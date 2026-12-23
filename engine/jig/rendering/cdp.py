"""The Chrome DevTools Protocol (docs/editors/layout-editor/running-and-rendering.md#rendering),
over the WebSocket Chromium opens on this machine: a command sent with an id and its answer matched
to it, a page's commands carrying the session it was attached as. A render asks for what it waits
for; the only events followed are a session's, by the listener `listen` gives it (the requests a
page makes, held by `Fetch`). It's what Playwright speaks to Chromium underneath, so JIG needs no
Node.js."""

from __future__ import annotations

import asyncio
import contextlib
import itertools
import json
from collections.abc import Callable
from typing import Any

from websockets.asyncio.client import ClientConnection, connect
from websockets.exceptions import ConnectionClosed

# The most a message from Chromium may be: a hundred pages' PDF, as base64.
MAX_MESSAGE = 512 * 1024 * 1024


class CDPError(Exception):
    """A command Chromium refused, or a connection gone."""


class Connection:
    def __init__(self, ws: ClientConnection):
        self.ws = ws
        self._ids = itertools.count(1)
        self._waiting: dict[int, asyncio.Future[dict[str, Any]]] = {}
        # Each session's listener, told its events' method and params as they come.
        self._listeners: dict[str, Callable[[str, dict[str, Any]], None]] = {}
        self._reading = asyncio.create_task(self._read())

    @classmethod
    async def open(cls, url: str) -> Connection:
        return cls(await connect(url, max_size=MAX_MESSAGE, ping_interval=None))

    async def send(
        self,
        method: str,
        params: dict[str, Any] | None = None,
        session: str | None = None,
        timeout: float = 60.0,
    ) -> dict[str, Any]:
        """Send a command and wait for its result; a CDPError when it's refused or the time's
        up."""
        id = next(self._ids)
        message: dict[str, Any] = {"id": id, "method": method, "params": params or {}}
        if session:
            message["sessionId"] = session
        answer = asyncio.get_running_loop().create_future()
        self._waiting[id] = answer
        try:
            await self.ws.send(json.dumps(message))
            return await asyncio.wait_for(answer, timeout)
        except ConnectionClosed as e:
            raise CDPError("Chromium closed its connection") from e
        except TimeoutError as e:
            raise CDPError(f"Chromium didn't answer {method} in {timeout:g} s") from e
        finally:
            self._waiting.pop(id, None)

    def listen(self, session: str, listener: Callable[[str, dict[str, Any]], None] | None) -> None:
        """Tell `listener` the session's events, or no longer, given None. It's called as they're
        read, so it mustn't wait for an answer itself: it starts a task to."""
        if listener is None:
            self._listeners.pop(session, None)
        else:
            self._listeners[session] = listener

    async def _read(self) -> None:
        try:
            async for raw in self.ws:
                data = json.loads(raw)
                if "id" not in data:
                    heard = self._listeners.get(data.get("sessionId") or "")
                    if heard is not None and data.get("method"):
                        heard(data["method"], data.get("params") or {})
                    continue
                answer = self._waiting.get(data.get("id", 0))
                if answer is None or answer.done():
                    continue
                if "error" in data:
                    error = data["error"]
                    answer.set_exception(CDPError(error.get("message") or str(error)))
                else:
                    answer.set_result(data.get("result") or {})
        except ConnectionClosed:
            pass
        finally:
            for answer in self._waiting.values():
                if not answer.done():
                    answer.set_exception(CDPError("Chromium closed its connection"))

    @property
    def alive(self) -> bool:
        return not self._reading.done()

    async def close(self) -> None:
        with contextlib.suppress(Exception):
            await self.ws.close()
        self._reading.cancel()
        with contextlib.suppress(BaseException):
            await self._reading
