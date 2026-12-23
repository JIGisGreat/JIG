"""Sessions with MCP servers (docs/ai/mcp/servers.md#sessions): opened when a server is first
needed, kept while it's used, and closed when it has been idle for `IDLE` seconds, when its settings
change, and when the engine stops. Each lives in a task of its own, which opens it and closes it,
since the SDK's client is entered and left in one task. A server over HTTP opened inside a run
counts as a node's web request does (docs/architecture/safeguards/what-goes-out.md#what-counts).

What a session is opened with is a `Spec`, the server's settings with its variables filled in:
asked for with a different one (a variable changed, or a project's), it's opened again."""

from __future__ import annotations

import asyncio
import contextlib
import contextvars
import time
from collections.abc import AsyncIterator, Callable, Iterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TextIO

import anyio
import httpx2 as httpx
from mcp import Client, MCPError, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamable_http_client
from mcp_types import CallToolResult, Implementation, Tool

from .. import web
from ..access import FROM_NODE
from ..context import RUNNING
from ..messages import Said
from ..version import VERSION

# How long a session nothing uses stays open, how long a server has to answer at first, and how
# long for each request after.
IDLE = 300.0
CONNECT = 30.0
READ = 120.0
# How long a tool's call may take, a tool that never answers being stopped (docs/ai/mcp/README.md).
CALL = 600.0
# How many pages of tools are read before the rest are left out.
PAGES = 100
# How long a closing session's server has to end before it's stopped.
CLOSING = 10.0

# Tests replace it, to reach a server without a socket.
TRANSPORT: httpx.AsyncBaseTransport | None = None


class McpError(Said, RuntimeError):
    pass


class NeedsSignIn(McpError):
    """The server refused JIG with OAuth's Bearer challenge: the user signs in on its card
    (docs/ai/mcp/signing-in.md)."""


def asks_to_sign_in(response: httpx.Response) -> bool:
    return response.status_code == 401 and response.headers.get(
        "www-authenticate", ""
    ).lower().startswith("bearer")


@dataclass(frozen=True)
class Spec:
    """A server's settings as a session is opened with them, its variables filled in."""

    transport: str
    command: str = ""
    args: tuple[str, ...] = ()
    env: tuple[tuple[str, str], ...] = ()
    url: str = ""
    headers: tuple[tuple[str, str], ...] = ()
    # The folder a command runs in.
    cwd: str = ""
    # Signed in with OAuth: its requests carry the grant's token (`oauth.Held`).
    oauth: bool = False


class _Live:
    def __init__(self, id: str, spec: Spec):
        self.id = id
        self.spec = spec
        self.client: Client | None = None
        self.stop = asyncio.Event()
        self.task: asyncio.Task | None = None
        self.used = time.monotonic()
        self.busy = 0
        # Replaced by a session with other settings while a call was using it: it closes once
        # no call is.
        self.retired = False
        # An HTTP server's last answer that wasn't a success.
        self.refused: httpx.Response | None = None

    def alive(self) -> bool:
        return self.client is not None and self.task is not None and not self.task.done()


def _leaves(e: BaseException) -> Iterator[BaseException]:
    """The exceptions in a task group's, one by one."""
    stack = [e]
    while stack:
        x = stack.pop()
        if isinstance(x, BaseExceptionGroup):
            stack.extend(reversed(x.exceptions))
        else:
            yield x


def _said(e: BaseException, spec: Spec, refused: httpx.Response | None = None) -> McpError:
    """What went wrong opening a session, in words. `refused`: an HTTP server's answer that
    wasn't a success, which the SDK tells only as an error response."""
    if refused is not None and asks_to_sign_in(refused):
        return NeedsSignIn(
            "The server asks JIG to sign in: Sign In on its card in Preferences › Connections › MCP"
        )
    if refused is not None:
        return McpError(
            "The server answered {status} {reason}",
            status=refused.status_code,
            reason=refused.reason_phrase,
        )
    for x in _leaves(e):
        if isinstance(x, McpError):
            return x
        if isinstance(x, MCPError):
            return McpError("The server said: {error}", error=x.error.message)
        if isinstance(x, httpx.HTTPStatusError):
            return McpError(
                "The server answered {status} {reason}",
                status=x.response.status_code,
                reason=x.response.reason_phrase,
            )
        if isinstance(x, httpx.HTTPError | httpx.InvalidURL):
            return McpError("Can't reach {url} ({error})", url=spec.url, error=type(x).__name__)
        if isinstance(x, OSError) and spec.transport == "stdio":
            return McpError(
                "Can't run {command}: {error}", command=spec.command, error=x.strerror or x
            )
        if isinstance(x, anyio.EndOfStream | anyio.ClosedResourceError | anyio.BrokenResourceError):
            return McpError("The server closed the connection before it answered")
    first = next(_leaves(e))
    return McpError("The server couldn't be reached: {error}", error=str(first) or type(first))


