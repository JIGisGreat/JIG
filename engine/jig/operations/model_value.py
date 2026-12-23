"""The model value (docs/ai/models/connections.md#the-model-value): what a value names and the
connection it's on, every connection's models by kind as the picker lists them, and the default of
each kind."""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from typing import Any

from .. import providers
from ..providers.base import kinds_by_name
from ..providers.ollama_answers import same_model
from ..runtimes import embedding
from ..runtimes.pytorch import headers
from ..types import DEFAULT_KINDS, MODEL_KINDS
from .base import Cause, Invalid, NotFound, Unavailable
from .downloads import DownloadOps

# How long a connection's list of models is kept for finding a bare name's connection, so a chat
# doesn't ask every service before each reply. The picker asks afresh each time it opens.
LISTED_FOR = 60.0

# The default kind an image loader's file comes from when it's left empty, by the loader's folder:
# the image model's, a diffusion model or a checkpoint, and the parts a diffusion model needs.
IMAGE_DEFAULTS = {
    "diffusion_models": "image",
    "checkpoints": "image",
    "text_encoders": "text_encoder",
    "vae": "vae",
}


@dataclass(frozen=True)
class Chosen:
    """What a model value names: its connection, the provider made from it, and the model's own
    name there."""

    connection: providers.Connection
    provider: providers.Provider
    name: str

    @property
    def value(self) -> str:
        return f"{self.connection.id}:{self.name}"


