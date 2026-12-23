"""A container's console (docs/editors/terminal.md#a-containers-console): a Terminal session whose
process runs in a container through Docker's exec API (`execs.py`), with a TTY, its stream
taken both ways while it runs. It's resized as the area is, ends with the process or the
container, and closing it closes the stream, which ends a shell at its prompt; what still runs
after a moment, a program that doesn't read its input, is ended (`ending.py`)."""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from typing import Any

from ..messages import Message
from ..process import MAX_PENDING_INPUT, Session, size
from . import ending, execs
from .client import Api, Daemon
from .errors import Missing, Refused, Unreachable
from .logs import about

# What opens the API for as long as the console runs: the operations' `_docker`.
Docker = Callable[[], AbstractAsyncContextManager[tuple[Api, Daemon]]]


class Console(Session):
    """A process in a container, on a TTY. `start` runs it in a task of its own, which holds the
    API's connection until the process ends or the console is closed."""

    kind = "container"

    def __init__(self, id: str, command: str, on_change: Callable[[], None]):
        super().__init__(id, "", on_change)
        self.command = command
        self.container: dict[str, str] = {"id": "", "name": ""}
        self.user = ""
        self.folder = ""
        # Whether the container stopped (or was removed) under it.
        self.stopped = False
        self._task: asyncio.Task | None = None
        self._pending = bytearray()
        self._input = asyncio.Event()
        self._size: tuple[int, int] = (80, 24)
        self._resized = asyncio.Event()
        self._docker: Docker | None = None
        self._made: execs.Made | None = None
        self._shell = True
        # What's been read, while it's few enough bytes to be Docker refusing the start.
        self._heard = 0

    def describe(self) -> dict[str, Any]:
        return {
            **super().describe(),
            "folder": self.folder,
            "cwd": self.folder,
            "shell": self.command.split()[0] if self.command.strip() else "shell",
            "pid": None,
            "command": self.command,
            "user": self.user,
            "container": dict(self.container),
            "stopped": self.stopped,
        }

    async def start(
        self,
        docker: Docker,
        container: str,
        argv: list[str],
        named: Callable[[str], str],
        shells: execs.Shells,
        user: str = "",
        folder: str = "",
        cols: int = 80,
        rows: int = 24,
    ) -> None:
        """Make the exec and take its stream, raising what refused it; then it runs on in its
        task. `named` gives the session its name from the container's; `shells` says whether
        it has a shell, without which there's no console but a program's."""
        self.user, self.folder, self._docker = user, folder, docker
        self._size = size(cols, rows)
        ready: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        self._task = asyncio.create_task(self._run(docker, container, argv, named, shells, ready))
        try:
            await asyncio.shield(ready)
        except asyncio.CancelledError:
            self._task.cancel()
            raise

    async def _run(
        self,
        docker: Docker,
        container: str,
        argv: list[str],
        named: Callable[[str], str],
        shells: execs.Shells,
        ready: asyncio.Future[None],
    ) -> None:
        code: int | None = None
        try:
            async with docker() as (api, _):
                found = await about(api, container)
                self.container = {"id": found["id"], "name": found["name"]}
                if not found["running"]:
                    raise Refused(Message(execs.NOT_RUNNING, container=found["name"]))
                self._shell = await shells.of(api, found["id"])
                if argv == execs.SHELL and not self._shell:
                    raise Refused(Message(execs.NO_SHELL, container=found["name"], sh=execs.SH))
                self.name = named(f"{found['name']} (container)")
                made = self._made = await execs.create(
                    api,
                    found,
                    argv,
                    tty=True,
                    user=self.user,
                    folder=self.folder,
                    mark=execs.new_mark(),
                )
                cols, rows = self._size
                async with execs.attach(api, made.id, made.name, True, cols, rows) as stream:
                    ready.set_result(None)
                    await self._streamed(api, made.id, stream)
                code = await execs.exit_code(api, made.id)
                self.stopped = await _stopped(api, found["id"])
        except asyncio.CancelledError:
            raise
        except Exception as e:
            if not ready.done():
                ready.set_exception(e)
                return
        self._finish(code)

    async def _streamed(self, api: Api, exec_id: str, stream: Any) -> None:
        """Output to the areas until the stream ends, while input and sizes go the other way."""
        helpers = [
            asyncio.create_task(self._writing(stream)),
            asyncio.create_task(self._resizing(api, exec_id)),
        ]
        try:
            while chunk := await execs.read(stream):
                self._output(self._plainly(chunk))
        finally:
            for task in helpers:
                task.cancel()
            await asyncio.gather(*helpers, return_exceptions=True)

    def _plainly(self, chunk: bytes) -> bytes:
        """What's read, or, when it's Docker saying its runtime couldn't start the program (a
        container with no shell), that said plainly."""
        heard, self._heard = self._heard, self._heard + len(chunk)
        if heard > 4096 or self._made is None:
            return chunk
        why = execs.not_started(chunk.decode("utf-8", errors="replace"), self._made.name)
        return chunk if why is None else f"{why}\r\n".encode()

    async def _writing(self, stream: Any) -> None:
        while True:
            await self._input.wait()
            self._input.clear()
            data, self._pending = bytes(self._pending), bytearray()
            if data:
                try:
                    await stream.write(data)
                except Exception:  # the stream is going: what's read says when it's gone
                    return

    async def _resizing(self, api: Api, exec_id: str) -> None:
        """The size the areas ask for, the latest only, once the exec has started (Docker
        refuses a resize before)."""
        self._resized.set()
        while True:
            await self._resized.wait()
            self._resized.clear()
            cols, rows = self._size
            with contextlib.suppress(Refused, Missing, Unreachable):
                await execs.resize(api, exec_id, cols, rows)

    def write(self, data: bytes) -> None:
        if self.ended or not data:
            return
        if len(self._pending) + len(data) <= MAX_PENDING_INPUT:
            self._pending += data
            self._input.set()

    def resize(self, cols: int, rows: int) -> None:
        with contextlib.suppress(TypeError, ValueError):
            self._size = size(cols, rows)
            self._resized.set()

    async def close(self) -> None:
        """Close the stream, which closes the process's input and ends a shell at its prompt;
        what still runs a moment later is ended, its children too (`ending.py`), and `note`
        says how, or that it may still be running."""
        was_running = not self.ended
        task = self._task
        if task is not None and not task.done():
            task.cancel()
            with contextlib.suppress(BaseException):
                await task
        self.ended = True
        self._send({"type": "closed"})
        if was_running and self._made is not None and self._docker is not None:
            self.note = NOTES.get(await self._ended(self._docker, self._made), "")

    async def _ended(self, docker: Docker, made: execs.Made) -> str:
        try:
            async with docker() as (api, _):
                return await ending.end(api, made, self._shell, wait=ending.EOF_WAIT)
        except Exception:  # Docker out of reach, the container gone: nothing more to know
            return ending.LEFT


# What closing a console says of what still ran in it, after "Closed web (container)".
NOTES = {
    ending.ENDED: ", ending what still ran in it",
    ending.KILLED: ", killing what still ran in it, which didn't end when asked",
    ending.LEFT: "; what it ran couldn't be ended, and may still be running",
    ending.NO_SHELL: "; the container has no shell to end what it ran with, so it may still be "
    "running",
}


async def _stopped(api: Api, container_id: str) -> bool:
    try:
        return not (await about(api, container_id))["running"]
    except Missing:
        return True
    except (Refused, Unreachable):
        return False