def marked(headers: Any) -> dict[str, str]:
    """The server's headers, and the mark of a node's request (`access.FROM_NODE`), set after
    them, so a server at JIG's own address is refused as a web node's request is."""
    return {**dict(headers), FROM_NODE: "1"}


@asynccontextmanager
async def _http(spec: Spec, live: _Live, auth: httpx.Auth | None) -> AsyncIterator[Any]:
    """Streamable HTTP's streams, over a client of JIG's own with the server's headers, and
    `auth`, signing in. An answer from the server's address that isn't a success is kept, to
    say what it was (not one of signing in's, such as metadata that isn't there)."""
    address = httpx.URL(spec.url)

    async def seen(response: httpx.Response) -> None:
        url = response.request.url
        if response.is_error and (url.host, url.port, url.path) == (
            address.host,
            address.port,
            address.path,
        ):
            live.refused = response

    timeout = httpx.Timeout(CONNECT, read=300.0)
    hooks = {"response": [seen]}
    async with (
        httpx.AsyncClient(
            headers=marked(spec.headers),
            timeout=timeout,
            transport=TRANSPORT,
            event_hooks=hooks,
            auth=auth,
        ) as http,
        streamable_http_client(spec.url, http_client=http) as streams,
    ):
        yield streams


def _client(spec: Spec, live: _Live, errors: TextIO | None, auth: httpx.Auth | None) -> Client:
    info = Implementation(name="JIG", version=VERSION)
    if spec.transport == "stdio":
        params = StdioServerParameters(
            command=spec.command, args=list(spec.args), env=dict(spec.env), cwd=spec.cwd or None
        )
        assert errors is not None
        transport: Any = stdio_client(params, errlog=errors)
    else:
        transport = _http(spec, live, auth)
    return Client(transport, client_info=info, read_timeout_seconds=READ)


