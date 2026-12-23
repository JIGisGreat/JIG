"""Anthropic's Messages API as a provider (docs/ai/models/connections.md), reached natively for
what its OpenAI-compatible endpoint lacks: thinking, and its blocks kept through tool calls.

Its API version takes no `temperature`, sampling or `seed`, so a chat's are left out: only its
reply's length, stop texts and effort are sent, effort left out for a model that refuses it.
Thinking is asked for as each model takes it: adaptive on current models, a token budget on
older ones, none on those without; with thinking off, a model that always thinks still does,
and isn't shown."""

from __future__ import annotations

import re
from typing import Any

from . import messages as forms
from .base import Format, OnChunk, OnCut, Options, ProviderError, Reply, Unsupported, closed
from .service import Refused, Service

VERSION = "2026-10-21"

# A reply's length when the chat doesn't set one; a model allowed less says so, and is asked
# again with its most.
MAX_TOKENS = 64000

# Ways of asking for thinking, tried in turn until one is taken.
THINKING: tuple[dict[str, Any] | None, ...] = (
    {"type": "adaptive", "display": "summarized"},
    {"type": "enabled"},  # with a budget below the reply's length
    None,
)

FINISH = {"end_turn": "stop", "max_tokens": "length", "tool_use": "tool_calls"}


