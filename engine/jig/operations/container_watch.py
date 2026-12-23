"""The Containers editor kept live (docs/editors/containers/editor.md#kept-live): while a window has
one open, Docker's event stream is followed and each change announced as `containers` changing, with
its `kind`, `event`, `id` and `name`, so the editor asks again for only what changed; the stream
is opened again, waiting longer each time, when the daemon goes away, and announced as the
`daemon`'s `lost` and `back`. The containers a window shows running have their CPU and memory
read, each announced as `containers` changing with `stats`, and stopped once no window shows
them. A window's Info editor showing a container's output has it followed
(`container_logs.py`), the event stream too, for when it starts again. Nothing is polled, and
none of it is an operation on the user's data, so it has no node."""

from __future__ import annotations

import asyncio
import contextlib
import functools
from dataclasses import dataclass, field
from typing import Any

from .. import containers
from .base import Invalid, NotFound, Unavailable
from .container_logs import MAX_LOGS, ContainerLogOps

# Seconds before trying the socket again, after each failure in turn.
BACKOFF = (1.0, 2.0, 5.0, 10.0, 30.0)
# The most containers whose stats are read at once, every window's together.
MAX_STATS = 64


@dataclass
class Watch:
    # Each window with a Containers editor open, and the containers whose stats it shows.
    windows: dict[str, list[str]] = field(default_factory=dict)
    # Each window with an Info editor showing a container's output, and the containers.
    logging: dict[str, list[str]] = field(default_factory=dict)
    events: asyncio.Task | None = None
    stats: dict[str, asyncio.Task] = field(default_factory=dict)


class ContainerWatchOps(ContainerLogOps):
    @functools.cached_property
    def _container_watch(self) -> Watch:
        return Watch()

    def containers_shown(
        self, window: str, open: bool, stats: list[str], logs: list[str] | None = None
    ) -> None:
        """What a window shows: whether it has a Containers editor open, the running
        containers whose CPU and memory it shows (the one selected and the rows in view), and
        those whose output its Info editors show, until it says otherwise or its events socket
        closes. On the event loop."""
        w = self._container_watch
        if open:
            w.windows[window] = [s for s in stats if isinstance(s, str) and s][:MAX_STATS]
        else:
            w.windows.pop(window, None)
        shown = [c for c in logs or [] if isinstance(c, str) and c][:MAX_LOGS]
        if shown:
            w.logging[window] = shown
        else:
            w.logging.pop(window, None)
        self._container_watch_settle()

    def _container_watch_settle(self) -> None:
        w = self._container_watch
        allowed, _ = self._containers_rule
        watched = bool(w.windows or w.logging)
        if watched and allowed and (w.events is None or w.events.done()):
            w.events = asyncio.create_task(self._follow_container_events())
        elif not watched and w.events is not None:
            w.events.cancel()
            w.events = None
        wanted: list[str] = []
        for ids in w.windows.values():
            wanted += [i for i in ids if i not in wanted]
        wanted = wanted[:MAX_STATS] if allowed else []
        for cid in [c for c in w.stats if c not in wanted]:
            w.stats.pop(cid).cancel()
        for cid in wanted:
            if cid not in w.stats or w.stats[cid].done():
                w.stats[cid] = asyncio.create_task(self._follow_container_stats(cid))
        logs: list[str] = []
        for ids in w.logging.values():
            logs += [i for i in ids if i not in logs]
        self._container_logs_settle(logs[:MAX_LOGS] if allowed else [])

    def _container_heard(self, change: dict[str, str]) -> None:
        self._changed("containers", **change)
        self._container_logs_heard(change)

    async def _follow_container_events(self) -> None:
        tries = 0
        lost = False
        while True:
            try:
                async with self._docker() as (api, _):
                    tries = 0
                    if lost:
                        lost = False
                        self._container_heard({"kind": "daemon", "event": "back"})
                    await containers.watching.follow_events(api, self._container_heard)
            except (Unavailable, NotFound, Invalid):
                pass
            if not lost:
                lost = True
                self._changed("containers", kind="daemon", event="lost")
            await asyncio.sleep(BACKOFF[min(tries, len(BACKOFF) - 1)])
            tries += 1

    async def _follow_container_stats(self, container: str) -> None:
        def heard(usage: dict[str, Any]) -> None:
            # Announced as a pull's progress is: not a change to the user's data, but what the
            # editor shows of it.
            self._changed("containers", stats={"id": container, **usage})

        tries = 0
        while True:
            try:
                async with self._docker() as (api, _):
                    tries = 0
                    await containers.watching.follow_stats(api, container, heard)
            except (NotFound, Invalid):
                return  # gone, or one Docker won't read
            except Unavailable:
                pass
            await asyncio.sleep(BACKOFF[min(tries, len(BACKOFF) - 1)])
            tries += 1

    async def stop_containers(self) -> None:
        """At shutdown: every run from the Run tab (what it ran ended), every pull, the event
        stream, every container's stats and output stopped."""
        for run in list(self._container_runs.values()):
            if run.task and not run.task.done():
                run.task.cancel()
                with contextlib.suppress(BaseException):
                    await run.task
        await self.stop_container_pulls()
        await self._stop_container_logs()
        w = self._container_watch
        w.windows.clear()
        w.logging.clear()
        tasks = [t for t in (w.events, *w.stats.values()) if t is not None]
        w.events = None
        w.stats.clear()
        for task in tasks:
            task.cancel()
            with contextlib.suppress(BaseException):
                await task
