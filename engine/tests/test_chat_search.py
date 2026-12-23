"""Search Chat History: messages found by words, meaning or both, in a chat, an agent's or all,
with their neighbours, on the conversations shown (docs/ai/context.md#search-by-meaning)."""

from __future__ import annotations

import json

import httpx2 as httpx
from helpers import state
from test_agents import Model, call, client, make_agent, reply_of, say, send, wait_run
from test_branches import on_loop
from test_chat_chunks import chunks, default_embedding, until
from test_resources import one_node, run_outputs

from jig.providers import ollama

# What each topic's words are; a text's vector points at the topics it's about.
TOPICS = (("cat", "feline", "purr"), ("engine", "motor", "fuel", "car"))


def topical(model: Model, monkeypatch) -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.path != "/api/embed":
            return model.handle(request)
        text = json.loads(request.content)["input"].lower()
        vector = [float(any(w in text for w in words)) for words in TOPICS] + [0.1]
        return httpx.Response(200, json={"embeddings": [vector], "prompt_eval_count": 1})

    monkeypatch.setattr(ollama, "TRANSPORT", httpx.MockTransport(handle))


def search(c, query: str, **params) -> dict:
    r = c.get("/api/chats/search", params={"query": query, **params})
    assert r.status_code == 200, r.text
    return r.json()


def texts(found: dict) -> list[str]:
    return [m["content"] for m in found["found"]]


