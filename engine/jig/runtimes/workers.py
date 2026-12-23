"""Workers (docs/ai/models/runtime.md#workers): each loaded model in a `llama-server` process of its
own, which JIG starts and stops. Stopping one is the only sure way to give its GPU memory back, and
one that crashes or runs out of memory can't take the engine with it.

A worker listens on a free port on this machine only, and answers only requests with its own key,
given in its environment so it isn't in the process list. It's one of the engine's helpers,
stopped with it even when the engine is killed (`process/helpers.py`)."""

from __future__ import annotations

import asyncio
import contextlib
import re
import secrets
import socket
import time
from collections import deque
from collections.abc import AsyncIterator, Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx2 as httpx

from ..messages import Said
from ..process import helpers
from . import architectures, builds

# How long a model has to load before it's given up on: a big one from a slow disk takes minutes.
LOAD_TIMEOUT = 600.0
# Lines of a worker's output kept, to say why it stopped.
TAIL = 40
# What llama.cpp says Flash Attention came to as it loads a model, and the device that can't run
# it, when one can't.
FLASH = re.compile(r"Flash Attention (enabled|disabled)", re.IGNORECASE)
NO_FLASH = re.compile(r"flash attention not supported by (\S+)", re.IGNORECASE)
# What llama.cpp says of a model whose architecture it doesn't know.
UNKNOWN_ARCHITECTURE = re.compile(r"unknown model architecture: '([^']*)'")


class WorkerError(Said, Exception):
    pass


def unknown_architecture(model: str, architecture: str, installed: str | None) -> WorkerError:
    """Why `model`, of an `architecture` the `installed` build doesn't know, didn't load: an older
    build than JIG pins is updated when the pinned one loads it; an image model's never loads;
    otherwise JIG can't run it yet."""
    if architectures.image(architecture):
        return WorkerError(
            "{model} is an image model's file ({architecture}), which llama.cpp doesn't load",
            model=model,
            architecture=architecture,
        )
    if installed and installed != builds.BUILD and architecture in architectures.ARCHITECTURES:
        return WorkerError(
            "{model} is a model of a kind llama.cpp {build} can't load ({architecture}): update "
            "llama.cpp under Runtimes, in Preferences › System, to run it",
            model=model,
            build=installed,
            architecture=architecture,
        )
    return WorkerError(
        "{model} is a model of a kind JIG's llama.cpp can't load yet ({architecture})",
        model=model,
        architecture=architecture,
    )


