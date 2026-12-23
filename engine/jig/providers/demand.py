"""Loading by demand (docs/ai/models/runtime.md#loading-by-demand): the models on this machine,
JIG's and Ollama's, share its GPU. Before one loads, what it needs is counted against the GPU's
memory free now, and the least recently used are unloaded until it fits, rather than letting the GPU
run out. One left unused is unloaded after Preferences' Keep Models Loaded. A model in use is never
unloaded for another, and loads are made one at a time, so two can't both count the same room.

A model JIG hasn't used since it started (loaded by Ollama for another program) counts as the
least recently used."""

from __future__ import annotations

import asyncio
import contextlib
import time
from collections import Counter
from collections.abc import AsyncIterator, Awaitable, Callable
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from .. import hardware
from . import memory
from .base import ProviderError

if TYPE_CHECKING:
    from .base import Provider

# The room asked for when the GPU ran out of memory anyway: every other model that can be is
# moved off it or unloaded.
EVERYTHING = 1 << 62
# The context a model is loaded with when no call asks for one and what fits can't be told.
UNCOUNTED = 32768


def key(connection: str, name: str) -> str:
    """A model's value, as its connection lists it loaded: Ollama's `:latest` is the bare name."""
    return f"{connection}:{name.removesuffix(':latest')}"


