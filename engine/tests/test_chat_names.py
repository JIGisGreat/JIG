"""Chats named by their model: the default behaviours' Name Chat (docs/ai/agents/chats.md)."""

from __future__ import annotations

from pathlib import Path

from test_agents import TITLE, Model, client, say, send, wait_run


def test_the_default_behaviour_names_a_chat_after_its_first_reply(tmp_path, monkeypatch):
    from jig import sharing

    monkeypatch.setattr(sharing, "DEFAULTS_DIR", Path(sharing.__file__).parents[1] / "defaults")
    model = Model(monkeypatch, say("Start with the soil."), say("Tomatoes."))
    with client(tmp_path) as c:
        agent = c.post("/api/agents", json={"name": "Gardener", "values": {"agent_model": "tiny"}})
        assert agent.json()["behaviour"] == "lib:default-behaviour:root"
        chat = c.post("/api/chats", json={"agent": agent.json()["key"]}).json()["id"]
        sent = send(c, chat, "Help me plan a vegetable garden")
        # The first message is the title until the reply is in.
        assert c.get(f"/api/chats/{chat}").json()["title"] == "Help me plan a vegetable garden"
        wait_run(c, sent["run"])
        got = c.get(f"/api/chats/{chat}").json()
        assert got["title"] == TITLE
        # JIG's own naming call isn't part of the reply: nothing of it in the turn's sidebar.
        assert "written" not in got["messages_list"][-1]
        assert sent["quiet"] == ["name"]
        # Later turns leave the title alone, the user's own too.
        c.patch(f"/api/chats/{chat}", json={"title": "Garden"})
        wait_run(c, send(c, chat, "What first?")["run"])
        assert c.get(f"/api/chats/{chat}").json()["title"] == "Garden"
    # Asked once, of the agent's model, with the message and the reply's start.
    (asked,) = model.named
    assert asked["model"] == "tiny"
    prompt = asked["messages"][-1]["content"]
    assert "Help me plan a vegetable garden" in prompt and "Start with the soil." in prompt


def test_a_title_is_one_line_of_plain_words(tmp_path, monkeypatch):
    from jig import sharing

    monkeypatch.setattr(sharing, "DEFAULTS_DIR", Path(sharing.__file__).parents[1] / "defaults")
    model = Model(monkeypatch, say("Start with the soil."))
    model.title = "**Vegetable** _garden_ plan\n\nA plan for the `garden`."
    with client(tmp_path) as c:
        agent = c.post("/api/agents", json={"name": "Gardener", "values": {"agent_model": "tiny"}})
        chat = c.post("/api/chats", json={"agent": agent.json()["key"]}).json()["id"]
        wait_run(c, send(c, chat, "# Help me\nplan a **garden**")["run"])
        assert c.get(f"/api/chats/{chat}").json()["title"] == (
            "Vegetable garden plan A plan for the garden"
        )
        # The user's own and a node's are kept so too.
        for given, kept in (
            ("“Garden”", "Garden"),
            ("## Plot\nTwo", "Plot Two"),
            ("[Beds](https://x.test) and snake_case", "Beds and snake_case"),
        ):
            assert c.patch(f"/api/chats/{chat}", json={"title": given}).json()["title"] == kept
        made = c.post("/api/chats", json={"agent": agent.json()["key"], "title": "**New**"})
        assert made.json()["title"] == "New"


def test_a_first_message_s_title_is_plain_words():
    from jig.operations.base import _title

    assert _title("# Help me\nplan a **garden**") == "Help me plan a garden"
    # A list's mark at its start is taken off a title JIG suggests.
    assert _title("2. Plan a garden") == "Plan a garden"


def test_a_suggested_title_loses_its_label_but_a_rename_keeps_its_number(tmp_path, monkeypatch):
    from jig import sharing

    monkeypatch.setattr(sharing, "DEFAULTS_DIR", Path(sharing.__file__).parents[1] / "defaults")
    model = Model(monkeypatch, say("Start with the soil."))
    model.title = "Title: Garden plan"
    with client(tmp_path) as c:
        agent = c.post("/api/agents", json={"name": "Gardener", "values": {"agent_model": "tiny"}})
        chat = c.post("/api/chats", json={"agent": agent.json()["key"]}).json()["id"]
        wait_run(c, send(c, chat, "Help me plan a garden")["run"])
        assert c.get(f"/api/chats/{chat}").json()["title"] == "Garden plan"
        # A person's own title is theirs: a number or a mark at its start is kept.
        for given in ("2. Garden", "- Beds", "> Quoted", "Title: Mine"):
            assert c.patch(f"/api/chats/{chat}", json={"title": given}).json()["title"] == given
        made = c.post("/api/chats", json={"agent": agent.json()["key"], "title": "1. First"})
        assert made.json()["title"] == "1. First"


def test_a_name_chat_inside_another_group_is_quiet_by_its_whole_path():
    # A behaviour that puts Name Chat inside a group of its own still hides what it does.
    from helpers import IN, OUT, group, link, node, sock, workflow

    from jig import default_registry
    from jig.compiler import compile_workflow
    from jig.operations.turn_events import NAME_CHAT, _heard, _quiet

    upper = group(
        [IN, node("u", "text.case", values={"case": "upper"}), OUT],
        [link("in", "t", "u", "string"), link("u", "string", "out", "r")],
        inputs=[sock("t", "string")],
        outputs=[sock("r", "string")],
    )
    wrapper = group(
        [
            IN,
            node("name", "core.group", group=NAME_CHAT),
            node("other", "core.group", group="up"),
            OUT,
        ],
        [
            link("in", "t", "name", "t"),
            link("name", "r", "other", "t"),
            link("other", "r", "out", "r"),
        ],
        inputs=[sock("t", "string")],
        outputs=[sock("r", "string")],
    )
    root = group(
        [
            node("s", "input.string", values={"string": "hi"}),
            node("w", "core.group", group="wrap"),
            OUT,
        ],
        [link("s", "string", "w", "t"), link("w", "r", "out", "r")],
        outputs=[sock("r", "string")],
    )
    groups = {"root": root, "wrap": wrapper, NAME_CHAT: upper, "up": upper}
    plan = compile_workflow(workflow(groups), default_registry())
    assert plan.ok, plan.issues
    assert _quiet(plan) == ["w/name"]
    events = [{"node": "w/name/u"}, {"node": "w/other/u"}, {"node": "w/namesake"}]
    assert _heard(events, _quiet(plan)) == events[1:]
