"""MCP servers (docs/ai/mcp/README.md): the saved list, sessions opened, kept and closed, Test over
stdio and Streamable HTTP with `mcp_server.py`, variables filled in, the endpoints and nodes."""

from __future__ import annotations

import asyncio
import contextlib
import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest
from helpers import state
from test_operations import client, one

from jig import mcp
from jig.mcp import McpServer

SERVER = str(Path(__file__).with_name("mcp_server.py"))


def stdio(c, name="Test", **fields) -> dict:
    """A stdio server running `mcp_server.py`, with `fields` changed."""
    made = c.post(
        "/api/mcp/servers",
        json={"name": name, "command": sys.executable, "args": ["-I", SERVER]},
    ).json()
    if fields:
        made = c.patch(f"/api/mcp/servers/{made['id']}", json=fields).json()
    return made


def test_servers_are_saved_beside_the_variables_and_read_back(tmp_path):
    file = tmp_path / "settings.json"
    file.write_text(json.dumps({"environment": {"A": "1"}}))
    store = mcp.Servers(file)
    made = store.add(McpServer("", "GitHub", "http", url="https://api.example.com/mcp"))
    again = store.add(McpServer("", "GitHub", "stdio", "uvx", ("mcp-server-git",)))
    assert (made.id, again.id) == ("github", "github-2")
    store.change(
        "github",
        {"name": "Work GitHub", "headers": {"Authorization": "Bearer ${GITHUB_TOKEN}"}},
    )
    saved = json.loads(file.read_text())
    assert saved["environment"] == {"A": "1"}
    assert [s["id"] for s in saved["mcp_servers"]] == ["github", "github-2"]
    read = mcp.Servers(file).items
    assert read[0].name == "Work GitHub"
    assert read[0].variables() == ["GITHUB_TOKEN"]
    assert read[1].args == ("mcp-server-git",)
    store.remove("github-2")
    assert [s.id for s in mcp.Servers(file).items] == ["github"]


@pytest.mark.parametrize(
    ("changes", "said"),
    [
        ({"transport": "sse"}, "unknown transport"),
        ({"url": "ftp://x"}, "is a URL"),
        ({"env": {"1X": "y"}}, "isn't an environment variable's name"),
        ({"headers": {"Bad Name": "y"}}, "isn't a header's name"),
        ({"headers": {"X": "a\nb"}}, "is one line"),
        ({"args": "one"}, "is a list of text"),
        ({"colour": "red"}, "has no field"),
        ({"name": " "}, "give the server a name"),
    ],
)
def test_a_server_that_isnt_one_is_refused(tmp_path, changes, said):
    store = mcp.Servers(tmp_path / "settings.json")
    store.add(McpServer("", "A"))
    with pytest.raises(mcp.InvalidServer, match=said):
        store.change("a", changes)


def test_an_address_may_be_a_variable(tmp_path):
    store = mcp.Servers(tmp_path / "settings.json")
    made = store.add(McpServer("", "A", "http", url="${MCP_URL}"))
    assert made.variables() == ["MCP_URL"]
    assert mcp.fill("Bearer ${T}-${U}", {"T": "x"}) == "Bearer x-"


def test_a_stdio_server_is_tested_by_listing_its_tools(tmp_path):
    with client(tmp_path) as c:
        made = stdio(c)
        assert (made["transport"], made["status"]) == ("stdio", None)
        got = c.post(f"/api/mcp/servers/{made['id']}/test").json()
        assert got["ok"], got["message"]
        assert got["message"] == "Connected: 7 tools."
        tools = {t["name"]: t for t in got["tools"]}
        assert set(tools) == {"echo", "add", "whoami", "fail", "picture", "sound", "forecast"}
        # The server's hint is shown, never taken: only the user marks a tool Read Only.
        assert tools["echo"]["hints"]["read_only"] is True
        assert tools["echo"]["read_only"] is False
        assert tools["add"]["description"] == "Adds two numbers."
        c.patch(f"/api/mcp/servers/{made['id']}", json={"read_only": ["echo"]})
        got = c.post(f"/api/mcp/servers/{made['id']}/test").json()
        assert {t["name"] for t in got["tools"] if t["read_only"]} == {"echo"}
        listed = c.get("/api/mcp/servers").json()
        assert listed["servers"][0]["read_only"] == ["echo"]
        assert [t["transport"] for t in listed["transports"]] == ["stdio", "http"]


