"""A chat's turns: the agent run and the conversation kept, its own outputs, tool calls,
thinking, and a turn stopped (docs/editors/chat/chat-editor.md#conversation)."""

from __future__ import annotations

import asyncio
import json

import httpx2 as httpx
from helpers import OUT, link, node, sock, state
from test_agents import (
    AGENT_LINKS,
    Model,
    behaviour,
    call,
    client,
    make_agent,
    own_output,
    replied,
    reply_of,
    save,
    say,
    send,
    wait_for,
    wait_run,
)


def test_a_chat_turn_runs_the_agent_and_keeps_the_conversation(tmp_path, monkeypatch):
    model = Model(monkeypatch, say("Hi! How can I help?"), say("Sure."))
    with client(tmp_path) as c:
        agent = make_agent(c, agent_system="Be kind")
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        assert chat["title"] == "" and not chat["temporary"]
        sent = send(c, chat["id"], "Hello there, can you help me plan my week?")
        assert sent["reply_node"] == "agent"
        events = wait_run(c, sent["run"])
        streamed = "".join(
            e["text"] for e in events if e["type"] == "node_stream" and e["node"] == "agent"
        )
        assert streamed == "Hi! How can I help?"
        done = reply_of(c, chat["id"], 2)
        assert done["title"] == "Hello there, can you help me plan my week?"
        assert [(m["role"], m["content"]) for m in done["messages_list"]] == [
            ("user", "Hello there, can you help me plan my week?"),
            ("assistant", "Hi! How can I help?"),
        ]
        assert done["messages_list"][1]["run"] == sent["run"]
        assert done["messages_list"][1]["status"] == "done"
        # The run says it came from the chat.
        run = next(r for r in c.get("/api/queue").json()["runs"] if r["id"] == sent["run"])
        assert run["source"]["kind"] == "chat" and run["source"]["id"] == chat["id"]

        sent = send(c, chat["id"], "Yes please")
        wait_run(c, sent["run"])
        done = reply_of(c, chat["id"], 4)
    # The second turn got the history, and the system prompt.
    assert model.sent(1) == [
        {"role": "system", "content": "Be kind"},
        {"role": "user", "content": "Hello there, can you help me plan my week?"},
        {"role": "assistant", "content": "Hi! How can I help?"},
        {"role": "user", "content": "Yes please"},
    ]
    listed = c.get("/api/chats").json()
    assert listed["total"] == 1 and listed["chats"][0]["agent_name"] == "Helper"


def test_a_reply_keeps_the_behaviour_s_own_outputs(tmp_path, monkeypatch):
    Model(monkeypatch, say("Hi there"), say("Pong"))
    with client(tmp_path) as c:
        agent = make_agent(c)
        save(c, own_output(behaviour()))  # the agent's behaviour, now with an output of its own
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        sent = send(c, chat["id"], "Hello")
        wait_run(c, sent["run"])
        reply = replied(c, chat["id"], sent["run"])["messages_list"][-1]
        assert reply["content"] == "Hi there"
        assert reply["outputs"] == [
            {"id": "loud", "name": "Loud", "type": "string", "value": "HI THERE"}
        ]

        # Send to Agent gives them by name.
        d = {
            "id": "n",
            "name": "N",
            "root": "root",
            "groups": {
                "root": {
                    "name": "N",
                    "interface": {"inputs": [], "outputs": [sock("o", "json")]},
                    "nodes": [
                        node(
                            "x",
                            "chats.send_to_agent",
                            values={"agent": agent["key"], "message": "Ping"},
                        ),
                        OUT,
                    ],
                    "links": [link("x", "outputs", "out", "o")],
                }
            },
        }
        body = c.post("/api/run", json={"workflow": d}).json()
        assert body["ok"], body
        events = wait_run(c, body["run"])
        assert next(e for e in events if e["type"] == "result")["outputs"] == {
            "o": {"Loud": "PONG"}
        }


