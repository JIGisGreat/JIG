"""How an agent's model runs, and a model's failures said (docs/ai/models/model-settings.md)."""

from __future__ import annotations

from datetime import datetime

import httpx2 as httpx
from test_agents import Model, call, client, replied, run_agent, say, send


def test_an_agent_sets_how_its_model_runs(tmp_path, monkeypatch):
    """Max Steps, Thinking, Temperature and Context Length are each agent's (b973): Agent Input
    gives them, at its defaults until the agent sets them (the Agent node's), and the Default
    Behaviour links them into its Agent node.
    Their widgets take the Agent node's limits."""
    from pathlib import Path

    from jig import sharing

    monkeypatch.setattr(sharing, "DEFAULTS_DIR", Path(sharing.__file__).parents[1] / "defaults")
    model = Model(monkeypatch, say("Hi"), call("current_time"), say("It's late"))
    clock = [{"kind": "node", "ref": "utility.current_time", "approval": "never"}]
    tuning = {
        "agent_model": "tiny",
        "agent_tools": clock,
        "agent_max_steps": 1,
        "agent_thinking": True,
        "agent_temperature": 0.2,
        "agent_context": 4096,
    }
    with client(tmp_path) as c:
        plain = c.post("/api/agents", json={"name": "Plain", "values": {"agent_model": "tiny"}})
        tuned = c.post("/api/agents", json={"name": "Tuned", "values": tuning})
        for agent in (plain.json(), tuned.json()):
            chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
            sent = send(c, chat["id"], "Hello")
            replied(c, chat["id"], sent["run"])
        hints = c.get(f"/api/agents/{tuned.json()['key']}").json()["base"]["hints"]
    assert hints["agent_temperature"] == {
        "min": 0.0,
        "soft_max": 2.0,
        "step": 0.05,
        "connections": ["jig", "ollama", "openai", "google"],
    }
    assert hints["agent_max_steps"] == {"min": 1, "soft_max": 50}
    first, second, third = model.requests
    assert (first["options"], first["think"]) == ({"temperature": 0.8}, False)
    assert (second["options"], second["think"]) == ({"temperature": 0.2, "num_ctx": 4096}, True)
    # One round of tool calls, then it must answer.
    assert "tools" in second and "tools" not in third


def test_a_turn_ollama_couldn_t_read_says_so(tmp_path, monkeypatch):
    # N1: gemma4 wrote a call Ollama dropped, and the agent answered nothing as if that were all.
    unread = [
        {"message": {"content": ""}},
        {"message": {"content": ""}, "done": True, "eval_count": 412},
    ]
    Model(monkeypatch, call("math", operation="add", value=1, value_2=1), unread)
    with client(tmp_path) as c:
        _, events = run_agent(c, [{"kind": "node", "ref": "math.math"}])
        err = next(e for e in events if e["type"] == "node_error")
        assert "no reply and no call, though it wrote 412 tokens" in err["message"]


def test_a_prompt_bigger_than_ollama_s_default_window_fails_saying_so(tmp_path, monkeypatch):
    # N1c: with Context Length 0, Ollama cut the start of a prompt bigger than its default
    # window, the message with it, and the model answered the tool list.
    long = "word " * 4000  # about 5,000 tokens
    model = Model(monkeypatch, say("About the tools…"), window=4096)
    with client(tmp_path) as c:
        _, events = run_agent(c, [{"kind": "node", "ref": "math.math"}], message=long)
        err = next(e for e in events if e["type"] == "node_error")
        assert "more than the 4,096 Ollama gives it when Context Length is 0" in err["message"]
        assert "Set Context Length to 8,192, or give it fewer tools" in err["message"]

        # Ollama's default is bigger than that: it runs, asking the window once.
        model.window, model.replies, model.asked_window = 32768, [say("Done")], 0
        out, _ = run_agent(c, [{"kind": "node", "ref": "math.math"}], message=long)
        assert out["reply"] == "Done" and model.asked_window == 1

        # A short prompt fits any default: nothing to ask.
        model.replies, model.asked_window = [say("Done")], 0
        run_agent(c, [{"kind": "node", "ref": "math.math"}])
        assert model.asked_window == 0


def test_a_context_length_too_small_fails_before_sending(tmp_path, monkeypatch):
    model = Model(monkeypatch, say("Done"))
    with client(tmp_path) as c:
        _, events = run_agent(c, [], message="word " * 4000, context_length=4096)
        err = next(e for e in events if e["type"] == "node_error")
        assert "more than its Context Length of 4,096" in err["message"]
        assert "fewer tools" not in err["message"]
        assert model.requests == []


def test_a_turn_with_nothing_written_is_an_empty_reply(tmp_path, monkeypatch):
    Model(monkeypatch, say(""))
    with client(tmp_path) as c:
        out, _ = run_agent(c, [{"kind": "node", "ref": "math.math"}])
        assert out["reply"] == ""


def test_a_model_that_cant_use_tools_says_so(tmp_path, monkeypatch):
    Model(
        monkeypatch,
        httpx.Response(400, json={"error": "registry.ollama.ai/library/x does not support tools"}),
    )
    with client(tmp_path) as c:
        _, events = run_agent(c, [{"kind": "node", "ref": "math.math"}])
        err = next(e for e in events if e["type"] == "node_error")
        assert "can't use tools" in err["message"]


def test_an_agent_is_told_today_s_date(tmp_path, monkeypatch):
    # N1: asked for a task due tomorrow, a model with no date guessed one a year out.
    model = Model(monkeypatch, say("Hi"), say("Hi"))
    with client(tmp_path) as c:
        run_agent(c, [], system="Be kind")
        run_agent(c, [], today=False)
    today = datetime.now().astimezone()
    assert model.requests[0]["messages"][0] == {
        "role": "system",
        "content": f"Be kind\n\nToday is {today:%A}, {today.date().isoformat()}.",
    }
    assert [m["role"] for m in model.requests[1]["messages"]] == ["user"]
