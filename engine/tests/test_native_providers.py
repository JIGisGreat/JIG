"""Anthropic's and Google's adapters (docs/ai/models/connections.md#online-services), reached
natively: their thinking, kept through tool calls, on the mock transport `test_providers.py` sets
up."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import httpx2 as httpx
import pytest
from test_providers import TOOL, Service, chat, sse

from jig.providers import ProviderError, Unsupported
from jig.providers.anthropic import Anthropic
from jig.providers.google import Google

# ── Anthropic ────────────────────────────────────────────────────────────────


def anthropic_reply(*blocks: dict[str, Any], stop="end_turn") -> httpx.Response:
    events: list[Any] = [{"type": "message_start", "message": {"usage": {"output_tokens": 1}}}]
    for i, b in enumerate(blocks):
        start = {k: ("" if k in ("text", "thinking") else v) for k, v in b.items() if k != "input"}
        events.append({"type": "content_block_start", "index": i, "content_block": start})
        if b["type"] == "thinking":
            events.append(
                {
                    "type": "content_block_delta",
                    "index": i,
                    "delta": {"type": "thinking_delta", "thinking": b["thinking"]},
                }
            )
            events.append(
                {
                    "type": "content_block_delta",
                    "index": i,
                    "delta": {"type": "signature_delta", "signature": "sig"},
                }
            )
        elif b["type"] == "text":
            events.append(
                {
                    "type": "content_block_delta",
                    "index": i,
                    "delta": {"type": "text_delta", "text": b["text"]},
                }
            )
        elif b["type"] == "tool_use":
            events.append(
                {
                    "type": "content_block_delta",
                    "index": i,
                    "delta": {"type": "input_json_delta", "partial_json": json.dumps(b["input"])},
                }
            )
        events.append({"type": "content_block_stop", "index": i})
    events.append(
        {"type": "message_delta", "delta": {"stop_reason": stop}, "usage": {"output_tokens": 12}}
    )
    events.append({"type": "message_stop"})
    return sse(*events)


def test_anthropic_keeps_its_signed_thinking_with_the_calls_it_makes(monkeypatch):
    s = Service(
        monkeypatch,
        anthropic_reply(
            {"type": "thinking", "thinking": "Use add."},
            {"type": "tool_use", "id": "tu_1", "name": "add", "input": {"a": 2}},
            stop="tool_use",
        ),
        anthropic_reply({"type": "text", "text": "4."}),
    )
    p = Anthropic("Anthropic", "https://api.anthropic.test", "sk-ant")
    first = [{"role": "system", "content": "Be brief."}, {"role": "user", "content": "2 + 2?"}]
    reply, chunks = chat(
        p, "claude-x", first, think=True, tools=[TOOL], options={"temperature": 0.2}
    )
    assert reply["thinking"] == "Use add." and chunks == [("thinking", "Use add.")]
    assert reply["tool_calls"] == [
        {"id": "tu_1", "function": {"name": "add", "arguments": {"a": 2}}}
    ]
    assert (reply["finish"], reply["tokens"]) == ("tool_calls", 12)
    req = s.requests[0]
    assert str(req.url) == "https://api.anthropic.test/v1/messages"
    assert req.headers["x-api-key"] == "sk-ant" and req.headers["anthropic-version"] == "2026-10-21"
    body = s.body()
    assert body["system"] == "Be brief." and body["max_tokens"] == 64000
    assert body["thinking"] == {"type": "adaptive", "display": "summarized"}
    assert "temperature" not in body  # its API version takes none
    assert body["tools"][0]["input_schema"] == TOOL["function"]["parameters"]

    # As the Agent node goes on: the reply's state kept on its message, the result after it.
    entry = {
        "role": "assistant",
        "content": "",
        "tool_calls": reply["tool_calls"],
        **reply["state"],
    }
    reply, _ = chat(
        p,
        "claude-x",
        [*first, entry, {"role": "tool", "tool_name": "add", "content": "4"}],
        think=True,
    )
    assert reply["content"] == "4." and reply["finish"] == "stop"
    sent = s.body()["messages"]
    assert sent[1]["content"] == [
        {"type": "thinking", "thinking": "Use add.", "signature": "sig"},
        {"type": "tool_use", "id": "tu_1", "name": "add", "input": {"a": 2}},
    ]
    assert sent[2] == {
        "role": "user",
        "content": [{"type": "tool_result", "tool_use_id": "tu_1", "content": "4"}],
    }


def test_anthropic_asks_for_thinking_as_each_model_takes_it_and_within_its_length(monkeypatch):
    def no(message):
        return httpx.Response(
            400,
            json={"type": "error", "error": {"type": "invalid_request_error", "message": message}},
        )

    s = Service(
        monkeypatch,
        no("max_tokens: 64000 > 8192, which is the maximum allowed number of output tokens"),
        no("thinking.type: adaptive isn't supported by this model"),
        no("this model does not support thinking"),
        anthropic_reply({"type": "text", "text": "Hi."}),
    )
    reply, _ = chat(
        Anthropic("A", "https://api.anthropic.test", "k"),
        "old",
        [{"role": "user", "content": "Hi"}],
        think=True,
    )
    assert reply["content"] == "Hi."
    bodies = [json.loads(r.content) for r in s.requests]
    assert [b["max_tokens"] for b in bodies] == [64000, 8192, 8192, 8192]
    assert [b.get("thinking") for b in bodies[1:]] == [
        {"type": "adaptive", "display": "summarized"},
        {"type": "enabled", "budget_tokens": 4096},
        None,
    ]


def test_anthropic_sends_only_the_options_it_takes_and_effort_where_a_model_does(monkeypatch):
    """docs/ai/models/nodes.md#options: its stop texts and effort, never sampling or a seed; a model
    that refuses effort is asked again without it."""
    refused = {"type": "error", "error": {"type": "invalid_request_error", "message": "effort"}}
    s = Service(
        monkeypatch,
        httpx.Response(400, json=refused),
        anthropic_reply({"type": "text", "text": "Hi."}),
    )
    options = {"temperature": 0.2, "top_k": 5, "seed": 3, "stop": ["END"], "effort": "low"}
    reply, _ = chat(
        Anthropic("A", "https://api.anthropic.test", "k"),
        "claude-x",
        [{"role": "user", "content": "Hi"}],
        options=options,
    )
    assert reply["content"] == "Hi."
    first, second = (json.loads(r.content) for r in s.requests)
    assert first["stop_sequences"] == ["END"] and first["output_config"] == {"effort": "low"}
    assert not {"temperature", "top_k", "seed"} & set(first)
    assert "output_config" not in second and second["stop_sequences"] == ["END"]
    assert Anthropic.options == {"max_tokens", "stop", "effort"}


def test_anthropic_says_when_a_model_declines(monkeypatch):
    Service(monkeypatch, anthropic_reply(stop="refusal"))
    with pytest.raises(ProviderError, match="declined"):
        chat(
            Anthropic("A", "https://api.anthropic.test", "k"),
            "claude-x",
            [{"role": "user", "content": "?"}],
        )


def test_anthropic_lists_every_page_of_models_and_has_no_embeddings(monkeypatch):
    s = Service(
        monkeypatch,
        httpx.Response(200, json={"data": [{"id": "a"}], "has_more": True, "last_id": "a"}),
        httpx.Response(
            200,
            json={"data": [{"id": "b", "created_at": "2026-01-01T00:00:00Z"}], "has_more": False},
        ),
    )
    p = Anthropic("Anthropic", "https://api.anthropic.test", "k")
    assert str(asyncio.run(p.test())) == "Connected: 2 models."
    assert s.requests[1].url.params["after_id"] == "a"
    with pytest.raises(Unsupported, match="no embedding models"):
        asyncio.run(p.embed("a", "hi"))


# ── Google ───────────────────────────────────────────────────────────────────


def test_google_keeps_its_thought_signatures_with_the_calls_it_makes(monkeypatch):
    call = {"functionCall": {"name": "add", "args": {"a": 2}}, "thoughtSignature": "sig"}
    s = Service(
        monkeypatch,
        sse(
            {
                "candidates": [
                    {"content": {"role": "model", "parts": [{"text": "Use add.", "thought": True}]}}
                ]
            },
            {
                "candidates": [
                    {"content": {"role": "model", "parts": [call]}, "finishReason": "STOP"}
                ],
                "usageMetadata": {"candidatesTokenCount": 7},
            },
        ),
        sse({"candidates": [{"content": {"parts": [{"text": "4."}]}, "finishReason": "STOP"}]}),
    )
    p = Google("Google", "https://gemini.test/v1beta", "g-key")
    first = [{"role": "system", "content": "Be brief."}, {"role": "user", "content": "2 + 2?"}]
    reply, chunks = chat(
        p, "gemini-x", first, think=True, tools=[TOOL], options={"max_tokens": 100}
    )
    assert chunks == [("thinking", "Use add.")]
    assert reply["tool_calls"] == [{"function": {"name": "add", "arguments": {"a": 2}}}]
    assert reply["state"] == {"google": [call]}  # thoughts unsigned aren't sent back
    req = s.requests[0]
    assert req.url.path == "/v1beta/models/gemini-x:streamGenerateContent"
    assert req.url.params["alt"] == "sse" and req.headers["x-goog-api-key"] == "g-key"
    body = s.body()
    assert body["systemInstruction"] == {"parts": [{"text": "Be brief."}]}
    assert body["generationConfig"] == {
        "maxOutputTokens": 100,
        "thinkingConfig": {"includeThoughts": True},
    }
    declared = body["tools"][0]["functionDeclarations"][0]
    assert declared["parametersJsonSchema"] == TOOL["function"]["parameters"]

    entry = {
        "role": "assistant",
        "content": "",
        "tool_calls": reply["tool_calls"],
        **reply["state"],
    }
    reply, _ = chat(
        p, "gemini-x", [*first, entry, {"role": "tool", "tool_name": "add", "content": "4"}]
    )
    assert reply["content"] == "4."
    contents = s.body()["contents"]
    assert contents[1] == {"role": "model", "parts": [call]}
    assert contents[2] == {
        "role": "user",
        "parts": [{"functionResponse": {"name": "add", "response": {"result": "4"}}}],
    }


def test_google_says_why_a_reply_stopped_empty(monkeypatch):
    Service(monkeypatch, sse({"candidates": [{"finishReason": "SAFETY"}]}))
    with pytest.raises(ProviderError, match="stopped for safety"):
        chat(
            Google("G", "https://gemini.test/v1beta", "k"),
            "gemini-x",
            [{"role": "user", "content": "?"}],
        )


def test_google_lists_models_by_their_names_and_embeds(monkeypatch):
    s = Service(
        monkeypatch,
        httpx.Response(200, json={"models": [{"name": "models/gemini-x"}], "nextPageToken": "t"}),
        httpx.Response(200, json={"models": [{"name": "models/embed-x"}]}),
        httpx.Response(200, json={"embedding": {"values": [0.1]}}),
    )
    p = Google("G", "https://gemini.test/v1beta", "k")
    assert [m["name"] for m in asyncio.run(p.models())] == ["gemini-x", "embed-x"]
    assert s.requests[1].url.params["pageToken"] == "t"
    assert asyncio.run(p.embed("embed-x", "hi")) == [0.1]
    assert s.requests[2].url.path == "/v1beta/models/embed-x:embedContent"
