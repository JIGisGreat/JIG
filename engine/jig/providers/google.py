"""Google's Gemini API as a provider (docs/ai/models/connections.md), reached natively for its
thinking and the signatures it puts on tool calls, which go back with them.

With thinking on, a model's thoughts are asked for and shown; with it off they aren't asked
for, though a model that always thinks still does."""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from ..messages import msg
from . import messages as forms
from .base import Format, OnChunk, OnCut, Options, ProviderError, Reply
from .service import Refused, Service

# A chat's options as the API names them; `context` is the service's, so it isn't sent.
OPTIONS = {
    "temperature": "temperature",
    "top_p": "topP",
    "top_k": "topK",
    "max_tokens": "maxOutputTokens",
    "stop": "stopSequences",
    "presence_penalty": "presencePenalty",
    "frequency_penalty": "frequencyPenalty",
    "seed": "seed",
}

FINISH = {"STOP": "stop", "MAX_TOKENS": "length"}

# Why a reply ended with nothing in it, as a message with the model and Gemini's reason.
STOPPED = {
    "SAFETY": msg("{model} stopped for safety ({finish})."),
    "RECITATION": msg("{model} stopped as it would have recited its training data ({finish})."),
    "BLOCKLIST": msg("{model} stopped on a blocked term ({finish})."),
    "PROHIBITED_CONTENT": msg("{model} stopped on prohibited content ({finish})."),
    "SPII": msg("{model} stopped on personal information ({finish})."),
    "MALFORMED_FUNCTION_CALL": msg(
        "{model} stopped on a tool call it wrote that Gemini couldn't read ({finish})."
    ),
}


def kinds(model: dict[str, Any]) -> list[str]:
    """What a model is for, from the methods it takes: Gemini's chat models read images too."""
    methods = model.get("supportedGenerationMethods") or []
    out = ["chat", "vision"] if "generateContent" in methods else []
    if "embedContent" in methods:
        out = ["embedding"]
    return out + (["image"] if "predict" in methods else [])


