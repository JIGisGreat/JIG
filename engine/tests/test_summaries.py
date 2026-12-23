"""Summaries kept by a chat: saved from a turn's History, placed in the next, moved with what
they cover, and carried by backups (docs/ai/context.md#summaries)."""

from __future__ import annotations

from helpers import link, node, state
from test_agents import Model, behaviour, client, reply_of, save, say, send, wait_run
from test_branches import on_loop, query, said

from jig.chats import hours_ago

# Compacting by hand: all but the last two messages summarized as "gist".
COMPACT = [
    node("split", "ai.split_history", values={"split": "last_messages", "keep": 2}),
    node("sum", "ai.summary_message", values={"text": "gist"}),
    node("join", "ai.join_messages"),
]
COMPACT_LINKS = [
    link("in", "agent_history", "split", "history"),
    link("split", "older", "sum", "covers"),
    link("sum", "history", "join", "histories"),
    link("split", "recent", "join", "histories"),
    link("join", "history", "agent", "history"),
]


def compacting() -> dict:
    doc = behaviour("compactwf", "Compacting")
    g = doc["groups"]["root"]
    g["nodes"] += COMPACT
    g["links"] = [lk for lk in g["links"] if lk["to"] != ["agent", "history"]] + COMPACT_LINKS
    return doc


def chat_with(c) -> str:
    save(c, compacting())
    res = c.post(
        "/api/agents",
        json={
            "name": "Compactor",
            "behaviour": "lib:compactwf:root",
            "values": {"agent_model": "tiny"},
        },
    )
    assert res.status_code == 200, res.text
    return c.post("/api/chats", json={"agent": res.json()["key"]}).json()["id"]


def summaries(chat: dict) -> list[dict]:
    return [m for m in chat["messages_list"] if "summary" in m]


def test_a_summary_in_a_turns_history_is_kept_placed_and_sent_again(tmp_path, monkeypatch):
    model = Model(monkeypatch, say("A"), say("B"), say("C"), say("D"), say("E"))
    with client(tmp_path) as c:
        cid = chat_with(c)
        wait_run(c, send(c, cid, "one")["run"])
        reply_of(c, cid, 2)
        wait_run(c, send(c, cid, "two")["run"])
        two = reply_of(c, cid, 4)
        # The first turn had nothing older to cover, so it kept no summary.
        assert not summaries(two)
        wait_run(c, send(c, cid, "three")["run"])
        three = reply_of(c, cid, 7)
        # The third's History was "one" and A summarized, "two" and B as they were.
        assert model.sent(2)[0]["content"].endswith("gist")
        one, a = three["messages_list"][:2]
        (kept,) = summaries(three)
        assert kept["role"] == "user" and kept["summary"]["covers"] == [one["id"], a["id"]]
        # Placed after the last message it covers; the messages stay as they were.
        assert said(three)[:3] == ["one", "A", kept["content"]] and three["messages"] == 6
        edges = query(c, "SELECT VALUE <string>out FROM summarizes")
        assert sorted(e.removeprefix("message:") for e in edges) == sorted([one["id"], a["id"]])

        # The next turn's History has it where it was placed, with its id: the behaviour's
        # split leaves the older part out, and its new summary covers the old one.
        wait_run(c, send(c, cid, "four")["run"])
        four = reply_of(c, cid, 10)
        older, newer = summaries(four)
        assert older["id"] == kept["id"]
        assert set(newer["summary"]["covers"]) >= {kept["id"], one["id"]}
        assert [m["content"] for m in model.sent(3)][1:] == ["three", "C", "four"]
        # Regenerating answers the user's last message, not a summary placed after it.
        wait_run(c, c.post(f"/api/chats/{cid}/regenerate").json()["run"])
        assert said(reply_of(c, cid, 10))[-2:] == ["four", "E"]
        # Export as Markdown leaves them out.
        md = c.get(f"/api/chats/{cid}/markdown").json()["text"]
        assert "four" in md and "gist" not in md


def test_a_summary_moves_with_what_it_covers_and_goes_with_its_branch(tmp_path, monkeypatch):
    Model(monkeypatch, say("A"), say("B"), say("C"))
    with client(tmp_path, {"JIG_KEEP_BRANCHES": "30"}) as c:
        cid = chat_with(c)
        chats = state(c).ops.chats
        wait_run(c, send(c, cid, "one")["run"])
        first = reply_of(c, cid, 2)
        one, a = first["messages_list"]
        kept = on_loop(c, chats.summarize, cid, "gist", [one["id"], a["id"]])
        assert kept["seq"] == 2 and said(c.get(f"/api/chats/{cid}").json())[-1] == "gist"
        # Covering nothing of this chat's, it has no place.
        assert on_loop(c, chats.summarize, cid, "nothing", ["nope"]) is None

        # Editing "one" leaves it with A, on the old branch: the edit doesn't see it.
        wait_run(c, send(c, cid, "edited", edit=one["id"])["run"])
        edited = reply_of(c, cid, 2)
        assert said(edited) == ["edited", "B"]
        c.patch(f"/api/chats/{cid}", json={"branch": edited["messages_list"][0]["versions"][0]})
        assert said(c.get(f"/api/chats/{cid}").json()) == ["one", "A", "gist"]

        # Regenerating A's next reply keeps it: it covers what both versions follow.
        wait_run(c, send(c, cid, "two")["run"])
        reply_of(c, cid, 5)
        wait_run(c, c.post(f"/api/chats/{cid}/regenerate").json()["run"])
        again = reply_of(c, cid, 5)
        assert said(again)[:3] == ["one", "A", "gist"]

        # Its branch cleared, it goes too, with its edges.
        c.patch(f"/api/chats/{cid}", json={"branch": edited["branch"]})
        query(c, "UPDATE branch SET left = time::now() - 40d WHERE left != NONE")
        on_loop(c, chats.clear_left, hours_ago(24))
        assert query(c, "SELECT * FROM summary") == []
        assert query(c, "SELECT * FROM summarizes") == []


def test_backups_carry_summaries_and_deleting_a_chat_deletes_them(tmp_path, monkeypatch):
    Model(monkeypatch, say("A"))
    with client(tmp_path) as c:
        cid = chat_with(c)
        chats = state(c).ops.chats
        wait_run(c, send(c, cid, "one")["run"])
        one, a = reply_of(c, cid, 2)["messages_list"]
        first = on_loop(c, chats.summarize, cid, "gist", [one["id"]])
        on_loop(c, chats.summarize, cid, "more", [first["id"], a["id"]])
        (chat,) = on_loop(c, chats.everything)["chats"]
        assert [s["content"] for s in chat["summaries"]] == ["gist", "more"]

        on_loop(c, chats.restore, chat)
        back = c.get(f"/api/chats/{cid}").json()
        assert said(back) == ["one", "gist", "A", "more"]
        one, gist, a, more = back["messages_list"]
        assert gist["summary"]["covers"] == [one["id"]]
        assert more["summary"]["covers"] == [gist["id"], a["id"]]
        assert len(query(c, "SELECT * FROM summarizes")) == 3

        c.delete(f"/api/chats/{cid}")
        assert query(c, "SELECT * FROM summary") == []
