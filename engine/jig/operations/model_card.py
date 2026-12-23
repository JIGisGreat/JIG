"""What a model's details in Preferences › AI › Models show and edit: where one of JIG's models
came from (docs/ai/models/model-store.md#where-a-model-came-from), the user's notes on it
(docs/ai/models/model-store.md#notes), and a chat model's settings
(docs/ai/models/model-settings.md)."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from .. import providers
from ..providers.jig import Jig
from ..runtimes import SettingError, gguf, licences, origins
from ..runtimes.pytorch import is_part
from .base import Cause, Invalid, NotFound
from .image_files import ImageFileOps


class ModelCardOps(ImageFileOps):
    @property
    def _models_folder(self) -> Path:
        return self.runtime.models_folder

    def _models_changed(self, **fields: Any) -> None:
        self._model_lists.pop("jig", None)
        self._changed("models", **fields)

    # ── Where it came from, and notes ───────────────────────────────────────

    def _model_file(self, name: str) -> Path | None:
        """A model's file, or an image model's (its first, when it's split): what its record of
        where it came from is beside. An image model's is one `files` lists, so a name can't
        reach out of its folder."""
        if is_part(name):
            found = self.pytorch.files.get(name)
            return found["path"] if found else None
        m = self.runtime.model(name)
        return m["path"] if m else None

    def model_origin(self, name: str) -> dict[str, Any] | None:
        """Where one of JIG's models came from (`origins`), None when that isn't known."""
        found = self._model_file(name.removeprefix("jig:"))
        return origins.read(found) if found else None

    def model_terms(self, name: str) -> dict[str, Any]:
        """What one of JIG's models' card says of its licence (`licences.terms`), unknown
        without a record (docs/architecture/safeguards/generated-media.md#licences)."""
        found = self.model_origin(name)
        return found["terms"] if found else licences.terms(None)

    def model_notes(self, name: str) -> str:
        """The user's notes on one of JIG's models, empty when there are none or it isn't one."""
        found = self._model_file(name.removeprefix("jig:"))
        return origins.notes(found) if found else ""

    def set_model_notes(self, name: str, text: str, cause: Cause | None = None) -> dict[str, Any]:
        """Keep the user's notes on one of JIG's models or image model files, with its record of
        where it came from (docs/ai/models/model-store.md#notes): empty takes them out."""
        name = name.removeprefix("jig:")
        found = self._model_file(name)
        if found is None:
            raise NotFound("JIG has no model {name}", name=repr(name))
        kept = origins.set_notes(found, text)
        self._done(f"Changed the notes on jig:{name}", cause, model=f"jig:{name}")
        self._models_changed()
        return {"name": name, "notes": kept}

    # ── Settings (docs/ai/models/model-settings.md) ─────────────────────────

    async def model_settings(self, name: str) -> dict[str, Any]:
        """A chat model's settings, each `{id, label, kind, description, default, choices,
        advanced, value}`, `value` None while it's llama.cpp's default; those that don't apply to
        it (Experts on the CPU without experts, the split with one GPU) left out. An embedding
        model has none."""
        name = name.removeprefix("jig:")
        m = self.runtime.model(name)
        if m is None:
            raise NotFound("JIG has no model {name}", name=repr(name))
        if gguf.kind(await self.runtime.header(m)) != "chat":
            return {"name": name, "settings": []}
        return {"name": name, "settings": await self.runtime.model_settings(name)}

    async def set_model_settings(
        self, name: str, changes: dict[str, Any], cause: Cause | None = None
    ) -> dict[str, Any]:
        """Change a chat model's settings, None putting one back to its default: its settings
        changed from the defaults. A loaded model's worker restarts with them once the calls in
        flight on it are done."""
        name = name.removeprefix("jig:")
        template = changes.get("chat_template")
        if isinstance(template, str) and template.strip():
            # A path as nodes take one, relative to the files folder; kept whole.
            found = self.path(template.strip())
            if not found.is_file():
                raise NotFound("There's no file {template}", template=template)
            changes = {**changes, "chat_template": str(found)}
        try:
            values = await self.runtime.change_settings(name, changes)
        except LookupError as e:
            raise NotFound("JIG has no model {name}", name=repr(name)) from e
        except SettingError as e:
            raise Invalid(str(e)) from e
        self._done(f"Changed the settings of jig:{name}", cause, model=f"jig:{name}")
        self._models_changed()
        chosen = await self.model(f"jig:{name}")
        if isinstance(chosen.provider, Jig):
            task = asyncio.create_task(self._reload(chosen.provider, name))
            self.background.add(task)
            task.add_done_callback(self.background.discard)
        return {"name": name, "settings": values}

    async def _reload(self, jig: Jig, name: str) -> None:
        try:
            if await jig.reload(name):
                self._changed("models")
        except providers.ProviderError as e:
            self.log.warning(f"jig:{name} couldn't restart with its new settings: {e}")
