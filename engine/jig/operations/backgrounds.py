"""Removing backgrounds (docs/ai/models/editing-images.md#removing-backgrounds): Load Background
Model describes a file in `background_models/` as the image loaders describe theirs, and Remove
Background readies it on JIG's connection as a step of making a picture is readied, then asks
PyTorch's worker, which sees the picture squeezed to a square of Resolution's side and gives its
foreground as a grey mask and the picture cut out by it, both kept as images."""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from .. import provenance
from .base import Cause, Invalid, OperationsBase
from .part_kinds import _part, _remove

# The square's side the picture is seen at by default (BiRefNet's own), what it's rounded to,
# and the least and most.
RESOLUTION = 1024
STEP = 32
LEAST, MOST = 256, 2560


class BackgroundOps(OperationsBase):
    # `GenerateOps'` and `ImageOps'`.
    image_part: Callable[..., Awaitable[dict[str, Any]]]
    _picture: Callable[[str, Cause | None], Awaitable[tuple[Path, dict[str, Any]]]]
    _step: Callable[..., Awaitable[Any]]
    keep_image: Callable[..., str]
    made_of: Callable[..., Awaitable[provenance.Made | None]]

    async def background_model(self, file: str) -> dict[str, Any]:
        """Load Background Model's description of background model `file`
        (`BiRefNet.safetensors`, or `background_models/…`); nothing is loaded until Remove
        Background needs it."""
        return await self.image_part("background_models", file)

    async def remove_background(
        self, model: Any, image: str, resolution: int = RESOLUTION, *, cause: Cause | None = None
    ) -> dict[str, str]:
        """Remove Background: `image`'s foreground by background model `model`, seeing it at
        `resolution` square (rounded to 32), as `image`, the picture with its alpha made the
        foreground's, and `mask`, a grey image of its size, white the foreground."""
        part = _part(model, "background_models")
        if not LEAST <= resolution <= MOST:
            raise Invalid("Resolution is from {least} to {most}", least=LEAST, most=MOST)
        side = round(resolution / STEP) * STEP
        path, _ = await self._picture(image, cause)
        folder = self.paths.tmp / f"background-{uuid.uuid4().hex[:8]}"
        folder.mkdir(parents=True, exist_ok=True)
        body = {"model": part["file"], "image": str(path), "side": side, "into": str(folder)}
        try:
            done = await self._step(
                part, "/background", side * side, lambda: self.pytorch.run("/background", body)
            )

            # The picture is the one given, its background cut out: its mark is kept.
            mark = await self.made_of(image)

            def keep() -> dict[str, str]:
                return {
                    "image": self.keep_image(Path(done["image"]).read_bytes(), made=mark),
                    "mask": self.keep_image(Path(done["mask"]).read_bytes()),
                }

            return await asyncio.to_thread(keep)
        finally:
            await asyncio.to_thread(_remove, folder)
