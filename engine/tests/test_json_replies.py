"""A reply as JSON (docs/ai/models/replies-and-embeddings.md#json-replies): each provider asked for
it as its service takes it, Chat's JSON output parsed and checked, and the Agent node's final reply
held to it without its tool calls being."""

from __future__ import annotations

import json

import httpx2 as httpx
import pytest
from helpers import link, node, run_root, sock
from test_agents import Model, call, client, run_agent, say
from test_native_providers import anthropic_reply
from test_ollama import CHAT_LINKS, CHAT_OUTS, chat_nodes
from test_providers import Service, chat, sse

from jig.executor import NodeError
from jig.nodes.ai.formats import read
from jig.providers.anthropic import Anthropic
from jig.providers.base import closed
from jig.providers.google import Google
from jig.providers.llama import Llama
from jig.providers.openai import OpenAI

SCHEMA = {
    "type": "object",
    "properties": {"name": {"type": "string"}, "age": {"type": "integer"}},
    "required": ["name"],
}
CLOSED = {**SCHEMA, "additionalProperties": False}  # as strict structured outputs need
TYPED = json.dumps(SCHEMA)  # as it's typed, or a JSON value linked arrives
ASK = [{"role": "user", "content": "Who?"}]
JSON_LINKS = [*CHAT_LINKS, link("c", "json", "out", "j")]
JSON_OUTS = [*CHAT_OUTS, sock("j", "json")]


def openai_reply(text: str) -> httpx.Response:
    return sse({"choices": [{"delta": {"content": text}, "finish_reason": "stop"}]}, "[DONE]")


# ── Each provider ────────────────────────────────────────────────────────────


def test_openai_compatible_servers_are_sent_a_response_format(monkeypatch):
    s = Service(monkeypatch, openai_reply("{}"), openai_reply("{}"), openai_reply("Hi"))
    p = OpenAI("OpenAI", "https://api.openai.test/v1", "sk")
    chat(p, messages=ASK, format="json")
    assert s.body()["response_format"] == {"type": "json_object"}
    chat(p, messages=ASK, format=SCHEMA)
    assert s.body()["response_format"] == {
        "type": "json_schema",
        "json_schema": {"name": "reply", "schema": CLOSED, "strict": True},
    }
    chat(p, messages=ASK)
    assert "response_format" not in s.body()


def test_a_schemas_objects_are_closed_unless_they_say_otherwise():
    schema = {
        "type": "object",
        "properties": {
            "properties": {"type": "object", "properties": {"a": {"type": "string"}}},
            "open": {"type": "object", "additionalProperties": True},
            "list": {"type": "array", "items": {"type": "object"}},
        },
        "$defs": {"x": {"anyOf": [{"type": "object"}, {"type": "null"}]}},
    }
    out = closed(schema)
    assert out["additionalProperties"] is False and "additionalProperties" not in schema
    inner = out["properties"]
    assert "additionalProperties" not in inner  # a property's name, not a schema
    assert inner["properties"]["additionalProperties"] is False
    assert inner["open"]["additionalProperties"] is True
    assert inner["list"]["items"]["additionalProperties"] is False
    assert out["$defs"]["x"]["anyOf"][0]["additionalProperties"] is False


def test_a_schema_strict_mode_refuses_is_sent_loose_then_not_at_all(monkeypatch):
    refused = {"error": {"message": "Invalid schema for response_format 'reply': closed"}}
    s = Service(
        monkeypatch,
        httpx.Response(400, json=refused),
        httpx.Response(400, json={"error": {"message": "response_format isn't supported"}}),
        openai_reply('{"name": "Ada"}'),
    )
    reply, _ = chat(OpenAI("O", "https://o.test/v1", "k"), messages=ASK, format=SCHEMA)
    assert reply["content"] == '{"name": "Ada"}'
    assert s.body(0)["response_format"]["json_schema"]["strict"] is True
    assert s.body(1)["response_format"]["json_schema"]["strict"] is False
    assert "response_format" not in s.body(2)


def test_jigs_own_runtime_takes_the_schema_as_llama_cpp_does(monkeypatch):
    s = Service(monkeypatch, openai_reply('{"name": "Ada"}'))
    chat(Llama("JIG", "http://127.0.0.1:9/v1", "k"), messages=ASK, format=SCHEMA, think=True)
    body = s.body()
    assert body["response_format"]["json_schema"]["schema"] == SCHEMA  # as written
    assert body["chat_template_kwargs"]["enable_thinking"] is True


def test_anthropic_holds_a_schema_and_is_only_told_of_any_json(monkeypatch):
    text = anthropic_reply({"type": "text", "text": "{}"})
    s = Service(monkeypatch, text, anthropic_reply({"type": "text", "text": "{}"}))
    p = Anthropic("A", "https://api.anthropic.test", "k")
    chat(p, "claude-x", ASK, format=SCHEMA, options={"effort": "low"})
    assert s.body()["output_config"] == {
        "effort": "low",
        "format": {"type": "json_schema", "schema": CLOSED},
    }
    chat(p, "claude-x", ASK, format="json")
    assert "output_config" not in s.body()


def test_anthropic_asks_again_without_a_format_its_model_refuses(monkeypatch):
    refused = {"error": {"message": "output_config.format: not supported on this model"}}
    s = Service(
        monkeypatch,
        httpx.Response(400, json=refused),
        anthropic_reply({"type": "text", "text": '{"name": "Ada"}'}),
    )
    reply, _ = chat(Anthropic("A", "https://a.test", "k"), "claude-old", ASK, format=SCHEMA)
    assert reply["content"] == '{"name": "Ada"}' and "output_config" not in s.body()


