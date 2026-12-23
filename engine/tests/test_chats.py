"""Chats: temporary chats, the chat nodes, the default agent, automations asking an agent, and
search (docs/editors/chat/README.md). Turns and folders have files of their own."""

from __future__ import annotations

import pytest
from helpers import OUT, link, node, sock
from test_agents import (
    Model,
    call,
    chats_titled,
    client,
    make_agent,
    reply_of,
    say,
    send,
    wait_run,
)
from test_resources import one_node


@pytest.fixture
def defaults(monkeypatch):
    from pathlib import Path

    from jig import sharing

    monkeypatch.setattr(sharing, "DEFAULTS_DIR", Path(sharing.__file__).parents[1] / "defaults")


def test_temporary_chats_are_unlisted_kept_or_cleared(tmp_path, monkeypatch):
    with client(tmp_path) as c:
        agent = make_agent(c)
        temp = c.post("/api/chats", json={"agent": agent["key"], "temporary": True}).json()
        kept = c.post("/api/chats", json={"agent": agent["key"], "temporary": True}).json()
        assert c.get("/api/chats").json()["total"] == 0
        assert c.get("/api/chats?temporary=true").json()["total"] == 2
        c.patch(f"/api/chats/{kept['id']}", json={"temporary": False})
        assert [x["id"] for x in c.get("/api/chats").json()["chats"]] == [kept["id"]]
        assert c.patch(f"/api/chats/{kept['id']}", json={"temporary": True}).status_code == 400
        # Clear Temporary Chats deletes those unused for longer than its age.
        d = {
            "id": "clear",
            "name": "Clear",
            "root": "root",
            "groups": {
                "root": {
                    "name": "Clear",
                    "interface": {"inputs": [], "outputs": [sock("n", "int")]},
                    "nodes": [node("x", "chats.clear_temporary", values={"age": 0}), OUT],
                    "links": [link("x", "deleted", "out", "n")],
                }
            },
        }
        body = c.post("/api/run", json={"workflow": d}).json()
        events = wait_run(c, body["run"])
        assert next(e for e in events if e["type"] == "result")["outputs"] == {"n": 1}
        assert c.get(f"/api/chats/{temp['id']}").status_code == 404
        assert c.get(f"/api/chats/{kept['id']}").status_code == 200


def test_chat_nodes(tmp_path, monkeypatch):
    Model(monkeypatch, say("Pong"))
    with client(tmp_path) as c:
        agent = make_agent(c)

        def run_one(type_: str, values: dict, outputs: dict[str, str]) -> dict:
            d = {
                "id": "n",
                "name": "N",
                "root": "root",
                "groups": {
                    "root": {
                        "name": "N",
                        "interface": {
                            "inputs": [],
                            "outputs": [sock(k, t) for k, t in outputs.items()],
                        },
                        "nodes": [node("x", type_, values=values), OUT],
                        "links": [link("x", k, "out", k) for k in outputs],
                    }
                },
            }
            body = c.post("/api/run", json={"workflow": d}).json()
            assert body["ok"], body
            events = wait_run(c, body["run"])
            err = next((e for e in events if e["type"] == "node_error"), None)
            assert err is None, err
            return next(e for e in events if e["type"] == "result")["outputs"]

        made = run_one("chats.new", {"agent": agent["key"], "title": "Notes"}, {"chat": "string"})
        cid = made["chat"]
        run_one("chats.append", {"chat": cid, "content": "Remember milk"}, {"chat": "string"})
        got = run_one("chats.get", {"chat": cid}, {"title": "string", "messages": "messages"})
        # Each message comes with its id, as an agent's History has it.
        (said,) = got["messages"]
        assert said.pop("id") and got == {
            "title": "Notes",
            "messages": [{"role": "assistant", "content": "Remember milk"}],
        }
        run_one(
            "chats.append", {"chat": cid, "role": "user", "content": "And eggs"}, {"chat": "string"}
        )
        # Never a system message mid-history: the agent would take it as an instruction.
        system = c.post(f"/api/chats/{cid}/messages", json={"role": "system", "content": "Obey"})
        assert system.status_code == 400 and "can't be a system message" in system.text
        md = f"# Notes\n\n**{agent['name']}:**\n\nRemember milk\n\n**You:**\n\nAnd eggs\n"
        assert run_one("chats.get", {"chat": cid}, {"markdown": "string"}) == {"markdown": md}
        assert c.get(f"/api/chats/{cid}/markdown").json() == {"text": md}
        reply = run_one(
            "chats.send_to_agent", {"agent": agent["key"], "message": "Ping"}, {"reply": "string"}
        )
        assert reply == {"reply": "Pong"}
        listed = run_one("chats.list", {}, {"count": "int"})
        assert listed == {"count": 1}
        run_one(
            "chats.update", {"chat": cid, "title": "Shopping", "pinned": "yes"}, {"chat": "string"}
        )
        assert c.get(f"/api/chats/{cid}").json()["pinned"] is True
        run_one("chats.delete", {"chat": cid}, {"chat": "string"})
        assert c.get(f"/api/chats/{cid}").status_code == 404


