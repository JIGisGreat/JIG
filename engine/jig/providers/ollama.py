"""Ollama's REST API as a provider (docs/ai/models/connections.md). A connection's empty
address is `OLLAMA_HOST`, read as Ollama reads it (`settings.ollama_url`)."""

from __future__ import annotations

import contextlib
import json
from collections.abc import AsyncIterator
from typing import Any

import httpx2 as httpx

from ..counted import Counted
from ..settings import Settings
from . import memory
from .base import (
    Format,
    OnChunk,
    OnCut,
    Options,
    Provider,
    ProviderError,
    Reply,
    Unreachable,
    Unsupported,
    kinds_by_name,
)
from .demand import key
from .ollama_answers import check, same_model, too_long

# Tests replace this with an `httpx.MockTransport`.
TRANSPORT: httpx.AsyncBaseTransport | None = None

# Loading a large model can take minutes before the first token arrives.
TIMEOUT = httpx.Timeout(connect=10.0, read=600.0, write=60.0, pool=10.0)

# What each model version is for, by digest: what Ollama says doesn't change while it doesn't.
KINDS: dict[str, list[str]] = {}
# The KV cache each model version's context takes, and its trained context, by digest, for the
# room it needs to load and the context that fits.
KV: dict[str, tuple[int, int] | None] = {}
TRAINED: dict[str, int | None] = {}
# Ollama's capabilities as the kinds of `types.MODEL_KINDS`.
CAPABILITIES = {
    "completion": "chat",
    "vision": "vision",
    "embedding": "embedding",
    "image": "image",
}

# A chat's options as Ollama names them; `effort` is sent as how it thinks.
OPTIONS = {
    "temperature": "temperature",
    "top_p": "top_p",
    "top_k": "top_k",
    "min_p": "min_p",
    "max_tokens": "num_predict",
    "context": "num_ctx",
    "stop": "stop",
    "repeat_penalty": "repeat_penalty",
    "repeat_last_n": "repeat_last_n",
    "presence_penalty": "presence_penalty",
    "frequency_penalty": "frequency_penalty",
    "seed": "seed",
}


