"""Models through a connection (docs/ai/models/README.md): listing every connection's models or
one's, those loaded, loading and unloading, embedding, and what a model needs. The model value is
`model_value.py`'s."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Any

from .. import hardware, providers
from ..providers import memory
from ..providers.base import OnCut
from ..providers.demand import key
from ..providers.ollama_answers import same_model
from ..runtimes import embedding
from ..types import MODEL_KINDS
from .base import Cause, Invalid, NotFound, Unavailable
from .model_value import ValueOps


class ModelOps(ValueOps):
    # ── Listing and loaded models (docs/ai/models/nodes.md) ───────────

    def _asked(self, connection: str) -> list[providers.Connection]:
        """The connection named, or with "" every one that may have models."""
        if not connection:
            return self._serving()
        try:
            return [self.connections.get(connection)]
        except LookupError as e:
            raise NotFound(str(e)) from e

    async def list_models(self, connection: str = "", kind: str = "") -> list[dict[str, Any]]:
        """Every connection's models, or one's, of `kind` (any when ""): each one's value, name,
        connection, kinds, size, parameters, quantization, when it changed and, for JIG's, whether
        its llama.cpp loads it, those its service doesn't say as None. One that can't be listed is
        left out, unless it's the one named."""
        if kind and kind not in MODEL_KINDS:
            raise Invalid(
                "there's no kind of model {kind}: they're {list}",
                kind=repr(kind),
                list=", ".join(MODEL_KINDS),
            )
        environ = self.environ()

        async def one(c: providers.Connection) -> list[dict[str, Any]]:
            try:
                if c.key and not environ.get(c.key):
                    raise providers.ProviderError(
                        "{name}'s key variable, {key}, isn't set (Preferences › AI)",
                        name=c.name,
                        key=c.key,
                    )
                found = await self._listed(c, fresh=True)
            except providers.ProviderError as e:
                if connection:
                    raise Unavailable(str(e)) from e
                return []
            return [
                {
                    "value": f"{c.id}:{m['name']}",
                    "name": m["name"],
                    "connection": c.id,
                    "kinds": m["kinds"],
                    **{
                        k: m.get(k)
                        for k in ("size", "parameters", "quantization", "modified", "loads")
                    },
                }
                for m in sorted(found, key=lambda m: m["name"])
                if not kind or kind in m["kinds"]
            ]

        found = await asyncio.gather(*(one(c) for c in self._asked(connection)))
        return [m for listed in found for m in listed]

    async def embed(
        self,
        model: str,
        text: str,
        on_progress: Callable[[dict[str, Any]], None] | None = None,
        cause: Cause | None = None,
        on_cut: OnCut | None = None,
    ) -> list[float]:
        """A text's vector. JIG's own embedding model is downloaded the first time it's needed,
        `on_progress` saying how far (docs/ai/models/runtime.md#the-embedding-model); `on_cut` is
        told when the text was too long and only its beginning was embedded."""
        chosen = await self.model(model, "embedding")
        if chosen.value == embedding.VALUE:
            await self.embedding_model(on_progress, cause)
        return await chosen.provider.embed(chosen.name, text, on_cut)

    async def loaded_models(self, connection: str = "") -> list[dict[str, Any]]:
        """The models loaded now by every connection that loads them, or by one: each one's
        name, model value and connection, memory in bytes (`size`, and how much is `vram`), its
        context length and when it'll be unloaded (`until`). One that can't say is left out,
        unless it's the one named or none could."""
        found, failed, asked = await self.loaded_now(connection)
        if failed and (connection or len(failed) == asked):
            raise Unavailable("; ".join(str(e) for _, e in failed))
        return found

    async def loaded_now(
        self, connection: str = ""
    ) -> tuple[list[dict[str, Any]], list[tuple[str, providers.ProviderError]], int]:
        """As `loaded_models`, never failing for one that can't say: the models known, each such
        connection's id and why, and how many were asked. What the editor reads every few
        seconds, so a server that's off isn't an error there."""
        asked = [
            c for c in self._asked(connection) if connection or providers.KINDS[c.kind].manages
        ]

        async def one(c: providers.Connection) -> list[dict[str, Any]] | providers.ProviderError:
            try:
                found = await self._provider(c).loaded()
            except providers.ProviderError as e:
                return e
            return [{**m, "value": f"{c.id}:{m['name']}", "connection": c.id} for m in found]

        got = await asyncio.gather(*(one(c) for c in asked))
        found = [m for listed in got if not isinstance(listed, Exception) for m in listed]
        failed = [
            (c.id, e)
            for c, e in zip(asked, got, strict=True)
            if isinstance(e, providers.ProviderError)
        ]
        return found, failed, len(asked)

    async def load_model(self, model: str, cause: Cause | None = None) -> str:
        """Load a model now, so the run that needs it doesn't wait (Ollama's, or a worker for
        JIG's own, docs/ai/models/runtime.md#workers): the model value loaded."""
        chosen = await self.model(model, "chat")
        await self._loading(chosen.provider.load(chosen.name))
        self._done(f"Loaded {chosen.value}", cause, model=chosen.value)
        return chosen.value

    async def unload_model(self, model: str, cause: Cause | None = None) -> str:
        """Unload a model, giving its memory back (stopping JIG's worker): the model value."""
        chosen = await self.model(model, "chat")
        await self._loading(chosen.provider.unload(chosen.name))
        self._done(f"Unloaded {chosen.value}", cause, model=chosen.value)
        return chosen.value

    @staticmethod
    async def _loading(doing: Any) -> None:
        try:
            await doing
        except providers.Unsupported as e:
            raise Invalid(str(e)) from e
        except providers.ProviderError as e:
            raise Unavailable(str(e)) from e

    async def model_info(self, model: str) -> dict[str, Any]:
        """A model's details and what it costs to run (docs/editors/agents.md#sidebar-n): its
        size, parameters, quantization, capabilities and trained context; whether it's loaded and
        where; the KV cache each token of context takes, at its type, and the weights on the GPU,
        by its settings (docs/ai/models/model-settings.md); for one of JIG's, where it came from
        (`origin`, docs/ai/models/model-store.md#where-a-model-came-from) and the user's `notes`;
        and, when its connection runs on this machine, the GPU's memory and system memory, and the
        largest context that fits beside the model, in system memory alone when none of it is on the
        GPU."""
        chosen = await self.model(model, "chat")
        connection, provider, model = chosen.connection, chosen.provider, chosen.name
        settings = self.settings()
        local = connection.is_local(settings)
        try:
            installed = next(
                (m for m in await provider.models() if same_model(m["name"], model)), None
            )
            if installed is None:
                pull = (
                    f" Pull it with `ollama pull {model}`." if connection.kind == "ollama" else ""
                )
                raise NotFound(
                    "{name} has no model {model}.{pull}",
                    name=connection.name,
                    model=repr(model),
                    pull=pull,
                )
            # A model's shape doesn't change while the model doesn't, and asking for it can
            # send megabytes: once per model version.
            digest = str(installed.get("digest") or model)
            shape = self._model_shapes.get(digest)
            if shape is None:
                try:
                    shape = await provider.details(model)
                except providers.Unsupported:  # an online service's: what its list says
                    shape = {
                        **{k: installed.get(k) for k in ("family", "parameters", "quantization")},
                        "format": None,
                        "capabilities": None,
                        "context_length": None,
                        "kv": None,
                    }
                self._model_shapes[digest] = shape
            try:
                running = await provider.loaded()
            except providers.Unsupported:
                running = []
            disk = int(installed.get("size") or 0)
            # Where its memory goes, by its settings: they change without the model.
            split = await provider.split(model, disk, shape["kv"])
        except providers.ProviderError as e:
            raise Unavailable(str(e)) from e
        here = next((m for m in running if same_model(m["name"], model)), None)
        kv = split.whole_kv
        trained = shape["context_length"]
        loaded = None
        if here:
            # JIG's runtime puts what its settings say in system memory, and its VRAM holds its
            # cache and working memory too; of Ollama's, what isn't in VRAM is.
            if connection.kind == "jig":
                gpu = not memory.on_cpu(split, here["vram"] or None)
                ram = memory.in_ram(split, here.get("context") or 0, gpu)
            else:
                ram = max(0, here["size"] - here["vram"])
            loaded = {**here, "ram": ram}
            del loaded["name"]
        out: dict[str, Any] = {
            "model": model,
            "value": chosen.value,
            "connection": connection.name,
            "kind": connection.kind,
            "size": disk,
            **{k: v for k, v in shape.items() if k != "kv"},
            "kv_per_token": kv[0] if kv else None,
            "kv_fixed": kv[1] if kv else None,
            "kv_type": split.kv_type if kv else None,
            "gpu_size": split.gpu,
            "loaded": loaded,
            "origin": self.model_origin(model) if connection.kind == "jig" else None,
            "notes": self.model_notes(model) if connection.kind == "jig" else "",
            "local": local,
            "gpus": None,
            "memory": None,
            "fit": None,
            "other_models": 0,
        }
        if not local:
            out["why_no_fit"] = f"{connection.name} isn't on this machine (Preferences › AI)"
            return out
        gpus = await asyncio.to_thread(hardware.gpus)
        out["gpus"] = gpus
        out["memory"] = await asyncio.to_thread(hardware.memory)
        if not gpus and not out["memory"]:
            out["why_no_fit"] = "This machine's memory can't be read"
        elif not kv or not kv[0]:
            out["why_no_fit"] = "The model doesn't say how big its context memory is"
        else:
            # Its own memory once it's loaded is free for it, and so are the other models that
            # could be unloaded for it, as loading by demand counts them.
            others, unloadable = await self.demand.held(key(connection.id, model))
            out["other_models"] = others if gpus else 0
            own = loaded["vram"] if loaded else 0
            own_ram = loaded["ram"] if loaded else 0
            free = own + unloadable if gpus else 0
            out["fit"] = memory.fit(split, trained, gpus, free, out["memory"], own_ram)
        return out
