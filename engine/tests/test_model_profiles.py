"""Model profiles (docs/ai/models/nodes.md#model-profiles): kept in settings.json, checked against
the Chat and Agent nodes' options, laid under a node's own, and their nodes."""

from __future__ import annotations

import json

import pytest
from helpers import link, make_ops, node, sock
from test_agents import client
from test_files import run_root
from test_ollama import CHAT_LINKS, CHAT_OUTS, chat_nodes, ndjson, ollama_server  # noqa: F401

from jig import agents
from jig.cache import ResultCache
from jig.operations import Invalid, NotFound


def test_profiles_are_made_changed_and_deleted_through_the_api(tmp_path):
    with client(tmp_path) as c:
        res = c.post(
            "/api/models/profiles",
            json={
                "name": "Qwen Thinking",
                "models": ["ollama:qwen3:8b", " ", "ollama:qwen3:8b"],
                "options": {"temperature": "0.6", "top_k": 20, "top_p": 3},
            },
        )
        assert res.status_code == 200, res.text
        made = res.json()
        # The id is made once from the name; values are their types, held to their limits.
        assert made == {
            "id": "qwen-thinking",
            "name": "Qwen Thinking",
            "description": "",
            "models": ["ollama:qwen3:8b"],
            "options": {"temperature": 0.6, "top_k": 20, "top_p": 1.0},
        }
        renamed = c.patch("/api/models/profiles/qwen-thinking", json={"name": "Deep"}).json()
        assert renamed["id"] == "qwen-thinking" and renamed["name"] == "Deep"
        listed = c.get("/api/models/profiles", params={"model": "ollama:qwen3:8b"}).json()
        assert [p["applies"] for p in listed["profiles"]] == [True]
        assert "temperature" in {o["id"] for o in listed["options"]}
        other = c.get("/api/models/profiles", params={"model": "ollama:gemma3"}).json()
        assert [p["applies"] for p in other["profiles"]] == [False]
        bad = c.patch("/api/models/profiles/qwen-thinking", json={"options": {"warmth": 1}})
        assert bad.status_code == 400 and "warmth" in bad.text
        bad = c.post("/api/models/profiles", json={"name": "x", "options": {"mirostat": "9"}})
        assert bad.status_code == 400
        assert c.delete("/api/models/profiles/qwen-thinking").status_code == 200
        assert c.get("/api/models/profiles").json()["profiles"] == []
        assert c.delete("/api/models/profiles/qwen-thinking").status_code == 404
        # Undoing a delete makes it again under its own id.
        again = c.post("/api/models/profiles", json={"name": "Deep", "id": "qwen-thinking"})
        assert again.json()["id"] == "qwen-thinking"


def test_which_models_a_profile_is_for(tmp_path):
    ops = make_ops(tmp_path)
    ops.create_model_profile("Any", options={"temperature": 0.1})
    ops.create_model_profile("Bare", models=["qwen3"])
    ops.create_model_profile("Named", models=["ollama:qwen3:8b"])
    applies = {
        model: {p["name"] for p in ops.list_model_profiles(model) if p["applies"]}
        for model in ("ollama:qwen3:latest", "ollama:qwen3:8b", "qwen3:8b", "jig:qwen3")
    }
    assert applies == {
        "ollama:qwen3:latest": {"Any", "Bare"},
        "ollama:qwen3:8b": {"Any", "Named"},
        "qwen3:8b": {"Any", "Named"},
        "jig:qwen3": {"Any", "Bare"},
    }
    # Empty is the default chat model's.
    ops.set_default_model("chat", "ollama:qwen3:8b")
    assert {p["name"] for p in ops.list_model_profiles("") if p["applies"]} == {"Any", "Named"}
    with pytest.raises(NotFound):
        ops.update_model_profile("gone", {"name": "x"})
    with pytest.raises(Invalid):
        ops.create_model_profile("  ")


def _profiled(**values):
    nodes = chat_nodes(**values)
    nodes[0]["values"]["profile"] = "warm"
    return nodes