class Sessions:
    def __init__(self, logs: Path, idle: float = IDLE, call_seconds: float = CALL):
        # Each stdio server's own messages (its standard error), the last session's.
        self.logs = logs
        self.idle = idle
        self.call_seconds = call_seconds
        self.live: dict[str, _Live] = {}
        # Sessions replaced while in use, each closing when its last call ends.
        self.retired: list[_Live] = []
        self._locks: dict[str, asyncio.Lock] = {}
        # Each server's tools when they were last listed, for suggestions, which never start one.
        self.listed: dict[str, list[Tool]] = {}
        # How a server signed in with OAuth signs its requests, given its id and spec.
        self.auth: Callable[[str, Spec], httpx.Auth | None] | None = None

    def errors(self, id: str, lines: int = 5) -> str:
        """The last of what a stdio server wrote to its standard error."""
        try:
            text = (self.logs / f"{id}.log").read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""
        return "\n".join([line for line in text.splitlines() if line.strip()][-lines:])

    @asynccontextmanager
    async def use(self, id: str, spec: Spec) -> AsyncIterator[Client]:
        """The server's session, opened if it isn't, and kept open while it's used."""
        live = await self._open(id, spec)
        assert live.client is not None
        live.busy += 1
        try:
            yield live.client
        except (anyio.ClosedResourceError, anyio.BrokenResourceError, anyio.EndOfStream) as e:
            raise McpError("The server closed the connection") from e
        finally:
            live.busy -= 1
            live.used = time.monotonic()
            if live.retired and live.busy == 0:
                live.stop.set()

    async def tools(self, id: str, spec: Spec, fresh: bool = False) -> list[Tool]:
        """Every tool the server has, page by page."""
        found: list[Tool] = []
        async with self.use(id, spec) as client:
            cursor: str | None = None
            for _ in range(PAGES):
                try:
                    page = await client.list_tools(
                        cursor=cursor, cache_mode="refresh" if fresh else "use"
                    )
                except MCPError as e:
                    raise McpError("The server said: {error}", error=e.error.message) from e
                found += page.tools
                cursor = page.next_cursor
                if cursor is None:
                    break
        self.listed[id] = found
        return found

    async def call(self, id: str, spec: Spec, name: str, args: dict[str, Any]) -> CallToolResult:
        """A tool called with its arguments. A tool's own failure is in the result
        (`is_error`); the protocol's is an `McpError`."""
        async with self.use(id, spec) as client:
            try:
                return await asyncio.wait_for(client.call_tool(name, args), self.call_seconds)
            except TimeoutError as e:
                raise McpError(
                    "{tool} didn't answer within {seconds} seconds and was stopped",
                    tool=name,
                    seconds=int(self.call_seconds),
                ) from e
            except MCPError as e:
                raise McpError("The server said: {error}", error=e.error.message) from e

    async def _open(self, id: str, spec: Spec) -> _Live:
        async with self._locks.setdefault(id, asyncio.Lock()):
            live = self.live.get(id)
            if live is not None and live.alive() and live.spec == spec:
                return live
            if live is not None and live.busy and live.alive():
                # Another run's settings (a project's variables): its calls finish first.
                live.retired = True
                self.retired.append(live)
            elif live is not None:
                await self._end(live)
            live = _Live(id, spec)
            self.live[id] = live
            ready: asyncio.Future[None] = asyncio.get_running_loop().create_future()
            # Read, so one that fails after a timeout isn't reported as never retrieved.
            ready.add_done_callback(lambda f: f.cancelled() or f.exception())
            # The session outlives the run that opened it, so it's counted as it opens, here,
            # and its task is no run's.
            alone = contextvars.copy_context()
            alone.run(RUNNING.set, None)
            reaching = (
                web.going_out(spec.url)
                if spec.transport != "stdio"
                else contextlib.nullcontext(web.UNPACED)
            )
            async with reaching as going:
                live.task = asyncio.create_task(self._run(id, live, ready), context=alone)
                try:
                    await asyncio.wait_for(asyncio.shield(ready), CONNECT)
                except TimeoutError as e:
                    going.failed()
                    await self._end(live)
                    raise McpError(
                        "The server didn't answer within {seconds} seconds", seconds=int(CONNECT)
                    ) from e
                except McpError:
                    refused = live.refused
                    if refused is not None:
                        going.answered(refused.status_code)
                    else:
                        going.failed()
                    raise
                going.answered(200)
            return live

    async def _run(self, id: str, live: _Live, ready: asyncio.Future[None]) -> None:
        errors: TextIO | None = None
        try:
            if live.spec.transport == "stdio":
                self.logs.mkdir(parents=True, exist_ok=True)
                errors = open(self.logs / f"{id}.log", "w", encoding="utf-8", errors="replace")  # noqa: SIM115
            auth = self.auth(id, live.spec) if live.spec.oauth and self.auth else None
            async with _client(live.spec, live, errors, auth) as client:
                live.client = client
                ready.set_result(None)
                while not live.stop.is_set():
                    with contextlib.suppress(TimeoutError):
                        await asyncio.wait_for(live.stop.wait(), min(self.idle, 30.0))
                    if live.busy == 0 and time.monotonic() - live.used >= self.idle:
                        break
        except Exception as e:
            if not ready.done():
                ready.set_exception(_said(e, live.spec, live.refused))
        finally:
            live.client = None
            if errors is not None:
                errors.close()
            if not ready.done():
                ready.set_exception(McpError("The session was closed"))
            if self.live.get(id) is live:
                del self.live[id]
            if live in self.retired:
                self.retired.remove(live)

    async def _end(self, live: _Live) -> None:
        live.stop.set()
        task = live.task
        if task is None or task.done():
            return
        try:
            await asyncio.wait_for(asyncio.shield(task), CLOSING)
        except TimeoutError:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await task
        except Exception:
            pass

    async def close(self, id: str) -> None:
        """Its session closed, if it has one, and its tools forgotten: its settings changed, or
        it's gone."""
        self.listed.pop(id, None)
        gone = [x for x in self.retired if x.id == id]
        live = self.live.get(id)
        await asyncio.gather(*(self._end(x) for x in [*gone, *([live] if live else [])]))

    async def close_all(self) -> None:
        self.listed.clear()
        every = [*self.retired, *self.live.values()]
        await asyncio.gather(*(self._end(live) for live in every))