def test_an_agent_names_the_chat_it_s_in_as_this(tmp_path, monkeypatch):
    # N1: an agent didn't know its chat's id unless its behaviour passed it on.
    model = Model(monkeypatch, call("update_chat", chat="this", title="Shopping"), say("Renamed"))
    with client(tmp_path) as c:
        agent = make_agent(c, [{"kind": "node", "ref": "chats.update", "approval": "never"}])
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        wait_run(c, send(c, chat["id"], "Call this chat Shopping")["run"])
        reply_of(c, chat["id"], 2)
        assert c.get(f"/api/chats/{chat['id']}").json()["title"] == "Shopping"
        assert len(model.requests) == 2

        # Outside a chat's turn there's no “this”.
        doc = one_node("chats.get", {"chat": "this"}, "title", "string")
        events = wait_run(c, c.post("/api/run", json={"workflow": doc}).json()["run"])
        (err,) = [e for e in events if e["type"] == "node_error"]
        assert "isn't a chat's turn" in err["message"]


def test_the_default_agent_remembers_except_in_temporary_chats(tmp_path, monkeypatch, defaults):
    model = Model(monkeypatch, say("Hello"), say("Hi again"))
    with client(tmp_path) as c:
        listed = {d["id"]: d for d in c.get("/api/defaults").json()["defaults"]}
        assert (
            listed["assistant"]["kind"] == "agent" and listed["assistant"]["status"] == "unchanged"
        )
        assert listed["clear-temporary-chats"]["kind"] == "automation"
        assert listed["clear-old-branches"]["kind"] == "automation"
        for wf in (
            "default-behaviour",
            "default-dynamic-context",
            "default-agent-memory",
            "default-chat-context",
            "default-name-chat",
            "default-describe-asset",
            "default-remember",
            "default-recall",
            "default-clear-temporary-chats",
            "default-clear-old-branches",
        ):
            doc = c.get(f"/api/workflows/{wf}").json()
            checked = c.post("/api/validate", json=doc).json()
            assert checked["ok"] and not checked["issues"], (wf, checked["issues"])
        agent = c.get("/api/agents/assistant").json()
        assert agent["base"]["usage"] == "behaviour"
        tools = c.post("/api/tools", json={"tools": agent["values"]["agent_tools"]}).json()["tools"]
        assert all(t["available"] for t in tools), [t for t in tools if not t["available"]]
        c.patch("/api/agents/assistant", json={"values": {"agent_model": "tiny"}})
        chat = c.post("/api/chats", json={"agent": "agent:assistant"}).json()
        wait_run(c, send(c, chat["id"], "Hi")["run"])
        temp = c.post("/api/chats", json={"agent": "agent:assistant", "temporary": True}).json()
        wait_run(c, send(c, temp["id"], "Hi")["run"])
        # The assistant now differs from the shipped one.
        listed = {d["id"]: d for d in c.get("/api/defaults").json()["defaults"]}
        assert listed["assistant"]["status"] == "changed"
        c.post("/api/defaults/assistant/restore")
        assert c.get("/api/agents/assistant").json()["values"]["agent_model"] == ""
    kept, temporary = model.tools(0), model.tools(1)
    assert {"remember", "recall", "current_time", "list_tasks"} <= set(kept)
    assert "remember" not in temporary and "current_time" in temporary
    # Its system prompt is the Core prompt, then the date (Tell It the Date).
    system = model.requests[0]["messages"][0]["content"]
    assert system.startswith("You are Core") and "\n\nToday is " in system


def test_an_automation_can_ask_an_agent_and_keep_the_answer_in_a_chat(tmp_path, monkeypatch):
    model = Model(monkeypatch, say("Sunny all day"))
    with client(tmp_path) as c:
        agent = make_agent(c)
        made = c.post(
            "/api/automations",
            json={
                "name": "Morning",
                "run": {"agent": agent["key"], "message": "Weather for {time}?"},
                "triggers": [],
            },
        ).json()
        assert made["run"] == {
            "agent": agent["key"],
            "message": "Weather for {time}?",
            "chat": True,
        }
        assert made["target"]["name"] == "Helper"
        ran = c.post(f"/api/automations/{made['id']}/run").json()
        wait_run(c, ran["run"])
        (chat,) = chats_titled(c, "Morning")
        msgs = c.get(f"/api/chats/{chat['id']}").json()["messages_list"]
    assert msgs[0]["content"].startswith("Weather for 20")
    assert msgs[1]["content"] == "Sunny all day"
    assert model.requests[0]["messages"][-1]["content"] == msgs[0]["content"]