def test_chat_sends_its_profiles_options_under_its_own(tmp_path, ollama_server):  # noqa: F811
    requests = ollama_server(
        lambda r: ndjson({"message": {"role": "assistant", "content": "Hi"}, "done": True})
    )
    ops = make_ops(tmp_path)
    ops.create_model_profile("Warm", models=["tiny"], options={"temperature": 1.1, "top_k": 30})
    run_root(_profiled(temperature=0.2), CHAT_LINKS, CHAT_OUTS, tmp_path, ops=ops)
    assert json.loads(requests[-1].content)["options"] == {"temperature": 0.2, "top_k": 30}
    # Not for its model, or gone: the model's own, said on the node.
    ops.update_model_profile("warm", {"models": ["other"]})
    _, events = run_root(_profiled(), CHAT_LINKS, CHAT_OUTS, tmp_path, ops=ops)
    assert "options" not in json.loads(requests[-1].content)
    assert any("isn't for ollama:tiny" in str(e.get("message")) for e in events)
    ops.delete_model_profile("warm")
    _, events = run_root(_profiled(), CHAT_LINKS, CHAT_OUTS, tmp_path, ops=ops)
    assert any("is gone" in str(e.get("message")) for e in events)


def test_a_reply_isn_t_reused_once_its_profile_changes(tmp_path, ollama_server):  # noqa: F811
    requests = ollama_server(
        lambda r: ndjson({"message": {"role": "assistant", "content": "Hi"}, "done": True})
    )
    ops, cache = make_ops(tmp_path), ResultCache()

    def run():
        import asyncio

        from helpers import OUT, group, workflow

        from jig import default_registry
        from jig.compiler import compile_workflow
        from jig.context import RunEnv
        from jig.executor import Executor
        from jig.settings import Settings

        doc = workflow({"root": group([*_profiled(), OUT], CHAT_LINKS, outputs=CHAT_OUTS)})
        plan = compile_workflow(doc, default_registry())
        env = RunEnv(files=tmp_path / "files", settings=Settings.from_env({}), ops=ops)
        asyncio.run(Executor(plan, lambda e: None, None, env, cache).run())

    ops.create_model_profile("Warm", options={"temperature": 1.1})
    run()
    run()
    assert len(requests) == 1
    ops.update_model_profile("warm", {"options": {"temperature": 0.5}})
    run()
    assert len(requests) == 2


def test_an_agent_s_profile_gives_the_settings_it_hasn_t_set(tmp_path):
    ops = make_ops(tmp_path)
    ops.create_model_profile("Cool", options={"temperature": 0.3, "context_length": 8192})
    a = agents.Agent(values={"agent_model": "tiny", "agent_profile": "cool"})
    got = ops.agent_values(a)
    assert (got["agent_temperature"], got["agent_context"]) == (0.3, 8192)
    a = agents.Agent(values={"agent_profile": "cool", "agent_temperature": 0.9})
    assert ops.agent_values(a)["agent_temperature"] == 0.9
    assert "agent_temperature" not in ops.agent_values(agents.Agent(values={}))


def test_the_profile_menu_offers_those_for_the_model(tmp_path):
    with client(tmp_path) as c:
        for name, models in (("Qwen", ["qwen3"]), ("Gemma", ["gemma3"]), ("Any", [])):
            c.post("/api/models/profiles", json={"name": name, "models": models})

        def labels(q: str) -> list[str]:
            return [i["label"] for i in c.get("/api/suggest/model_profiles" + q).json()["items"]]

        assert labels("?by=ollama:qwen3") == ["Any", "Qwen"]
        assert labels("") == ["Any", "Gemma", "Qwen"]


def test_the_profile_nodes(tmp_path):
    ops = make_ops(tmp_path)
    nodes = [
        node("make", "ai.create_model_profile", values={"name": "Code", "models": "qwen3"}),
        node(
            "change",
            "ai.update_model_profile",
            values={"options": {"temperature": 0.2}},
            items={"fields": [{"id": "options", "name": "Options", "type": "json"}]},
        ),
        node("list", "ai.list_model_profiles", values={"model": "ollama:qwen3"}),
    ]
    links = [
        link("make", "profile", "change", "profile"),
        link("change", "profile", "out", "p"),
        link("list", "profiles", "out", "l"),
    ]
    out, _ = run_root(nodes, links, [sock("p", "string"), sock("l", "json")], tmp_path, ops=ops)
    assert out["p"] == "code"
    assert ops.list_model_profiles()[0]["options"] == {"temperature": 0.2}
    out, _ = run_root(
        [node("del", "ai.delete_model_profile", values={"profile": "code"})],
        [link("del", "profile", "out", "p")],
        [sock("p", "string")],
        tmp_path,
        ops=ops,
    )
    assert out["p"] == "code" and ops.list_model_profiles() == []
