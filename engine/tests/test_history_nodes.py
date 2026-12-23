"""The nodes that build and cut histories (docs/ai/context.md#message-nodes)."""

import asyncio

import pytest
from helpers import state
from test_agents import client
from test_resources import one_node, run_outputs

from jig.nodes.ai.messages import (
    SUMMARY,
    HistoryToText,
    JoinMessages,
    SplitHistory,
    SummaryMessage,
)
from jig.providers import memory
from jig.types import can_convert, convert


def msg(role: str, content: str = "x", **more) -> dict:
    return {"role": role, "content": content, **more}


def turn(n: int) -> list[dict]:
    """A user's message, a tool call with its result, and a reply."""
    call = {"function": {"name": "look", "arguments": {"n": n}}}
    return [
        msg("user", f"q{n}", id=f"u{n}"),
        msg("assistant", "", tool_calls=[call], id=f"c{n}"),
        msg("tool", f"r{n}", tool_name="look", id=f"t{n}"),
        msg("assistant", f"a{n}", id=f"a{n}"),
    ]


def test_join_messages_keeps_link_order_and_leaves_out_repeats():
    a, b = turn(1), turn(1)[2:] + turn(2)
    joined = JoinMessages().run([a, None, b, [msg("user", "no id"), msg("user", "no id")]])
    ids = [m.get("id") for m in joined["history"]]
    assert ids == ["u1", "c1", "t1", "a1", "u2", "c2", "t2", "a2", None, None]


def test_split_cuts_only_before_a_users_message():
    h = turn(1) + turn(2) + turn(3)
    split = SplitHistory().run(h, "last_messages", 2)
    # The last two are a tool result and a reply: Recent goes back to their turn's question.
    assert [m["id"] for m in split["recent"]] == ["u3", "c3", "t3", "a3"]
    assert split["older"] + split["recent"] == h and split["summary"] == []
    assert SplitHistory().run(h, "last_messages", 0)["recent"] == []
    assert SplitHistory().run(h, "last_messages", 99)["older"] == []


def test_split_by_tokens_keeps_at_least_keep():
    h = [msg("user", "a" * 400, id="1"), msg("assistant", "b" * 400, id="2")]
    h += [msg("user", "c" * 400, id="3"), msg("assistant", "d" * 400, id="4")]
    assert [m["id"] for m in SplitHistory().run(h, "last_tokens", 150)["recent"]] == ["3", "4"]
    assert [m["id"] for m in SplitHistory().run(h, "last_tokens", 201)["recent"]] == list("1234")


def test_split_at_the_last_summary():
    first = SummaryMessage().run("old", turn(1))["history"]
    second = SummaryMessage().run("newer", [*first, *turn(2)])["history"]
    h = [*first, *turn(2), *second, *turn(3)]
    split = SplitHistory().run(h, "at_summary", 0)
    assert split["recent"] == [*second, *turn(3)]
    assert split["summary"] == second
    assert SplitHistory().run(turn(1), "at_summary", 0)["recent"] == turn(1)


def test_summary_message_covers_the_ids_it_was_given():
    [entry] = SummaryMessage().run(" The gist. ", [*turn(1), msg("user", "unsaved")])["history"]
    assert entry["role"] == "user"
    assert entry["content"] == f"{SUMMARY}\n\nThe gist."
    assert entry["summary"] == {"covers": ["u1", "c1", "t1", "a1"]}


def test_history_to_text():
    h = [*turn(1), msg("user", "see", images=["image:a", "image:b"])]
    assert HistoryToText().run(h, False)["text"] == (
        "User: q1\n\nAssistant: a1\n\nUser: see\n(2 pictures)"
    )
    traffic = HistoryToText().run(turn(1), True)["text"]
    assert 'Assistant: Called look with {"n": 1}' in traffic
    assert "Tool (look): r1" in traffic


def test_pictures_are_counted_in_the_estimate():
    words = memory.prompt_tokens([msg("user", "a" * 40)])
    pictured = memory.prompt_tokens([msg("user", "a" * 40, images=["image:a"])])
    assert (words, pictured - words) == (10, memory.PICTURE_TOKENS)


def test_a_history_converts_to_json_and_back():
    assert can_convert("json", "messages") and can_convert("messages", "json")
    h = turn(1)
    assert convert(convert(h, "messages", "json"), "json", "messages") == h
    assert convert('[{"role": "user", "content": "hi"}]', "json", "messages")[0]["content"] == "hi"
    assert convert({"role": "user", "content": "hi"}, "json", "messages") == [msg("user", "hi")]
    with pytest.raises(TypeError):
        convert([1, 2], "json", "messages")


def test_count_tokens_runs_as_a_node(tmp_path):
    with client(tmp_path) as c:
        doc = one_node("ai.count_tokens", {"system": "s" * 400}, "tokens", "int")
        assert run_outputs(c, doc) == {"o": 100}


def test_count_tokens_counts_skills_as_the_agent_sends_them(tmp_path):
    with client(tmp_path) as c:
        skill = c.post("/api/skills", json={"name": "Tidy", "description": "d" * 400}).json()
        bare = run_outputs(c, one_node("ai.count_tokens", {}, "tokens", "int"))["o"]
        sid = skill["key"].removeprefix("skill:")
        values = {"skills": [{"kind": "skill", "ref": sid}]}
        counted = run_outputs(c, one_node("ai.count_tokens", values, "tokens", "int"))["o"]
        assert counted > bare + 100


def test_ids_and_summaries_are_not_sent(tmp_path):
    with client(tmp_path) as c:
        [summary] = SummaryMessage().run("gist", turn(1))["history"]
        sent = asyncio.run(state(c).ops.with_pictures([summary, *turn(2)]))
    assert all("id" not in m and "summary" not in m for m in sent)
    assert sent[0]["content"].startswith(SUMMARY)


def test_context_window_runs_as_a_node(tmp_path):
    with client(tmp_path) as c:
        doc = one_node("ai.context_window", {"context_length": 2048}, "window", "int")
        assert run_outputs(c, doc) == {"o": 2048}