class Ollama(Provider):
    kind = "ollama"
    label = "Ollama"
    found_by = "OLLAMA_HOST"
    manages = True
    options = frozenset({*OPTIONS, "effort"})

    @classmethod
    def default_url(cls, settings: Settings) -> str:
        return settings.ollama_host

    def _client(self) -> httpx.AsyncClient:
        headers = {"Authorization": f"Bearer {self.key}"} if self.key else None
        return Counted(base_url=self.url, timeout=TIMEOUT, transport=TRANSPORT, headers=headers)

    def _unreachable(self, e: Exception) -> ProviderError:
        return Unreachable(
            "Can't reach {name} at {url} ({type}). Is Ollama running? Its address is in "
            "Preferences › AI.",
            name=self.name,
            url=self.url,
            type=type(e).__name__,
        )

    async def _send(self, method: str, path: str, model: str | None = None, **kw) -> Any:
        try:
            async with self._client() as client:
                res = await client.request(method, path, **kw)
        except httpx.TransportError as e:
            raise self._unreachable(e) from e
        check(res, model)
        return res.json()

    async def models(self) -> list[dict[str, Any]]:
        out = []
        for m in (await self._send("GET", "/api/tags")).get("models", []):
            details = m.get("details") or {}
            out.append(
                {
                    "name": m.get("name") or m.get("model") or "",
                    "size": m.get("size"),
                    "family": details.get("family"),
                    "parameters": details.get("parameter_size"),
                    "quantization": details.get("quantization_level"),
                    "modified": m.get("modified_at"),
                    "digest": m.get("digest"),
                }
            )
        return out

    async def kinds(self, model: dict[str, Any]) -> list[str]:
        """From the capabilities `/api/show` lists, asked once per model version; an Ollama too
        old to list them, by the name."""
        digest = str(model.get("digest") or model["name"])
        if digest not in KINDS:
            shown = await self._send(
                "POST", "/api/show", model["name"], json={"model": model["name"]}
            )
            capabilities = shown.get("capabilities")
            if not isinstance(capabilities, list):
                return kinds_by_name(model["name"])
            KINDS[digest] = [k for c, k in CAPABILITIES.items() if c in capabilities]
        return KINDS[digest]

    async def loaded(self) -> list[dict[str, Any]]:
        return [
            {
                "name": m.get("name") or m.get("model") or "",
                "size": int(m.get("size") or 0),
                "vram": int(m.get("size_vram") or 0),
                "context": m.get("context_length"),
                "until": m.get("expires_at"),
            }
            for m in (await self._send("GET", "/api/ps")).get("models", [])
        ]

    async def window(self, model: str) -> int | None:
        """The context window `model` is loaded with now, from /api/ps: what a chat that doesn't
        set one ran in. None when it isn't loaded."""
        here = next((m for m in await self.loaded() if same_model(m["name"], model)), None)
        n = (here or {}).get("context")
        return int(n) if n else None

    async def details(self, model: str) -> dict[str, Any]:
        """From /api/show, asked with `verbose` for the per-layer figures: megabytes, with the
        tokenizer, so callers keep it per model version."""
        shown = await self._send("POST", "/api/show", model, json={"model": model, "verbose": True})
        info = shown.get("model_info") or {}
        details = shown.get("details") or {}
        return {
            "family": details.get("family") or info.get("general.architecture") or "",
            "parameters": details.get("parameter_size") or "",
            "quantization": details.get("quantization_level") or "",
            "format": details.get("format") or "",
            "capabilities": shown.get("capabilities") or [],
            "context_length": memory.context_length(info),
            "kv": memory.kv_cache(info),
        }

    async def embed(self, model: str, text: str, on_cut: OnCut | None = None) -> list[float]:
        """Asked first not to cut the text, so that one too long is known: then it's asked again
        cut, as Ollama cuts one by default, and `on_cut` told."""
        body = {"model": model, "input": text, **self._keep()}
        async with self._using(model, embedding=True):
            try:
                got = await self._send(
                    "POST", "/api/embed", model, json={**body, "truncate": False}
                )
            except ProviderError as e:
                if not too_long(str(e)):
                    raise
                got = await self._send("POST", "/api/embed", model, json=body)
                if on_cut:
                    on_cut(int(got.get("prompt_eval_count") or 0))
        vectors = got.get("embeddings") or []
        if not vectors:
            raise ProviderError(
                "{model} returned no embedding. Is it an embedding model?", model=model
            )
        return vectors[0]

    async def load(self, model: str) -> None:
        embedding = await self._embeds(model)
        async with self._using(model, embedding=embedding):
            await self._load(model, embedding=embedding)

    async def _embeds(self, model: str) -> bool:
        """Whether `model` only embeds, as Ollama lists it."""
        listed = next((m for m in await self.models() if same_model(m["name"], model)), None)
        return listed is not None and await self.kinds(listed) == ["embedding"]

    async def _load(self, model: str, context: int = 0, embedding: bool = False) -> None:
        """Load `model` with nothing to answer: Ollama refuses `/api/generate` for a model that
        only embeds, and loads one through `/api/embed` with no input."""
        body: dict[str, Any] = {"model": model, **self._keep()}
        if context:
            body["options"] = {"num_ctx": context}
        await self._send("POST", "/api/embed" if embedding else "/api/generate", model, json=body)

    def _keep(self) -> dict[str, Any]:
        """On this machine, Keep Models Loaded as Ollama takes it: seconds, or -1 for until
        the room is needed. Elsewhere, its server's own."""
        if self.keep is None:
            return {}
        return {"keep_alive": int(self.keep) if self.keep > 0 else -1}

    @contextlib.asynccontextmanager
    async def _using(
        self, model: str, context: int = 0, embedding: bool = False
    ) -> AsyncIterator[int]:
        """While a call uses `model` on this machine: if it isn't loaded (or is, with another
        context), room is made for it and it's loaded first, so Ollama doesn't load it beside
        what JIG's runtime holds (docs/ai/models/runtime.md#loading-by-demand). Gives the context to
        send: `context`, or a chat model's that fits, with a GPU, when it's 0."""
        if self.demand is None:
            yield context
            return
        value = key(self.connection, model)
        async with self.demand.using(value):
            if await self.demand.shared():
                loaded = await self.loaded()
                here = next((m for m in loaded if same_model(m["name"], model)), None)
                chose = not context and not embedding
                if chose:
                    context = await self._fits(value, model, here) or 0
                if here is None or (context and here["context"] != context):
                    async with self.demand.loading():
                        figures = await self._figures(model)
                        need = context or memory.LEAST_CONTEXT
                        await self.demand.room(
                            value, memory.need(figures[0], need) if figures else 0
                        )
                        await self._load(model, context, embedding)
                    if chose and context:
                        self.demand.chosen[value] = context
                    else:
                        self.demand.chosen.pop(value, None)
            yield context

    async def fitting(self, model: str) -> int | None:
        """On this machine with a GPU, what fits beside the model
        (docs/ai/context.md#the-context-window), which a call that sets no context is sent rather
        than left to Ollama's default of a few thousand tokens. Without a GPU, Ollama's own."""
        if self.demand is None or not await self.demand.shared():
            return None
        here = next((m for m in await self.loaded() if same_model(m["name"], model)), None)
        return await self._fits(key(self.connection, model), model, here)

    async def _fits(self, value: str, model: str, here: dict[str, Any] | None) -> int | None:
        """The context it was loaded with when that was chosen as what fits, else counted now."""
        if (
            here
            and here["context"]
            and self.demand
            and self.demand.chosen.get(value) == here["context"]
        ):
            return int(here["context"])
        figures = await self._figures(model)
        return await self.demand.context(value, *figures) if figures and self.demand else None

    async def _figures(self, model: str) -> tuple[memory.Split, int | None] | None:
        """Where `model`'s memory goes and its trained context, from its size and its details,
        asked once per model version. None when Ollama hasn't the model."""
        listed = next((m for m in await self.models() if same_model(m["name"], model)), None)
        if listed is None:
            return None
        digest = str(listed.get("digest") or model)
        if digest not in KV:
            with contextlib.suppress(ProviderError):
                shape = await self.details(model)
                KV[digest], TRAINED[digest] = shape["kv"], shape["context_length"]
        return memory.Split(int(listed.get("size") or 0), KV.get(digest)), TRAINED.get(digest)

    async def unload(self, model: str) -> None:
        await self._send("POST", "/api/generate", model, json={"model": model, "keep_alive": 0})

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
        sent = {OPTIONS[k]: v for k, v in (options or {}).items() if k in OPTIONS}
        # With Effort, a model that thinks in levels (gpt-oss) is told which.
        how: bool | str = (options or {}).get("effort") or True if think else False
        async with self._using(model, (options or {}).get("context") or 0) as context:
            if context:
                sent["num_ctx"] = context  # every call, or Ollama reloads it with its own
            call = (model, messages, sent, on_chunk, tools, format)
            return await self._chats(think, how, call)

    async def _chats(self, think: bool, how: bool | str, call: tuple[Any, ...]) -> Reply:
        """`_chat` with `call`'s arguments, asked again without what the model refuses."""
        model = call[0]
        try:
            try:
                return await self._chat(how, *call)
            except ProviderError as e:
                # A level it doesn't take: think as it does.
                if isinstance(how, str) and "think" in str(e) and "not support" not in str(e):
                    return await self._chat(True, *call)
                # Ollama refuses "think: true" for models without thinking: answer without it.
                if not (think and "does not support thinking" in str(e)):
                    raise
                return await self._chat(None, *call)
        except ProviderError as e:
            if "does not support tools" in str(e):
                raise Unsupported(
                    "{model} can't use tools: pick a model that can (such as qwen3 or llama3.1), "
                    "or give the agent none",
                    model=model,
                ) from e
            raise

    async def _chat(
        self,
        think: bool | str | None,
        model: str,
        messages: list[dict[str, Any]],
        options: dict[str, Any],
        on_chunk: OnChunk | None,
        tools: list[dict[str, Any]] | None,
        format: Format,
    ) -> Reply:
        body: dict[str, Any] = {"model": model, "messages": messages, "stream": True}
        body.update(self._keep())
        if format:
            body["format"] = format  # "json", or a JSON schema
        if options:
            body["options"] = options
        if think is not None:
            body["think"] = think
        if tools:
            body["tools"] = tools
        content: list[str] = []
        thinking: list[str] = []
        calls: list[dict[str, Any]] = []
        final: dict[str, Any] = {}
        answered = False
        try:
            async with (
                self._client() as client,
                client.stream("POST", "/api/chat", json=body) as res,
            ):
                if res.status_code >= 400:
                    await res.aread()
                    check(res, model)
                answered = True
                async for line in res.aiter_lines():
                    if not line.strip():
                        continue
                    try:
                        chunk = json.loads(line)
                    except ValueError as e:  # a line cut off as the connection dropped
                        raise self._dropped(e) from e
                    if "error" in chunk:
                        raise ProviderError(chunk["error"])
                    msg = chunk.get("message") or {}
                    for channel, parts in (("thinking", thinking), ("content", content)):
                        if text := msg.get(channel):
                            parts.append(text)
                            if on_chunk:
                                on_chunk(channel, text)
                    calls += msg.get("tool_calls") or []
                    if chunk.get("done"):
                        final = chunk
        except httpx.TransportError as e:
            raise (self._dropped(e) if answered else self._unreachable(e)) from e
        return {
            "content": "".join(content),
            "thinking": "".join(thinking),
            "tool_calls": calls,
            "finish": final.get("done_reason"),
            "tokens": final.get("eval_count"),
        }
