"""Chats embedded for search by meaning: each turn as it's saved, chats from before and another
model's chunks while nothing runs, and the chunks gone with their messages
(docs/ai/context.md#search-by-meaning)."""

from __future__ import annotations

import json
import time

import httpx2 as httpx
from helpers import state
from test_agents import Model, client, make_agent, replied, reply_of, say, send, wait_run
from test_branches import on_loop, query

from jig.database import plain
from jig.providers import ollama


def embedder(model: Model, monkeypatch) -> list[str]:
    """Ollama's embedding models beside the scripted chat model: `embedder` gives three
    dimensions and `other` four. Returns the texts embedded."""
    embedded: list[str] = []

    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.path != "/api/embed":
            return model.handle(request)
        body = json.loads(request.content)
        embedded.append(body["input"])
        n = 4 if body["model"] == "other" else 3
        vector = [float(len(body["input"])), *([1.0] * (n - 1))]
        return httpx.Response(200, json={"embeddings": [vector], "prompt_eval_count": 1})

    monkeypatch.setattr(ollama, "TRANSPORT", httpx.MockTransport(handle))
    return embedded


def chunks(c, **where) -> list[dict]:
    cond = " AND ".join(f"{k} = ${k}" for k in where) or "true"
    return query(c, f"SELECT * FROM message_chunk WHERE {cond} ORDER BY message, n", **where)


def until(check, timeout: float = 5.0):
    end = time.time() + timeout
    while not (got := check()) and time.time() < end:
        time.sleep(0.02)
    return got


def default_embedding(c, model: str) -> None:
    assert c.put("/api/models/defaults/embedding", json={"model": model}).status_code == 200


def test_a_turn_is_embedded_as_its_saved(tmp_path, monkeypatch):
    model = Model(monkeypatch, say("A reply."), say("Not kept."))
    embedded = embedder(model, monkeypatch)
    with client(tmp_path) as c:
        default_embedding(c, "ollama:embedder")
        agent = make_agent(c)
        cid = c.post("/api/chats", json={"agent": agent["key"]}).json()["id"]
        wait_run(c, send(c, cid, "A question?")["run"])
        user, reply = reply_of(c, cid, 2)["messages_list"]
        until(lambda: len(chunks(c)) == 2)
        got = chunks(c)
        # A chunk each, with its text, vector, model and chat, and an edge to its message.
        assert sorted(g["text"] for g in got) == ["A question?", "A reply."]
        one = next(g for g in got if g["text"] == "A question?")
        assert one["v3"] == [11.0, 1.0, 1.0] and one["model"] == "ollama:embedder"
        assert (
            plain(one["chat"]) == f"chat:{cid}" and plain(one["message"]) == f"message:{user['id']}"
        )
        edge = query(c, "SELECT VALUE ->chunk_of->message FROM $k", k=one["id"])
        assert [plain(m) for m in edge[0]] == [f"message:{user['id']}"]
        said = query(c, "SELECT VALUE embedded FROM message WHERE id = $m", m=one["message"])
        assert said == ["ollama:embedder"] and reply["role"] == "assistant"

        # A temporary chat's turn isn't embedded.
        temp = c.post("/api/chats", json={"agent": agent["key"], "temporary": True}).json()
        wait_run(c, send(c, temp["id"], "Off the record")["run"])
        reply_of(c, temp["id"], 2)
        on_loop(c, state(c).ops._embed_some)
        assert "Off the record" not in embedded and not chunks(c, chat=f"chat:{temp['id']}")

        # Deleting the chat deletes its chunks.
        c.delete(f"/api/chats/{cid}")
        assert chunks(c) == []


