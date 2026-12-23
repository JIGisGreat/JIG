"""The preprocessors (docs/ai/models/controlnets.md#preprocessing): a picture made into the kind a
ControlNet was trained on, white lines on black, or a pose's stick figure. Canny, Line Art, Soft
Edge, Scribble and Estimate Pose ask PyTorch's worker, which writes a PNG of the picture's size,
kept as an image. Their models are downloaded the first time they're used, pinned as Speak Text's
voices are, and run on the CPU, so nothing is readied for them."""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from .. import web
from ..runtimes import WorkerError, hub
from ..runtimes.pytorch import preprocessors
from .base import Cause, Invalid, OperationsBase, Unavailable
from .part_kinds import _remove

# Canny's thresholds, by default (ControlNet's own) and at the most.
LOW, HIGH, MOST_THRESHOLD = 100, 200, 1000
# The shorter side a preprocessor's model sees a picture at, by default (ControlNet's own) and at
# the least and most, and the multiple each side is rounded to.
RESOLUTION, LEAST, MOST, MULTIPLE = 512, 64, 2048, 8


def seen_size(width: int, height: int, resolution: int) -> tuple[int, int]:
    """The size a preprocessor's model sees a picture at: its shorter side `resolution`, each side
    a multiple of 8."""
    scale = resolution / max(min(width, height), 1)

    def side(n: int) -> int:
        return max(MULTIPLE, round(n * scale / MULTIPLE) * MULTIPLE)

    return side(width), side(height)


def _resolution(resolution: int) -> None:
    if not LEAST <= resolution <= MOST:
        raise Invalid("Resolution is from {least} to {most}", least=LEAST, most=MOST)


class PreprocessOps(OperationsBase):
    # `GenerateOps'` and `ImageOps'`.
    _picture: Callable[[str, Cause | None], Awaitable[tuple[Path, dict[str, Any]]]]
    keep_image: Callable[..., str]

    async def canny(
        self, image: str, low: int = LOW, high: int = HIGH, *, cause: Cause | None = None
    ) -> str:
        """Canny: `image`'s edges by OpenCV's Canny, an edge where the picture changes more
        sharply than `high`, and on from it where more than `low`, as a grey image of its size,
        white edges on black."""
        if not 0 <= low <= high <= MOST_THRESHOLD:
            raise Invalid(
                "Low and High are from 0 to {most}, and Low no more than High",
                most=MOST_THRESHOLD,
            )
        done = await self._preprocess("/canny", image, {"low": int(low), "high": int(high)}, cause)
        return done["image"]

    async def line_art(
        self,
        image: str,
        coarse: bool = False,
        resolution: int = RESOLUTION,
        *,
        cause: Cause | None = None,
    ) -> str:
        """Line Art: `image` drawn as lines by informative-drawings' model (its coarse one, bolder
        and fewer, with `coarse`), seen at `resolution` on its shorter side, as a grey image of
        its size, white lines on black."""
        _resolution(resolution)
        model = await self._preprocessor("line_art_coarse" if coarse else "line_art")
        body = {"model": str(model), "resolution": int(resolution)}
        return (await self._preprocess("/line_art", image, body, cause))["image"]

    async def soft_edge(
        self,
        image: str,
        safe: bool = False,
        resolution: int = RESOLUTION,
        *,
        cause: Cause | None = None,
    ) -> str:
        """Soft Edge: `image`'s edges by HED, soft, or stepped with `safe`,
        seen at `resolution` on its shorter side, as a grey image of its size, white edges on
        black."""
        return await self._soft_edge(image, resolution, cause, safe=bool(safe), scribble=False)

    async def scribble(
        self,
        image: str,
        resolution: int = RESOLUTION,
        *,
        cause: Cause | None = None,
    ) -> str:
        """Scribble: `image`'s soft edges by HED, thinned to lines of one
        width, as a grey image of its size, white lines on black."""
        return await self._soft_edge(image, resolution, cause, safe=False, scribble=True)

    async def _soft_edge(
        self, image: str, resolution: int, cause: Cause | None, **flags: bool
    ) -> str:
        _resolution(resolution)
        path = await self._preprocessor("hed")
        body = {"kind": "hed", "model": str(path), "resolution": int(resolution), **flags}
        return (await self._preprocess("/soft_edge", image, body, cause))["image"]

    async def estimate_pose(
        self,
        image: str,
        body: bool = True,
        hands: bool = True,
        face: bool = True,
        resolution: int = RESOLUTION,
        *,
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """Estimate Pose: the people in `image` by DWPose, `{figure, pose}`: their stick figures
        as OpenPose draws them, showing their `body`, `hands` and `face`, its lines as thick as
        on a picture `resolution` on its shorter side, as an image of its size; and their points
        as OpenPose's JSON (`people`, each one's `pose_keypoints_2d` and the rest, and
        `canvas_width` and `canvas_height`), in the picture's pixels."""
        _resolution(resolution)
        detector = await self._preprocessor("pose_detector")
        model = await self._preprocessor("pose")
        shown = {"body": bool(body), "hands": bool(hands), "face": bool(face)}
        asked = {"detector": str(detector), "model": str(model), **shown}
        done = await self._preprocess("/pose", image, asked | {"drawn": int(resolution)}, cause)
        return {"figure": done["image"], "pose": done["pose"]}

    async def _preprocess(
        self, step: str, image: str, body: dict[str, Any], cause: Cause | None
    ) -> dict[str, Any]:
        """The worker's answer to step `step` of `image`, its picture kept as an image."""
        path, seen = await self._picture(image, cause)
        if "resolution" in body:
            w, h = seen_size(seen["width"], seen["height"], body.pop("resolution"))
            body |= {"width": w, "height": h}
        folder = self.paths.tmp / f"preprocess-{uuid.uuid4().hex[:8]}"
        folder.mkdir(parents=True, exist_ok=True)
        try:
            try:
                done = await self.pytorch.run(
                    step, {**body, "image": str(path), "into": str(folder)}
                )
            except WorkerError as e:
                raise Unavailable(str(e)) from e
            kept = await asyncio.to_thread(
                lambda: self.keep_image(Path(done["image"]).read_bytes())
            )
            return done | {"image": kept}
        finally:
            await asyncio.to_thread(_remove, folder)

    async def _preprocessor(self, key: str) -> Path:
        """A preprocessor's model in the cache's `preprocessors/`, downloaded from the hub the
        first time and checked against its SHA-256."""
        (repo, revision), file, name, sha256 = preprocessors.MODELS[key]
        path = self.paths.cache / "preprocessors" / file
        if path.is_file():
            return path
        try:
            await hub.pinned(self.environ(), repo, revision, file, sha256, path)
        except web.WebError as e:
            raise Unavailable(
                "{name} couldn't be downloaded: {error}", name=name, error=str(e)
            ) from e
        except ValueError:
            raise Unavailable(
                "{name} downloaded isn't the one JIG pins: try again", name=name
            ) from None
        return path