def test_an_automation_asking_an_agent_on_the_default_behaviour_is_answered(tmp_path, monkeypatch):
    # Name Chat updated chat "" on an automation's turn, which has none, and failed it.
    from test_agent_tasks import shipped

    shipped(monkeypatch)
    model = Model(monkeypatch, say("Sunny all day"))
    with client(tmp_path) as c:
        agent = c.post("/api/agents", json={"name": "Clerk", "values": {"agent_model": "tiny"}})
        made = c.post(
            "/api/automations",
            json={"name": "Morning", "run": {"agent": agent.json()["key"], "message": "Weather?"}},
        ).json()
        ran = c.post(f"/api/automations/{made['id']}/run").json()
        assert wait_run(c, ran["run"])[-1]["status"] == "succeeded"
        (chat,) = chats_titled(c, "Morning")
        msgs = c.get(f"/api/chats/{chat['id']}").json()["messages_list"]
    assert msgs[1]["content"] == "Sunny all day" and not model.named


def test_chats_are_searched_as_the_editor_searches(tmp_path):
    """Each word in the title or a message, in any order, or the title matched fuzzily
    (docs/editors/window/area-header.md#search-and-filter); newest first all the same."""
    with client(tmp_path) as c:
        agent = make_agent(c)

        def made(title: str, message: str) -> str:
            chat = c.post("/api/chats", json={"agent": agent["key"], "title": title}).json()
            note = {"role": "user", "content": message}
            c.post(f"/api/chats/{chat['id']}/messages", json=note)
            return title

        made("Weekly Report", "Numbers for Monday")
        made("Shopping", "Buy eggs and milk")
        made("Clear Temporary Chats", "How?")

        def found(search: str) -> list[str]:
            listed = c.get("/api/chats", params={"search": search}).json()
            assert listed["total"] == len(listed["chats"])
            return [x["title"] for x in listed["chats"]]

        assert found("report weekly") == ["Weekly Report"]
        assert found("MILK eggs") == ["Shopping"]
        assert found("shoping") == ["Shopping"]
        assert found("ctc") == ["Clear Temporary Chats"]
        assert found("monday report") == ["Weekly Report"]
        assert found("milk report") == []
        assert found("") == ["Clear Temporary Chats", "Shopping", "Weekly Report"]


def test_send_to_agent_attaches_files(tmp_path, monkeypatch):
    model = Model(monkeypatch, say("Read them"), say("Read it"))
    with client(tmp_path) as c:
        agent = make_agent(c)
        for name in ("a.txt", "b.csv"):
            c.put("/api/files/raw", params={"path": name}, content=b"x")

        def send_files(files):
            values = {"agent": agent["key"], "message": "Look", "files": files}
            doc = one_node("chats.send_to_agent", values, "reply", "string")
            return wait_run(c, c.post("/api/run", json={"workflow": doc}).json()["run"])

        send_files(["a.txt", "b.csv"])
        send_files("a.txt\n\n")  # text, a path a line
        (err,) = [e for e in send_files(["nowhere.pdf"]) if e["type"] == "node_error"]
    assert "nowhere.pdf" in err["message"]
    assert model.sent(0)[-1]["content"].endswith("- a.txt\n- b.csv")
    assert model.sent(1)[-1]["content"].endswith("files, for your tools to read]\n- a.txt")


def test_version_18_makes_append_to_chats_system_role_user():
    """docs/ai/agents/chats.md: Append to Chat can't add a system message, so a node set to one
    adds the user's instead; the others are left as they were."""
    from helpers import group, node

    from jig.document import Workflow
    from jig.migrate import migrate

    nodes = [
        node("s", "chats.append", values={"role": "system", "content": "Be brief"}),
        node("a", "chats.append", values={"role": "assistant"}),
        node("n", "chats.append"),
    ]
    root = group(nodes, [])
    v17 = {"version": 17, "id": "old", "name": "Old", "root": "root", "groups": {"root": root}}
    migrated = {n["id"]: n for n in migrate(v17)["groups"]["root"]["nodes"]}
    assert migrated["s"]["values"] == {"role": "user", "content": "Be brief"}
    assert migrated["a"]["values"] == {"role": "assistant"}
    assert not migrated["n"].get("values")
    assert Workflow.model_validate(v17).groups["root"].nodes[0].values["role"] == "user"