def test_a_variable_is_filled_in_as_the_server_starts_and_never_shown(tmp_path):
    with client(tmp_path, environ={}) as c:
        made = stdio(c, env={"MCP_TEST_USER": "${WHO}"})
        assert made["variables"] == [{"name": "WHO", "set": False}]
        assert made["status"] == "no_variables"
        got = c.post(f"/api/mcp/servers/{made['id']}/test").json()
        assert not got["ok"]
        assert "names the variable WHO, which isn't set" in got["message"]
        c.put("/api/environment/WHO", json={"value": "ada"})
        listed = c.get("/api/mcp/servers").json()["servers"][0]
        assert listed["status"] is None
        assert "ada" not in json.dumps(listed)
        ops = state(c).ops
        spec = ops._mcp_spec(ops.mcp_servers.get(made["id"]))

        async def whoami() -> str:
            async with ops.mcp_sessions.use(made["id"], spec) as session:
                got = await session.call_tool("whoami", {})
                return got.content[0].text

        assert c.portal is not None
        assert c.portal.call(whoami) == "ada"


def test_what_a_command_said_on_its_way_out_is_shown(tmp_path):
    with client(tmp_path) as c:
        made = stdio(c, env={"MCP_TEST_BROKEN": "1"})
        got = c.post(f"/api/mcp/servers/{made['id']}/test").json()
        assert not got["ok"]
        assert "It said: mcp_server: no configuration found" in got["message"]
        missing = c.post(
            "/api/mcp/servers", json={"name": "Gone", "command": str(tmp_path / "no-such")}
        ).json()
        got = c.post(f"/api/mcp/servers/{missing['id']}/test").json()
        assert not got["ok"]
        assert got["message"].startswith("Can't run")
        empty = c.post("/api/mcp/servers", json={"name": "Empty"}).json()
        assert empty["status"] == "no_command"
        got = c.post(f"/api/mcp/servers/{empty['id']}/test").json()
        assert got["message"] == "Give “Empty” a command to run first"


def test_a_session_is_kept_while_used_and_closed_when_changed_or_idle(tmp_path):
    with client(tmp_path) as c:
        made = stdio(c)
        ops = state(c).ops
        c.post(f"/api/mcp/servers/{made['id']}/test")
        first = ops.mcp_sessions.live[made["id"]]
        c.post(f"/api/mcp/servers/{made['id']}/test")
        assert ops.mcp_sessions.live[made["id"]] is first
        # A new name or Read Only leaves it open; a new argument opens it again.
        c.patch(f"/api/mcp/servers/{made['id']}", json={"name": "Renamed"})
        assert ops.mcp_sessions.live[made["id"]] is first
        c.patch(f"/api/mcp/servers/{made['id']}", json={"args": ["-I", SERVER, "x"]})
        assert made["id"] not in ops.mcp_sessions.live
        c.post(f"/api/mcp/servers/{made['id']}/test")
        ops.mcp_sessions.idle = 0.05
        live = ops.mcp_sessions.live[made["id"]]
        live.stop.set()  # wakes it, to find it idle
        deadline = time.monotonic() + 10
        assert c.portal is not None
        while made["id"] in ops.mcp_sessions.live and time.monotonic() < deadline:
            c.portal.call(asyncio.sleep, 0.05)
        assert made["id"] not in ops.mcp_sessions.live
        c.delete(f"/api/mcp/servers/{made['id']}")
        assert c.get("/api/mcp/servers").json()["servers"] == []


def test_a_session_with_other_settings_lets_a_call_on_the_old_one_finish(tmp_path):
    """Two runs whose projects fill a variable in differently each get a session of their own:
    the second doesn't close the first under a call still using it."""
    usual = {k: os.environ[k] for k in ("PATH", "HOME") if k in os.environ}

    def spec(value: str) -> mcp.Spec:
        env = tuple({**usual, "WHICH": value}.items())
        return mcp.Spec("stdio", command=sys.executable, args=("-I", SERVER), env=env)

    async def go() -> None:
        sessions = mcp.Sessions(tmp_path / "logs")
        async with sessions.use("s", spec("one")) as first:
            assert (await sessions.call("s", spec("two"), "add", {"a": 1, "b": 2})).content
            assert sessions.retired and sessions.live["s"].spec == spec("two")
            assert (await first.call_tool("echo", {"text": "still here"})).content
        deadline = time.monotonic() + 10
        while sessions.retired and time.monotonic() < deadline:
            await asyncio.sleep(0.05)
        assert not sessions.retired
        await sessions.close_all()

    asyncio.run(go())


