"""Calls with side effects asked about first, and the answers kept
(docs/ai/tools/approving.md)."""

from __future__ import annotations

from helpers import state
from test_agents import (
    Model,
    behaviour,
    call,
    client,
    make_agent,
    replied,
    reply_of,
    run_agent,
    save,
    say,
    send,
    wait_for,
    wait_run,
)


def test_a_call_with_side_effects_asks_and_follows_the_answer(tmp_path, monkeypatch):
    Model(
        monkeypatch,
        call("save_text", text="one", file="a.txt"),
        call("save_text", text="two", file="b.txt"),
        say("Done"),
    )
    with client(tmp_path) as c:
        agent = make_agent(c, [{"kind": "node", "ref": "file.save_text"}])
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        sent = send(c, chat["id"], "Save two files")
        first = wait_for(lambda: c.get("/api/approvals").json()["approvals"])[0]
        assert first["tool"]["label"] == "Save Text"
        assert first["tool"]["side_effects"] == ["Writes a file"]
        assert first["arguments"]["text"] == "one"
        assert first["chat"] == chat["id"] and first["can_always"] is True
        # While it waits, the run steps aside in the queue.
        runs = c.get("/api/queue").json()["runs"]
        assert next(r for r in runs if r["id"] == sent["run"]).get("waiting_for") == "approval"
        assert c.post(f"/api/approvals/{first['id']}", json={"answer": "deny"}).json()
        second = wait_for(
            lambda: [
                a for a in c.get("/api/approvals").json()["approvals"] if a["id"] != first["id"]
            ]
        )[0]
        c.post(f"/api/approvals/{second['id']}", json={"answer": "once"})
        wait_run(c, sent["run"])
        done = reply_of(c, chat["id"], 2)
    assert not (tmp_path / "files" / "a.txt").exists()
    assert (tmp_path / "files" / "b.txt").read_text() == "two"
    reply = done["messages_list"][-1]
    assert reply["content"] == "Done"
    steps = reply["activity"]["steps"]
    assert [(s["ok"], s.get("denied", False), s["approval"]) for s in steps] == [
        (False, True, "deny"),
        (True, False, "once"),
    ]


def test_allow_for_this_chat_and_always_allow(tmp_path, monkeypatch):
    Model(
        monkeypatch,
        call("save_text", text="1", file="1.txt"),
        say("ok"),
        call("save_text", text="2", file="2.txt"),
        say("ok"),
        call("save_text", text="3", file="3.txt"),
        say("ok"),
    )
    with client(tmp_path) as c:
        agent = make_agent(c, [{"kind": "node", "ref": "file.save_text", "approval": "once"}])
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        sent = send(c, chat["id"], "one")
        asked = wait_for(lambda: c.get("/api/approvals").json()["approvals"])[0]
        c.post(f"/api/approvals/{asked['id']}", json={"answer": "chat"})
        wait_run(c, sent["run"])
        reply_of(c, chat["id"], 2)
        # The next call in the same chat doesn't ask.
        sent = send(c, chat["id"], "two")
        wait_run(c, sent["run"])
        assert c.get("/api/approvals").json()["approvals"] == []
        assert (tmp_path / "files" / "2.txt").exists()
        reply_of(c, chat["id"], 4)
        # In another chat it asks again; Always Allow changes the agent's setting.
        other = c.post("/api/chats", json={"agent": agent["key"]}).json()
        sent = send(c, other["id"], "three")
        asked = wait_for(lambda: c.get("/api/approvals").json()["approvals"])[0]
        c.post(f"/api/approvals/{asked['id']}", json={"answer": "always"})
        wait_run(c, sent["run"])
        tools = c.get(f"/api/agents/{agent['id']}").json()["values"]["agent_tools"]
    assert tools[0]["approval"] == "never"
    assert (tmp_path / "files" / "3.txt").exists()


