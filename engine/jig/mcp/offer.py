"""JIG as an MCP server (docs/ai/mcp/jig-as-a-server.md): what it offers other clients, saved in
`settings.json` under `mcp_offer` (whether it's on, and a `tools` value), and the Streamable HTTP
endpoint at `/mcp` that offers it, through the SDK's low-level server.

The endpoint is stateless, each request a session of its own, so nothing is kept between a
client's calls and a call waiting for the user's answer only holds its own request open. Who's
calling is the API token the gate let in (`account/gate.py`), read from the request's scope.
Listing and calling are the operations' (`operations/mcp_serving.py`): this is only the wire."""

from __future__ import annotations

import asyncio
import base64
import contextlib
import json
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

import mcp_types as types
from mcp.server.lowlevel import Server
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager

from ..storage import read_json, write_json

OFFER = "mcp_offer"
PATH = "/mcp"
INSTRUCTIONS = (
    "JIG's tools, as its user picked them. A tool that changes things may wait for the user to "
    "allow it in JIG first; one they don't allow says so."
)


class Offer:
    """Whether JIG serves MCP, and what it offers: off, and nothing, until the user says."""

    def __init__(self, file: Path):
        self.file = file

    def get(self) -> dict[str, Any]:
        stored = read_json(self.file).get(OFFER)
        stored = stored if isinstance(stored, dict) else {}
        tools = stored.get("tools")
        return {"on": stored.get("on") is True, "tools": tools if isinstance(tools, list) else []}

    def put(self, on: bool, tools: list[dict[str, Any]]) -> dict[str, Any]:
        data = read_json(self.file)
        data[OFFER] = {"on": on, "tools": tools}
        write_json(self.file, data)
        return self.get()

    def reset(self) -> None:
        data = read_json(self.file)
        if data.pop(OFFER, None) is not None:
            write_json(self.file, data)


# What a call gave: {"ok", "text", "images": [(bytes, mime type)], "error"}.
Called = dict[str, Any]
Lister = Callable[[], Awaitable[list[types.Tool]]]
Caller = Callable[[str, dict[str, Any], dict[str, Any]], Awaitable[Called]]


def client_of(ctx: Any) -> dict[str, Any]:
    """Who's calling: the API token the request came with, by id and name; none with sign-in
    off."""
    request = getattr(ctx, "request", None)
    state = (getattr(request, "scope", None) or {}).get("state") or {}
    token = state.get("token")
    return {"token": token.id, "client": token.name} if token is not None else {}


def result_of(called: Called) -> types.CallToolResult:
    if not called.get("ok"):
        text = types.TextContent(type="text", text=str(called.get("error") or "It failed"))
        return types.CallToolResult(content=[text], is_error=True)
    content: list[Any] = [types.TextContent(type="text", text=str(called.get("text") or ""))]
    for data, mime in called.get("images") or []:
        encoded = base64.b64encode(data).decode()
        content.append(types.ImageContent(type="image", data=encoded, mime_type=mime))
    return types.CallToolResult(content=content)


class Serving:
    """The endpoint, an ASGI app. The SDK's session manager runs in a task of its own, started
    by the first request and stopped with the engine (`stop`)."""

    def __init__(self, on: Callable[[], bool], tools: Lister, call: Caller, version: str):
        self.on = on

        async def list_tools(ctx: Any, params: Any) -> types.ListToolsResult:
            return types.ListToolsResult(tools=await tools())

        async def call_tool(ctx: Any, params: types.CallToolRequestParams) -> Any:
            return result_of(await call(params.name, dict(params.arguments or {}), client_of(ctx)))

        self.server: Server[Any] = Server(
            "JIG",
            version=version,
            instructions=INSTRUCTIONS,
            on_list_tools=list_tools,
            on_call_tool=call_tool,
        )
        self.manager: StreamableHTTPSessionManager | None = None
        self.task: asyncio.Task | None = None
        self.stopping = asyncio.Event()
        self.lock = asyncio.Lock()

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            return
        if not self.on():
            why = "JIG's MCP server is off: turn it on in Preferences › Connections › MCP"
            return await _answer(send, 404, {"detail": why})
        manager = await self._started()
        await manager.handle_request(scope, receive, send)

    async def _started(self) -> StreamableHTTPSessionManager:
        async with self.lock:
            if self.manager is None or self.task is None or self.task.done():
                manager = StreamableHTTPSessionManager(app=self.server, stateless=True)
                ready = asyncio.Event()
                self.stopping = asyncio.Event()
                self.task = asyncio.create_task(self._run(manager, ready))
                await ready.wait()
                self.manager = manager
            return self.manager

    async def _run(self, manager: StreamableHTTPSessionManager, ready: asyncio.Event) -> None:
        async with manager.run():
            ready.set()
            await self.stopping.wait()

    async def stop(self) -> None:
        """As the engine stops: calls still waiting end."""
        task, self.task, self.manager = self.task, None, None
        if task is not None:
            self.stopping.set()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await task


async def _answer(send: Any, status: int, body: dict[str, Any]) -> None:
    data = json.dumps(body).encode()
    headers = [(b"content-type", b"application/json"), (b"content-length", str(len(data)).encode())]
    await send({"type": "http.response.start", "status": status, "headers": headers})
    await send({"type": "http.response.body", "body": data})
