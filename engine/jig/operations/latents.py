"""Latents as the image nodes pass them (docs/ai/models/generating-images.md): `{tensor, width,
height, batch}`, a video's with its `frames` too (docs/ai/models/video.md), `tensor`
None for an empty one, which the worker makes with the model's channels; and a video's `start`,
the latent (`tensor:<id>`) of the picture Sample keeps as its first frame, or Wan VACE's `trim`,
the latent frames before it that Sample makes for its reference picture and drops
(docs/ai/models/video.md#wan-vace)."""

from __future__ import annotations

from typing import Any

from .. import provenance
from .base import Invalid

# Width and Height are rounded to this, which every model's latents and patches divide.
ROUND = 16
LARGEST = 8192
# A video's frames: a latent frame for the first and one for every four after (Wan's), and at
# most as many as Wan's positions reach.
FRAMES_PER = 4
MOST_FRAMES = 1025


def empty(width: int, height: int, batch: int, frames: int | None = None) -> dict[str, Any]:
    """An empty latent: its size rounded to a multiple of 16, at least 16; a video's `frames`
    rounded to one more than a multiple of 4."""
    if not 1 <= batch <= 64:
        raise Invalid("Batch Size is from 1 to 64")
    w, h = (max(ROUND, (v + ROUND // 2) // ROUND * ROUND) for v in (width, height))
    if w > LARGEST or h > LARGEST:
        raise Invalid("Width and Height are at most 8,192")
    made: dict[str, Any] = {"tensor": None, "width": w, "height": h, "batch": batch}
    if frames is not None:
        if not 1 <= frames <= MOST_FRAMES:
            raise Invalid("Frames is from 1 to 1,025")
        made["frames"] = (frames - 1 + FRAMES_PER // 2) // FRAMES_PER * FRAMES_PER + 1
    return made


def shape(value: Any) -> dict[str, Any]:
    """A latent's description, checked; a video's with its frames."""
    if not isinstance(value, dict) or "width" not in value or "height" not in value:
        raise Invalid("That isn't a latent: link one from Empty Latent, Sample or VAE Encode")
    found = {
        "tensor": value.get("tensor"),
        "width": int(value["width"]),
        "height": int(value["height"]),
        "batch": int(value.get("batch") or 1),
    }
    if value.get("frames"):
        found["frames"] = int(value["frames"])
    if value.get("start"):
        found["start"] = value["start"]
    if value.get("trim"):
        found["trim"] = int(value["trim"])
    if isinstance(value.get("made"), list):
        # The models Sample made it with, the mark VAE Decode writes into its pictures.
        found["made"] = [str(m) for m in value["made"] if m]
    if value.get("edited"):
        found["edited"] = True
    return found


def source(picture: provenance.Made | None) -> dict[str, Any]:
    """What VAE Encode's latent says of the picture it encoded, for VAE Decode's mark
    (docs/architecture/safeguards/generated-media.md): `edited` unless a model made the picture
    whole, so sampling it is a model's edit of it, and the models of its mark."""
    found: dict[str, Any] = {} if picture and picture.kind == "made" else {"edited": True}
    if picture and picture.models:
        found["made"] = list(picture.models)
    return found


def source_of(latent: dict[str, Any]) -> dict[str, Any]:
    """`source`'s keys of a latent, carried into another made from it (a video's start)."""
    return {k: latent[k] for k in ("edited", "made") if k in latent}


def mark(latent: dict[str, Any]) -> provenance.Made | None:
    """The mark a latent's pictures carry: none until a model has sampled it or it came from a
    marked picture; made by the models, or edited when it started from another picture."""
    if not latent.get("made"):
        return None
    return provenance.Made("edited" if latent.get("edited") else "made", tuple(latent["made"]))


def frames(value: dict[str, Any]) -> int:
    """How many frames a latent is: a picture's one."""
    return int(value.get("frames") or 1)
