"""MCP tools as an agent's (docs/ai/mcp/agent-tools.md), with `mcp_server.py`: one tool
or a whole server, named after the server, its schema the server's less what's set, run as Call
MCP Tool, asked about unless it's Read Only and kept by Always Allow; a server that can't be
reached left out and said; Tools from MCP Server; and a server of 300 tools."""

from __future__ import annotations

import json
import time

from test_agents import (
    Model,
    call,
    client,
    make_agent,
    reply_of,
    run_agent,
    say,
    send,
    wait_for,
    wait_run,
)
from test_mcp import stdio
from test_operations import one


def told(model: Model, i: int) -> list[dict]:
    """The tool results request i sent the model."""
    return [m for m in model.requests[i]["messages"] if m["role"] == "tool"]


def test_an_agent_calls_a_servers_tool_by_its_schema_with_set_arguments(tmp_path, monkeypatch):
    model = Model(monkeypatch, call("test_add", a=2), say("done"))
    with client(tmp_path) as c:
        s = stdio(c)["id"]
        entry = {"kind": "mcp", "ref": f"{s}/add", "set": {"b": 10}, "approval": "never"}
        out, _ = run_agent(c, [entry])
    assert model.tools(0) == ["test_add"]
    params = model.requests[0]["tools"][0]["function"]["parameters"]
    # The server's own schema, less what's set.
    assert list(params["properties"]) == ["a"]
    assert params["required"] == ["a"]
    assert json.loads(told(model, 1)[0]["content"]) == {"result": {"result": 12}}
    assert out["reply"] == "done"
    assert out["calls"][0]["ok"]


def test_a_whole_server_offers_every_tool_and_one_entry_wins(tmp_path, monkeypatch):
    model = Model(monkeypatch, call("test_echo", text="hi"), say("ok"))
    with client(tmp_path) as c:
        s = stdio(c)["id"]
        tools = [
            {"kind": "mcp", "ref": s},
            {"kind": "mcp", "ref": f"{s}/echo", "approval": "never"},
        ]
        info = c.post("/api/tools", json={"tools": tools}).json()["tools"]
        out, _ = run_agent(c, tools)
    assert len(info) == 7
    assert {t["name"] for t in info} >= {"test_echo", "test_add", "test_picture"}
    echo = next(t for t in info if t["name"] == "test_echo")
    assert echo["key"] == f"mcp:{s}/echo" and echo["label"] == "echo (Test)"
    assert echo["inputs"][0]["socket"] == "text" and echo["inputs"][0]["type"] == "string"
    assert sorted(model.tools(0)) == sorted(t["name"] for t in info)
    assert out["calls"][0]["result"]["result"] == {"result": "hi"}


def test_a_server_that_cant_be_reached_is_left_out_and_said(tmp_path, monkeypatch):
    model = Model(monkeypatch, say("without it"))
    with client(tmp_path) as c:
        s = c.post("/api/mcp/servers", json={"name": "Gone", "command": "/no/such/program"})
        sid = s.json()["id"]
        info = c.post("/api/tools", json={"tools": [{"kind": "mcp", "ref": sid}]}).json()
        out, events = run_agent(c, [{"kind": "mcp", "ref": sid}, {"kind": "mcp", "ref": "x/y"}])
    assert [t["available"] for t in info["tools"]] == [False]
    assert "can't be reached: Can't run /no/such/program" in info["tools"][0]["why"]
    assert model.tools(0) == []
    warned = [e["message"] for e in events if e.get("level") == "warning"]
    assert any("“Gone” can't be used as a tool: “Gone” can't be reached" in w for w in warned)
    assert any("there's no MCP server x" in w for w in warned)
    assert out["reply"] == "without it"


def test_an_mcp_tool_is_asked_about_and_always_allow_is_kept(tmp_path, monkeypatch):
    Model(
        monkeypatch,
        call("test_add", a=1, b=2),
        say("ok"),
        call("test_add", a=3, b=4),
        say("ok"),
        call("test_add", a=5, b=6),
        say("ok"),
    )
    with client(tmp_path) as c:
        s = stdio(c)["id"]
        agent = make_agent(c, [{"kind": "mcp", "ref": s, "approval": "ask"}])
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        sent = send(c, chat["id"], "one")
        asked = wait_for(lambda: c.get("/api/approvals").json()["approvals"])[0]
        assert asked["tool"]["key"] == f"mcp:{s}/add"
        assert asked["tool"]["label"] == "add (Test)"
        assert asked["can_always"]
        c.post(f"/api/approvals/{asked['id']}", json={"answer": "always"})
        wait_run(c, sent["run"])
        reply_of(c, chat["id"], 2)
        tools = c.get(f"/api/agents/{agent['id']}").json()["values"]["agent_tools"]
        assert tools[0] == {"kind": "mcp", "ref": f"{s}/add", "approval": "never"}
        # Never Ask now; but the chat has read the server's result, which asks whatever the
        # setting (docs/architecture/safeguards/untrusted-content.md).
        sent = send(c, chat["id"], "two")
        asked = wait_for(lambda: c.get("/api/approvals").json()["approvals"])[0]
        assert asked["read"] == [{"kind": "mcp", "server": "Test", "tool": "add"}]
        c.post(f"/api/approvals/{asked['id']}", json={"answer": "once"})
        wait_run(c, sent["run"])
        reply_of(c, chat["id"], 4)
        # Read Only on its server, a tool isn't asked about whatever its setting.
        c.patch(f"/api/agents/{agent['id']}", json={"values": {"agent_tools": tools[1:]}})
        c.patch(f"/api/mcp/servers/{s}", json={"read_only": ["add"]})
        sent = send(c, chat["id"], "three")
        wait_run(c, sent["run"])
        assert c.get("/api/approvals").json()["approvals"] == []
        reply_of(c, chat["id"], 6)


def test_tools_from_mcp_server(tmp_path):
    with client(tmp_path) as c:
        s = stdio(c)["id"]
        got = one(c, "agents.tools_from_mcp_server", {"server": s}, "tools", "tools")
        assert got["outputs"]["r"] == [{"kind": "mcp", "ref": s, "approval": "default"}]
        values = {"server": s, "tool": "add", "approval": "ask"}
        got = one(c, "agents.tools_from_mcp_server", values, "tools", "tools")
        assert got["outputs"]["r"] == [{"kind": "mcp", "ref": f"{s}/add", "approval": "ask"}]
        got = one(c, "agents.tools_from_mcp_server", {"server": "nope"}, "tools", "tools")
        assert got["status"] == "failed"


def test_a_server_of_300_tools_in_the_picker_and_a_call(tmp_path, monkeypatch):
    model = Model(monkeypatch, call("many_tool_299"), say("ok"))
    with client(tmp_path) as c:
        s = stdio(c, "Many", env={"MCP_TEST_MANY": "300"})["id"]
        tools = [{"kind": "mcp", "ref": s, "approval": "never"}]
        c.post("/api/tools", json={"tools": tools})  # started
        began = time.perf_counter()
        info = c.post("/api/tools", json={"tools": tools}).json()["tools"]
        took = time.perf_counter() - began
        listed = c.get(f"/api/mcp/servers/{s}/tools").json()["tools"]
        out, _ = run_agent(c, tools)
    assert len(info) == len(listed) == 307
    assert took < 1, took
    assert len(model.tools(0)) == 307
    assert out["calls"][0]["ok"], out["calls"][0]
