"""The session over the one connection: who it's signed in as, signing in again when its token
runs out or its socket drops."""

from __future__ import annotations

import contextlib
from typing import Any

from .names import NAMESPACE, READER, SYSTEM, USER, WRITER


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
        # The socket signed in on: a dropped one is opened again by the client's next call,
        # signed out.
        self.socket: Any = None

    def _dropped(self) -> bool:
        """Whether the socket signed in on has gone: its server forgot who it was with it."""
        task = self.conn.recv_task
        return self.socket is not self.conn.socket or task is None or task.done()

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
        self.socket = self.conn.socket

    async def become(self, which: str) -> None:
        if self._dropped():
            self.tokens = dict.fromkeys(self.tokens)
            self.who = self.database = None
        if self.who != which:
            token = self.tokens[which]
            if which == "root" and self.root is None:
                await self.conn.invalidate()
            elif token is None:
                await self.signin(which)
            else:
                await self.conn.authenticate(token)
            self.who = which
            self.socket = self.conn.socket
        database = SYSTEM if which == "root" else USER
        if self.database != database:
            await self.conn.use(NAMESPACE, database)
            self.database = database

    async def close(self) -> None:
        with contextlib.suppress(Exception):
            await self.conn.close()
