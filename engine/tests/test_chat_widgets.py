"""Widgets in a chat's messages (docs/editors/chat/widgets.md): a saved one by its key, or a
layout made for the chat and kept in the message, shown by Show Widget in Chat."""

from __future__ import annotations

from helpers import state
from test_agents import Model, call, client, make_agent, replied, say, send, wait_run
from test_branches import on_loop, query
from test_layouts import make_widget
from test_resources import one_node

FORM = {
    "name": "Order",
    "parameters": [{"id": "p1", "name": "Item", "type": "string", "default": "Tea"}],
    "components": [{"id": "c1", "type": "textfield", "props": {}}],
}
TOOL = [{"kind": "node", "ref": "chats.show_widget", "approval": "never"}]


def test_an_agent_s_widget_joins_its_reply(tmp_path, monkeypatch):
    model = Model(
        monkeypatch,
        call("show_widget_in_chat", layout=FORM, parameters={"Item": "Coffee"}),
        say("Fill this in."),
        say("Thanks."),
    )
    with client(tmp_path) as c:
        agent = make_agent(c, TOOL)
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        run = send(c, chat["id"], "I'd like to order")["run"]
        wait_run(c, run)
        got = replied(c, chat["id"], run)["messages_list"]
        reply = got[-1]
        assert reply["content"] == "Fill this in."
        (w,) = reply["widgets"]
        assert w["id"] and w["params"] == {"p1": "Coffee"}
        assert w["layout"]["name"] == "Order" and w["layout"]["components"][0]["id"] == "c1"
        assert "asset" not in w["layout"] or w["layout"]["asset"] is None
        # It names the agent that made it, which decides what it runs by itself.
        assert w["agent"] == agent["key"]
        # Kept in the message, it's no layout of the user's.
        assert c.get("/api/layouts").json()["layouts"] == []

        # The next turn tells the agent what it showed.
        wait_run(c, send(c, chat["id"], "Done")["run"])
        sent = model.requests[-1]["messages"]
        assert any("[Widget: Order]" in m["content"] for m in sent if m["role"] == "assistant")

        md = c.get(f"/api/chats/{chat['id']}/markdown").json()["text"]
        assert "Fill this in.\n*Widget: Order*" in md


def test_an_agent_shows_a_widget_only_in_the_chat_it_s_answering(tmp_path, monkeypatch):
    with client(tmp_path) as c:
        other = c.post("/api/chats", json={}).json()
        Model(
            monkeypatch,
            call("show_widget_in_chat", chat=other["id"], layout=FORM),
            say("Shown."),
        )
        agent = make_agent(c, TOOL)
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        run = send(c, chat["id"], "Show it there")["run"]
        wait_run(c, run)
        got = replied(c, chat["id"], run)["messages_list"]
        # It asks no one, so another chat's is Append to Chat's, which asks first.
        (result,) = [m for m in got if m["role"] == "tool"]
        assert "only in the chat it's answering" in result["content"]
        assert c.get(f"/api/chats/{other['id']}").json()["messages_list"] == []


def test_a_widget_shown_outside_a_turn_is_a_message_of_its_own(tmp_path):
    with client(tmp_path) as c:
        saved = make_widget(c)
        chat = c.post("/api/chats", json={}).json()
        res = c.post(f"/api/chats/{chat['id']}/widgets", json={"widget": saved["key"]})
        assert res.status_code == 200, res.text
        (m,) = c.get(f"/api/chats/{chat['id']}").json()["messages_list"]
        assert m["role"] == "assistant" and m["content"] == ""
        assert m["widgets"] == [{"id": res.json()["widget"], "widget": saved["key"], "params": {}}]
        assert "*Widget: Adder*" in c.get(f"/api/chats/{chat['id']}/markdown").json()["text"]

        # Kept as text in the record, it's a value again wherever a message is read, a backup's
        # too, and put back as it was.
        (raw,) = query(c, "SELECT VALUE widgets FROM message")
        assert isinstance(raw, str)
        chats = state(c).ops.chats
        (kept,) = on_loop(c, chats.everything)["chats"]
        assert kept["messages"][0]["widgets"] == m["widgets"]
        on_loop(c, chats.restore, kept)
        (back,) = c.get(f"/api/chats/{chat['id']}").json()["messages_list"]
        assert back["widgets"] == m["widgets"]

        # The node, given its chat; "this" is only a turn's.
        doc = one_node("chats.show_widget", {"chat": chat["id"], "layout": FORM}, "chat", "string")
        body = c.post("/api/run", json={"workflow": doc}).json()
        assert body["ok"], body
        events = wait_run(c, body["run"])
        assert not [e for e in events if e["type"] == "node_error"]
        assert len(c.get(f"/api/chats/{chat['id']}").json()["messages_list"]) == 2


