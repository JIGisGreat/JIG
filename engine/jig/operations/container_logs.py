"""A container's output (docs/editors/containers/logs-and-console.md#logs): read as Read Container
Logs reads it, and followed while a window's Info editor shows it. One stream per container however
many windows show it, its lines announced as `containers` changing with `logs` (`id`, `lines` as
[stream, time, text], and how many were `skipped`), in batches at most five times a second and
of about `MAX_MESSAGE` bytes, the oldest let go past that; and its `state` as it changes
(`running`, `stopped`, `gone`, `lost`). A container that stops is followed again when it starts,
Docker's event stream saying so. Nothing of it is written to JIG's log or its files."""

from __future__ import annotations

import asyncio
import contextlib
import functools
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from .. import containers
from .base import Invalid, NotFound, Unavailable
from .container_images import ContainerImageOps

Line = containers.logs.Line

# Seconds before trying the socket again, after each failure in turn, as the event stream's.
BACKOFF = (1.0, 2.0, 5.0, 10.0, 30.0)
# How far back a stream starts, in seconds: a window reads what came before it from Read
# Container Logs, and the lines both give are told apart by their times.
LOOKBACK = 5.0
# How far before its last line a stream that ended starts again, in seconds, for a line stamped
# earlier on the other stream that hadn't come; the lines read again are told by `Seen`.
OVERLAP = 2.0
# Seconds between a stream's announcements, and about the most each carries.
FLUSH = 0.2
MAX_MESSAGE = 128 * 1024
# The most containers followed at once, every window's together.
MAX_LOGS = 16
# What starts a container that stopped, or ends it: a stream waiting on one asks again.
WAKING = ("start", "restart", "unpause", "destroy")


class Batch:
    """A stream's lines, sent `FLUSH` seconds after the first comes; past `MAX_MESSAGE` the
    oldest are let go, and counted. A line sent already, read again when the stream starts again
    `OVERLAP` seconds back, is passed over (`logs.Seen`); one stamped earlier than the last is
    sent all the same, as stdout's and stderr's are stamped apart."""

    def __init__(self, send: Callable[[list[list[str]], int], None]) -> None:
        self.send = send
        self.kept = containers.logs.Kept(MAX_MESSAGE)
        self.seen = containers.logs.Seen(2 * OVERLAP)
        self.due: asyncio.TimerHandle | None = None

    def add(self, lines: list[Line]) -> None:
        fresh = [ln for ln in lines if self.seen.fresh(ln)]
        if not fresh:
            return
        self.kept.add(fresh)
        if self.due is None:
            self.due = asyncio.get_running_loop().call_later(FLUSH, self.flush)

    def flush(self) -> None:
        self.cancel()
        kept = self.kept
        if kept.lines:
            self.kept = containers.logs.Kept(MAX_MESSAGE)
            self.send([list(ln) for ln in kept.lines], kept.dropped)

    def cancel(self) -> None:
        if self.due is not None:
            self.due.cancel()
            self.due = None


@dataclass
class Following:
    """A container followed: as it was asked for, its id once found, and what wakes it."""

    task: asyncio.Task | None = None
    id: str = ""
    woken: asyncio.Event = field(default_factory=asyncio.Event)


class ContainerLogOps(ContainerImageOps):
    @functools.cached_property
    def _container_logs(self) -> dict[str, Following]:
        return {}

    async def read_container_logs(
        self,
        container: str,
        tail: int = 100,
        since: str = "",
        stdout: bool = True,
        stderr: bool = True,
        plain: bool = False,
    ) -> dict[str, Any]:
        """A container's output so far, by name, id or the start of one: its last `tail` lines
        (0 for all, at most 10,000), since `since` (a time, or 30s, 10m, 2h, 1d ago), stdout's,
        stderr's or both, at most about 512 KB of them, the oldest let go (`truncated`). Each
        line [stream, time, text], the time UTC to the nanosecond, the text with the colours it
        was written in (ANSI escapes), or without any escape when `plain`; with `id`, `name`,
        `tty` (all of it stdout then) and `running`."""
        async with self._docker() as (api, _):
            return await containers.logs.read(api, container, tail, since, stdout, stderr, plain)

    def _container_logs_settle(self, wanted: list[str]) -> None:
        """Follow the containers `wanted` and only those. On the event loop."""
        f = self._container_logs
        for asked in [a for a in f if a not in wanted]:
            task = f.pop(asked).task
            if task is not None:
                task.cancel()
        for asked in wanted[:MAX_LOGS]:
            following = f.get(asked)
            if following is None or following.task is None or following.task.done():
                following = f[asked] = Following()
                following.task = asyncio.create_task(self._follow_container_logs(asked, following))

    def _container_logs_heard(self, change: dict[str, str]) -> None:
        """What Docker's event stream said: a stream waiting on a container that stopped asks
        again when it starts or is removed, and every one when the daemon's back."""
        back = change.get("kind") == "daemon" and change.get("event") == "back"
        if not back and (change.get("kind") != "container" or change.get("event") not in WAKING):
            return
        for asked, following in self._container_logs.items():
            if back or change.get("id") in (following.id, asked) or change.get("name") == asked:
                following.woken.set()

    async def _follow_container_logs(self, asked: str, following: Following) -> None:
        def send(**fields: Any) -> None:
            self._changed("containers", logs={"id": asked, **fields})

        batch = Batch(lambda lines, skipped: send(lines=lines, skipped=skipped))
        since = f"{time.time() - LOOKBACK:.9f}"
        state, tries = "", 0

        def now(said: str, name: str = "") -> str:
            if said != state:
                send(state=said, **({"name": name} if name else {}))
            return said

        try:
            while True:
                try:
                    async with self._docker() as (api, _):
                        found = await containers.logs.about(api, asked)
                        following.id, tries = found["id"], 0
                        following.woken.clear()
                        if found["running"]:
                            state = now("running", found["name"])
                        await containers.logs.stream(
                            api, found, batch.add, follow=True, since=since
                        )
                        batch.flush()
                        if last := batch.seen.last:
                            since = f"{float(containers.logs.unix(last)) - OVERLAP:.9f}"
                        found = await containers.logs.about(api, asked)
                    if found["running"]:
                        continue  # it stopped and started again, or the stream was cut
                    state = now("stopped", found["name"])
                    await following.woken.wait()
                    continue
                except NotFound:
                    batch.flush()
                    now("gone")
                    return
                except Invalid:
                    return  # one Docker won't read
                except Unavailable:
                    batch.flush()
                    state = now("lost")
                await asyncio.sleep(BACKOFF[min(tries, len(BACKOFF) - 1)])
                tries += 1
        finally:
            batch.cancel()

    async def _stop_container_logs(self) -> None:
        tasks = [f.task for f in self._container_logs.values() if f.task is not None]
        self._container_logs.clear()
        for task in tasks:
            task.cancel()
            with contextlib.suppress(BaseException):
                await task
