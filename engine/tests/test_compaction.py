"""Compaction: the Default Behaviour's Compact History, summarizing the older part of a history
once it nears the window, its summary kept by the chat (docs/ai/context.md#compaction)."""

from __future__ import annotations

from pathlib import Path

from test_agents import Model, client, reply_of, say, send, wait_run

from jig import sharing
from jig.nodes.ai.messages import SUMMARY

# About 1,500 tokens each, at four characters a token: two and a little are past three quarters
# of a 4,000-token window, and one is past a quarter, so Keep holds the last user's message.
LONG = "word " * 1200


def chatting(c, context: int) -> str:
    agent = c.post(
        "/api/agents",
        json={"name": "Long", "values": {"agent_model": "tiny", "agent_context": context}},
    ).json()
    return c.post("/api/chats", json={"agent": agent["key"]}).json()["id"]


def turn(c, cid: str, text: str, count: int) -> dict:
    wait_run(c, send(c, cid, text)["run"])
    return reply_of(c, cid, count)


def summaries(chat: dict) -> list[dict]:
    return [m for m in chat["messages_list"] if "summary" in m]


def test_the_default_behaviour_compacts_past_the_threshold(tmp_path, monkeypatch):
    monkeypatch.setattr(sharing, "DEFAULTS_DIR", Path(sharing.__file__).parents[1] / "defaults")
    model = Model(monkeypatch, say("A"), say("B"), say("gist"), say("C"), say("gist 2"), say("D"))
    with client(tmp_path) as c:
        cid = chatting(c, 4000)
        turn(c, cid, "1 " + LONG, 2)
        two = turn(c, cid, "2 " + LONG, 4)
        # Under three quarters of the window, nothing was summarized.
        assert len(model.requests) == 2 and not summaries(two)

        three = turn(c, cid, "3 " + LONG, 7)
        # The model summarized what's older than the last quarter, with the Summarize
        # Conversation prompt, the history as text...
        asked = model.sent(2)
        assert asked[0]["role"] == "system" and "summarize the earlier part" in asked[0]["content"]
        text = asked[1]["content"]
        assert text.startswith("User: 1 word") and "Assistant: A" in text
        # ...and the agent was sent the summary in its place.
        sent = [m["content"] for m in model.sent(3)]
        assert sent[0] == f"{SUMMARY}\n\ngist" and sent[2:] == ["B", "3 " + LONG]
        # The chat keeps it after what it covers, and all the messages.
        one, a = three["messages_list"][:2]
        (kept,) = summaries(three)
        assert kept["summary"]["covers"] == [one["id"], a["id"]]
        assert [m["content"] for m in three["messages_list"]][1:3] == ["A", kept["content"]]

        # From the last summary on is all that's counted: past the threshold again, the next
        # summary covers the last and what followed it.
        four = turn(c, cid, "4 " + LONG, 10)
        assert model.sent(4)[1]["content"].startswith(f"Summary: {SUMMARY}")
        older, newer = summaries(four)
        assert older["id"] == kept["id"]
        two_id = four["messages_list"][3]["id"]
        assert newer["summary"]["covers"][:2] == [kept["id"], two_id]
        sent = [m["content"] for m in model.sent(5)]
        assert sent == [f"{SUMMARY}\n\ngist 2", "3 " + LONG, "C", "4 " + LONG]


def test_an_unknown_window_never_compacts(tmp_path, monkeypatch):
    monkeypatch.setattr(sharing, "DEFAULTS_DIR", Path(sharing.__file__).parents[1] / "defaults")
    model = Model(monkeypatch, say("A"), say("B"), say("C"))
    with client(tmp_path) as c:
        # At 0, with a model whose window nothing can tell, the history goes on as it is.
        cid = chatting(c, 0)
        for i, count in ((1, 2), (2, 4), (3, 6)):
            chat = turn(c, cid, f"{i} " + LONG, count)
        assert len(model.requests) == 3 and not summaries(chat)
        assert len(model.sent(2)) == 5