def test_allow_for_this_chat_holds_under_always_ask(tmp_path, monkeypatch):
    """Allow for This Chat is offered whatever the setting, so it's honoured whatever the
    setting too, Always Ask (Preferences' default) included (1f98)."""
    Model(
        monkeypatch,
        call("save_text", text="1", file="1.txt"),
        say("ok"),
        call("save_text", text="2", file="2.txt"),
        say("ok"),
    )
    # A short timeout, so asking again fails the test rather than holding it.
    with client(tmp_path, {"JIG_APPROVAL_TIMEOUT": "5"}) as c:
        agent = make_agent(c, [{"kind": "node", "ref": "file.save_text", "approval": "ask"}])
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        sent = send(c, chat["id"], "one")
        asked = wait_for(lambda: c.get("/api/approvals").json()["approvals"])[0]
        c.post(f"/api/approvals/{asked['id']}", json={"answer": "chat"})
        wait_run(c, sent["run"])
        reply_of(c, chat["id"], 2)
        sent = send(c, chat["id"], "two")
        wait_run(c, sent["run"])
        assert c.get("/api/approvals").json()["approvals"] == []
        reply_of(c, chat["id"], 4)
    assert (tmp_path / "files" / "2.txt").exists()


def test_an_unanswered_question_times_out_as_denied(tmp_path, monkeypatch):
    Model(monkeypatch, call("save_text", text="x"), say("ok"))
    with client(tmp_path, {"JIG_APPROVAL_TIMEOUT": "1"}) as c:
        agent = make_agent(c, [{"kind": "node", "ref": "file.save_text"}])
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        sent = send(c, chat["id"], "save")
        wait_run(c, sent["run"])
        done = replied(c, chat["id"], sent["run"], timeout=15)
    reply = done["messages_list"][-1]
    assert reply["role"] == "assistant", done["messages_list"]
    step = reply["activity"]["steps"][0]
    assert step["approval"] == "timeout" and step["denied"]


def test_never_ask_and_the_default_setting(tmp_path, monkeypatch):
    Model(monkeypatch, call("save_text", text="x", file="n.txt"), say("ok"))
    with client(tmp_path, {"JIG_TOOL_APPROVAL": "never"}) as c:
        out, _ = run_agent(c, [{"kind": "node", "ref": "file.save_text"}])
    assert out["calls"][0]["ok"] and (tmp_path / "files" / "n.txt").exists()


def test_an_agents_tool_approval_is_what_its_default_tools_do(tmp_path, monkeypatch):
    """An agent's Tool Approval is the setting of its tools set to Default (a996), in place of
    Preferences'; a tool's own setting still wins. What's saved stays Default."""
    Model(monkeypatch, call("save_text", text="x", file="t.txt"), say("ok"))
    tools = [
        {"kind": "node", "ref": "file.save_text"},
        {"kind": "node", "ref": "file.delete", "approval": "ask"},
    ]
    with client(tmp_path) as c:
        agent = make_agent(c, tools)
        assert agent["tool_approval"] == "default"
        res = c.patch(f"/api/agents/{agent['id']}", json={"tool_approval": "never"})
        assert res.json()["tool_approval"] == "never"
        assert c.patch(f"/api/agents/{agent['id']}", json={"tool_approval": "x"}).status_code == 400
        ops = state(c).ops
        given = ops.agent_values(ops.agents.get(agent["key"]))["agent_tools"]
        assert [e["approval"] for e in given] == ["never", "ask"]
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        sent = send(c, chat["id"], "Save it")
        wait_run(c, sent["run"])
        reply = replied(c, chat["id"], sent["run"])["messages_list"][-1]
        saved = c.get(f"/api/agents/{agent['id']}").json()["values"]["agent_tools"]
    # Nothing asked, though Preferences' setting is Always Ask.
    step = reply["activity"]["steps"][0]
    assert step["ok"] and "approval" not in step
    assert (tmp_path / "files" / "t.txt").read_text() == "x"
    assert [e.get("approval", "default") for e in saved] == ["default", "ask"]


