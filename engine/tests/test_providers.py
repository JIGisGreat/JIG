"""The online services' adapters (docs/ai/models/connections.md#online-services): what they
share, the OpenAI-compatible one, and each kind as a connection, on a mock transport standing
for the service, as `test_connections.py` has Ollama's. Anthropic's and Google's are in
`test_native_providers.py`."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import httpx2 as httpx
import pytest

from jig import providers
from jig.providers import ProviderError, service
from jig.providers.anthropic import Anthropic
from jig.providers.messages import paired
from jig.providers.openai import OpenAI
from jig.settings import Settings

TOOL = {
    "type": "function",
    "function": {
        "name": "add",
        "description": "Add two numbers",
        "parameters": {"type": "object", "properties": {"a": {"type": "number"}}},
    },
}

# A tool loop as the Agent node keeps it: the call has no id, nor does its result.
LOOP = [
    {"role": "system", "content": "Be brief."},
    {"role": "user", "content": "What's 2 + 2?"},
    {
        "role": "assistant",
        "content": "",
        "tool_calls": [{"function": {"name": "add", "arguments": {"a": 2}}}],
    },
    {"role": "tool", "tool_name": "add", "content": "4"},
]


def sse(*events: Any) -> httpx.Response:
    text = "".join(f"data: {e if isinstance(e, str) else json.dumps(e)}\n\n" for e in events)
    return httpx.Response(200, text=text, headers={"content-type": "text/event-stream"})


class Service:
    """Answers each request with the next of `answers`, keeping the requests and their bodies."""

    def __init__(self, monkeypatch, *answers: httpx.Response):
        self.answers = list(answers)
        self.requests: list[httpx.Request] = []
        monkeypatch.setattr(service, "TRANSPORT", httpx.MockTransport(self.handle))

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return self.answers.pop(0)

    def body(self, n: int = -1) -> dict[str, Any]:
        return json.loads(self.requests[n].content)


def chat(provider, model="m", messages=None, **kw) -> tuple[dict[str, Any], list]:
    chunks: list[tuple[str, str]] = []
    reply = asyncio.run(
        provider.chat(model, messages or LOOP, on_chunk=lambda c, t: chunks.append((c, t)), **kw)
    )
    return dict(reply), chunks


# ── Messages ─────────────────────────────────────────────────────────────────


def test_tool_results_are_paired_with_their_calls_by_id():
    out = paired(
        [
            {
                "role": "assistant",
                "tool_calls": [
                    {"function": {"name": "a"}},
                    {"id": "x", "function": {"name": "b"}},
                ],
            },
            {"role": "tool", "tool_name": "b", "content": "B"},
            {"role": "tool", "content": "A"},
            {"role": "tool", "tool_name": "c", "content": "C"},
        ]
    )
    assert [c["id"] for c in out[0]["tool_calls"]] == ["call_1", "x"]
    assert [(m.get("id"), m.get("tool_name")) for m in out[1:3]] == [("x", "b"), ("call_1", "a")]
    # Answering no call, it's said as the user's, since services refuse it.
    assert out[3] == {"role": "user", "content": "The result of c: C"}


# ── OpenAI-compatible ────────────────────────────────────────────────────────


def test_openai_streams_a_reply_with_its_thinking_and_a_call_in_pieces(monkeypatch):
    s = Service(
        monkeypatch,
        sse(
            {"choices": [{"delta": {"reasoning_content": "Hmm."}}]},
            {"choices": [{"delta": {"content": "Let me add."}}]},
            {
                "choices": [
                    {
                        "delta": {
                            "tool_calls": [
                                {
                                    "index": 0,
                                    "id": "c1",
                                    "function": {"name": "add", "arguments": '{"a":'},
                                }
                            ]
                        }
                    }
                ]
            },
            {
                "choices": [
                    {
                        "delta": {"tool_calls": [{"index": 0, "function": {"arguments": " 3}"}}]},
                        "finish_reason": "tool_calls",
                    }
                ]
            },
            {"choices": [], "usage": {"completion_tokens": 9}},
            "[DONE]",
        ),
    )
    p = OpenAI("Work", "https://api.test/v1", "sk-1")
    reply, chunks = chat(p, tools=[TOOL], options={"temperature": 0.2, "context": 8192})
    assert reply == {
        "content": "Let me add.",
        "thinking": "Hmm.",
        "tool_calls": [{"id": "c1", "function": {"name": "add", "arguments": {"a": 3}}}],
        "finish": "tool_calls",
        "tokens": 9,
    }
    assert chunks == [("thinking", "Hmm."), ("content", "Let me add.")]
    req = s.requests[0]
    assert str(req.url) == "https://api.test/v1/chat/completions"
    assert req.headers["authorization"] == "Bearer sk-1"
    body = s.body()
    assert body["temperature"] == 0.2 and "context" not in body and "num_ctx" not in body
    assert body["tools"] == [TOOL]
    # The call and its result paired by an id, its arguments as JSON text.
    call = body["messages"][2]["tool_calls"][0]
    assert call["function"] == {"name": "add", "arguments": '{"a": 2}'}
    assert body["messages"][3] == {"role": "tool", "tool_call_id": call["id"], "content": "4"}


def test_openai_asks_again_without_what_the_model_refuses(monkeypatch):
    refused = [
        "Unsupported parameter: 'max_tokens' is not supported with this model. Use "
        "'max_completion_tokens' instead.",
        "Unsupported value: 'temperature' does not support 0.2 with this model.",
    ]
    s = Service(
        monkeypatch,
        *(httpx.Response(400, json={"error": {"message": m}}) for m in refused),
        sse({"choices": [{"delta": {"content": "4"}, "finish_reason": "stop"}]}),
    )
    reply, _ = chat(
        OpenAI("OpenAI", "https://api.test/v1"), options={"temperature": 0.2, "max_tokens": 50}
    )
    assert (reply["content"], reply["finish"]) == ("4", "stop")
    body = s.body()
    assert "temperature" not in body and "max_tokens" not in body
    assert body["max_completion_tokens"] == 50
    assert "authorization" not in s.requests[0].headers  # no key, as LM Studio takes none


def test_openai_sends_its_options_by_its_names_and_drops_a_refused_effort(monkeypatch):
    s = Service(
        monkeypatch,
        httpx.Response(400, json={"error": {"message": "Unsupported: 'reasoning_effort'"}}),
        sse({"choices": [{"delta": {"content": "4"}, "finish_reason": "stop"}]}),
    )
    options = {"top_p": 0.5, "top_k": 9, "stop": ["END"], "presence_penalty": 1.0, "effort": "high"}
    chat(OpenAI("OpenAI", "https://api.test/v1"), options=options)
    first, second = (json.loads(r.content) for r in s.requests)
    assert (first["top_p"], first["stop"], first["presence_penalty"]) == (0.5, ["END"], 1.0)
    assert first["reasoning_effort"] == "high" and "top_k" not in first
    assert "reasoning_effort" not in second and second["top_p"] == 0.5


def test_openai_lists_models_and_embeds(monkeypatch):
    s = Service(
        monkeypatch,
        httpx.Response(200, json={"data": [{"id": "gpt-x", "created": 0}, {"id": "emb"}]}),
        httpx.Response(200, json={"data": [{"embedding": [0.5, 0.25]}]}),
    )
    p = OpenAI("OpenAI", "https://api.test/v1", "k")
    models = asyncio.run(p.models())
    assert [m["name"] for m in models] == ["gpt-x", "emb"]
    assert models[0]["modified"] == "1970-01-01T00:00:00+00:00"
    assert asyncio.run(p.embed("emb", "hi")) == [0.5, 0.25]
    assert s.body() == {"model": "emb", "input": "hi"}


def test_a_services_errors_say_which_connection_and_what_it_said(monkeypatch):
    Service(
        monkeypatch,
        httpx.Response(401, json={"error": {"message": "Incorrect API key"}}),
        httpx.Response(404, json={"error": {"message": "not found"}}),
        httpx.Response(502, text="<html>Bad gateway</html>"),
        httpx.Response(401, json={"error": {"message": "x-api-key header is required."}}),
    )
    p = OpenAI("Work", "https://api.test/v1", "k")
    with pytest.raises(ProviderError, match="Work refused its key: Incorrect API key"):
        asyncio.run(p.models())
    with pytest.raises(ProviderError, match="Work has no model 'nope': not found"):
        chat(p, "nope")
    with pytest.raises(ProviderError, match="Work answered 502: 502 Bad Gateway"):
        asyncio.run(p.models())
    with pytest.raises(
        ProviderError, match=r"Work needs a key: x-api-key header is required\. Give"
    ):
        asyncio.run(OpenAI("Work", "https://api.test/v1").models())


def test_a_service_that_cant_be_reached_says_where(monkeypatch):
    def down(request):
        raise httpx.ConnectError("refused")

    monkeypatch.setattr(service, "TRANSPORT", httpx.MockTransport(down))
    with pytest.raises(ProviderError, match=r"Can't reach LM Studio at http://127.0.0.1:1234/v1"):
        asyncio.run(OpenAI("LM Studio", "http://127.0.0.1:1234/v1").test())


def test_a_reply_that_drops_mid_stream_says_so_not_that_it_cant_be_reached(monkeypatch):
    # It said "Can't reach … Its address is in Preferences › AI" though the service had answered.
    piece = {"choices": [{"delta": {"content": "Hel"}}]}

    async def then_reset():
        yield f"data: {json.dumps(piece)}\n\n".encode()
        raise httpx.ReadError("Connection reset by peer")

    async def cut():
        yield f'data: {json.dumps(piece)}\n\ndata: {{"choices": [{{"del'.encode()

    p = OpenAI("Work", "https://api.test/v1", "k")
    for body, why in ((then_reset, r"\(ReadError\)"), (cut, r"\(JSONDecodeError\)")):
        stream = httpx.Response(200, content=body(), headers={"content-type": "text/event-stream"})
        Service(monkeypatch, stream)
        with pytest.raises(ProviderError, match=rf"The connection to Work dropped mid-reply {why}"):
            chat(p)


# ── As connections ───────────────────────────────────────────────────────────


def test_each_kind_is_a_connection_named_for_it_with_its_usual_key(tmp_path):
    store = providers.Connections(tmp_path / "settings.json")
    made = [store.add(k) for k in ("openai", "anthropic", "google")]
    assert [(c.id, c.name, c.key) for c in made] == [
        ("openai", "OpenAI", "OPENAI_API_KEY"),
        ("anthropic", "Anthropic", "ANTHROPIC_API_KEY"),
        ("google", "Google", "GEMINI_API_KEY"),
    ]
    lm = store.add("openai", "LM Studio", "http://127.0.0.1:1234/v1/", key="")
    settings = Settings(ollama_host="http://ollama.test:11434")
    assert lm.address(settings) == "http://127.0.0.1:1234/v1" and lm.is_local(settings)
    p = made[1].provider(settings, {"ANTHROPIC_API_KEY": "sk"})
    assert (type(p), p.url, p.key) == (Anthropic, "https://api.anthropic.com", "sk")
    with pytest.raises(providers.InvalidConnection, match="is a URL"):
        store.add("google", url="gemini.test")
