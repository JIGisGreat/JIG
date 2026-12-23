"""JIG's own runtime as a connection (docs/ai/models/runtime.md): the models in JIG's
models folder, each loaded into a worker process of its own and unloaded by stopping it, so the
nodes don't know a model is local. Always there, offering nothing until a runtime is installed.

A worker is llama.cpp's `llama-server`, which speaks OpenAI's API, so chatting and embedding go
through the OpenAI-compatible adapter (`llama.py`), with llama.cpp's own settings beside OpenAI's.
A model not loaded is loaded for the call, as Ollama does.

An image model's file (`vae/ae.safetensors`) is a part PyTorch's worker loads
(docs/ai/models/image-runtime.md), listed loaded with the rest; `parts.py` makes them ready
and makes room."""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

import httpx2 as httpx

from .. import hardware
from ..messages import Message, msg
from ..runtimes import Runtime, Worker, WorkerError, gguf
from ..runtimes.pytorch.files import is_part
from . import memory
from .base import Format, OnChunk, OnCut, Options, ProviderError, Reply, Unsupported
from .demand import key
from .llama import Llama
from .parts import ImageParts

if TYPE_CHECKING:
    from ..runtimes.pytorch import PyTorch

# What a file is for, as the model value's kinds: an adapter (LoRA) is for none on its own.
KINDS = {"chat": ["chat"], "embedding": ["embedding"]}
# A file that isn't for what it was asked to do, as a message with its name.
UNSUITED = {
    "chat": msg("{model} isn't a chat model, so it can't chat"),
    "embedding": msg("{model} isn't an embedding model, so it can't embed texts"),
}
# The most context an embedding model runs with: its whole text is one batch, whose working
# memory grows with it, and one trained for more is rarely given texts that long.
EMBEDDING_CONTEXT = 8192
# A text's start and end tokens, which the worker adds to what it's given.
SPECIAL_TOKENS = 2


