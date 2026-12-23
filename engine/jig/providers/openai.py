"""OpenAI's chat completions API as a provider (docs/ai/models/connections.md), which OpenAI
speaks and so do OpenRouter, LM Studio, vLLM and llama.cpp's `llama-server`. A connection's
address is the API's base, with its `/v1`."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any, ClassVar

from . import messages as forms
from .base import Format, OnChunk, OnCut, Options, ProviderError, Reply, closed
from .service import Refused, Service

# A chat's options as the API names them; `context` is the server's, so it isn't sent.
OPTIONS = {
    "temperature": "temperature",
    "top_p": "top_p",
    "max_tokens": "max_tokens",
    "stop": "stop",
    "presence_penalty": "presence_penalty",
    "frequency_penalty": "frequency_penalty",
    "seed": "seed",
    "effort": "reasoning_effort",
}

# How it says why a reply ended, as JIG says it.
FINISH = {"stop": "stop", "length": "length", "tool_calls": "tool_calls"}


class OpenAI(Service):
    kind = "openai"
    label = "OpenAI-compatible"
    named = "OpenAI"
    address = "https://api.openai.com/v1"
    key_variable = "OPENAI_API_KEY"
    # The options it sends, as its API names them.
    sends: ClassVar[dict[str, str]] = OPTIONS
    options = frozenset(OPTIONS)
    tells_vision = False
    # Whether a schema's objects are closed for strict mode, which OpenAI requires; llama.cpp
    # holds a schema as it's written.
    closes: ClassVar[bool] = True
    hint = (
        "The API's base URL, with its /v1: http://localhost:1234/v1 for LM Studio, "
        "https://openrouter.ai/api/v1 for OpenRouter."
    )

    async def models(self) -> list[dict[str, Any]]:
        return [
            {
                "name": str(m.get("id") or ""),
                "size": None,
                "family": None,
                "parameters": None,
                "quantization": None,
                "modified": (
                    datetime.fromtimestamp(m["created"], UTC).isoformat()
                    if isinstance(m.get("created"), int | float)
                    else None
                ),
                "digest": None,
            }
            for m in (await self._send("GET", "/models")).get("data") or []
        ]

    async def embed(self, model: str, text: str, on_cut: OnCut | None = None) -> list[float]:
        got = await self._send("POST", "/embeddings", model, json={"model": model, "input": text})
        data = got.get("data") or []
        if not data or not data[0].get("embedding"):
            raise ProviderError(
                "{model} returned no embedding. Is it an embedding model?", model=model
            )
        return data[0]["embedding"]

    async def chat(
        self,
        model: str,
        messages: list[dict[str, Any]],
        *,
        options: Options | None = None,
        think: bool = False,
        on_chunk: OnChunk | None = None,
        tools: list[dict[str, Any]] | None = None,
        format: Format = None,
    ) -> Reply:
        body = self._body(model, messages, options or {}, think, tools)
        if format:
            body["response_format"] = response_format(format, self.closes)
        # A model or server refuses a setting it doesn't take (OpenAI's reasoning models take
        # no temperature, and max_completion_tokens for max_tokens): answer without it.
        for _ in range(len(OPTIONS) + 3):
            try:
                return await self._chat(model, body, on_chunk)
            except Refused as e:
                if e.status != 400 or not without(body, e.message):
                    raise
        return await self._chat(model, body, on_chunk)

    def _body(
        self,
        model: str,
        messages: list[dict[str, Any]],
        options: Options,
        think: bool,
        tools: list[dict[str, Any]] | None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "model": model,
            "messages": sent(messages),
            "stream": True,
            "stream_options": {"include_usage": True},
            **{self.sends[k]: v for k, v in options.items() if k in self.sends},
        }
        if tools:
            body["tools"] = tools
        return body

    async def _chat(self, model: str, body: dict[str, Any], on_chunk: OnChunk | None) -> Reply:
        content: list[str] = []
        thinking: list[str] = []
        calls: dict[int, dict[str, str]] = {}
        finish = tokens = None
        async for event in self._events("/chat/completions", body, model):
            for choice in event.get("choices") or []:
                delta = choice.get("delta") or {}
                # Servers that send a model's thinking name it one of these.
                said = delta.get("reasoning_content") or delta.get("reasoning")
                for channel, text, parts in (
                    ("thinking", said, thinking),
                    ("content", delta.get("content"), content),
                ):
                    if isinstance(text, str) and text:
                        parts.append(text)
                        if on_chunk:
                            on_chunk(channel, text)
                for call in delta.get("tool_calls") or []:
                    slot = calls.setdefault(
                        int(call.get("index", len(calls))), {"id": "", "name": "", "arguments": ""}
                    )
                    fn = call.get("function") or {}
                    slot["id"] = slot["id"] or str(call.get("id") or "")
                    slot["name"] = slot["name"] or str(fn.get("name") or "")
                    slot["arguments"] += str(fn.get("arguments") or "")
                if choice.get("finish_reason"):
                    finish = choice["finish_reason"]
            if usage := event.get("usage"):
                tokens = usage.get("completion_tokens")
        return {
            "content": "".join(content),
            "thinking": "".join(thinking),
            "tool_calls": [
                {
                    **({"id": c["id"]} if c["id"] else {}),
                    "function": {"name": c["name"], "arguments": forms.parsed(c["arguments"])},
                }
                for _, c in sorted(calls.items())
            ],
            "finish": FINISH.get(finish, finish) if finish else None,
            "tokens": tokens,
        }


def response_format(format: Format, closes: bool = True) -> dict[str, Any]:
    """A JSON reply as the API asks for it: a JSON object, or one held strictly to a schema,
    its objects closed when `closes`."""
    if not isinstance(format, dict):
        return {"type": "json_object"}
    schema = closed(format) if closes else format
    return {
        "type": "json_schema",
        "json_schema": {"name": "reply", "schema": schema, "strict": True},
    }


def without(body: dict[str, Any], message: str) -> bool:
    """Take out of `body` the setting an error names, saying whether there was one. A schema
    strict mode can't hold (OpenAI's needs every object closed) is sent without it, and a
    server that takes no `response_format` is asked without one: the reply is still checked
    (docs/ai/models/replies-and-embeddings.md#json-replies)."""
    if "max_completion_tokens" in message and "max_tokens" in body:
        body["max_completion_tokens"] = body.pop("max_tokens")
        return True
    if "response_format" in body and ("response_format" in message or "schema" in message):
        held = body["response_format"].get("json_schema") or {}
        if held.get("strict"):
            held["strict"] = False
        else:
            del body["response_format"]
        return True
    refusable = ("stream_options", *(v for v in OPTIONS.values() if v != "max_tokens"))
    for setting in refusable:
        if setting in message and setting in body:
            del body[setting]
            return True
    return False


def sent(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The messages as the API takes them: calls with ids and their arguments as JSON text, and
    a message's pictures as parts of it, data URLs."""
    out: list[dict[str, Any]] = []
    for m in forms.paired(messages):
        role = m.get("role") or "user"
        if role == "tool":
            out.append(
                {"role": "tool", "tool_call_id": m["id"], "content": forms.text(m.get("content"))}
            )
            continue
        entry: dict[str, Any] = {"role": role, "content": forms.text(m.get("content") or "")}
        if role == "user" and (shown := forms.pictures(m)):
            entry["content"] = [
                *([{"type": "text", "text": entry["content"]}] if entry["content"] else []),
                *(
                    {"type": "image_url", "image_url": {"url": f"data:{kind};base64,{data}"}}
                    for kind, data in shown
                ),
            ]
        if role == "assistant" and m.get("tool_calls"):
            entry["tool_calls"] = [
                {
                    "id": c["id"],
                    "type": "function",
                    "function": {
                        "name": forms.call_name(c),
                        "arguments": json.dumps(forms.arguments(c), ensure_ascii=False),
                    },
                }
                for c in m["tool_calls"]
            ]
        out.append(entry)
    return out
