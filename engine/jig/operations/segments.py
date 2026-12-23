"""Segmenting (docs/ai/models/editing-images.md#segmenting): Load Segment Model describes a file in
`segment_models/` as the image loaders describe theirs, and Segment readies it on JIG's
connection as a step of making a picture is readied, then asks PyTorch's worker for the objects
marked on a picture (points and boxes, drawn in the Image Viewer), giving their mask and the
picture cut out by it, both kept as images."""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from .. import marks as marking
from .. import provenance
from .base import Cause, Invalid, OperationsBase
from .part_kinds import _part, _remove

# The square SAM 2 sees a picture at, for its working memory.
SIDE = 1024


class SegmentOps(OperationsBase):
    # `GenerateOps'` and `ImageOps'`.
    image_part: Callable[..., Awaitable[dict[str, Any]]]
    _picture: Callable[[str, Cause | None], Awaitable[tuple[Path, dict[str, Any]]]]
    _step: Callable[..., Awaitable[Any]]
    keep_image: Callable[..., str]
    made_of: Callable[..., Awaitable[provenance.Made | None]]

    async def segment_model(self, file: str) -> dict[str, Any]:
        """Load Segment Model's description of segment model `file` (`sam2.1_hiera_tiny.pt`,
        or `segment_models/…`); nothing is loaded until Segment needs it."""
        return await self.image_part("segment_models", file)

    async def segment(
        self, model: Any, image: str, marks: Any, *, cause: Cause | None = None
    ) -> dict[str, str]:
        """Segment: the objects marked on `image` by `marks` (points to include or leave out and
        boxes, in its pixels from the bottom left), found by segment model `model`, as `mask`, a
        grey image of its size, white what's found, and `image`, the picture with its alpha
        made the mask's."""
        part = _part(model, "segment_models")
        try:
            given = marking.normalize(marks)
        except (TypeError, ValueError) as e:
            raise Invalid("Those marks can't be read: {error}", error=str(e)) from e
        if not given["boxes"] and not any(p[2] for p in given["points"]):
            raise Invalid("Mark what to segment: a point on it, or a box round it")
        path, info = await self._picture(image, cause)
        top = marking.from_top(given, int(info["height"]))
        folder = self.paths.tmp / f"segment-{uuid.uuid4().hex[:8]}"
        folder.mkdir(parents=True, exist_ok=True)
        body = {"model": part["file"], "image": str(path), "into": str(folder), **top}
        try:
            done = await self._step(
                part, "/segment", SIDE * SIDE, lambda: self.pytorch.run("/segment", body)
            )

            # The picture cut out by the mask keeps its mark; the mask, a reading of it, has none.
            mark = await self.made_of(image)

            def keep() -> dict[str, str]:
                return {
                    "image": self.keep_image(Path(done["image"]).read_bytes(), made=mark),
                    "mask": self.keep_image(Path(done["mask"]).read_bytes()),
                }

            return await asyncio.to_thread(keep)
        finally:
            await asyncio.to_thread(_remove, folder)
