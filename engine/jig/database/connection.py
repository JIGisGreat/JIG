"""The connection: JIG's own server and its folder's lock, the session and its roles, and running
SurrealQL as one of them."""

from __future__ import annotations

import asyncio
import contextlib
import re
import secrets
from collections.abc import Callable
from pathlib import Path
from typing import Any

from ..file_lock import FileLock
from ..messages import Value, reason, said_of
from ..settings import Settings
from . import server as own
from .installing import _OwnServer
from .names import (
    NAMESPACE,
    READER,
    SYSTEM,
    USER,
    WRITER,
    DatabaseError,
    Unavailable,
    failed,
    message,
)

# ── The connection ─────────────────────────────────────────────────────────────


class _Session:
    """The one connection and who it's signed in as: it changes who it's signed in as for each
    call (`Database.run`), which runs them one at a time."""

    def __init__(self, conn: Any, server: bool, root: tuple[str, str] | None):
        self.conn = conn
        self.server = server
        # A server's user and password; None for a server without authentication, where being
        # signed out is having every permission.
        self.root = root
        self.tokens: dict[str, str | None] = {"root": None, "writer": None, "reader": None}
        self.passwords: dict[str, str] = {}
        self.who: str | None = None
        self.database: str | None = None

    async def signin(self, which: str) -> None:
        """Sign in afresh (at connect, and when a token has run out)."""
        if which == "root":
            if self.root is None:
                await self.conn.invalidate()
            else:
                user, password = self.root
                tokens = await self.conn.signin({"username": user, "password": password})
                self.tokens["root"] = tokens.access
        else:
            name = WRITER if which == "writer" else READER
            tokens = await self.conn.signin(
                {
                    "namespace": NAMESPACE,
                    "database": USER,
                    "username": name,
                    "password": self.passwords[name],
                }
            )
            self.tokens[which] = tokens.access
        self.who, self.database = which, None

    async def become(self, which: str) -> None:
        if self.who != which:
            token = self.tokens[which]
            if which == "root" and self.root is None:
                await self.conn.invalidate()
            elif token is None:
                await self.signin(which)
            else:
                await self.conn.authenticate(token)
            self.who = which
        database = SYSTEM if which == "root" else USER
        if self.database != database:
            await self.conn.use(NAMESPACE, database)
            self.database = database

    async def close(self) -> None:
        with contextlib.suppress(Exception):
            await self.conn.close()


# Seconds a cancelled call is waited for, then its connection is closed.
CANCEL_WAIT = 10.0


def _results(raw: Any) -> list[dict[str, Any]]:
    """`query_raw`'s answer as one entry per statement, raising for a failed request."""
    if isinstance(raw, dict) and raw.get("error"):
        err = raw["error"]
        raise DatabaseError(err.get("message") if isinstance(err, dict) else str(err))
    out = raw.get("result") if isinstance(raw, dict) else raw
    return out if isinstance(out, list) else []