@dataclass
class Worker:
    model: str
    path: Path
    port: int
    key: str
    process: asyncio.subprocess.Process
    started: float = field(default_factory=time.time)
    # The context it runs with, once it says, and the flags its settings gave.
    context: int | None = None
    args: tuple[str, ...] = ()
    tail: deque[str] = field(default_factory=lambda: deque(maxlen=TAIL))
    # The calls in flight on it, set when there are none; retiring, the restarts waiting to stop
    # it, keeps new calls off it until it restarts (`Workers.retire`). Not `Demand.busy`, which
    # counts by model and includes the call asking for the restart: waiting for that would never
    # end, and a new worker's count starts at 0 while calls on the one it replaced finish.
    calls: int = 0
    idle: asyncio.Event = field(default_factory=asyncio.Event)
    retiring: int = 0
    # The task reading its output, held here as asyncio holds a task only weakly.
    reading: asyncio.Task[None] | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        self.idle.set()

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    @property
    def headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.key}"}

    def said(self) -> str:
        """Its last lines of output, for an error."""
        return "\n".join(self.tail)


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Workers:
    """The running workers, by model name. `server` is the installed `llama-server`, None when
    no runtime is; `environ` the environment workers start with (the engine's, with
    Preferences' variables); `build` the build installed, to say why a model didn't load."""

    def __init__(
        self,
        server: Callable[[], Path | None],
        environ: Callable[[], Mapping[str, str]],
        on_change: Callable[[], None] = lambda: None,
        build: Callable[[], str | None] = lambda: None,
    ):
        self.server = server
        self.build = build
        self.environ = environ
        self.on_change = on_change
        self.running: dict[str, Worker] = {}
        # What Flash Attention came to the last time each model loaded, by model: `on`, and the
        # `device` that couldn't run it (docs/ai/models/model-settings.md).
        self.flash: dict[str, dict[str, Any]] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    def _lock(self, model: str) -> asyncio.Lock:
        return self._locks.setdefault(model, asyncio.Lock())

    async def start(
        self,
        model: str,
        path: Path,
        embedding: bool = False,
        context: int | None = None,
        settings: Sequence[str] = (),
    ) -> Worker:
        """The worker running `model` from the GGUF at `path`, started if it isn't, once it's
        ready: an embedding model's to embed, any other's to chat with its own template, tool
        calls held to their schemas by the grammar llama.cpp makes of them. With `context`, it
        runs with that many tokens, restarted if it runs with others (as Ollama reloads a model
        asked for another context); without, llama.cpp's own. An embedding model takes a text
        in one batch, so its batches are its context, and any text that fits is embedded.
        `settings` are the flags of the model's settings (docs/ai/models/model-settings.md); one
        running with others is restarted too."""
        settings = tuple(settings)
        async with self._lock(model):
            w = self.running.get(model)
            if w and w.process.returncode is None:
                same = (not context or w.context == context) and w.args == settings
                if not w.retiring and same:
                    return w
                del self.running[model]
                await self._end(w)
            server = self.server()
            if server is None:
                raise WorkerError(
                    "No runtime is installed: install llama.cpp under Runtimes, in "
                    "Preferences › System"
                )
            port, key = free_port(), secrets.token_urlsafe(24)
            env = {**environment(self.environ()), "LLAMA_ARG_API_KEY": key}
            args = ["-m", str(path), "--host", "127.0.0.1", "--port", str(port)]
            args += ["--alias", model, "--offline"]
            args += ["--embeddings"] if embedding else ["--jinja"]
            args += ["--ctx-size", str(context)] if context else []
            if embedding and context:
                args += ["--batch-size", str(context), "--ubatch-size", str(context)]
            args += settings
            process = await helpers.start(
                str(server),
                *args,
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT,
                env=env,
                cwd=str(server.parent),
            )
            w = Worker(model, path, port, key, process, args=settings)
            w.reading = asyncio.create_task(self._read(w))
            try:
                await self._ready(w)
            except BaseException:
                await self._end(w)
                w.reading.cancel()
                raise
            self.running[model] = w
            self.on_change()
            return w

    async def _read(self, w: Worker) -> None:
        assert w.process.stdout is not None
        # Off when asked for says nothing about what it could be.
        asked = w.args[w.args.index("--flash-attn") + 1] if "--flash-attn" in w.args else "auto"
        device = None
        async for line in w.process.stdout:
            text = line.decode(errors="replace").rstrip()
            w.tail.append(text)
            if found := NO_FLASH.search(text):
                device = found[1].rstrip(",")
            elif asked != "off" and (found := FLASH.search(text)):
                on = found[1].lower() == "enabled"
                self.flash[w.model] = {"on": on, "device": None if on else device}

    async def _ready(self, w: Worker) -> None:
        """Wait for its `/health` to say it's loaded, then read the context it runs with."""
        deadline = time.monotonic() + LOAD_TIMEOUT
        async with httpx.AsyncClient(base_url=w.url, headers=w.headers, timeout=5.0) as client:
            while True:
                if w.process.returncode is not None:
                    await asyncio.sleep(0.1)  # its last words
                    if found := UNKNOWN_ARCHITECTURE.search(w.said()):
                        raise unknown_architecture(w.model, found[1], self.build())
                    raise WorkerError(
                        f"llama.cpp stopped while loading {w.model} (exit code "
                        f"{w.process.returncode}):\n{w.said()}".rstrip()
                    )
                with contextlib.suppress(httpx.TransportError):
                    if (await client.get("/health")).status_code == 200:
                        break
                if time.monotonic() > deadline:
                    raise WorkerError(
                        "{model} didn't load in {minutes} minutes",
                        model=w.model,
                        minutes=f"{LOAD_TIMEOUT / 60:.0f}",
                    )
                await asyncio.sleep(0.25)
            with contextlib.suppress(httpx.HTTPError, ValueError, KeyError, TypeError):
                props = (await client.get("/props")).json()
                w.context = int(props["default_generation_settings"]["n_ctx"])

    @contextlib.contextmanager
    def use(self, w: Worker) -> Iterator[None]:
        """While a call is in flight on `w`, so it isn't restarted under it."""
        w.calls += 1
        w.idle.clear()
        try:
            yield
        finally:
            w.calls -= 1
            if not w.calls:
                w.idle.set()

    def in_use(self, model: str) -> bool:
        """Whether a call is in flight on `model`'s worker."""
        w = self.running.get(model)
        return bool(w and w.calls)

    @contextlib.asynccontextmanager
    async def retire(
        self, model: str, waiting: Callable[[int], None] = lambda _: None
    ) -> AsyncIterator[None]:
        """Keep new calls off `model`'s worker and wait for those in flight on it to finish
        before it's restarted, as Ollama waits before reloading a model, rather than cutting
        their replies off. `waiting` is told how many there are, when there are any. A restart
        that ends without stopping it, cancelled or failed, lets it take calls again, unless
        another is waiting too."""
        w = self.running.get(model)
        if w is None or w.process.returncode is not None:
            yield
            return
        w.retiring += 1
        try:
            if w.calls:
                waiting(w.calls)
            await w.idle.wait()
            yield
        finally:
            w.retiring -= 1

    async def stop(self, model: str) -> bool:
        """Stop the worker running `model`; False when none was."""
        async with self._lock(model):
            w = self.running.pop(model, None)
            if w is None:
                return False
            await self._end(w)
        self.on_change()
        return True

    async def stop_all(self) -> None:
        for model in list(self.running):
            await self.stop(model)

    async def _end(self, w: Worker) -> None:
        await helpers.end(w.process)

    def alive(self) -> list[Worker]:
        """The workers running, those that stopped on their own forgotten."""
        for model, w in list(self.running.items()):
            if w.process.returncode is not None:
                del self.running[model]
        return list(self.running.values())

    def describe(
        self, w: Worker, vram: Mapping[int, int], until: str | None, sizes: Mapping[str, int]
    ) -> dict[str, Any]:
        """As Loaded Models lists it: its files' size (all of a split model's parts, and its
        projector, as the store's `sizes` have it), the GPU memory its process uses, the context
        it runs with, and when it'll be unloaded if it's left unused (`until`)."""
        size, used = sizes.get(w.model, 0), vram.get(w.process.pid, 0)
        return {
            "name": w.model,
            "size": max(size, used),
            "vram": used,
            "context": w.context,
            "until": until,
        }


def environment(environ: Mapping[str, str]) -> dict[str, str]:
    """The engine's environment for a worker, without the variables llama.cpp would take as its
    own settings (`LLAMA_ARG_*`), which JIG gives."""
    return {k: v for k, v in environ.items() if not k.startswith("LLAMA_ARG_")}
