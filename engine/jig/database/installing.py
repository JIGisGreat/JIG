"""JIG's own server for the connection (`connection.py`): started, and in the background installed
the first time (`releases.py`) or a folder SurrealDB 2 wrote moved (`moving.py`); until either
is done, calls are told so at once."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable, Coroutine
from pathlib import Path
from typing import Any

from ..file_lock import FileLock
from ..messages import Message, Said, Value, msg, reason
from ..runtimes.install import InstallError
from ..settings import Settings
from . import moving, releases
from . import server as own
from .names import DatabaseError, Unavailable, message

# After a failed install or move, calls are told why without trying again for this long,
# doubled after each failure up to the longest; Try Again in the Database editor tries now.
RETRY_AFTER, RETRY_LONGEST = 30.0, 600.0
INSTALLING = msg("Installing SurrealDB, JIG's database server: the database opens once it's done")
MOVING = msg("Moving the database to SurrealDB 3.3: it opens once it's done")


class _OwnServer:
    folder: Path
    lock: FileLock
    settings: Callable[[], Settings]
    programs: Path
    password: Path
    _error: Value | None
    # Installing or moving in the background, then opening; which one; when it may be tried
    # again after it failed, how long the next wait is, and why it failed.
    _install: asyncio.Task[None] | None = None
    _job = "install"
    _retry_at = 0.0
    _wait = RETRY_AFTER
    _install_error: Value = ""
    # Called when an install or move ends, either way, so the engine can announce it.
    settled: Callable[[], None]

    async def open(self) -> None:
        raise NotImplementedError

    def retry(self) -> None:
        """Try installing or moving again on the next call, rather than waiting."""
        self._retry_at, self._wait = 0.0, RETRY_AFTER

    def _installing(self) -> bool:
        return self._install is not None and not self._install.done()

    def _moving(self) -> bool:
        return self._installing() and self._job == "move"

    def _program_folder(self) -> Path:
        chosen = self.settings().surrealdb_dir
        return Path(chosen).expanduser() if chosen else self.programs

    def _moving_folder(self) -> Path:
        """Where the last 2.x is installed: beside JIG's own install in `<data>/runtimes`,
        never the image's folder, which is read-only."""
        return self.programs.parent / releases.MOVING.folder

    def _begin(self, job: str, work: Coroutine[Any, Any, None]) -> Unavailable:
        """Begin `work` in the background; what calls are told."""
        self._job = job
        self._install = asyncio.create_task(work)
        return Unavailable(MOVING if job == "move" else INSTALLING)

    async def _start(self) -> own.Server:
        """JIG's own server over the folder, once it's installed and the folder is 3.x's."""
        if self._installing():
            raise Unavailable(MOVING if self._job == "move" else INSTALLING)
        if time.monotonic() < self._retry_at:
            raise Unavailable(self._install_error)
        folder = self._program_folder()
        if (program := releases.installed(folder)) is None:
            raise self._begin("install", self._installing_into(folder))
        if not moving.is_moving(self.folder):
            try:
                return await own.start(program, self.folder, own.password(self.password))
            except own.WrittenBy2:
                pass
        raise self._begin("move", self._moving_with(program))

    async def _installing_into(self, folder: Path) -> None:
        try:
            await releases.install(folder)
        except Exception as e:
            why = reason(e) if isinstance(e, InstallError) else message(e)
            self._failed(
                Message("Can't install SurrealDB, JIG's database server: {reason}", reason=why)
            )
            return
        await self._done()

    async def _moving_with(self, program: Path) -> None:
        """Move the folder SurrealDB 2 wrote, holding its lock (`_ready` let go of it)."""
        try:
            if not self.lock.acquire():
                raise Unavailable("The database is in use by another JIG engine")
            try:
                old = await releases.install(self._moving_folder(), releases.MOVING)
                await moving.move(program, old, self.folder, own.password(self.password))
            finally:
                self.lock.release()
        except Exception as e:
            why = reason(e) if isinstance(e, Said) else message(e)
            self._failed(Message("Can't move the database to SurrealDB 3.3: {reason}", reason=why))
            return
        await self._done()

    def _failed(self, why: Message) -> None:
        self._install_error = why
        self._retry_at = time.monotonic() + self._wait
        self._wait = min(self._wait * 2, RETRY_LONGEST)
        if isinstance(self._error, Message) and self._error.key in (INSTALLING, MOVING):
            self._error = why
        self.settled()

    async def _done(self) -> None:
        self.retry()
        await self.open()
        self.settled()

    async def converters(self) -> tuple[Path, Path]:
        """SurrealDB 3 and the last 2.x, installed first if they aren't, to read an export JIG
        made under 2.x (`moving.converted`)."""
        try:
            folder = self._program_folder()
            new = releases.installed(folder) or await releases.install(folder)
            return new, await releases.install(self._moving_folder(), releases.MOVING)
        except InstallError as e:
            raise DatabaseError(
                "Can't read a database export made by SurrealDB 2: {reason}", reason=reason(e)
            ) from e