def test_requests_to_a_server_carry_the_mark_of_a_nodes():
    """So a server at JIG's own address is refused as a web node's request is (`access.py`)."""
    marked = mcp.sessions.marked((("JIG-Node-Request", "0"), ("X-Key", "k")))
    assert marked == {"X-Key": "k", "JIG-Node-Request": "1"}


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@contextlib.contextmanager
def serving(*extra: str, env: dict[str, str] | None = None):
    """`mcp_server.py` over Streamable HTTP on a port of its own: its address."""
    port = free_port()
    environ = {**os.environ, **(env or {})}
    proc = subprocess.Popen(
        [sys.executable, "-I", SERVER, "--http", str(port), *extra], env=environ
    )
    try:
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            with socket.socket() as s:
                if s.connect_ex(("127.0.0.1", port)) == 0:
                    break
            time.sleep(0.1)
        yield f"http://127.0.0.1:{port}/mcp"
    finally:
        proc.terminate()
        proc.wait(10)


@pytest.fixture
def http_server():
    with serving() as url:
        yield url


def test_a_streamable_http_server_is_reached_with_its_headers(tmp_path, http_server):
    with client(tmp_path, environ={"TEST_KEY": "wrong"}) as c:
        made = c.post(
            "/api/mcp/servers", json={"name": "Web", "transport": "http", "url": http_server}
        ).json()
        made = c.patch(
            f"/api/mcp/servers/{made['id']}", json={"headers": {"X-Test-Key": "${TEST_KEY}"}}
        ).json()
        got = c.post(f"/api/mcp/servers/{made['id']}/test").json()
        assert not got["ok"]
        assert "401" in got["message"]
        c.put("/api/environment/TEST_KEY", json={"value": "secret"})
        got = c.post(f"/api/mcp/servers/{made['id']}/test").json()
        assert got["ok"], got["message"]
        assert len(got["tools"]) == 7


def test_a_server_of_300_tools_is_listed_quickly(tmp_path):
    with client(tmp_path) as c:
        made = stdio(c, env={"MCP_TEST_MANY": "300"})
        c.post(f"/api/mcp/servers/{made['id']}/test")  # started
        began = time.perf_counter()
        got = c.post(f"/api/mcp/servers/{made['id']}/test").json()
        took = time.perf_counter() - began
        assert len(got["tools"]) == 307
        assert took < 2, took
        # Called by name among them, its schema checked, as quickly.
        ops = state(c).ops
        assert c.portal is not None
        began = time.perf_counter()
        texts = [
            c.portal.call(ops.call_mcp_tool, made["id"], "tool_299", {})["text"] for _ in range(20)
        ]
        took = time.perf_counter() - began
        assert set(texts) == {"299"}
        assert took < 2, took


def test_the_nodes_add_change_list_test_and_remove_servers(tmp_path):
    with client(tmp_path) as c:
        values = {"name": "Node", "command": sys.executable, "args": ["-I", SERVER]}
        added = one(c, "agents.add_mcp_server", values, "server")
        id = added["outputs"]["r"]
        assert id == "node"
        changed = one(
            c, "agents.change_mcp_server", {"server": id, "changes": {"name": "N"}}, "server"
        )
        assert changed["outputs"]["r"] == "node"
        listed = one(c, "agents.list_mcp_servers", {}, "ids", "json")
        assert listed["outputs"]["r"] == ["node"]
        tested = one(c, "agents.test_mcp_server", {"server": id}, "ok", "bool")
        assert tested["outputs"]["r"] is True
        one(c, "agents.remove_mcp_server", {"server": id}, "server")
        assert c.get("/api/mcp/servers").json()["servers"] == []


def test_delete_everything_removes_the_servers_and_closes_their_sessions(tmp_path):
    with client(tmp_path) as c:
        made = stdio(c)
        c.post(f"/api/mcp/servers/{made['id']}/test")
        assert c.post("/api/delete-everything", json={"confirm": "Delete Everything"}).is_success
        assert c.get("/api/mcp/servers").json()["servers"] == []
        assert state(c).ops.mcp_sessions.live == {}


def test_only_the_user_marks_tools_read_only(tmp_path):
    """A run or an agent can't mark a server's tools Read Only, so they'd never be asked about
    (docs/ai/mcp/servers.md#read-only-tools); the user still can."""
    with client(tmp_path) as c:
        made = stdio(c)
        changes = {"server": made["id"], "changes": {"read_only": ["echo"]}}
        result = one(c, "agents.change_mcp_server", changes, "server")
        assert result["status"] == "failed", result
        assert c.get("/api/mcp/servers").json()["servers"][0]["read_only"] == []
        c.patch(f"/api/mcp/servers/{made['id']}", json={"read_only": ["echo"]})
        assert c.get("/api/mcp/servers").json()["servers"][0]["read_only"] == ["echo"]