def test_chats_from_before_and_another_models_are_embedded_while_idle(tmp_path, monkeypatch):
    model = Model(monkeypatch)
    embedded = embedder(model, monkeypatch)
    with client(tmp_path) as c:
        ops = state(c).ops
        # JIG's own embedding model isn't downloaded for this: nothing is embedded without it.
        chat = on_loop(c, ops.chats.create, "agent")
        long = "A sentence of words. " * 300
        said = [
            {"role": "user", "content": long},
            {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": "t"}}]},
            {"role": "tool", "content": "What a tool said", "tool_name": "t"},
            {"role": "assistant", "content": "Done."},
        ]
        on_loop(c, ops.chats.append, chat["id"], said)
        assert on_loop(c, ops._embed_some) == 0 and embedded == []
        assert ops.runtime.model("nomic-embed-text") is None

        # With a model, the chat is embedded a few messages at a time: a long one in chunks,
        # tool traffic left out, a message with nothing said marked without any.
        default_embedding(c, "ollama:embedder")
        while on_loop(c, ops._embed_some):
            pass
        got = chunks(c)
        assert len(got) > 3 and "What a tool said" not in embedded
        assert {g["text"] for g in got} >= {"Done."}
        assert all(len(g["text"]) <= 512 * 4 for g in got)
        marked = query(c, "SELECT seq, embedded FROM message ORDER BY seq")
        e = "ollama:embedder"
        assert [m.get("embedded") for m in marked] == [e, e, None, e]

        # Another default: each message's chunks are made again with it, in place of the old.
        default_embedding(c, "ollama:other")
        while on_loop(c, ops._embed_some):
            pass
        again = chunks(c)
        assert len(again) == len(got) and {g["model"] for g in again} == {"ollama:other"}
        assert all("v4" in g and "v3" not in g for g in again)


def test_a_branch_swept_takes_its_chunks(tmp_path, monkeypatch):
    model = Model(monkeypatch, say("First."), say("Second."))
    embedder(model, monkeypatch)
    with client(tmp_path) as c:
        default_embedding(c, "ollama:embedder")
        agent = make_agent(c)
        cid = c.post("/api/chats", json={"agent": agent["key"]}).json()["id"]
        wait_run(c, send(c, cid, "Hello")["run"])
        until(lambda: len(chunks(c)) == 2)
        wait_run(c, c.post(f"/api/chats/{cid}/regenerate").json()["run"])
        until(lambda: len(chunks(c)) == 3)
        # The first reply's branch, no longer shown, is swept with its chunk.
        query(c, "UPDATE branch SET left = time::now() - 40d WHERE left != NONE")
        assert on_loop(c, state(c).ops.clear_old_branches) == 1
        assert sorted(g["text"] for g in chunks(c)) == ["Hello", "Second."]


def test_messages_saved_without_a_turn_are_embedded_soon(tmp_path, monkeypatch):
    model = Model(monkeypatch, say("Done."))
    embedder(model, monkeypatch)
    with client(tmp_path) as c:
        default_embedding(c, "ollama:embedder")
        agent = make_agent(c)
        cid = c.post("/api/chats", json={"agent": agent["key"]}).json()["id"]

        def texts() -> list[str]:
            return sorted(g["text"] for g in chunks(c))

        # A workflow's note, then the scan finding nothing else: everything is embedded.
        c.post(f"/api/chats/{cid}/messages", json={"role": "assistant", "content": "A note"})
        assert until(lambda: texts() == ["A note"])
        assert until(lambda: state(c).ops._embedded_all == "ollama:embedder")

        # A task's run, its question and reply posted in a chat of their own.
        task = c.post("/api/tasks", json={"title": "Water", "assignee": agent["key"]}).json()
        ran = c.post(f"/api/tasks/{task['id']}/run").json()["run"]
        wait_run(c, ran)
        posted = next(x for x in c.get("/api/chats").json()["chats"] if x["id"] != cid)
        replied(c, posted["id"], ran)
        assert until(lambda: "Done." in texts())

        # A chat restored from a backup.
        c.post("/api/backup", json={"path": "backup.jig"})
        c.delete(f"/api/chats/{cid}")
        assert "A note" not in texts()
        c.post(
            "/api/import",
            json={"allow_untrusted": True, "path": "backup.jig", "conflict": "replace"},
        )
        assert until(lambda: "A note" in texts())


def test_a_failure_thats_a_bug_is_said_once_and_embedding_goes_on(tmp_path, monkeypatch):
    model = Model(monkeypatch, say("A reply."))
    embedder(model, monkeypatch)
    with client(tmp_path) as c:
        default_embedding(c, "ollama:embedder")
        ops = state(c).ops
        broken = [True]
        embed = ops.embed

        async def flaky(*args, **kwargs):
            if broken[0]:
                raise KeyError("dims")
            return await embed(*args, **kwargs)

        monkeypatch.setattr(ops, "embed", flaky)
        agent = make_agent(c)
        cid = c.post("/api/chats", json={"agent": agent["key"]}).json()["id"]
        wait_run(c, send(c, cid, "A question?")["run"])
        assert until(lambda: ops._embed_failed == "KeyError: 'dims'")
        # Said with its type, and the embedder carries on: the next turn's are embedded, and
        # the first's are found by looking through every message.
        broken[0] = False
        wait_run(c, send(c, cid, "Again?")["run"])
        assert until(lambda: len(chunks(c)) == 4)


def test_a_turn_is_embedded_by_its_ids_without_looking_through_the_rest(tmp_path, monkeypatch):
    model = Model(monkeypatch, say("First."), say("Second."), say("Off the record."))
    embedded = embedder(model, monkeypatch)
    with client(tmp_path) as c:
        default_embedding(c, "ollama:embedder")
        ops = state(c).ops
        # Nothing to embed yet: looking through every message finds none.
        assert on_loop(c, ops._embed_some) == 0 and ops._embedded_all == "ollama:embedder"
        looked: list[list[str] | None] = []
        unembedded = ops.chats.unembedded

        async def spied(model, limit, ids=None):
            looked.append(ids)
            return await unembedded(model, limit, ids)

        monkeypatch.setattr(ops.chats, "unembedded", spied)
        agent = make_agent(c)
        cid = c.post("/api/chats", json={"agent": agent["key"]}).json()["id"]
        wait_run(c, send(c, cid, "Hello")["run"])
        assert until(lambda: len(chunks(c)) == 2)
        wait_run(c, send(c, cid, "Again")["run"])
        assert until(lambda: len(chunks(c)) == 4)
        # Each turn's messages are read by their ids, and nothing else is looked through.
        assert looked and None not in looked and ops._embedded_all == "ollama:embedder"

        # One named again, already embedded, isn't embedded again.
        user = reply_of(c, cid, 4)["messages_list"][0]
        before = len(embedded)
        ops.embed_soon([user["id"]])
        on_loop(c, ops._embed_some)
        assert len(embedded) == before

        # A temporary chat's turn is left out; kept, it's found by looking through the rest.
        temp = c.post("/api/chats", json={"agent": agent["key"], "temporary": True}).json()
        wait_run(c, send(c, temp["id"], "Off the record")["run"])
        reply_of(c, temp["id"], 2)
        on_loop(c, ops._embed_some)
        assert "Off the record" not in embedded and None not in looked
        c.patch(f"/api/chats/{temp['id']}", json={"temporary": False})
        assert until(lambda: len(chunks(c)) == 6)
        assert "Off the record" in embedded and None in looked


def test_chunks_are_kept_in_one_call_and_not_for_a_message_gone(tmp_path, monkeypatch):
    with client(tmp_path) as c:
        store = state(c).ops.chats
        query(c, "CREATE chat:kept SET temporary = false; CREATE message:said SET chat = chat:kept")
        calls: list[str] = []
        run = store._run

        async def counted(text, variables=None):
            calls.append(text)
            return await run(text, variables)

        monkeypatch.setattr(store, "_run", counted)
        two = [("One", [1.0, 0.0, 0.0]), ("Two", [0.0, 1.0, 0.0])]
        assert on_loop(c, store.keep_chunks, "said", "m", two) and len(calls) == 1
        got = chunks(c)
        assert [(g["text"], g["n"], g["v3"], g["model"]) for g in got] == [
            ("One", 0, [1.0, 0.0, 0.0], "m"),
            ("Two", 1, [0.0, 1.0, 0.0], "m"),
        ]
        assert {plain(g["chat"]) for g in got} == {"chat:kept"}
        edges = query(c, "SELECT VALUE <-chunk_of<-message_chunk FROM message:said")
        assert len(edges[0]) == 2

        # Kept again, with another model, in place of the old, their edges gone with them.
        assert on_loop(c, store.keep_chunks, "said", "n", [("Three", [0.0, 0.0, 1.0, 0.0])])
        assert [(g["text"], g["v4"]) for g in chunks(c)] == [("Three", [0.0, 0.0, 1.0, 0.0])]
        edges = query(c, "SELECT VALUE <-chunk_of<-message_chunk FROM message:said")
        assert len(edges[0]) == 1
        assert query(c, "SELECT VALUE embedded FROM message:said") == ["n"]

        # A message gone meanwhile (its chat deleted) has none kept.
        assert on_loop(c, store.keep_chunks, "gone", "m", two) is False
        assert len(chunks(c)) == 1