class Google(Service):
    kind = "google"
    label = "Google"
    address = "https://generativelanguage.googleapis.com/v1beta"
    key_variable = "GEMINI_API_KEY"
    options = frozenset(OPTIONS)

    def headers(self) -> dict[str, str]:
        return {"x-goog-api-key": self.key} if self.key else {}

    async def models(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        token = None
        while True:
            params: dict[str, Any] = {"pageSize": 1000, **({"pageToken": token} if token else {})}
            page = await self._send("GET", "/models", params=params)
            out += [
                {
                    "name": str(m.get("name") or "").removeprefix("models/"),
                    "size": None,
                    "family": None,
                    "parameters": None,
                    "quantization": None,
                    "modified": None,
                    "digest": None,
                    "kinds": kinds(m),
                }
                for m in page.get("models") or []
            ]
            if not (token := page.get("nextPageToken")):
                return out

    async def embed(self, model: str, text: str, on_cut: OnCut | None = None) -> list[float]:
        got = await self._send(
            "POST",
            f"/{path(model)}:embedContent",
            model,
            json={"content": {"parts": [{"text": text}]}},
        )
        values = (got.get("embedding") or {}).get("values")
        if not values:
            raise ProviderError(
                "{model} returned no embedding. Is it an embedding model?", model=model
            )
        return values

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
        system, contents = sent(messages)
        config: dict[str, Any] = {OPTIONS[k]: v for k, v in (options or {}).items() if k in OPTIONS}
        if think:
            config["thinkingConfig"] = {"includeThoughts": True}
        if format:
            config["responseMimeType"] = "application/json"
            if isinstance(format, dict):
                config["responseJsonSchema"] = format
        body: dict[str, Any] = {"contents": contents, "generationConfig": config}
        if system:
            body["systemInstruction"] = {"parts": [{"text": system}]}
        if tools:
            body["tools"] = [
                {
                    "functionDeclarations": [
                        {
                            "name": fn.get("name") or "",
                            "description": fn.get("description") or "",
                            "parametersJsonSchema": fn.get("parameters")
                            or {"type": "object", "properties": {}},
                        }
                        for fn in (t.get("function") or t for t in tools)
                    ]
                }
            ]
        while True:
            try:
                return await self._chat(model, body, on_chunk)
            except Refused as e:
                said = e.message.lower() if e.status == 400 else ""
                # A model that can't think answers without; a schema it can't hold is asked
                # for in the prompt alone, and its reply checked
                # (docs/ai/models/replies-and-embeddings.md#json-replies).
                if "thinkingConfig" in config and "thinking" in said:
                    del config["thinkingConfig"]
                elif "responseJsonSchema" in config and "schema" in said:
                    del config["responseJsonSchema"]
                else:
                    raise

    async def _chat(self, model: str, body: dict[str, Any], on_chunk: OnChunk | None) -> Reply:
        content: list[str] = []
        thinking: list[str] = []
        parts: list[dict[str, Any]] = []
        finish = tokens = None
        async for event in self._events(
            f"/{path(model)}:streamGenerateContent", body, model, params={"alt": "sse"}
        ):
            if blocked := (event.get("promptFeedback") or {}).get("blockReason"):
                raise ProviderError(
                    "{name} blocked the prompt ({blocked}).", name=self.name, blocked=blocked
                )
            for candidate in (event.get("candidates") or [])[:1]:
                for part in (candidate.get("content") or {}).get("parts") or []:
                    text = part.get("text")
                    if isinstance(text, str) and text:
                        channel, into = (
                            ("thinking", thinking) if part.get("thought") else ("content", content)
                        )
                        into.append(text)
                        if on_chunk:
                            on_chunk(channel, text)
                    if not part.get("thought") or part.get("thoughtSignature"):
                        parts.append(part)
                finish = candidate.get("finishReason") or finish
            if usage := event.get("usageMetadata"):
                tokens = usage.get("candidatesTokenCount", tokens)
        calls = [p["functionCall"] for p in parts if p.get("functionCall")]
        if not content and not calls and finish in STOPPED:
            raise ProviderError(STOPPED[finish], model=model, finish=finish)
        return {
            "content": "".join(content),
            "thinking": "".join(thinking),
            "tool_calls": [
                {
                    **({"id": c["id"]} if c.get("id") else {}),
                    "function": {"name": c.get("name") or "", "arguments": c.get("args") or {}},
                }
                for c in calls
            ],
            "finish": FINISH.get(finish, finish.lower()) if finish else None,
            "tokens": tokens,
            # Its calls' thought signatures go back with them, which the API requires.
            "state": {"google": parts},
        }


def path(model: str) -> str:
    """A model's resource name: `models/gemini-2.5-flash`, or a tuned model's own."""
    named = model if model.startswith(("models/", "tunedModels/")) else f"models/{model}"
    return quote(named, safe="/-._")


def sent(messages: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    """The system prompt, and the messages as the API's contents: an assistant's as the parts
    it sent when it was this kind's, tool results as a user's turn of function responses, and
    a user's pictures as inline data before its text."""
    system: list[str] = []
    out: list[dict[str, Any]] = []

    def add(role: str, parts: list[dict[str, Any]]) -> None:
        if out and out[-1]["role"] == role:
            out[-1]["parts"] += parts
        else:
            out.append({"role": role, "parts": parts})

    for m in forms.paired(messages):
        role, text = m.get("role"), forms.text(m.get("content") or "")
        if role == "system":
            system.append(text)
        elif role == "tool":
            response = {"name": m.get("tool_name") or "", "response": {"result": text}}
            add("user", [{"functionResponse": response}])
        elif role == "assistant":
            parts = m.get("google") or [
                *([{"text": text}] if text else []),
                *(
                    {"functionCall": {"name": forms.call_name(c), "args": forms.arguments(c)}}
                    for c in m.get("tool_calls") or []
                ),
            ]
            if parts:
                add("model", list(parts))
        elif text or m.get("images"):
            add(
                "user",
                [
                    *({"inline_data": {"mime_type": k, "data": d}} for k, d in forms.pictures(m)),
                    *([{"text": text}] if text else []),
                ],
            )
    return "\n\n".join(s for s in system if s), out