def test_google_is_asked_for_json_with_its_schema(monkeypatch):
    reply = sse({"candidates": [{"content": {"parts": [{"text": "{}"}]}, "finishReason": "STOP"}]})
    s = Service(monkeypatch, reply)
    chat(Google("G", "https://gemini.test/v1beta", "k"), "gemini-x", ASK, format=SCHEMA)
    config = s.body()["generationConfig"]
    assert config["responseMimeType"] == "application/json"
    assert config["responseJsonSchema"] == SCHEMA


# ── Chat ─────────────────────────────────────────────────────────────────────


def test_chat_asks_ollama_for_the_schema_and_gives_the_reply_parsed(tmp_path, monkeypatch):
    model = Model(monkeypatch, say('{"name": "Ada", "age": 36}'), say("{}"), say("Hi"))
    requests = model.requests
    out, _ = run_root(chat_nodes(format="schema", schema=TYPED), JSON_LINKS, JSON_OUTS, tmp_path)
    assert out["j"] == {"name": "Ada", "age": 36} and out["r"] == '{"name": "Ada", "age": 36}'
    body = requests[0]
    assert body["format"] == SCHEMA
    system = body["messages"][0]["content"]
    assert system.startswith("Be brief\n\nAnswer with JSON only") and '"required"' in system

    out, _ = run_root(chat_nodes(format="json"), JSON_LINKS, JSON_OUTS, tmp_path)
    assert requests[1]["format"] == "json"
    out, _ = run_root(chat_nodes(), JSON_LINKS, JSON_OUTS, tmp_path)
    body = requests[2]
    assert "format" not in body and body["messages"][0]["content"] == "Be brief"
    assert out["j"] is None  # Text gives no JSON


def test_a_reply_that_isnt_what_format_asks_fails_the_chat(tmp_path, monkeypatch):
    Model(monkeypatch, say('{"age": "old"}'), say("Ada, 36"))
    with pytest.raises(NodeError, match="doesn't match the Schema at its top level: 'name'"):
        run_root(chat_nodes(format="schema", schema=TYPED), JSON_LINKS, JSON_OUTS, tmp_path)
    with pytest.raises(
        NodeError, match="tiny's reply isn't JSON, as Format asks .* It began: Ada, 36"
    ):
        run_root(chat_nodes(format="json"), JSON_LINKS, JSON_OUTS, tmp_path)


def test_a_schema_or_options_it_cant_take_fail_before_asking(tmp_path, monkeypatch):
    requests = Model(monkeypatch).requests
    with pytest.raises(NodeError, match="so give a Schema"):
        run_root(chat_nodes(format="schema"), JSON_LINKS, JSON_OUTS, tmp_path)
    with pytest.raises(NodeError, match="isn't a valid JSON schema"):
        bad = {"type": "nonsense"}
        run_root(
            chat_nodes(format="schema", schema=json.dumps(bad)), JSON_LINKS, JSON_OUTS, tmp_path
        )
    grammar = [{"id": "grammar", "name": "grammar", "type": "string"}]
    nodes = [
        node(
            "c",
            "ai.chat",
            values={"model": "tiny", "prompt": "Hi", "format": "json", "grammar": "root ::= x"},
            items={"options": grammar},
        )
    ]
    with pytest.raises(NodeError, match="Grammar and a JSON Format"):
        run_root(nodes, JSON_LINKS, JSON_OUTS, tmp_path)
    assert requests == []


def test_a_reply_in_a_code_block_is_read_inside_it():
    assert read('```json\n{"name": "Ada"}\n```', SCHEMA) == ({"name": "Ada"}, None)
    assert read("[1, 2]", "json") == ([1, 2], None)


# ── The Agent node ───────────────────────────────────────────────────────────

MATH = [{"kind": "node", "ref": "math.math"}]


def test_an_agents_tool_calls_are_free_and_a_reply_not_json_is_asked_again(tmp_path, monkeypatch):
    model = Model(
        monkeypatch,
        call("math", operation="add", value=1, value_2=1),
        say("It's 2."),
        say('{"name": "two"}'),
    )
    with client(tmp_path) as c:
        out, events = run_agent(c, MATH, format="schema", schema=TYPED)
        activity = c.get(f"/api/runs/{events[0]['run']}/activity").json()
    assert out["reply"] == '{"name": "two"}'
    agent = next(r for r in activity["nodes"] if r["node"] == "agent")
    assert agent["outputs"]["json"] == {"name": "two"}
    # Tools offered, nothing held; then the reply asked for alone, held to the schema.
    assert [r.get("format") for r in model.requests] == [None, None, SCHEMA]
    assert model.tools(1) == ["math"] and model.tools(2) == []
    # The answer that wasn't JSON isn't in the history.
    assert [m["role"] for m in out["h"]] == ["user", "assistant", "tool", "assistant"]
    logged = [e["message"] for e in events if e["type"] == "node_log"]
    assert any("asked for again" in m for m in logged)


def test_an_agents_json_reply_written_with_tools_offered_is_kept(tmp_path, monkeypatch):
    model = Model(monkeypatch, say('{"name": "Ada"}'))
    with client(tmp_path) as c:
        out, _ = run_agent(c, MATH, format="json")
    assert out["reply"] == '{"name": "Ada"}' and len(model.requests) == 1
    assert "Answer with JSON only" in model.requests[0]["messages"][0]["content"]


def test_an_agent_without_tools_is_held_from_the_start(tmp_path, monkeypatch):
    model = Model(monkeypatch, say('{"name": "Ada"}'))
    with client(tmp_path) as c:
        out, _ = run_agent(c, [], format="json")
    assert model.requests[0]["format"] == "json" and out["reply"] == '{"name": "Ada"}'
