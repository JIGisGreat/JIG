"""The image model kinds as the operations name them (docs/ai/models/generating-images.md), and a
loader's description checked to be of one: a file in its kind's folder, or a checkpoint's part of
that kind (`checkpoints/x.safetensors#vae`); and a step's leftover folder removed."""

from __future__ import annotations

import contextlib
from pathlib import Path
from typing import Any

from ..messages import msg
from ..runtimes.pytorch import headers, split
from .base import Invalid

KINDS = {
    "diffusion_models": "diffusion model",
    "text_encoders": "text encoder",
    "vae": "VAE",
    "loras": "LoRA",
    "checkpoints": "checkpoint",
    "upscale_models": "upscale model",
    "face_restorers": "face restorer",
    "face_detectors": "face detector",
    "depth_models": "depth model",
    "background_models": "background model",
    "segment_models": "segment model",
    "speech_models": "speech model",
    "music_models": "music model",
    "3d_models": "3D model",
    "clip_vision": "image encoder",
    "controlnet": "ControlNet",
}
# What's said of a value that isn't a part of the kinds that aren't the image nodes', each made
# by a loader of its own.
NOT_PART = {
    "upscale_models": msg("That isn't an upscale model: link one from Load Upscale Model"),
    "face_restorers": msg("That isn't a face restorer: link one from Load Face Restorer"),
    "face_detectors": msg("That isn't a face detector: link one from Load Face Detector"),
    "depth_models": msg("That isn't a depth model: link one from Load Depth Model"),
    "background_models": msg("That isn't a background model: link one from Load Background Model"),
    "segment_models": msg("That isn't a segment model: link one from Load Segment Model"),
    "speech_models": msg("That isn't a speech model: link one from Load Speech Model"),
    "music_models": msg("That isn't a music model: link one from Load Music Model"),
    "3d_models": msg("That isn't a 3D model: link one from Load 3D Model"),
    "clip_vision": msg("That isn't an image encoder: link one from Load 3D Model"),
    "controlnet": msg("That isn't a ControlNet: link one from Load ControlNet"),
}


def _part(value: Any, kind: str) -> dict[str, Any]:
    """A loader's description, checked to be of `kind`: a file in its folder, or a checkpoint's
    part of that kind."""
    what = KINDS[kind]
    if not isinstance(value, dict) or not isinstance(value.get("file"), str):
        if kind in NOT_PART:
            raise Invalid(NOT_PART[kind])
        raise Invalid(
            "That isn't a {what}: link one from Load {title} or Load Checkpoint",
            what=what,
            title=what.title(),
        )
    piece = split(value["file"])[1]
    if (headers.PIECES[piece][0] if piece else value["file"].partition("/")[0]) != kind:
        if kind == "upscale_models":
            raise Invalid("{file} isn't an upscale model", file=value["file"])
        raise Invalid("{file} isn't a {what}", file=value["file"], what=what)
    return value


def _remove(folder: Path) -> None:
    for p in folder.glob("*"):
        p.unlink(missing_ok=True)
    with contextlib.suppress(OSError):
        folder.rmdir()
