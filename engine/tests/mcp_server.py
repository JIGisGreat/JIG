"""A small MCP server for the MCP tests (docs/ai/mcp/README.md), as `graph_server.py` is Graph's:
run over stdio by default (`python mcp_server.py`), or Streamable HTTP with `--http <port>`.

Its tools: `echo` (hinted read-only, which JIG shows and doesn't trust), `add`, `whoami`, which
gives the variable `MCP_TEST_USER` it was started with, `fail`, which always fails, `picture`
(a PNG), `sound` (a WAV) and `forecast` (structured content). With
`MCP_TEST_HANG` set, `hang`, which never answers. With `MCP_TEST_MANY` set, that many more,
`tool_0` and on, to try lists at scale. With `MCP_TEST_BROKEN` set it writes to its standard
error and ends before answering. An HTTP server refuses a request without the header
`X-Test-Key: secret`, unless it's given `--oauth`: then it asks to sign in
with OAuth instead, as `mcp_oauth_server.py` has it."""

from __future__ import annotations

import asyncio
import io
import os
import sys
import wave
from typing import Any, TypedDict

from mcp.server.mcpserver import Audio, Image, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp_types import ToolAnnotations


class Forecast(TypedDict):
    city: str
    high: int


def made(**auth: Any) -> MCPServer:
    server = MCPServer("JIG test server", version="1.0", **auth)

    @server.tool(annotations=ToolAnnotations(read_only_hint=True))
    def echo(text: str) -> str:
        """Gives back the text it's given."""
        return text

    @server.tool()
    def add(a: int, b: int) -> int:
        """Adds two numbers."""
        return a + b

    @server.tool()
    def whoami() -> str:
        """The user it was started for."""
        return os.environ.get("MCP_TEST_USER", "")

    @server.tool()
    def fail() -> str:
        """Always fails."""
        raise ToolError("it failed, as it always does")

    @server.tool()
    def picture(colour: str = "red") -> Image:
        """A small picture of a colour."""
        from PIL import Image as Pillow

        out = io.BytesIO()
        Pillow.new("RGB", (4, 3), colour).save(out, "PNG")
        return Image(data=out.getvalue(), format="png")

    @server.tool()
    def sound() -> Audio:
        """A tenth of a second of silence."""
        out = io.BytesIO()
        with wave.open(out, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(8000)
            w.writeframes(b"\0\0" * 800)
        return Audio(data=out.getvalue(), format="wav")

    @server.tool()
    def forecast(city: str) -> Forecast:
        """Tomorrow's high in a city."""
        return {"city": city, "high": 21}

    if os.environ.get("MCP_TEST_HANG"):

        async def hang() -> str:
            """Never answers (for the call's time limit)."""
            await asyncio.sleep(3600)
            return "late"

        server.add_tool(hang)
    for n in range(int(os.environ.get("MCP_TEST_MANY") or 0)):
        server.add_tool(lambda n=n: n, name=f"tool_{n}", description=f"Tool number {n}.")
    return server


def main() -> None:
    if os.environ.get("MCP_TEST_BROKEN"):
        print("mcp_server: no configuration found", file=sys.stderr)
        sys.exit(1)
    port = int(sys.argv[sys.argv.index("--http") + 1]) if "--http" in sys.argv else 0
    oauth = "--oauth" in sys.argv
    if oauth:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from mcp_oauth_server import Provider, settings

        server = made(auth=settings(port), auth_server_provider=Provider())
    else:
        server = made()
    if not port:
        server.run()
        return
    import uvicorn
    from starlette.middleware.base import BaseHTTPMiddleware
    from starlette.responses import PlainTextResponse

    app = server.streamable_http_app(host="127.0.0.1")

    async def keyed(request, call_next):
        if request.headers.get("x-test-key") != "secret":
            return PlainTextResponse("no key", status_code=401)
        return await call_next(request)

    if not oauth:
        app.add_middleware(BaseHTTPMiddleware, dispatch=keyed)
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    main()