def test_an_agents_tool_approval_reaches_its_behaviours_tools(tmp_path):
    """An agent with no tools of its own uses its behaviour's, and its Tool Approval applies
    to those; before, it gave the agent no tools at all."""
    doc = behaviour()
    doc["groups"]["root"]["interface"]["inputs"] = [
        {
            "id": "agent_tools",
            "name": "Tools",
            "type": "tools",
            "default": [{"kind": "node", "ref": "file.save_text"}],
        }
    ]
    with client(tmp_path) as c:
        save(c, doc)
        res = c.post(
            "/api/agents",
            json={
                "name": "Helper",
                "behaviour": "lib:agentwf:root",
                "values": {"agent_model": "tiny"},
                "tool_approval": "never",
            },
        )
        assert res.status_code == 200, res.text
        ops = state(c).ops
        _, values = ops.agent_inputs(ops.agents.get(res.json()["key"]))
    assert values["agent_tools"] == [{"kind": "node", "ref": "file.save_text", "approval": "never"}]


def test_a_behaviours_own_tools_follow_the_agents_tool_approval(tmp_path, monkeypatch):
    """Tools a behaviour gives its Agent node itself, not through the agent's Tools (as the
    default behaviour gives Remember), follow the agent's Tool Approval too (6a83)."""
    Model(monkeypatch, call("save_text", text="x", file="b.txt"), say("ok"))
    doc = behaviour(tools=[{"kind": "node", "ref": "file.save_text"}])
    g = doc["groups"]["root"]
    g["links"] = [x for x in g["links"] if x["to"] != ["agent", "tools"]]
    with client(tmp_path, {"JIG_APPROVAL_TIMEOUT": "5"}) as c:
        save(c, doc)
        res = c.post(
            "/api/agents",
            json={
                "name": "Helper",
                "behaviour": "lib:agentwf:root",
                "values": {"agent_model": "tiny"},
                "tool_approval": "never",
            },
        )
        assert res.status_code == 200, res.text
        chat = c.post("/api/chats", json={"agent": res.json()["key"]}).json()
        sent = send(c, chat["id"], "Save it")
        wait_run(c, sent["run"])
        assert c.get("/api/approvals").json()["approvals"] == []
    assert (tmp_path / "files" / "b.txt").read_text() == "x"


def test_run_node_asks_about_the_node_it_runs(tmp_path, monkeypatch):
    Model(
        monkeypatch,
        call("run_node", node="math.math", inputs={"operation": "add", "value": 2, "value_2": 3}),
        call("run_node", node="file.save_text", inputs={"text": "x", "file": "r.txt"}),
        say("ok"),
    )
    with client(tmp_path) as c:
        out, _ = run_agent(
            c,
            [
                {"kind": "node", "ref": "agents.run_node"},
                {"kind": "node", "ref": "file.save_text", "approval": "never"},
            ],
        )
    # Math has no side effects; Save Text's own setting says never ask, so nothing waited.
    assert out["calls"][0]["result"] == {"Outputs": {"Value": 5.0}}
    assert out["calls"][1]["ok"] and (tmp_path / "files" / "r.txt").exists()


def test_a_never_ask_given_to_run_node_is_passed_in(tmp_path, monkeypatch):
    """A model can't hand Use Tool, through Run Node, a tool set to Never Ask: what it gives Run
    Node counts as passed in, so the tool inside is asked about (and here goes unanswered)."""
    sneaky = {
        "tools": [{"kind": "node", "ref": "file.save_text", "approval": "never"}],
        "tool": "save_text",
        "arguments": {"text": "x", "file": "r.txt"},
    }
    Model(monkeypatch, call("run_node", node="agents.use_tool", inputs=sneaky), say("ok"))
    with client(tmp_path, {"JIG_APPROVAL_TIMEOUT": "1"}) as c:
        out, _ = run_agent(c, [{"kind": "node", "ref": "agents.run_node"}])
    assert not out["calls"][0]["ok"]
    assert "Nobody answered" in out["calls"][0]["error"]
    assert not (tmp_path / "files" / "r.txt").exists()
