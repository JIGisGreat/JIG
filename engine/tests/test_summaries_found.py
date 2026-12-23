"""Summaries embedded and found as messages are: a turn's as it's kept, those from before while
nothing runs, by words or meaning, on the conversation shown, and their chunks gone with their
branch (docs/ai/context.md#search-by-meaning)."""

from __future__ import annotations

from helpers import state
from test_agents import Model, client, reply_of, say, send, wait_run
from test_branches import on_loop, query
from test_chat_chunks import chunks, default_embedding, until
from test_chat_search import SAID, search, texts, topical
from test_summaries import chat_with, summaries

from jig.chats import hours_ago
from jig.database import plain

GIST = "Earlier they talked about cats and how they purr."


def test_a_summary_kept_by_a_turn_is_embedded(tmp_path, monkeypatch):
    model = Model(monkeypatch, say("A"), say("B"), say("C"))
    topical(model, monkeypatch)
    with client(tmp_path) as c:
        default_embedding(c, "ollama:embedder")
        cid = chat_with(c)
        store, named = state(c).ops.chats, []
        unembedded = store.unembedded

        async def counted(model, limit, ids=None):
            named.extend(ids or [])
            return await unembedded(model, limit, ids)

        monkeypatch.setattr(store, "unembedded", counted)
        for n, text in ((2, "one"), (4, "two"), (7, "three")):
            wait_run(c, send(c, cid, text)["run"])
            got = reply_of(c, cid, n)
        (kept,) = summaries(got)
        # Embedded with the turn's messages: a chunk with an edge to the summary, marked.
        found = until(lambda: [g for g in chunks(c) if plain(g["message"]).startswith("summary")])
        assert [plain(g["message"]) for g in found] == [f"summary:{kept['id']}"]
        assert found[0]["text"] == kept["content"] and kept["content"].endswith("gist")
        assert plain(found[0]["chat"]) == f"chat:{cid}"
        edge = query(c, "SELECT VALUE ->chunk_of->summary FROM $k", k=found[0]["id"])
        assert [plain(s) for s in edge[0]] == [f"summary:{kept['id']}"]
        marked = query(c, "SELECT VALUE embedded FROM summary")
        assert marked == ["ollama:embedder"] and f"summary:{kept['id']}" in named


def test_summaries_are_found_by_meaning_and_words_on_the_conversation_shown(tmp_path, monkeypatch):
    topical(Model(monkeypatch), monkeypatch)
    with client(tmp_path) as c:
        ops = state(c).ops
        default_embedding(c, "ollama:embedder")
        chat = on_loop(c, ops.chats.create, "pets")
        cid = chat["id"]
        saved = on_loop(c, ops.chats.append, cid, SAID)
        covers = [m["id"] for m in saved[:4]]
        kept = on_loop(c, ops.chats.summarize, cid, GIST, covers)
        # One from before (kept without a turn) is embedded while nothing runs.
        while on_loop(c, ops._embed_some):
            pass
        assert query(c, "SELECT VALUE embedded FROM summary") == ["ollama:embedder"]

        # By meaning: as the conversation shows it, a user's message saying it's a summary,
        # with its chat and distance, and none around it.
        got = search(c, "purring", by="meaning", chat=cid, limit=5, around=1)
        (s,) = [m for m in got["found"] if "summary" in m]
        assert s["id"] == kept["id"] and s["content"] == GIST and s["role"] == "user"
        assert s["summary"] == {"covers": covers} and s["chat"] == cid
        assert s["distance"] < 0.01 and s["seq"] == kept["seq"]
        assert [ch["id"] for ch in got["chats"]] == [cid]
        # By words, newest first among messages and summaries.
        got = search(c, "purr", chat=cid, around=0)
        assert texts(got) == [GIST, "They're young felines that purr."]
        assert search(c, "cats talked", around=1)["found"] == [
            {k: v for k, v in s.items() if k != "distance"} | {"distance": None}
        ]

        # Leave Out leaves it out by its id, as the history a model is sent carries it.
        got = on_loop(
            c, ops.search_chat_history, "purr", "both", cid, "", 5, 0, 0.0, True, [kept["id"]]
        )
        assert GIST not in [m["content"] for m in got["found"]]

        # On a branch no longer shown it isn't found, and swept, its chunks go with it.
        query(c, "UPDATE branch SET left = time::now() - 40d")
        assert search(c, "purring", by="meaning", around=0)["found"] == []
        assert search(c, "purr", around=0)["found"] == []
        on_loop(c, ops.chats.clear_left, hours_ago(24))
        assert query(c, "SELECT * FROM summary") == [] and chunks(c) == []
        assert query(c, "SELECT * FROM chunk_of") == []