class ValueOps(DownloadOps):
    # ── The model value (docs/ai/models/connections.md#the-model-value) ─────────────────

    def default_models(self, project: str | None = None) -> dict[str, str]:
        """The default model value of each kind, "" for none: in `project` when it's given (its
        own, or Preferences' where it sets none), otherwise in the current project."""
        if project is not None:
            with self.scoped(project):
                return self.default_models()
        found = self.overrides.get(self.scope())
        own = found.default_models if found else {}
        return {k: own.get(k) or self.connections.defaults.get(k, "") for k in DEFAULT_KINDS}

    def used_models(self, project: str | None = None) -> dict[str, str]:
        """What an empty model field uses, by kind: the default, or for embedding without one
        JIG's own (docs/ai/models/runtime.md#the-embedding-model); "" for none."""
        used = self.default_models(project)
        used["embedding"] = used["embedding"] or embedding.VALUE
        return used

    def image_parts_needed(self, project: str | None = None) -> list[str]:
        """The default kinds the default image model needs set beside it: a diffusion model's text
        encoder and VAE, as the image nodes load them (`headers.parts_needed`); none for a
        checkpoint, which has its own, nor for a connection's image model."""
        folder = image_folder(self.default_models(project)["image"])
        return [IMAGE_DEFAULTS[k] for k in headers.parts_needed(folder)]

    def default_image_file(self, kind: str) -> str:
        """The file an image loader of `kind` (its folder) left empty loads: the default image
        model when it's one of that folder's, or the default text encoder or VAE, a file in
        theirs (docs/ai/models/connections.md#the-model-value)."""
        names = {"diffusion_models": "diffusion model", "checkpoints": "checkpoint"}
        defaults = self.default_models()
        if IMAGE_DEFAULTS[kind] != "image":
            file = defaults[IMAGE_DEFAULTS[kind]]
            if not file:
                raise Invalid(
                    "Choose a {kind}'s file, or set a default {kind} in Preferences › AI › "
                    "Default Models",
                    kind="text encoder" if kind == "text_encoders" else "VAE",
                )
            return file
        value = defaults["image"]
        if not value:
            raise Invalid(
                "Choose a {kind}'s file, or set a default image model in Preferences › AI › "
                "Default Models",
                kind=names[kind],
            )
        if image_folder(value) != kind:
            raise Invalid(
                "The default image model, {value}, isn't a {kind}: choose a file, or use the "
                "loader for what it is",
                value=value,
                kind=names[kind],
            )
        return value.removeprefix("jig:")

    def used_image_files(self) -> dict[str, dict[str, str]]:
        """What each image loader's File left empty loads, by its folder, as `default_image_file`
        finds it: `{file}`, or `{other}`, the folder of a default image model that's for the
        other loader, or nothing. The editor shows it as a model field shows its default."""
        found: dict[str, dict[str, str]] = {}
        for kind, of in IMAGE_DEFAULTS.items():
            try:
                found[kind] = {"file": self.default_image_file(kind).removeprefix(kind + "/")}
            except Invalid:
                other = image_folder(self.default_models()["image"]) if of == "image" else ""
                found[kind] = {"other": other} if other else {}
        return found

    def set_default_model(
        self, kind: str, model: str, cause: Cause | None = None, project: str | None = None
    ) -> dict[str, str]:
        """Set Preferences' default model of `kind`, or `project`'s; a run or an agent sets
        its own project's when it's in one. Empty clears it: a project's then uses
        Preferences'."""
        p = self._settings_of(project, cause)
        if p is not None:
            self._set_project_default(p, kind, model or "", cause)
            return self.default_models(p.key)
        try:
            self.connections.set_default(kind, model or "")
        except ValueError as e:
            raise Invalid(str(e)) from e
        said = (
            f"Set the default {kind} model to “{model.strip()}”"
            if model.strip()
            else (f"Cleared the default {kind} model")
        )
        self._done(said, cause)
        self._changed("connections")
        with self.scoped(None):
            return self.default_models()

    def _serving(self) -> list[providers.Connection]:
        """The connections that may have a model: JIG's own only once it has one, so an install
        with one other connection still finds a bare name without asking."""
        return [c for c in self.connections.items if c.kind != "jig" or self.runtime.models()]

    def _chosen(self, c: providers.Connection, name: str) -> Chosen:
        if c.key:
            self.unlocked(c.key)
        return Chosen(c, self._provider(c), name)

    async def _listed(self, c: providers.Connection, fresh: bool = False) -> list[dict[str, Any]]:
        """A connection's models, each with its `kinds`, kept for `LISTED_FOR` (a failure too,
        so an unreachable service doesn't hold up every run)."""
        environ = self.environ()
        key = (c.address(self.settings()), c.key, bool(c.key and environ.get(c.key)))
        kept = self._model_lists.get(c.id)
        if kept and not fresh and kept[0] == key and time.monotonic() - kept[1] < LISTED_FOR:
            if isinstance(kept[2], providers.ProviderError):
                raise kept[2]
            return kept[2]
        provider = self._provider(c)

        async def kinds(m: dict[str, Any]) -> list[str]:
            try:
                return await provider.kinds(m)
            except providers.ProviderError:
                return kinds_by_name(m["name"])

        try:
            found = await provider.models()
            for m, k in zip(found, await asyncio.gather(*(kinds(m) for m in found)), strict=True):
                m["kinds"] = k
        except providers.ProviderError as e:
            self._model_lists[c.id] = (key, time.monotonic(), e)
            raise
        self._model_lists[c.id] = (key, time.monotonic(), found)
        return found

    async def model_catalogue(self, kind: str = "", fresh: bool = False) -> list[dict[str, Any]]:
        """Every connection's models, in the connections' order, as the picker lists them: each
        connection's `{connection, name, kind, label, models, error?}`, a model's `{name, value,
        kinds, detail}`, only those of `kind` when it's given. A connection that can't be listed
        says why instead. JIG's own is listed even before it has a model, so the picker can say
        where to add one; its image models are files, which no model value names: for `image`,
        its group says so (`files`), so the picker can point at Image Model Info
        (docs/ai/models/connections.md#the-model-value)."""
        if kind and kind not in MODEL_KINDS:
            raise Invalid(
                "there's no kind of model {kind}: they're {list}",
                kind=repr(kind),
                list=", ".join(MODEL_KINDS),
            )
        environ = self.environ()

        def empty(c: providers.Connection) -> dict[str, Any]:
            label = providers.KINDS[c.kind].label
            return {
                "connection": c.id,
                "name": c.name,
                "kind": c.kind,
                "label": label,
                "models": [],
            }

        async def one(c: providers.Connection) -> dict[str, Any]:
            group = empty(c)
            if c.key and not environ.get(c.key):
                group["error"] = f"Its key's variable, {c.key}, isn't set (Preferences › AI)"
                return group
            try:
                found = await self._listed(c, fresh)
            except providers.ProviderError as e:
                group["error"] = str(e)
                return group
            for m in sorted(found, key=lambda m: m["name"]):
                if kind and kind not in m["kinds"]:
                    continue
                detail = " · ".join(d for d in (m.get("parameters"), m.get("quantization")) if d)
                group["models"].append(
                    {
                        "name": m["name"],
                        "value": f"{c.id}:{m['name']}",
                        "kinds": m["kinds"],
                        "detail": detail,
                    }
                )
            return group

        groups = list(await asyncio.gather(*(one(c) for c in self._serving())))
        # JIG's own is listed before it has a model, so the picker can say where to add one;
        # for `image`, its group says its models are files.
        jig = next(c for c in self.connections.items if c.kind == "jig")
        own = next((g for g in groups if g["connection"] == jig.id), None)
        if own is None:
            groups.insert(0, own := empty(jig))
        if kind == "image":
            own["files"] = True
        return groups

    async def model(self, value: str, kind: str = "chat") -> Chosen:
        """The model a model value names (docs/ai/models/connections.md#the-model-value):
        `connection:name`; a bare name, as whichever connection has it (the only one, without
        asking); or empty, the default of `kind`, for embedding JIG's own when none is set."""
        return self._chosen(*await self._named(value, kind))

    async def model_connection(self, value: str, kind: str = "chat") -> dict[str, str] | None:
        """The connection a model value is on, as `model()` finds it, without reading its key:
        its `{id, name, kind, label}`, or None when no connection is found for it. The editor
        asks it to dim the options that connection doesn't send."""
        try:
            c, _ = await self._named(value, kind)
        except (Invalid, NotFound, Unavailable):
            return None
        return {"id": c.id, "name": c.name, "kind": c.kind, "label": providers.KINDS[c.kind].label}

    async def _named(self, value: str, kind: str) -> tuple[providers.Connection, str]:
        """`model()`'s connection and the model's name there."""
        value = (value or "").strip()
        if not value:
            value = self.used_models().get(kind, "")
            if not value:
                raise Invalid(
                    "Choose a model, or set a default {kind} model in Preferences › AI", kind=kind
                )
        head, colon, rest = value.partition(":")
        every = self.connections.items
        named = next((c for c in every if c.id == head), None) if colon and rest else None
        if named is not None:
            return named, rest
        items = self._serving()
        if not items:
            raise Unavailable(
                "There's no model yet: add one of JIG's own in Preferences › AI › Add Model, or "
                "a model provider in Model Providers"
            )
        if len(items) == 1:
            return items[0], value
        environ = self.environ()
        unasked: list[str] = []
        for c in items:
            if c.key and not environ.get(c.key):
                continue
            try:
                found = await self._listed(c)
            except providers.ProviderError:
                unasked.append(c.name)
                continue
            have = next((m["name"] for m in found if same_model(m["name"], value)), None)
            if have is not None:
                return c, have
        but = f" ({', '.join(unasked)} couldn't be asked)" if unasked else ""
        raise NotFound(
            "No connection has a model {name}{but}. Choose one from the list, or name its "
            "connection, as in {id}:{model}",
            name=repr(value),
            but=but,
            id=items[0].id,
            model=value,
        )


def image_folder(value: str) -> str:
    """The folder of JIG's image models a model value names a file in (`jig:checkpoints/x.
    safetensors`, or without `jig:`), "" for any other value."""
    value = (value or "").strip()
    head, colon, rest = value.partition(":")
    if colon and head != "jig":
        return ""
    folder, slash, _ = (rest if colon else value).partition("/")
    return folder if slash and folder in IMAGE_DEFAULTS else ""