class Demand:
    """The models loaded on this machine. `local` gives the providers of the connections that
    load models here (JIG's own, an Ollama on this machine); `keep` Keep Models Loaded, in
    seconds (0 until another needs the room); `said` is told of each model unloaded, and why;
    `ceiling` Context When Not Set, the most context `context` gives (0: what fits)."""

    def __init__(
        self,
        local: Callable[[], list[Provider]],
        keep: Callable[[], float],
        said: Callable[[str], None] = lambda _: None,
        ceiling: Callable[[], int] = lambda: 0,
    ):
        self.local = local
        self.keep = keep
        self.said = said
        self.ceiling = ceiling
        # The context each was loaded with by `context`, not by a call that set one: a restart
        # chooses again, and a call that sets none keeps it.
        self.chosen: dict[str, int] = {}
        # When each was last used (monotonic), and the calls using each now, by model value, so
        # it isn't unloaded for another: any provider's, and from when the call asks for it, a
        # wait for it to load included. A worker's restart waits for `Worker.calls` instead,
        # which counts only calls already on it: a call waiting for the restart is busy here.
        self.used: dict[str, float] = {}
        self.busy: Counter[str] = Counter()
        # When each left unused will be unloaded (epoch), with its timer.
        self.until: dict[str, float] = {}
        self._timers: dict[str, asyncio.TimerHandle] = {}
        self._unloading: set[asyncio.Task] = set()
        self._lock = asyncio.Lock()

    # ── Using ────────────────────────────────────────────────────────────────

    @contextlib.asynccontextmanager
    async def using(
        self, value: str, unload: Callable[[], Awaitable[Any]] | None = None
    ) -> AsyncIterator[None]:
        """While a call uses `value`: in use, so not unloaded for another, and then the most
        recently used. Once nothing uses it, `unload` is called after Keep Models Loaded (JIG's
        workers; Ollama is told `keep_alive` and unloads its own)."""
        self._cancel(value)
        self.busy[value] += 1
        try:
            yield
        finally:
            self.busy[value] -= 1
            self.used[value] = time.monotonic()
            if self.busy[value] <= 0:
                del self.busy[value]
                if unload is not None:
                    self._unload_later(value, unload)

    def until_iso(self, value: str) -> str | None:
        """When `value` will be unloaded if it's left unused, as Loaded Models says it."""
        at = self.until.get(value)
        return datetime.fromtimestamp(at, UTC).isoformat() if at else None

    def forget(self, value: str) -> None:
        """`value` was unloaded: it has no time left."""
        self._cancel(value)
        self.chosen.pop(value, None)

    def _cancel(self, value: str) -> None:
        timer = self._timers.pop(value, None)
        if timer:
            timer.cancel()
        self.until.pop(value, None)

    def _unload_later(self, value: str, unload: Callable[[], Awaitable[Any]]) -> None:
        keep = self.keep()
        if keep <= 0:
            return

        def due() -> None:
            self._timers.pop(value, None)
            self.until.pop(value, None)
            if self.busy[value]:
                return
            task = asyncio.ensure_future(self._unload_unused(value, unload))
            self._unloading.add(task)
            task.add_done_callback(self._unloading.discard)

        self._timers[value] = asyncio.get_running_loop().call_later(keep, due)
        self.until[value] = time.time() + keep

    async def _unload_unused(self, value: str, unload: Callable[[], Awaitable[Any]]) -> None:
        async with self._lock:
            if self.busy[value]:
                return
            with contextlib.suppress(ProviderError):
                if await unload() is not False:
                    self.said(f"Unloaded {value}, unused for {self.keep() / 60:g} minutes")

    # ── Loading ──────────────────────────────────────────────────────────────

    @contextlib.asynccontextmanager
    async def loading(self) -> AsyncIterator[None]:
        """Around a load: one at a time, so `context` and `room` count what's loaded."""
        async with self._lock:
            yield

    async def shared(self) -> bool:
        """Whether there's a GPU to share: without one, nothing need be unloaded for room."""
        return bool(await asyncio.to_thread(hardware.gpus))

    async def _loaded(self) -> list[dict[str, Any]]:
        """Every model loaded on this machine, with its provider and value."""
        found: list[dict[str, Any]] = []
        for p in self.local():
            with contextlib.suppress(ProviderError):
                for m in await p.loaded():
                    found.append({**m, "value": key(p.connection, m["name"]), "provider": p})
        return found

    def _unloadable(self, loaded: list[dict[str, Any]], value: str) -> list[dict[str, Any]]:
        """Those that may make room for `value`, the least recently used first."""
        free = [
            m
            for m in loaded
            if m["value"] != value and not self.busy[m["value"]] and m.get("device") != "cpu"
        ]
        return sorted(free, key=lambda m: self.used.get(m["value"], 0.0))

    async def held(self, value: str) -> tuple[int, int]:
        """The GPU memory the other models loaded on this machine hold: all of them, and those
        that could be unloaded to make room for `value` (any model's, when "")."""
        loaded = [m for m in await self._loaded() if m["value"] != value]
        return sum(_held(m) for m in loaded), sum(_held(m) for m in self._unloadable(loaded, value))

    async def context(self, value: str, s: memory.Split, trained: int | None) -> int | None:
        """The context `value` loads with when no call asks for one
        (docs/ai/context.md#the-context-window): the largest that fits on the GPU beside its
        weights, counting what could be unloaded and its own memory as free, up to its trained
        context and `ceiling`, and at least `memory.LEAST_CONTEXT` (more spills to the CPU).
        Without a GPU, or with none of it there, the largest that fits in system memory. None
        without the figures, for llama.cpp's own."""
        if not s.whole_kv or not s.whole_kv[0]:
            return None
        limits = [n for n in (trained, self.ceiling()) if n and n > 0]
        most = min(limits) if limits else None
        gpus = await asyncio.to_thread(hardware.gpus_now)
        ram = await asyncio.to_thread(hardware.memory)
        free = 0
        if gpus:
            loaded = await self._loaded()
            own = sum(_held(m) for m in loaded if m["value"] == value)
            others = [m for m in loaded if m["value"] != value]
            free = own + sum(_held(m) for m in self._unloadable(others, value))
        fits = memory.fit(s, trained, gpus, free, ram)
        least = min(trained or memory.LEAST_CONTEXT, memory.LEAST_CONTEXT)
        fitting = fits["context"] // 1024 * 1024 if fits else min(most or UNCOUNTED, UNCOUNTED)
        return max(least, min(most, fitting) if most else fitting)

    async def room(self, value: str, need: int, unload: bool = True) -> bool:
        """Unload the least recently used of the others until `need` bytes of the GPU are free
        for `value`, as many as it takes; with none left to unload, it loads anyway, partly on
        the CPU or failing as llama.cpp or Ollama says. Called inside `loading`. Not to
        `unload`, False when there isn't room, for `value` to load on the CPU instead."""
        gpus = await asyncio.to_thread(hardware.gpus_now)
        if not gpus:
            return True
        free = sum(g["total"] - g["used"] for g in gpus)
        if need <= free:
            return True
        if not unload:
            self.said(f"Loaded {value} on the CPU: the GPU has no room")
            return False
        for m in self._unloadable(await self._loaded(), value):
            if free >= need:
                break
            p: Provider = m["provider"]
            try:
                unloaded = await p.make_room(m["name"])
            except ProviderError:
                continue
            free += _held(m)
            if unloaded:
                self.forget(m["value"])
                self.said(f"Unloaded {m['value']} to make room for {value}")
            else:
                self.said(f"Moved {m['value']} into system memory to make room for {value}")
        return True


def _held(m: dict[str, Any]) -> int:
    """The GPU memory a loaded model holds: what its process uses, or its size where that can't
    be read (an AMD card's); none for an image model's part in system memory."""
    if m.get("device") == "cpu":
        return 0
    return int(m.get("vram") or m.get("size") or 0)
