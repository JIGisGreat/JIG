"""Assets' preview pictures (docs/library/assets.md#previews), Blender's asset previews.

A preview is a picture in `data/previews/`, named by its content (`preview-<id>.webp`), and an
asset's metadata names it (`Asset.preview`), so setting one is a metadata change, undone as
any is. A picture is kept as a small WebP, from a file, an image (a resource's) or the bytes the
editor draws for Generate Preview. Those nothing names are cleared when the engine starts."""

from __future__ import annotations

import asyncio
import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from .. import image_resources, images, references, sharing, storage
from ..files.writing import write_bytes
from .base import Cause, Invalid, NotFound, OperationsBase

# The longer side of a kept preview: sharp on the Resource Manager's largest tiles.
SIDE = 512
SLOT = "preview"
NAME = re.compile(r"preview-[0-9a-f]{12,16}\.webp")
# Where a package carries them (docs/library/sharing/exporting.md#backups-and-shared-packages).
IN_PACKAGE = sharing.PREVIEWS.rstrip("/")


class PreviewOps(OperationsBase):
    async def add_preview(self, value: str, cause: Cause | None = None) -> dict[str, str]:
        """Keep a picture, a file or an image reference, as a preview. Returns its name, for the
        asset's metadata to name."""
        with self._fs():
            source = self.image_file(value, cause=cause)
        return await self.add_preview_bytes(await asyncio.to_thread(source.read_bytes))

    async def add_preview_bytes(self, data: bytes) -> dict[str, str]:
        """A picture's bytes (Generate Preview's drawing) kept as `add_preview` keeps a file."""
        try:
            kept = await asyncio.to_thread(image_resources.clean, data, "The preview", SIDE)
        except images.NotAnImage as e:
            raise Invalid(str(e)) from e
        name = f"{SLOT}-{references.content_id(kept)}.webp"
        path = self.paths.previews / name
        if not path.exists():
            await asyncio.to_thread(write_bytes, path, kept)
        return {"preview": name}

    def preview_picture(self, name: str) -> Path:
        """Where a preview is, to show it."""
        path = storage.picture_in(self.paths.previews, name)
        if path is None:
            raise NotFound("no preview {name}", name=repr(name))
        return path

    async def set_asset_preview(
        self, key: str, value: str, cause: Cause | None = None
    ) -> dict[str, Any]:
        """Give an asset a preview from a picture (a file or an image), or (empty) take its
        preview away, so it shows its kind's icon. Returns its key and the preview's name."""
        key = key.strip()
        meta = self.asset_meta(key)
        if meta is None:
            raise Invalid("{key} isn't an asset: mark it as one first", key=key)
        name = (await self.add_preview(value, cause))["preview"] if value.strip() else ""
        done = self.set_asset(key, meta.model_copy(update={"preview": name}), cause)
        return {"key": done, "preview": name}

    def _package_previews(
        self, c: dict[str, Any], found: dict[str, sharing.Source]
    ) -> dict[str, sharing.Source]:
        """A package's files with the previews its documents name."""
        folder = self.paths.previews
        if folder.is_dir():
            text = json.dumps(c)
            for f in folder.iterdir():
                if f.is_file() and NAME.fullmatch(f.name) and f.name in text:
                    found[f"{IN_PACKAGE}/{f.name}"] = f
        return found

    def _import_previews(
        self, found: Mapping[str, Any], skipped: list[dict[str, Any]] | None = None
    ) -> None:
        """Keep the previews a package carries, only under a preview's name, never over one
        here, and only what the name says (`sharing.save_picture`); any nothing names are
        cleared at the next start."""
        prefix = f"{IN_PACKAGE}/"
        for path in found:
            name = path.removeprefix(prefix)
            if path.startswith(prefix) and NAME.fullmatch(name):
                sharing.save_picture(found, path, self.paths.previews / name, skipped)

    def _sweep_previews(self) -> None:
        """Delete the previews nothing names any more, which were kept only for undo."""
        p = self.paths
        texts = [
            *p.workflows.glob("*.json"),
            *p.agents.glob("*.json"),
            *p.dashboards.glob("*.json"),
            *p.layouts.glob("*.json"),
            *p.workspaces.glob("*.json"),
            *p.themes.glob("*.json"),
            *p.fonts.glob("*.json"),
            *p.prompts.glob("*.md"),
            *p.skills.glob("*/SKILL.md"),
        ]
        used = storage.pictures_named(p.previews, sorted(texts))
        storage.sweep_pictures(p.previews, (SLOT,), set(used))