class Jig(ImageParts):
    kind = "jig"
    label = "JIG"
    manages = True
    addable = False
    options = frozenset({*Llama.sends, "effort", "context"})

    def __init__(
        self,
        name: str,
        url: str,
        key: str | None = None,
        runtime: Runtime | None = None,
        images: PyTorch | None = None,
    ):
        super().__init__(name, url, key, images)
        self.runtime = runtime

    def _runtime(self) -> Runtime:
        if self.runtime is None:
            raise ProviderError("{name} has no runtime here", name=self.name)
        return self.runtime

    async def models(self) -> list[dict[str, Any]]:
        if self.runtime is None:
            return []
        found = []
        for m in self.runtime.models():
            shape = gguf.describe(await self.runtime.header(m))
            found.append(
                {
                    "name": m["name"],
                    "size": m["size"],
                    "family": shape["family"] or None,
                    "parameters": shape["parameters"] or None,
                    "quantization": shape["quantization"] or gguf.quantization(m["name"]) or None,
                    "kinds": [
                        *KINDS.get(shape["kind"], []),
                        *(["vision"] if m["projector"] else []),
                    ],
                    "modified": datetime.fromtimestamp(m["modified"], UTC).isoformat(),
                    "digest": f"{m['path']}:{m['size']}:{m['modified']}",
                    "loads": shape["loads"],
                }
            )
        return found

    async def details(self, model: str) -> dict[str, Any]:
        """From the file's own header, as Ollama's /api/show gives the same figures."""
        m = self._runtime().model(model)
        if m is None:
            raise ProviderError("{name} has no model {model}", name=self.name, model=repr(model))
        meta = await self._runtime().header(m)
        shape = gguf.describe(meta)
        return {
            "family": shape["family"],
            "parameters": shape["parameters"],
            "quantization": shape["quantization"] or gguf.quantization(model),
            "format": "gguf",
            "capabilities": [
                *shape["capabilities"],
                *(["vision"] if self._runtime().projector(model) else []),
            ],
            "context_length": memory.context_length(meta),
            "kv": memory.kv_cache(meta),
            "loads": shape["loads"],
            "image": shape["image"],
        }

    async def split(self, model: str, size: int, kv: tuple[int, int] | None) -> memory.Split:
        """By its settings and its tensors (docs/ai/models/model-settings.md)."""
        runtime = self._runtime()
        m = runtime.model(model)
        if m is None:
            raise ProviderError("{name} has no model {model}", name=self.name, model=repr(model))
        return memory.split(await runtime.header(m), size, runtime.settings.get(model))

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
        options = {**(options or {})}
        context = options.pop("context", 0)
        async with self._call(model, "chat", context) as w:
            llama = Llama(self.name, f"{w.url}/v1", w.key)
            return await llama.chat(
                model,
                messages,
                options=options,
                think=think,
                on_chunk=on_chunk,
                tools=tools,
                format=format,
            )

    async def embed(self, model: str, text: str, on_cut: OnCut | None = None) -> list[float]:
        async with self._call(model, "embedding") as w:
            text = await self._within(w, text, on_cut)
            return await Llama(self.name, f"{w.url}/v1", w.key).embed(model, text)

    async def _within(self, w: Worker, text: str, on_cut: OnCut | None) -> str:
        """`text`, cut to the tokens its worker's context holds, as Ollama cuts a text too long
        to embed, and `on_cut` told (docs/ai/models/runtime.md#workers)."""
        if not w.context:
            return text
        room = w.context - SPECIAL_TOKENS
        try:
            async with httpx.AsyncClient(base_url=w.url, headers=w.headers, timeout=60.0) as c:
                tokens = (await c.post("/tokenize", json={"content": text})).json()["tokens"]
                if len(tokens) <= room:
                    return text
                cut = await c.post("/detokenize", json={"tokens": tokens[:room]})
                text = cut.json()["content"]
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as e:
            raise ProviderError(
                "{model} couldn't count the text's tokens: {error}", model=w.model, error=e
            ) from e
        if on_cut:
            on_cut(room)
        return text

    @contextlib.asynccontextmanager
    async def _call(self, model: str, kind: str, context: int = 0) -> AsyncIterator[Worker]:
        """A call on `model`'s worker, loaded for `kind` if it isn't, and in flight on it until
        the call ends, so a restart waits for it. Nothing awaits between the worker found and
        the call counted, so no restart comes between them."""
        async with self.using(model):
            w = await self._worker(model, kind, context)
            with self._runtime().workers.use(w):
                yield w

    def using(self, model: str) -> contextlib.AbstractAsyncContextManager[None]:
        """While a call uses `model`, or an image node's step a part: its worker stopped once
        it's left unused for Keep Models Loaded (docs/ai/models/runtime.md#loading-by-demand), or
        the part unloaded."""
        if self.demand is None:
            return contextlib.nullcontext()
        if is_part(model):
            images = self._images()
            return self.demand.using(key(self.connection, model), lambda: images.unload(model))
        workers = self._runtime().workers
        return self.demand.using(key(self.connection, model), lambda: workers.stop(model))

    async def _worker(self, model: str, kind: str, context: int = 0) -> Worker:
        """The worker running `model`, loaded if it isn't, once it's said to be for `kind`."""
        runtime = self._runtime()
        found = runtime.model(model)
        if found is None:
            raise ProviderError("{name} has no model {model}", name=self.name, model=repr(model))
        is_for = gguf.kind(await runtime.header(found))
        if is_for != kind:
            raise Unsupported(UNSUITED[kind], model=model)
        return await self._start(model, found, is_for == "embedding", context)

    async def _start(
        self, model: str, found: dict[str, Any], embedding: bool, context: int = 0
    ) -> Worker:
        """Its worker, started if it isn't, or restarted for a `context` it doesn't run with, or
        for settings changed since, once the calls in flight on it are done
        (docs/ai/models/runtime.md#workers). A chat model not asked for a context runs with what
        fits beside the others; an embedding model with its own, up to `EMBEDDING_CONTEXT`, on the
        CPU when the GPU has no room. Room is made first
        (docs/ai/models/runtime.md#loading-by-demand)."""
        runtime = self._runtime()
        if runtime.installed() is None:
            raise ProviderError(
                "{name} can't load {model}: install llama.cpp under Runtimes, in "
                "Preferences › System",
                name=self.name,
                model=model,
            )
        try:
            # An embedding model has none: JIG runs it as embeddings need, on the GPU or not.
            flags = () if embedding else tuple(runtime.load_args(model))
            asked = None if embedding else flags
            if running := self._running(model, context, asked):
                return running
            meta = await runtime.header(found)
            kv, trained = memory.kv_cache(meta), memory.context_length(meta)
            if embedding and trained:
                context = min(trained, EMBEDDING_CONTEXT)
            value = key(self.connection, model)

            def waiting(calls: int) -> None:
                if self.demand is not None:
                    n = "call on it is" if calls == 1 else f"{calls} calls on it are"
                    self.demand.said(f"Restarting {value} once the {n} done")

            loading = self.demand.loading if self.demand else contextlib.nullcontext
            while True:
                if running := self._running(model, context, asked):  # loaded by a call before
                    return running
                # The wait is outside the loading lock: it can be long.
                async with runtime.workers.retire(model, waiting), loading():
                    if running := self._running(model, context, asked):
                        return running
                    if runtime.workers.in_use(model):  # a call began on one started meanwhile
                        continue
                    await runtime.workers.stop(model)  # one running with another context
                    if self.demand is None:
                        return await runtime.workers.start(
                            model, found["path"], embedding, context or None, flags
                        )
                    split = (
                        memory.Split(found["size"], kv)  # run as embeddings need
                        if embedding
                        else memory.split(meta, found["size"], runtime.settings.get(model))
                    )
                    chose = not context and not embedding
                    if chose:
                        context = await self.demand.context(value, split, trained) or 0
                    need = memory.need(split, context or trained)
                    if not await self.demand.room(value, need, unload=not embedding):
                        flags = ("--n-gpu-layers", "0")  # small: it unloads no chat model
                    started = await runtime.workers.start(
                        model, found["path"], embedding, context or None, flags
                    )
                    if chose and started.context:
                        self.demand.chosen[value] = started.context
                    else:
                        self.demand.chosen.pop(value, None)
                    return started
        except WorkerError as e:
            raise ProviderError(str(e)) from e

    def _running(self, model: str, context: int, flags: tuple[str, ...] | None) -> Worker | None:
        """Its worker, if one is running with `context` (any, when 0) and the `flags` of its
        settings (any, when None), and isn't retiring."""
        w = self._runtime().workers.running.get(model)
        alive = w is not None and w.process.returncode is None and not w.retiring
        same = w is not None and (not context or w.context == context) and flags in (None, w.args)
        return w if w and alive and same else None

    async def reload(self, model: str) -> bool:
        """Restart `model`'s worker with its settings as they are now, once the calls in flight
        on it are done (docs/ai/models/model-settings.md): in the context a call set, or with
        what fits chosen again, since the settings change what does. False when it isn't
        loaded."""
        runtime = self._runtime()
        w, found = runtime.workers.running.get(model), runtime.model(model)
        if w is None or w.process.returncode is not None or found is None:
            return False
        context = w.context or 0
        if self.demand is not None:
            value = key(self.connection, model)
            self.demand.said(f"Restarting {value} for its new settings")
            if self.demand.chosen.get(value) == context:
                context = 0
        async with self.using(model):
            await self._start(model, found, False, context)
        return True

    async def loaded(self) -> list[dict[str, Any]]:
        runtime = self._runtime()
        alive = runtime.workers.alive()

        def until(name: str) -> str | None:
            return self.demand.until_iso(key(self.connection, name)) if self.demand else None

        parts = self.images.loaded(until) if self.images else []
        if not alive:
            return parts
        vram = await asyncio.to_thread(hardware.gpu_processes)
        sizes = {m["name"]: m["size"] for m in runtime.models()}
        return [*(runtime.workers.describe(w, vram, until(w.model), sizes) for w in alive), *parts]

    async def window(self, model: str) -> int | None:
        w = self._runtime().workers.running.get(model)
        return w.context if w else None

    async def fitting(self, model: str) -> int | None:
        """The context its worker runs with, or would load with now."""
        runtime = self._runtime()
        w, found = runtime.workers.running.get(model), runtime.model(model)
        if w is not None and w.context and w.process.returncode is None:
            return w.context
        if self.demand is None or found is None or is_part(model):
            return None
        meta = await runtime.header(found)
        if gguf.kind(meta) == "embedding":
            return None
        split = memory.split(meta, found["size"], runtime.settings.get(model))
        trained = memory.context_length(meta)
        return await self.demand.context(key(self.connection, model), split, trained)

    async def load(self, model: str) -> None:
        if is_part(model):
            async with self.using(model):
                await self.ready(model)
            return
        runtime = self._runtime()
        found = runtime.model(model)
        if found is None:
            raise ProviderError("{name} has no model {model}", name=self.name, model=repr(model))
        embedding = gguf.kind(await runtime.header(found)) == "embedding"
        async with self.using(model):
            await self._start(model, found, embedding)

    async def unload(self, model: str) -> None:
        try:
            done = await (
                self._images().unload(model)
                if is_part(model)
                else self._runtime().workers.stop(model)
            )
        except WorkerError as e:
            raise ProviderError(str(e)) from e
        if not done:
            raise ProviderError("{name} hasn't loaded {model}", name=self.name, model=model)
        if self.demand is not None:
            self.demand.forget(key(self.connection, model))

    async def test(self) -> Message:
        runtime = self._runtime()
        info = runtime.installed()
        if info is None:
            raise ProviderError(
                "No runtime is installed: install llama.cpp under Runtimes, in "
                "Preferences › System."
            )
        n = len(runtime.models())
        build, label = info.get("build"), info.get("label")
        if n == 1:
            return Message(
                "llama.cpp {build} ({label}) is installed, with 1 model.", build=build, label=label
            )
        return Message(
            "llama.cpp {build} ({label}) is installed, with {n} models.",
            build=build,
            label=label,
            n=n,
        )