def test_tool_calls_are_kept_in_the_chat(tmp_path, monkeypatch):
    model = Model(
        monkeypatch,
        call("math", operation="add", value=2, value_2=2),
        say("4"),
        say("Yes"),
    )
    with client(tmp_path) as c:
        agent = make_agent(c, [{"kind": "node", "ref": "math.math"}])
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        wait_run(c, send(c, chat["id"], "2+2?")["run"])
        done = reply_of(c, chat["id"], 4)
        assert [m["role"] for m in done["messages_list"]] == [
            "user",
            "assistant",
            "tool",
            "assistant",
        ]
        wait_run(c, send(c, chat["id"], "Sure?")["run"])
        reply_of(c, chat["id"], 6)
    sent = model.sent(2)
    assert [m["role"] for m in sent] == ["user", "assistant", "tool", "assistant", "user"]
    assert sent[1]["tool_calls"][0]["function"]["name"] == "math"


def test_a_stopped_turn_keeps_what_was_written(tmp_path, monkeypatch):
    import asyncio

    async def slow_stream():
        yield json.dumps({"message": {"content": "Partial "}}).encode() + b"\n"
        await asyncio.sleep(30)
        yield b""

    Model(monkeypatch, lambda body: httpx.Response(200, content=slow_stream()))
    with client(tmp_path) as c:
        agent = make_agent(c)
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        sent = send(c, chat["id"], "Go")
        # A second message while it answers is refused.
        busy = c.post(f"/api/chats/{chat['id']}/send", json={"text": "More"})
        assert busy.status_code == 400
        with c.websocket_connect(f"/api/runs/{sent['run']}") as ws:
            while ws.receive_json()["type"] != "node_stream":
                pass
            assert c.post(f"/api/chats/{chat['id']}/stop").json()["ok"]
            while ws.receive_json()["type"] != "done":
                pass
        done = reply_of(c, chat["id"], 2)
        # Stopped, the chat is let go once its reply is saved: the next message is answered.
        ops = state(c).ops
        wait_for(lambda: chat["id"] not in ops.turns)
        assert c.get(f"/api/chats/{chat['id']}").json()["running"] is False
        wait_run(c, send(c, chat["id"], "Again")["run"])
    reply = done["messages_list"][-1]
    assert reply["status"] == "cancelled" and reply["content"] == "Partial "


def test_a_save_that_fails_lets_the_chat_go(tmp_path, monkeypatch):
    model = Model(monkeypatch, say("One"), say("Two"))
    with client(tmp_path) as c:
        agent = make_agent(c)
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()["id"]
        ops = state(c).ops
        save_turn, failing = ops._save_turn, [True]

        async def broken(*args):
            if failing.pop() if failing else False:
                raise RuntimeError("the disk went away")
            await save_turn(*args)

        monkeypatch.setattr(ops, "_save_turn", broken)
        sent = send(c, chat, "Hello")
        wait_run(c, sent["run"])
        wait_for(lambda: chat not in ops.turns)
        assert c.get(f"/api/chats/{chat}").json()["running"] is False
        again = send(c, chat, "Again")
        wait_run(c, again["run"])
        assert replied(c, chat, again["run"])["messages_list"][-1]["content"] == "Two"
    assert [m["content"] for m in model.sent(1)[-1:]] == ["Again"]


def thought(thinking: str, text: str) -> list[dict]:
    return [{"message": {"content": "", "thinking": thinking}}, *say(text)]