def test_what_a_chat_s_widget_must_be(tmp_path):
    with client(tmp_path) as c:
        chat = c.post("/api/chats", json={}).json()
        url = f"/api/chats/{chat['id']}/widgets"

        def refused(body: dict) -> str:
            res = c.post(url, json=body)
            assert res.status_code in (400, 404), res.text
            return res.text

        assert "one of them" in refused({})
        assert "one of them" in refused({"widget": "layout:x", "layout": FORM})
        assert "no widget" in refused({"widget": "layout:nothere"})
        assert "isn't a widget" in refused({"layout": {**FORM, "type": "page"}})
        assert "no parameter" in refused({"layout": FORM, "params": {"Size": 2}})
        bad = {**FORM, "components": [{"id": "c1", "type": "text", "parent": "gone"}]}
        assert "isn't there" in refused({"layout": bad})
        nested = {**FORM, "components": [{"id": "n", "type": "widget", "widget": "layout:gone"}]}
        assert "missing" in refused({"layout": nested})
        assert c.get(f"/api/chats/{chat['id']}").json()["messages_list"] == []


def test_a_widget_s_marked_event_answers_the_agent(tmp_path, monkeypatch):
    form = {
        **FORM,
        "outputs": [
            {"id": "o1", "name": "Item", "value": {"kind": "control", "component": "c1"}},
            {"id": "o2", "name": "Count", "type": "integer"},
        ],
        "events": [{"id": "e1", "name": "Send", "component": "c1", "event": "change"}],
    }
    model = Model(
        monkeypatch,
        call("show_widget_in_chat", layout=form),
        say("Fill this in."),
        say("One coffee coming."),
        say("Two teas, then."),
    )
    with client(tmp_path) as c:
        agent = make_agent(c, TOOL)
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        wait_run(c, send(c, chat["id"], "I'd like to order")["run"])
        reply = c.get(f"/api/chats/{chat['id']}").json()["messages_list"][-1]
        (w,) = reply["widgets"]
        url = f"/api/chats/{chat['id']}/messages/{reply['id']}/widgets/{w['id']}/answer"

        # Only an event the widget marks sends.
        res = c.post(url, json={"event": "nope"})
        assert res.status_code == 400 and "no event" in res.text

        controls = {"": {"c1": "Coffee"}}
        body = {"event": "e1", "values": {"o1": "Coffee", "x": 1}, "controls": controls}
        res = c.post(url, json=body)
        assert res.status_code == 200, res.text
        sent = res.json()["message"]
        assert sent["role"] == "user"
        assert sent["content"] == '[Widget: Order, Send]\n{"Item": "Coffee"}'
        assert sent["answer"] == {
            "message": reply["id"],
            "widget": w["id"],
            "event": "e1",
            "controls": controls,
        }
        wait_run(c, res.json()["run"])
        got = c.get(f"/api/chats/{chat['id']}").json()["messages_list"]
        assert got[-1]["content"] == "One coffee coming."
        # Kept as it was sent, and the model is given the values as JSON.
        assert got[-2]["answer"]["controls"] == controls
        assert model.requests[-1]["messages"][-1]["content"] == sent["content"]

        # Sent again, it's a new version of the answer, beside the old one.
        again = {"event": "e1", "values": {"o1": "Tea"}, "controls": {"": {"c1": "Tea"}}}
        res = c.post(url, json={**again, "edit": sent["id"]})
        assert res.status_code == 200, res.text
        wait_run(c, res.json()["run"])
        got = c.get(f"/api/chats/{chat['id']}").json()["messages_list"]
        assert [m["content"] for m in got[-2:]] == [
            '[Widget: Order, Send]\n{"Item": "Tea"}',
            "Two teas, then.",
        ]
        assert len(got[-2]["versions"]) == 2


