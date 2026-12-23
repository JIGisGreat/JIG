"""Upscaling a picture (docs/ai/models/editing-images.md#upscaling): Load Upscale Model describes a
file in `upscale_models/` as the image loaders describe theirs, and Upscale Image readies it on
JIG's connection as a step of making a picture is readied (loaded, and on the GPU with room for a
tile's working memory), then asks PyTorch's worker, which runs the picture through it a tile at
a time and writes it as a PNG, kept as an image. A result with more pixels than JIG reads is
refused before it's made."""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from PIL import Image

from .. import provenance
from .base import Cause, OperationsBase
from .part_kinds import _part, _remove

# The side of the tiles the worker runs a picture in, which its working memory is counted by.
TILE = 512


class UpscaleOps(OperationsBase):
    # `GenerateOps'` and `ImageOps'`.
    image_part: Callable[..., Awaitable[dict[str, Any]]]
    _picture: Callable[[str, Cause | None], Awaitable[tuple[Path, dict[str, Any]]]]
    _step: Callable[..., Awaitable[Any]]
    keep_image: Callable[..., str]
    made_of: Callable[..., Awaitable[provenance.Made | None]]

    async def upscale_model(self, file: str) -> dict[str, Any]:
        """Load Upscale Model's description of upscale model `file` (`4x.pth`, or
        `upscale_models/4x.pth`); nothing is loaded until Upscale Image needs it."""
        return await self.image_part("upscale_models", file)

    async def upscale_image(
        self,
        model: Any,
        image: str,
        on_tile: Callable[[int, int], None] = lambda i, n: None,
        *,
        cause: Cause | None = None,
    ) -> str:
        """Upscale Image: `image` run through upscale model `model`, as an image, its size the
        model's scale times the picture's; says each tile as it's done."""
        part = _part(model, "upscale_models")
        path, seen = await self._picture(image, cause)
        folder = self.paths.tmp / f"upscaled-{uuid.uuid4().hex[:8]}"
        folder.mkdir(parents=True, exist_ok=True)
        body = {
            "model": part["file"],
            "image": str(path),
            "into": str(folder),
            "most": Image.MAX_IMAGE_PIXELS or 1 << 40,
        }
        pixels = min(seen["width"] * seen["height"], TILE * TILE)
        try:
            done = await self._step(
                part, "/upscale", pixels, lambda: self.pytorch.stream("/upscale", body, on_tile)
            )
            mark = provenance.Made("edited", (provenance.model_name(part["file"]),))
            mark = mark.then(given) if (given := await self.made_of(image)) else mark
            return await asyncio.to_thread(
                lambda: self.keep_image(Path(done["image"]).read_bytes(), made=mark)
            )
        finally:
            await asyncio.to_thread(_remove, folder)
