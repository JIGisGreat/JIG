"""Endpoints: MCP servers (docs/ai/mcp/servers.md#servers), as Preferences › Connections › MCP shows
them, their Trusted the user's alone (`trust_mcp_server`, which only a signed-in browser's request
with the editor's client header and `"confirm": true` reaches), and JIG's own MCP server
(docs/ai/mcp/jig-as-a-server.md): what it offers, under the account's paths so a token can't change
it, and `/mcp` itself. Thin adapters over `Operations`."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi import HTTPException as APIError
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from starlette.routing import Route

from ..mcp import CALLBACK, PATH
from ..operations import CLIENT, Invalid, NotFound, trust_mcp_server
from .accounts import SignIn, page
from .common import Engine, aop, op, the_users_only


class NewServer(BaseModel):
    name: str = ""
    transport: str = "stdio"
    command: str = ""
    args: list[str] = []
    url: str = ""


class Trusted(BaseModel):
    trusted: bool = False
    # Sent by the editor once the user has switched it in Preferences.
    confirm: bool = False


def add(app: FastAPI, e: Engine) -> None:
    ops = e.ops

    # Open without a session (`account/gate.py`), as accounts' callback is: the browser comes
    # back from the server's sign-in page without the session's cookie, and the `state` it
    # carries, made for one sign-in and used once, is what lets it in.
    @app.get(CALLBACK, response_class=HTMLResponse)
    async def mcp_oauth_callback(
        state: str = "", code: str = "", error: str = "", iss: str = ""
    ) -> HTMLResponse:
        try:
            done = await ops.finish_mcp_sign_in(state, code, error, iss)
        except (Invalid, NotFound) as err:
            return page("Not signed in", str(err), 400)
        return page(
            f"Signed in to {done['name']}",
            "JIG's agents can use this MCP server now. You can close this tab.",
        )

    @app.get("/api/mcp/servers")
    def list_mcp_servers() -> dict:
        return {"servers": ops.list_mcp_servers(), "transports": ops.mcp_transports()}

    @app.post("/api/mcp/servers")
    def add_mcp_server(body: NewServer) -> dict:
        return op(ops.add_mcp_server, body.name, body.transport, body.command, body.args, body.url)

    @app.patch("/api/mcp/servers/{server_id}")
    async def change_mcp_server(server_id: str, changes: dict[str, Any]) -> dict:
        return await aop(ops.change_mcp_server, server_id, changes)

    @app.put("/api/mcp/servers/{server_id}/trusted")
    def trust_mcp_server_endpoint(server_id: str, body: Trusted, request: Request) -> dict:
        """Only Preferences' Trusted switch, signed in: never a token, a node or an agent
        (docs/architecture/operations/how-it-works.md#the-exceptions)."""
        the_users_only(request, "trust an MCP server")
        if not body.confirm or CLIENT.get() is None:
            raise APIError(400, "trusting an MCP server needs the editor's confirmation")
        return op(trust_mcp_server, ops, server_id, body.trusted)

    @app.delete("/api/mcp/servers/{server_id}")
    async def remove_mcp_server(server_id: str) -> dict:
        return await aop(ops.remove_mcp_server, server_id)

    @app.get("/api/mcp/servers/{server_id}/tools")
    async def list_mcp_tools(server_id: str, fresh: bool = False) -> dict:
        return {"tools": await aop(ops.list_mcp_tools, server_id, fresh)}

    @app.post("/api/mcp/servers/{server_id}/test")
    async def test_mcp_server(server_id: str) -> dict:
        return await aop(ops.test_mcp_server, server_id)

    @app.post("/api/mcp/servers/{server_id}/sign-in")
    async def sign_in_mcp_server(server_id: str, body: SignIn) -> dict:
        if not body.address.strip():
            raise APIError(400, "the window's address is needed, to come back to")
        return await aop(ops.sign_in_mcp_server, server_id, body.address)

    @app.post("/api/mcp/servers/{server_id}/sign-out")
    async def sign_out_mcp_server(server_id: str) -> dict:
        return await aop(ops.sign_out_mcp_server, server_id)

    @app.get("/api/account/mcp-server")
    def mcp_server_offer() -> dict:
        return ops.mcp_offer_info()

    @app.patch("/api/account/mcp-server")
    def change_mcp_server_offer(changes: dict[str, Any]) -> dict:
        return op(ops.change_mcp_offer, changes)

    # The SDK's Streamable HTTP, an ASGI app of its own; the gate lets in only a token.
    app.router.routes.append(Route(PATH, ops.mcp_serving, methods=["GET", "POST", "DELETE"]))
