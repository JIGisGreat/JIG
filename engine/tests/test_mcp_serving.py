"""JIG as an MCP server (docs/ai/mcp/jig-as-a-server.md), tried with the SDK's own client: off
until turned on, reached only with an API token, offering the tools picked, each call made by Use
Tool as an agent's is (asked about in Notifications while the client waits, and logged), and what's
offered kept out of a token's reach."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable
from typing import Any

import httpx2 as httpx
from fastapi.testclient import TestClient
from helpers import state
from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from mcp_types import CallToolResult, TextContent
from test_operations import client, one
from test_sessions import clock, engine, make_token, paths_in, set_up  # noqa: F401  (fixtures)
from test_tokens import bearer

ADDRESS = "http://testserver/mcp"
TASKS = [
    {"kind": "node", "ref": "text.replace"},
    {"kind": "node", "ref": "tasks.create", "approval": "ask"},
]


def calling[T](c: TestClient, steps: Callable[[Client], Awaitable[T]], token: str = "") -> T:
    """The SDK's client, in the engine's loop, reaching the app without a socket."""

    async def go() -> T:
        headers = bearer(token) if token else {}
        transport = httpx.ASGITransport(app=c.app)
        async with (
            httpx.AsyncClient(transport=transport, headers=headers, timeout=30) as http,
            Client(streamable_http_client(ADDRESS, http_client=http)) as mcp,
        ):
            return await steps(mcp)

    assert c.portal is not None
    return c.portal.call(go)


def said(result: CallToolResult) -> str:
    return " ".join(x.text for x in result.content if isinstance(x, TextContent))


def offer(c: TestClient, **changes: Any) -> dict:
    res = c.patch("/api/account/mcp-server", json=changes)
    assert res.status_code == 200, res.text
    return res.json()


def test_its_off_until_turned_on_and_offers_what_was_picked(tmp_path):
    with client(tmp_path) as c:
        assert c.get("/api/account/mcp-server").json() == {"on": False, "tools": [], "path": "/mcp"}
        assert c.post("/mcp", json={}).status_code == 404
        assert offer(c, on=True, tools=TASKS)["on"]

        async def listed(mcp: Client) -> Any:
            return (await mcp.list_tools()).tools

        tools = {t.name: t for t in calling(c, listed)}
        assert set(tools) == {"replace_string", "create_task"}
        assert tools["replace_string"].annotations.read_only_hint
        assert not tools["create_task"].annotations.read_only_hint
        assert "title" in tools["create_task"].input_schema["properties"]

        async def replaced(mcp: Client) -> Any:
            given = {"string": "MCX", "find": "X", "replace": "P"}
            return await mcp.call_tool("replace_string", given)

        got = calling(c, replaced)
        assert not got.is_error and "MCP" in said(got)
        # Kept from what's offered, and a tool that isn't, said.
        got = calling(c, lambda mcp: mcp.call_tool("delete_task", {"id": "x"}))
        assert got.is_error and "no tool called" in said(got)
        bad = c.patch("/api/account/mcp-server", json={"on": "yes"})
        assert bad.status_code == 400
        offer(c, on=False)
        assert c.post("/mcp", json={}).status_code == 404


def test_a_call_that_changes_things_waits_for_the_user(tmp_path):
    with client(tmp_path) as c:
        offer(c, on=True, tools=TASKS)
        ops = state(c).ops

        def asked_then(answer: str) -> Callable[[Client], Awaitable[Any]]:
            async def steps(mcp: Client) -> Any:
                call = asyncio.ensure_future(mcp.call_tool("create_task", {"title": "From MCP"}))
                while not ops.approvals:
                    await asyncio.sleep(0.05)
                a = next(iter(ops.approvals.values()))
                assert a.source["kind"] == "mcp" and a.source["client"] == "An MCP client"
                assert a.info()["can_always"] is False  # no agent to remember it for
                ops.answer_approval(a.id, answer)
                return await call

            return steps

        denied = calling(c, asked_then("deny"))
        assert denied.is_error and "didn't allow" in said(denied)
        allowed = calling(c, asked_then("once"))
        assert not allowed.is_error, allowed.content
        tasks = one(c, "tasks.list", {}, "tasks", "json")["outputs"]["r"]
        assert [t["title"] for t in tasks] == ["From MCP"]
        records = (tmp_path / "logs" / "activity.jsonl").read_text().splitlines()
        logged = [r for r in map(json.loads, records) if r["kind"] == "tool_call"]
        assert [r["approval"] for r in logged] == ["deny", "once"]


def test_only_a_token_reaches_it_and_a_token_cant_change_it(engine, tmp_path, clock):  # noqa: F811
    paths = paths_in(tmp_path)
    with TestClient(engine()) as c:
        seed = set_up(c, paths)
        offer(c, on=True, tools=TASKS)
        secret = make_token(c, seed, clock, "Claude Code").json()["token"]
        # The browser's session isn't enough, nor no token.
        assert c.post("/mcp", json={}).status_code == 401
        script = TestClient(c.app)
        assert script.post("/mcp", json={}).status_code == 401
        res = script.patch("/api/account/mcp-server", json={"on": False}, headers=bearer(secret))
        assert res.status_code == 403

        async def listed(mcp: Client) -> Any:
            return [t.name for t in (await mcp.list_tools()).tools]

        assert set(calling(c, listed, secret)) == {"replace_string", "create_task"}
        # The token counts, whatever cookie comes with it.
        r = c.post("/mcp", json={}, headers=bearer(secret))
        assert r.status_code != 401


def test_a_call_the_client_gives_up_on_is_cancelled(tmp_path):
    with client(tmp_path) as c:
        offer(c, on=True, tools=TASKS)
        ops = state(c).ops
        assert ops.runs is not None

        async def given_up() -> Any:
            served = asyncio.ensure_future(
                ops.serve_mcp_call("create_task", {"title": "Gone"}, {"client": "Claude Code"})
            )
            while not ops.approvals:
                await asyncio.sleep(0.05)
            served.cancel()
            await asyncio.gather(served, return_exceptions=True)
            await ops.runs.idle()
            return list(ops.approvals)

        assert c.portal is not None
        assert c.portal.call(given_up) == []
        tasks = one(c, "tasks.list", {}, "tasks", "json")["outputs"]["r"]
        assert tasks == []