def test_keep_as_widget_makes_an_agent_s_widget_a_layout_of_the_user_s(tmp_path):
    with client(tmp_path) as c:
        chat = c.post("/api/chats", json={}).json()
        got = c.post(f"/api/chats/{chat['id']}/widgets", json={"layout": FORM}).json()
        url = f"/api/chats/{chat['id']}/messages/{got['message']}/widgets/{got['widget']}/keep"
        res = c.post(url)
        assert res.status_code == 200, res.text
        made = res.json()
        assert made["name"] == "Order" and made["key"].startswith("layout:")
        assert c.get(f"/api/layouts/{made['id']}").json()["components"][0]["id"] == "c1"

        # The message names it, beside its own copy, which it still shows.
        (m,) = c.get(f"/api/chats/{chat['id']}").json()["messages_list"]
        (w,) = m["widgets"]
        assert w["kept"] == made["key"] and w["layout"]["name"] == "Order"
        c.patch(f"/api/layouts/{made['id']}", json={"name": "Changed"})
        (m,) = c.get(f"/api/chats/{chat['id']}").json()["messages_list"]
        assert m["widgets"][0]["layout"]["name"] == "Order"

        # Kept already, it's given again, made by nothing (no undo step); once deleted, kept
        # anew.
        assert made["made"] is True
        given = c.post(url).json()
        assert given["id"] == made["id"] and given["made"] is False
        c.delete(f"/api/layouts/{made['id']}")
        again = c.post(url).json()
        assert again["id"] != made["id"]

        # A saved widget is one already.
        saved = make_widget(c)
        got = c.post(f"/api/chats/{chat['id']}/widgets", json={"widget": saved["key"]}).json()
        url = f"/api/chats/{chat['id']}/messages/{got['message']}/widgets/{got['widget']}/keep"
        res = c.post(url)
        assert res.status_code == 400 and "saved widget already" in res.text

        # The node, given its message and widget.
        args = {"chat": chat["id"], "message": m["id"], "widget": w["id"]}
        doc = one_node("chats.keep_widget", args, "layout", "string")
        body = c.post("/api/run", json={"workflow": doc}).json()
        assert body["ok"], body
        events = wait_run(c, body["run"])
        assert not [e for e in events if e["type"] == "node_error"]
        (m,) = c.get(f"/api/chats/{chat['id']}").json()["messages_list"][:1]
        assert m["widgets"][0]["kept"] == again["key"]


def test_the_widgets_skill_teaches_layouts_that_show_and_lends_the_tool(tmp_path, monkeypatch):
    """The shipped Widgets skill (docs/ai/skills/features.md#the-widgets-skill): its examples are
    layouts Show Widget in Chat takes, loading it lends that tool, and JIG's Assistant has it."""
    import json
    import re
    from pathlib import Path

    from jig import sharing

    real = Path(sharing.__file__).parents[1] / "defaults"
    monkeypatch.setattr(sharing, "DEFAULTS_DIR", real)
    text = (real / "skills" / "widgets" / "SKILL.md").read_text(encoding="utf-8")
    examples = [
        json.loads(block)
        for block in re.findall(r"```json\n(.*?)```", text, re.S)
        if '"components"' in block
    ]
    form = next(e for e in examples if e["events"])
    model = Model(
        monkeypatch,
        call("load_skill", name="Widgets"),
        call("show_widget_in_chat", layout=form),
        say("What would you like?"),
    )
    with client(tmp_path) as c:
        skill = c.get("/api/skills/widgets").json()
        assert skill["tools"] == [{"kind": "node", "ref": "chats.show_widget"}]
        assistant = c.get("/api/agents/assistant").json()
        assert {"kind": "skill", "ref": "skill:widgets"} in [
            {k: s[k] for k in ("kind", "ref")} for s in assistant["values"]["agent_skills"]
        ]
        chat = c.post("/api/chats", json={}).json()
        assert len(examples) >= 2
        for e in examples:
            res = c.post(f"/api/chats/{chat['id']}/widgets", json={"layout": e})
            assert res.status_code == 200, (e["name"], res.text)

        agent = make_agent(c, [], agent_skills=[{"kind": "skill", "ref": "skill:widgets"}])
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        run = send(c, chat["id"], "Order me a drink")["run"]
        wait_run(c, run)
        (w,) = replied(c, chat["id"], run)["messages_list"][-1]["widgets"]
        assert w["layout"]["name"] == "Order"
    assert model.tools(0) == ["load_skill"]
    assert "show_widget_in_chat" in model.tools(1)
