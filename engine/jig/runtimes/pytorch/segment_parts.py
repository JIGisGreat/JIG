"""Segment's models told from their files before they're loaded
(docs/ai/models/editing-images.md#segmenting): SAM 2 (and 2.1), as transformers saves it (the
`sam2.1-hiera-*` repositories' `model.safetensors`) or as its authors' `.pt` files have it
(`sam2.1_hiera_tiny.pt`), its size by its Hiera backbone's width and how many blocks it has, each
size's configuration pinned in the worker (`serving/configs.py`)."""

from __future__ import annotations

import re
from typing import Any

# Each format's patch embedding, whose width tells the size, a tensor of its mask decoder, and
# how its backbone's blocks are named.
FORMATS = (
    (
        "vision_encoder.backbone.patch_embed.projection.weight",
        "mask_decoder.iou_token.weight",
        re.compile(r"vision_encoder\.backbone\.blocks\.(\d+)\."),
    ),
    (
        "image_encoder.trunk.patch_embed.proj.weight",
        "sam_mask_decoder.iou_token.weight",
        re.compile(r"image_encoder\.trunk\.blocks\.(\d+)\."),
    ),
)
# Each size by its backbone's width and blocks in all.
SIZES = {(96, 12): "Tiny", (96, 16): "Small", (112, 24): "Base+", (144, 48): "Large"}
FAMILY = "SAM 2"


def segment_kind(tensors: dict[str, Any]) -> tuple[str | None, str]:
    """A segment model's kind and family; ("segment_models", "") for one of a size JIG doesn't
    pin, (None, "") for none."""
    for patch, decoder, block in FORMATS:
        if patch in tensors and decoder in tensors:
            width = int(tensors[patch]["shape"][0])
            blocks = 1 + max((int(m[1]) for k in tensors if (m := block.match(k))), default=-1)
            size = SIZES.get((width, blocks))
            return "segment_models", f"{FAMILY} {size}" if size else ""
    return None, ""