class Anthropic(Service):
    kind = "anthropic"
    label = "Anthropic"
    address = "https://api.anthropic.com"
    key_variable = "ANTHROPIC_API_KEY"
    options = frozenset({"max_tokens", "stop", "effort"})

    def headers(self) -> dict[str, str]:
        return {"anthropic-version": VERSION, **({"x-api-key": self.key} if self.key else {})}

    async def models(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        after = None
        while True:
            params: dict[str, Any] = {"limit": 1000, **({"after_id": after} if after else {})}
            page = await self._send("GET", "/v1/models", params=params)
            out += [
                {
                    "name": str(m.get("id") or ""),
                    "size": None,
                    "family": None,
                    "parameters": None,
                    "quantization": None,
                    "modified": m.get("created_at"),
                    "digest": None,
                    "kinds": ["chat", "vision"],  # every Claude model reads images
                }
                for m in page.get("data") or []
            ]
            if not page.get("has_more") or not page.get("last_id"):
                return out
            after = page["last_id"]

    async def embed(self, model: str, text: str, on_cut: OnCut | None = None) -> list[float]:
        raise Unsupported(
            "{name} has no embedding models: embed with another connection", name=self.name
        )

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
        system, turns = sent(messages)
        body: dict[str, Any] = {
            "model": model,
            "max_tokens": (options or {}).get("max_tokens") or MAX_TOKENS,
            "messages": turns,
            "stream": True,
        }
        if system:
            body["system"] = system
        if stop := (options or {}).get("stop"):
            body["stop_sequences"] = stop
        config: dict[str, Any] = {}
        if effort := (options or {}).get("effort"):
            config["effort"] = effort
        if isinstance(format, dict):
            # A schema is held, its objects closed as structured outputs require; any JSON is
            # only asked for in the prompt, as is a schema refused
            # (docs/ai/models/replies-and-embeddings.md#json-replies).
            config["format"] = {"type": "json_schema", "schema": closed(format)}
        if config:
            body["output_config"] = config
        if tools:
            body["tools"] = [
                {
                    "name": fn.get("name") or "",
                    "description": fn.get("description") or "",
                    "input_schema": fn.get("parameters") or {"type": "object", "properties": {}},
                }
                for fn in (t.get("function") or t for t in tools)
            ]
        ways = list(THINKING if think else (None,))
        while True:
            thinking = ways[0]
            if thinking and thinking["type"] == "enabled":
                budget = min(16000, body["max_tokens"] // 2)
                thinking = {"type": "enabled", "budget_tokens": budget} if budget >= 1024 else None
            if thinking:
                body["thinking"] = thinking
            else:
                body.pop("thinking", None)
            try:
                return await self._chat(model, body, on_chunk)
            except Refused as e:
                if e.status != 400:
                    raise
                if most := re.search(r"max_tokens: \d+ > (\d+)", e.message):
                    body["max_tokens"] = int(most.group(1))
                elif "thinking" in e.message and len(ways) > 1:
                    ways.pop(0)
                elif not refused_config(body, e.message):
                    raise

    async def _chat(self, model: str, body: dict[str, Any], on_chunk: OnChunk | None) -> Reply:
        blocks: dict[int, dict[str, Any]] = {}
        partial: dict[int, list[str]] = {}  # tool calls' arguments as they stream
        finish = tokens = None
        async for event in self._events("/v1/messages", body, model):
            kind = event.get("type")
            i = int(event.get("index") or 0)
            if kind == "content_block_start":
                blocks[i] = dict(event.get("content_block") or {})
                if blocks[i].get("type") == "tool_use":
                    partial[i] = []
            elif kind == "content_block_delta":
                block, delta = blocks.setdefault(i, {}), event.get("delta") or {}
                for field, channel in (("text", "content"), ("thinking", "thinking")):
                    if isinstance(piece := delta.get(field), str):
                        block[field] = block.get(field, "") + piece
                        if on_chunk and piece:
                            on_chunk(channel, piece)
                if isinstance(signature := delta.get("signature"), str):
                    block["signature"] = block.get("signature", "") + signature
                if isinstance(piece := delta.get("partial_json"), str):
                    partial.setdefault(i, []).append(piece)
            elif kind == "content_block_stop" and i in partial:
                blocks[i]["input"] = forms.parsed("".join(partial.pop(i)))
            elif kind == "message_delta":
                finish = (event.get("delta") or {}).get("stop_reason") or finish
                tokens = (event.get("usage") or {}).get("output_tokens", tokens)
        kept = [b for _, b in sorted(blocks.items()) if b.get("type") != "text" or b.get("text")]
        content = "".join(b.get("text", "") for b in kept if b.get("type") == "text")
        if finish == "refusal" and not content:
            raise ProviderError("{model} declined to answer this.", model=model)
        return {
            "content": content,
            "thinking": "\n\n".join(b["thinking"] for b in kept if b.get("thinking")),
            "tool_calls": [
                {"id": b.get("id"), "function": {"name": b.get("name"), "arguments": b["input"]}}
                for b in kept
                if b.get("type") == "tool_use"
            ],
            "finish": FINISH.get(finish, finish) if finish else None,
            "tokens": tokens,
            # Its thinking, signed, goes back with the calls it made, which the API requires.
            "state": {"anthropic": kept},
        }


def refused_config(body: dict[str, Any], message: str) -> bool:
    """Take out of `output_config` the effort or format an error names, saying whether it did."""
    config = body.get("output_config") or {}
    words = {"effort": ("effort",), "format": ("format", "schema")}
    named = next((k for k in config if any(w in message for w in words.get(k, ()))), None)
    if named is None:
        return False
    del config[named]
    if not config:
        del body["output_config"]
    return True


def sent(messages: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    """The system prompt, and the messages as the API takes them: an assistant's as the blocks
    it sent when it was this kind's, tool results as a user's message of them, and a user's
    pictures as image blocks before its text, as Anthropic advises."""
    system: list[str] = []
    out: list[dict[str, Any]] = []

    def add(role: str, blocks: list[dict[str, Any]]) -> None:
        if out and out[-1]["role"] == role:
            out[-1]["content"] += blocks
        else:
            out.append({"role": role, "content": blocks})

    for m in forms.paired(messages):
        role, text = m.get("role"), forms.text(m.get("content") or "")
        if role == "system":
            system.append(text)
        elif role == "tool":
            add("user", [{"type": "tool_result", "tool_use_id": m["id"], "content": text}])
        elif role == "assistant":
            blocks = m.get("anthropic") or [
                *([{"type": "text", "text": text}] if text else []),
                *(
                    {
                        "type": "tool_use",
                        "id": c["id"],
                        "name": forms.call_name(c),
                        "input": forms.arguments(c),
                    }
                    for c in m.get("tool_calls") or []
                ),
            ]
            if blocks:
                add("assistant", list(blocks))
        elif text or m.get("images"):
            add(
                "user",
                [
                    *(
                        {"type": "image", "source": {"type": "base64", "media_type": k, "data": d}}
                        for k, d in forms.pictures(m)
                    ),
                    *([{"type": "text", "text": text}] if text else []),
                ],
            )
    return "\n\n".join(s for s in system if s), out