class _Connection(_OwnServer):
    """The connection, opened at start-up or on first use, and again when the settings change.
    Calls run one at a time, each signed in as the role it needs:

    - `root`, in `system`: JIG's own tables, and reading `system` for the Database editor;
    - `writer`, a user that owns `user` and nothing else: every change to `user`, and Execute,
      so SurrealQL from the user or a workflow can't reach `system`;
    - `reader`, a viewer of `user`: Query, so read-only is enforced by the database rather than
      by checking the text.
    """

    def __init__(
        self,
        folder: Path,
        lock: Path,
        settings: Callable[[], Settings],
        programs: Path,
        password: Path,
    ):
        self.folder = folder
        self.lock = FileLock(lock)
        self.settings = settings
        # Where JIG's own server is installed, unless the settings name another folder, and the
        # file with its root password.
        self.programs = programs
        self.password = password
        self.server: own.Server | None = None
        self._session: _Session | None = None
        self._key: tuple[str, str, str] | None = None
        # Why it isn't open: the engine's message, or the database's words.
        self._error: Value | None = None
        self._busy = False
        # Installing JIG's own server or moving its folder in the background (`installing.py`).
        self._install: asyncio.Task[None] | None = None
        self.settled: Callable[[], None] = lambda: None
        self._turn: asyncio.Lock | None = None
        # Counts connections, so modules that define tables (`chats/`) do it once per one.
        self.generation = 0

    # The settings that pick the database. The password is part of it so a change reconnects,
    # but it's never shown.
    def _wanted(self) -> tuple[str, str, str]:
        s = self.settings()
        return (s.database_url, s.database_user, s.database_password)

    @property
    def ready(self) -> bool:
        """Open, on the database the settings name."""
        return self._session is not None and self._key == self._wanted()

    def describe(self) -> dict[str, Any]:
        url = self._wanted()[0]
        if self.ready:
            status = "ready"
        elif self._error is not None and self._key == self._wanted():
            status = (
                "busy"
                if self._busy
                else "moving"
                if self._moving()
                else "installing"
                if self._installing()
                else "error"
            )
        else:
            status = "closed"
        return {
            "kind": "server" if url else "own",
            "location": url or str(self.folder),
            "user": self._wanted()[1],
            "status": status,
            "error": str(self._error) if status in ("busy", "error") else None,
            "error_said": said_of(self._error) if status in ("busy", "error") else None,
        }

    async def open(self) -> None:
        """Connect now, so the lock is taken at start-up. Failure is kept, not raised; JIG's own
        server not installed yet is installed in the background, and opened then."""
        with contextlib.suppress(Unavailable):
            async with self._lock():
                await self._ready()

    async def close(self) -> None:
        task, self._install = self._install, None
        if task is not None:
            task.cancel()
            await asyncio.wait({task})
        async with self._lock():
            await self._close()

    async def _close(self) -> None:
        session, self._session = self._session, None
        if session is not None:
            await session.close()
        await self._stop()
        self._key = None

    async def _stop(self) -> None:
        """Stop JIG's own server, if it runs, and let go of its folder."""
        server, self.server = self.server, None
        if server is not None:
            await server.stop()
        self.lock.release()

    def _lock(self) -> asyncio.Lock:
        if self._turn is None:
            self._turn = asyncio.Lock()
        return self._turn

    async def _ready(self) -> _Session:
        """The session, (re)connecting if the settings changed. Called holding the lock."""
        wanted = self._wanted()
        # JIG's own server stopped on its own (killed, or out of memory) is started again.
        alive = self.server is None or self.server.process.returncode is None
        if self._session is not None and self._key == wanted and alive:
            return self._session
        await self._close()
        self._key = wanted
        self._error, self._busy = None, False
        try:
            self._session = await self._connect(*wanted)
            self.generation += 1
        except Unavailable as e:
            await self._stop()
            self._error = reason(e)
            raise
        except Exception as e:
            await self._stop()
            self._error = message(e)
            raise Unavailable("Can't open the database: {error}", error=self._error) from e
        return self._session

    async def _connect(self, url: str, user: str, password: str) -> _Session:
        from surrealdb import AsyncSurreal

        if url:
            if not re.match(r"^(wss?|https?)://", url):
                raise Unavailable(
                    "JIG_DATABASE_URL should be a SurrealDB server's address, ws://, wss://, "
                    "http:// or https://, not {url}",
                    url=repr(url),
                )
            # The same server's WebSocket endpoint: HTTP connections have no sessions to sign
            # in and out of.
            target = re.sub(r"^http", "ws", url).rstrip("/")
            if not target.endswith("/rpc"):
                target += "/rpc"
        else:
            if not self.lock.acquire():
                pid = self.lock.holder()
                self._busy = True
                if pid:
                    raise Unavailable(
                        "The database is in use by another JIG engine (process {pid}). Give this "
                        "engine its own JIG_HOME, or stop the other one.",
                        pid=pid,
                    )
                raise Unavailable(
                    "The database is in use by another JIG engine. Give this engine its own "
                    "JIG_HOME, or stop the other one."
                )
            self.folder.mkdir(parents=True, exist_ok=True)
            self.server = await self._start()
            target, user, password = self.server.url, self.server.user, self.server.password

        try:
            # As the engine manages it: a call waits as long as it takes (an import, a big
            # Execute); a dropped socket is opened again by the next call (`_ready`), JIG's own
            # server restarted if it stopped; sign-ins are `_Session`'s; and each call is one
            # request with one answer, which a cancelled call waits for (`run`).
            conn = AsyncSurreal(
                target, timeout=None, reconnect=False, renew_access=False, streaming=False
            )
            await conn.connect(target)
            session = _Session(conn, bool(url), (user, password) if user else None)
            await session.signin("root")
        except Exception as e:
            if url:
                raise Unavailable(
                    "Can't connect to the database at {url}: {error}", url=url, error=message(e)
                ) from e
            hint = (
                f": its root password isn't the one in {self.password}, which it was first "
                "started with"
                if "authentication" in message(e).lower()
                else f": {message(e)}"
            )
            raise Unavailable("Can't connect to JIG's own database{hint}", hint=hint) from e
        try:
            # A new server has neither; an install that made them already keeps them.
            for statement in (
                f"DEFINE NAMESPACE IF NOT EXISTS {NAMESPACE}",
                f"USE NS {NAMESPACE}; DEFINE DATABASE IF NOT EXISTS {USER}",
                f"USE NS {NAMESPACE}; DEFINE DATABASE IF NOT EXISTS {SYSTEM}",
            ):
                with contextlib.suppress(Exception):
                    await conn.query(statement)
            await conn.use(NAMESPACE, USER)
            session.passwords = {WRITER: secrets.token_hex(24), READER: secrets.token_hex(24)}
            for name, role in ((WRITER, "OWNER"), (READER, "VIEWER")):
                await conn.query(
                    f"DEFINE USER OVERWRITE {name} ON DATABASE "
                    f"PASSWORD '{session.passwords[name]}' "
                    f"ROLES {role} DURATION FOR TOKEN 1d, FOR SESSION NONE"
                )
            # The writer and reader sign in when first used (`become`): each sign-in checks a
            # password hash, a few tens of milliseconds, and many engines never Query. Root
            # signed in above still is, with no database chosen yet.
            session.who, session.database = "root", None
        except Exception as e:
            await session.close()
            if url and "permission" in message(e).lower():
                raise Unavailable(
                    "Can't set up the database: {error}. The database user needs to be able to "
                    "define users (a root or namespace owner)",
                    error=message(e),
                ) from e
            raise Unavailable("Can't set up the database: {error}", error=message(e)) from e
        return session

    async def one(self, which: str, text: str, variables: dict[str, Any] | None = None) -> Any:
        """Run SurrealQL and return the last statement's result, raising the first error (a
        table never made's as `MissingTable`)."""
        results = await self.run(which, text, variables)
        for r in results:
            if r.get("status") == "ERR":
                raise failed(r.get("result"))
        return results[-1].get("result") if results else None

    def _which(self, database: str) -> str:
        if database == SYSTEM:
            return "root"
        if database == USER:
            return "writer"
        raise DatabaseError(
            "no database {database}: it's “user” or “system”", database=repr(database)
        )

    async def run(
        self,
        which: str,
        text: str,
        variables: dict[str, Any] | None = None,
        limit: float | None = None,
    ) -> list:
        """Run SurrealQL as `root`, `writer` or `reader`; one entry per statement: status,
        result, time. With `limit` (seconds), a call that takes longer is stopped and refused:
        the connection is closed, which ends it on the server, so one slow Query can't hold
        the database for everyone."""
        async with self._lock():
            session = await self._ready()
            # A cancelled call is waited for, holding the lock: the server goes on running it, and
            # the next would sign in as another role under it. (B47: the 1.x client also stopped
            # reading when an answer came for one cancelled.)
            call = asyncio.ensure_future(self._call(session, which, text, variables))
            try:
                raw = await asyncio.wait_for(asyncio.shield(call), limit)
            except TimeoutError:
                await self._cut_off(call)
                raise DatabaseError(
                    "The query took longer than {seconds} seconds and was stopped",
                    seconds=int(limit or 0),
                ) from None
            except asyncio.CancelledError:
                await asyncio.wait({call}, timeout=CANCEL_WAIT)
                if not call.done():
                    await self._cut_off(call)
                elif not call.cancelled():
                    call.exception()  # said by the cancellation instead
                raise
        return _results(raw)

    async def _cut_off(self, call: asyncio.Future) -> None:
        """End a call that won't finish: its connection is closed (JIG's own server stopped, to
        start again with the next call)."""
        call.cancel()
        await asyncio.wait({call}, timeout=CANCEL_WAIT)
        if call.done() and not call.cancelled():
            call.exception()
        await self._close()

    async def _call(
        self, session: _Session, which: str, text: str, variables: dict[str, Any] | None
    ) -> Any:
        """One call's answer, as `which`, signing in again once if its token ran out."""
        for attempt in (1, 2):
            try:
                await session.become(which)
                return await session.conn.query_raw(text, variables or {})
            except Exception as e:
                reason = message(e)
                if attempt == 1 and ("expired" in reason or "authentication" in reason):
                    # A token ran out: sign in again and try once more.
                    await session.signin(which)
                    continue
                raise DatabaseError(reason) from e
        raise DatabaseError("the query was not run")  # not reached: the second try returns