def test_a_reply_through_another_node_keeps_every_nodes_thinking(tmp_path, monkeypatch):
    # A plain chat node with thinking on plans, the agent answers, and a Format String
    # wraps its reply: the chat still gets the agent's text, and both nodes' thinking, by name;
    # the planner's text is the turn's, not the reply's (d54a).
    Model(monkeypatch, thought("Plan it.", "A plan"), thought("Write it.", "Done."))
    doc = behaviour()
    root = doc["groups"]["root"]
    root["nodes"] += [
        node(
            "plan",
            "ai.chat",
            ui={"label": "Planner"},
            values={"model": "tiny", "thinking": True},
        ),
        node(
            "fmt",
            "text.format",
            values={"format": "Reply: {r}"},
            items={"items": [{"id": "it_r", "name": "r", "type": "string"}]},
        ),
    ]
    root["nodes"][1]["ui"] = {"label": "Writer"}
    root["links"] = [
        *(x for x in AGENT_LINKS if x["from"][0] != "agent" or x["to"][1] != "agent_reply"),
        link("in", "agent_message", "plan", "prompt"),
        link("plan", "response", "agent", "system"),
        link("agent", "reply", "fmt", "it_r"),
        link("fmt", "string", "out", "agent_reply"),
    ]
    root["links"] = [
        x for x in root["links"] if x["to"] != ["agent", "system"] or x["from"][0] == "plan"
    ]
    with client(tmp_path) as c:
        agent = make_agent(c)
        save(c, doc)
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        sent = send(c, chat["id"], "Go")
        assert sent["reply_node"] == "agent"
        reply = replied(c, chat["id"], sent["run"])["messages_list"][-1]
    assert reply["content"] == "Reply: Done."
    assert reply["written"] == "**Planner**\n\nA plan"
    assert reply["thinking"] == "**Planner**\n\nPlan it.\n\n**Writer**\n\nWrite it."
    assert reply["activity"]["thinking"]


def test_a_stopped_turn_keeps_only_its_reply_nodes_text():
    # What another node wrote isn't the reply, and what the agent wrote before a call isn't
    # either (d54a).
    from jig.operations.turn_events import _reply_text, _written

    def stream(node, text):
        return {"type": "node_stream", "node": node, "channel": "text", "text": text}

    events = [
        {"type": "node_started", "node": "plan", "label": "Planner"},
        stream("plan", "A plan"),
        stream("agent", "Let me look."),
        {"type": "tool_call", "node": "agent", "call": "1"},
        stream("agent", "Part"),
    ]
    assert _reply_text(events, "agent") == "Part"
    assert _written(events, "agent") == "**Planner**\n\nA plan"


def _chat_runs(c, chat_id: str) -> list[dict]:
    runs = c.get("/api/queue").json()["runs"]
    return [r for r in runs if r["source"].get("id") == chat_id]


def test_a_double_send_starts_one_turn(tmp_path, monkeypatch):
    # Both pass the check before either's run starts, unless the chat's place is held (F3y).
    Model(monkeypatch, say("One"), say("Two"))
    with client(tmp_path) as c:
        agent = make_agent(c)
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        ops = state(c).ops

        async def twice():
            sends = (ops.send_message(chat["id"], "Hello") for _ in range(2))
            return await asyncio.gather(*sends, return_exceptions=True)

        assert c.portal is not None
        results = c.portal.call(twice)
        started = [r for r in results if isinstance(r, dict)]
        refused = [r for r in results if isinstance(r, Exception)]
        assert len(started) == 1 and len(refused) == 1, results
        assert "a reply is still running" in str(refused[0])
        wait_run(c, started[0]["run"])
        done = replied(c, chat["id"], started[0]["run"])
        assert [(m["role"], m["content"]) for m in done["messages_list"]] == [
            ("user", "Hello"),
            ("assistant", "One"),
        ]
        assert len(_chat_runs(c, chat["id"])) == 1


def test_a_double_regenerate_answers_once(tmp_path, monkeypatch):
    Model(monkeypatch, say("One"), say("Two"), say("Three"))
    with client(tmp_path) as c:
        agent = make_agent(c)
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        first = send(c, chat["id"], "Hello")
        wait_run(c, first["run"])
        replied(c, chat["id"], first["run"])
        ops = state(c).ops
        assert c.portal is not None
        forks = len(c.portal.call(ops.chats.branches, chat["id"]))

        async def twice():
            again = (ops.regenerate_reply(chat["id"]) for _ in range(2))
            return await asyncio.gather(*again, return_exceptions=True)

        results = c.portal.call(twice)
        started = [r for r in results if isinstance(r, dict)]
        assert len(started) == 1, results
        assert "a reply is still running" in str(
            next(r for r in results if isinstance(r, Exception))
        )
        wait_run(c, started[0]["run"])
        done = replied(c, chat["id"], started[0]["run"])
        assert [(m["role"], m["content"]) for m in done["messages_list"]] == [
            ("user", "Hello"),
            ("assistant", "Two"),
        ]
        # One fork: the old reply split off to a branch, and a new one beside it.
        assert len(c.portal.call(ops.chats.branches, chat["id"])) == forks + 2
        assert len(_chat_runs(c, chat["id"])) == 2