SAID = [
    {"role": "user", "content": "Tell me about kittens"},
    {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": "look"}}]},
    {"role": "tool", "content": "kittens: young cats", "tool_name": "look"},
    {"role": "assistant", "content": "They're young felines that purr."},
    {"role": "user", "content": "And how does a motor work?"},
    {"role": "assistant", "content": "It burns fuel to turn a shaft."},
]


def test_found_by_words_meaning_or_both_with_neighbours(tmp_path, monkeypatch):
    topical(Model(monkeypatch), monkeypatch)
    with client(tmp_path) as c:
        ops = state(c).ops
        default_embedding(c, "ollama:embedder")
        one = on_loop(c, ops.chats.create, "pets")
        on_loop(c, ops.chats.append, one["id"], SAID)
        two = on_loop(c, ops.chats.create, "garage")
        on_loop(c, ops.chats.append, two["id"], [{"role": "user", "content": "My car's engine"}])
        temp = on_loop(c, ops.chats.create, "pets", "", True)
        on_loop(c, ops.chats.append, temp["id"], [{"role": "user", "content": "A cat, quietly"}])
        while on_loop(c, ops._embed_some):
            pass

        # By words: every word in a message said, tool traffic not searched.
        got = search(c, "KITTENS", limit=5, around=0)
        assert texts(got) == ["Tell me about kittens"] and got["found"][0]["distance"] is None
        assert [ch["id"] for ch in got["chats"]] == [one["id"]]
        assert texts(search(c, "motor work", around=0)) == ["And how does a motor work?"]
        assert search(c, "kittens motor")["found"] == []

        # By meaning: about the same thing in other words, nearest first, each with its chat
        # and distance; the temporary chat isn't searched.
        got = search(c, "a car with no fuel", by="meaning", limit=3, around=0)
        assert sorted(texts(got)) == [
            "And how does a motor work?",
            "It burns fuel to turn a shaft.",
            "My car's engine",
        ]
        assert all(m["distance"] < 0.01 for m in got["found"])
        assert {ch["id"] for ch in got["chats"]} == {one["id"], two["id"]}
        assert {m["chat"] for m in got["found"]} == {one["id"], two["id"]}
        near = search(c, "purring", by="meaning", limit=1, around=0)["found"]
        assert [m["content"] for m in near] == ["They're young felines that purr."]
        # Within keeps only those near enough.
        got = search(c, "purring", by="meaning", within=0.5, limit=10, around=0)
        assert texts(got) == ["They're young felines that purr."]

        # Around brings what each one answered and what followed, past tool traffic.
        got = search(c, "purring", by="meaning", limit=1, around=1)
        assert texts(got) == [
            "Tell me about kittens",
            "They're young felines that purr.",
            "And how does a motor work?",
        ]
        assert [("distance" in m) for m in got["found"]] == [False, True, False]

        # Both: found both ways first, then the rest of each.
        got = search(c, "motor", by="both", limit=3, around=0)
        assert texts(got)[0] == "And how does a motor work?"
        assert got["found"][0]["distance"] < 0.01 and len(got["found"]) == 3

        # One chat, or one agent's.
        assert texts(search(c, "engine", by="meaning", chat=two["id"], around=0)) == [
            "My car's engine"
        ]
        got = search(c, "engine", by="meaning", agent="pets", limit=10, around=0)
        assert {m["chat"] for m in got["found"]} == {one["id"]}
        # A temporary chat is searched when it's the one asked for.
        assert texts(search(c, "cat", chat=temp["id"], around=0)) == ["A cat, quietly"]

        assert c.get("/api/chats/search", params={"query": "x", "by": "smell"}).status_code == 400
        assert search(c, "  ")["found"] == []


def test_an_earlier_version_isnt_found(tmp_path, monkeypatch):
    model = Model(monkeypatch, say("Kittens purr."), say("Engines hum."))
    topical(model, monkeypatch)
    with client(tmp_path) as c:
        default_embedding(c, "ollama:embedder")
        agent = make_agent(c)
        cid = c.post("/api/chats", json={"agent": agent["key"]}).json()["id"]
        wait_run(c, send(c, cid, "Say something")["run"])
        until(lambda: len(chunks(c)) == 2)
        wait_run(c, c.post(f"/api/chats/{cid}/regenerate").json()["run"])
        reply_of(c, cid, 2)
        until(lambda: len(chunks(c)) == 3)
        # The first reply is kept as a version but not shown, so it isn't found either way.
        assert search(c, "kittens", around=0)["found"] == []
        assert "Kittens purr." not in texts(search(c, "a cat", by="meaning", around=0))
        got = search(c, "engines", around=1)
        assert texts(got) == ["Say something", "Engines hum."]


def test_an_agent_searches_this_chat_with_the_node(tmp_path, monkeypatch):
    model = Model(
        monkeypatch,
        say("Cats purr."),
        call("search_chat_history", query="purr", by="words"),
        say("Found it."),
    )
    topical(model, monkeypatch)
    with client(tmp_path) as c:
        tools = [{"kind": "node", "ref": "chats.search", "approval": "never"}]
        agent = make_agent(c, tools)
        cid = c.post("/api/chats", json={"agent": agent["key"]}).json()["id"]
        other = c.post("/api/chats", json={"agent": agent["key"]}).json()["id"]
        on_loop(c, state(c).ops.chats.append, other, [{"role": "user", "content": "I purr too"}])
        wait_run(c, send(c, cid, "Do cats purr?")["run"])
        reply_of(c, cid, 2)
        wait_run(c, send(c, cid, "What did you say about purring?")["run"])
        reply_of(c, cid, 4)
        # This Chat by default: the other chat's message isn't found, nor the one being
        # answered.
        result = json.loads(model.sent(2)[-1]["content"])
        assert {m["content"] for m in result["Found"]} == {"Do cats purr?", "Cats purr."}
        assert [ch["id"] for ch in result["Chats"]] == [cid]


def test_a_workflow_names_the_chat_or_agent_it_searches(tmp_path, monkeypatch):
    topical(Model(monkeypatch), monkeypatch)
    with client(tmp_path) as c:
        ops = state(c).ops
        one = on_loop(c, ops.chats.create, "pets")
        on_loop(c, ops.chats.append, one["id"], [{"role": "user", "content": "A purring cat"}])
        two = on_loop(c, ops.chats.create, "garage")
        on_loop(c, ops.chats.append, two["id"], [{"role": "user", "content": "A purring motor"}])

        def found(**values) -> list[str]:
            doc = one_node("chats.search", {"query": "purring", **values}, "found", "messages")
            return [m["content"] for m in run_outputs(c, doc)["o"]]

        assert found(chat=two["id"]) == ["A purring motor"]
        assert found(scope="agent", agent="pets") == ["A purring cat"]
        assert sorted(found(scope="all")) == ["A purring cat", "A purring motor"]
        # Outside a chat's turn there's no “this” chat or agent.
        for values in ({}, {"scope": "agent"}):
            doc = one_node("chats.search", {"query": "purring", **values}, "found", "messages")
            events = wait_run(c, c.post("/api/run", json={"workflow": doc}).json()["run"])
            (err,) = [e for e in events if e["type"] == "node_error"]
            assert "isn't a chat's turn" in err["message"]
