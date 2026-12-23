"""Estimating depth (docs/ai/models/controlnets.md#estimating-depth): Load Depth Model describes a
file in `depth_models/` as the image loaders describe theirs, and Estimate Depth readies it on JIG's
connection as a step of making a picture is readied, then asks PyTorch's worker, which runs the
picture through it at Resolution and writes the depth as a grey PNG of the picture's size, kept
as an image."""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from .base import Cause, Invalid, OperationsBase
from .part_kinds import _part, _remove

# The side a picture's patches are, which the size it's seen at is a multiple of.
PATCH = 14
# The shorter side it's seen at, by default (Depth Anything's own) and at the least and most.
RESOLUTION = 518
LEAST, MOST = 140, 2044


def seen_at(width: int, height: int, resolution: int) -> tuple[int, int]:
    """The size a picture is seen at: its shorter side `resolution`, each a multiple of PATCH and
    neither below `resolution`, as Depth Anything's own code makes it."""
    scale = resolution / max(min(width, height), 1)

    def side(n: int) -> int:
        x = round(n * scale / PATCH) * PATCH
        return x if x >= resolution else -(-int(n * scale) // PATCH) * PATCH

    return max(side(width), PATCH), max(side(height), PATCH)


class DepthOps(OperationsBase):
    # `GenerateOps'` and `ImageOps'`.
    image_part: Callable[..., Awaitable[dict[str, Any]]]
    _picture: Callable[[str, Cause | None], Awaitable[tuple[Path, dict[str, Any]]]]
    _step: Callable[..., Awaitable[Any]]
    keep_image: Callable[..., str]

    async def depth_model(self, file: str) -> dict[str, Any]:
        """Load Depth Model's description of depth model `file`
        (`Depth-Anything-V2-Small-hf.safetensors`, or `depth_models/…`); nothing is loaded until
        Estimate Depth needs it."""
        return await self.image_part("depth_models", file)

    async def estimate_depth(
        self, model: Any, image: str, resolution: int = RESOLUTION, *, cause: Cause | None = None
    ) -> str:
        """Estimate Depth: how near each part of `image` is, by depth model `model` seeing it at
        `resolution` on its shorter side, as a grey image of its size, white nearest."""
        part = _part(model, "depth_models")
        if not LEAST <= resolution <= MOST:
            raise Invalid("Resolution is from {least} to {most}", least=LEAST, most=MOST)
        path, seen = await self._picture(image, cause)
        w, h = seen_at(seen["width"], seen["height"], resolution)
        folder = self.paths.tmp / f"depth-{uuid.uuid4().hex[:8]}"
        folder.mkdir(parents=True, exist_ok=True)
        body = {
            "model": part["file"],
            "image": str(path),
            "width": w,
            "height": h,
            "into": str(folder),
        }
        try:
            done = await self._step(part, "/depth", w * h, lambda: self.pytorch.run("/depth", body))
            return await asyncio.to_thread(
                lambda: self.keep_image(Path(done["image"]).read_bytes())
            )
        finally:
            await asyncio.to_thread(_remove, folder)