def test_a_send_that_fails_lets_the_chat_go(tmp_path, monkeypatch):
    Model(monkeypatch, say("Hi"))
    with client(tmp_path) as c:
        agent = make_agent(c)
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        ops = state(c).ops
        res = c.post(f"/api/chats/{chat['id']}/send", json={"text": "Hi", "edit": "nope"})
        assert res.status_code == 404
        res = c.post(f"/api/chats/{chat['id']}/regenerate")
        assert res.status_code == 400 and "nothing to answer" in res.text
        assert chat["id"] not in ops.turns
        assert c.get(f"/api/chats/{chat['id']}").json()["turn"] is None
        sent = send(c, chat["id"], "Hello")
        wait_run(c, sent["run"])
        assert replied(c, chat["id"], sent["run"])["messages_list"][-1]["content"] == "Hi"


def test_a_send_while_the_reply_is_saved_is_refused(tmp_path, monkeypatch):
    # The run had ended but its reply wasn't saved yet: a message sent then was answered without
    # the reply before it (QA).
    model = Model(monkeypatch, say("One"), say("Two"))
    with client(tmp_path) as c:
        agent = make_agent(c)
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()["id"]
        ops = state(c).ops
        saving, go_on = asyncio.Event(), asyncio.Event()
        save_turn = ops._save_turn

        async def slow(*args):
            saving.set()
            await go_on.wait()
            await save_turn(*args)

        monkeypatch.setattr(ops, "_save_turn", slow)
        sent = send(c, chat, "Hello")
        wait_run(c, sent["run"])
        assert c.portal is not None
        c.portal.call(saving.wait)
        # Held while it's saved, and said so, so the editor waits too.
        assert c.get(f"/api/chats/{chat}").json()["running"] is True
        res = c.post(f"/api/chats/{chat}/send", json={"text": "Again"})
        assert res.status_code == 400 and "a reply is still running" in res.text
        c.portal.call(go_on.set)
        replied(c, chat, sent["run"])
        wait_run(c, send(c, chat, "Again")["run"])
    assert [m["content"] for m in model.sent(1)[-3:]] == ["Hello", "One", "Again"]


def test_files_attached_to_a_message_are_listed_for_the_agent(tmp_path, monkeypatch):
    model = Model(monkeypatch, say("It's a sheet."), say("Done."))
    with client(tmp_path) as c:
        agent = make_agent(c)
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        # The editor writes a file from this computer into the files folder first.
        path = "Chat Attachments/2026-11-15/q3.xlsx"
        put = c.put("/api/files/raw", params={"path": path, "number": "true"}, content=b"x")
        written = put.json()["path"]
        again = c.put("/api/files/raw", params={"path": path, "number": "true"}, content=b"y")
        assert again.json()["path"] != written  # a name that's taken is numbered
        url = f"/api/chats/{chat['id']}/send"
        missing = c.post(url, json={"files": ["nowhere.pdf"]})
        assert missing.status_code == 400 and "nowhere.pdf" in missing.json()["detail"]
        sent = c.post(url, json={"files": [written]}).json()
        wait_run(c, sent["run"])
        done = reply_of(c, chat["id"], 2)
        # Kept as a path from the files folder, as tools take it, and the chat named by it.
        assert done["messages_list"][0]["files"] == [path]
        assert done["title"] == "q3.xlsx"
        sent = send(c, chat["id"], "Sum it")
        wait_run(c, sent["run"])
        reply_of(c, chat["id"], 4)
        markdown = c.get(f"/api/chats/{chat['id']}/markdown").json()["text"]
    listed = f"[Attached files, for your tools to read]\n- {path}"
    assert model.sent(0)[-1]["content"] == listed
    assert model.sent(1)[-3]["content"] == listed  # in the history too
    assert f"*Attached: `{path}`*" in markdown
