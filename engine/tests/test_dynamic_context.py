"""Dynamic Context, the second default behaviour: Compact History, then what Search Chat History
finds for the message that the history doesn't have, sent after the summary
(docs/ai/context.md#two-default-behaviours)."""

from __future__ import annotations

from pathlib import Path

from helpers import state
from test_agents import Model, client, say
from test_branches import on_loop
from test_chat_chunks import chunks, default_embedding, until
from test_chat_search import search, texts, topical
from test_compaction import LONG, turn
from test_resources import one_node, run_outputs

from jig import sharing
from jig.database import plain
from jig.nodes.ai.messages import SUMMARY


def test_split_history_after_the_last_summary(tmp_path, monkeypatch):
    with client(tmp_path) as c:
        summary = {"role": "user", "content": "gist", "summary": {"covers": []}}
        history = [
            {"role": "user", "content": "1"},
            summary,
            {"role": "user", "content": "2"},
            {"role": "assistant", "content": "B"},
        ]
        doc = one_node(
            "ai.split_history", {"history": history, "split": "after_summary"}, "older", "messages"
        )
        assert [m["content"] for m in run_outputs(c, doc)["o"]] == ["1", "gist"]
        doc = one_node(
            "ai.split_history",
            {"history": history[2:], "split": "after_summary"},
            "recent",
            "messages",
        )
        assert [m["content"] for m in run_outputs(c, doc)["o"]] == ["2", "B"]


def test_leave_out_isnt_found_or_brought_along(tmp_path, monkeypatch):
    topical(Model(monkeypatch), monkeypatch)
    with client(tmp_path) as c:
        ops = state(c).ops
        chat = on_loop(c, ops.chats.create, "pets")
        said = [
            {"role": "user", "content": "A cat"},
            {"role": "assistant", "content": "It purrs"},
            {"role": "user", "content": "Another cat"},
        ]
        on_loop(c, ops.chats.append, chat["id"], said)
        got = search(c, "cat", chat=chat["id"], around=1)
        assert texts(got) == ["It purrs", "Another cat", "A cat"]
        last = got["found"][1]

        def found(**values) -> list[str]:
            values = {"query": "cat", "chat": chat["id"], **values}
            doc = one_node("chats.search", values, "found", "messages")
            return [m["content"] for m in run_outputs(c, doc)["o"]]

        # Left out: not found, nor brought along by the one before it.
        assert found(leave_out=[last]) == ["A cat", "It purrs"]
        assert found(leave_out=[last["id"]]) == ["A cat", "It purrs"]
        # An empty Chat searches nothing, rather than every chat.
        assert found(chat="") == []


def test_dynamic_context_sends_what_the_history_lacks_after_the_summary(tmp_path, monkeypatch):
    monkeypatch.setattr(sharing, "DEFAULTS_DIR", Path(sharing.__file__).parents[1] / "defaults")
    model = Model(monkeypatch, say("A"), say("B"), say("gist"), say("C"))
    topical(model, monkeypatch)
    with client(tmp_path) as c:
        default_embedding(c, "ollama:embedder")
        agent = c.post(
            "/api/agents",
            json={
                "name": "Dynamic",
                "behaviour": "lib:default-dynamic-context:root",
                "values": {"agent_model": "tiny", "agent_context": 4000, "memory": False},
            },
        ).json()
        cid = c.post("/api/chats", json={"agent": agent["key"]}).json()["id"]
        turn(c, cid, "1 cat " + LONG, 2)
        two = turn(c, cid, "2 " + LONG, 4)
        # Under six tenths of the window nothing was compacted, and nothing found: it's all in
        # the history sent. The chat was named after the first reply, as the default's are.
        assert len(model.requests) == 2 and len(model.named) == 1
        assert [m["content"] for m in model.sent(1)] == ["1 cat " + LONG, "A", "2 " + LONG]
        said = {f"message:{m['id']}" for m in two["messages_list"]}
        assert until(lambda: {plain(ch["message"]) for ch in chunks(c)} >= said, 15.0)

        three = turn(c, cid, "Do cats purr?", 7)
        # Compacted: the first turn summarized, then found by meaning and sent after the summary
        # as text; the turn's own message isn't found, nor what the history has.
        sent = [m["content"] for m in model.sent(3)]
        assert sent[0] == f"{SUMMARY}\n\ngist"
        assert (
            sent[1]
            == f"Earlier in this conversation:\n\nUser: 1 cat {LONG.strip()}\n\nAssistant: A"
        )
        assert sent[2:] == ["2 " + LONG, "B", "Do cats purr?"]
        # The chat doesn't keep it: only the summary and what was said.
        kept = [m["content"] for m in three["messages_list"]]
        assert not any(k.startswith("Earlier in this conversation") for k in kept)
        assert kept[-1] == "C"
