"""Estimate Depth's models told from their files before they're loaded
(docs/ai/models/controlnets.md#estimating-depth): Depth Anything V2, as transformers saves it (the
`-hf` repositories' `model.safetensors`) or as its authors' `.pth` files have it
(`depth_anything_v2_vits.pth`), its size by its backbone's width, each size's configuration
pinned in the worker (`serving/configs.py`)."""

from __future__ import annotations

from typing import Any

# Each format's patch embedding, whose width tells the size, and a tensor of its head.
FORMATS = (
    ("backbone.embeddings.patch_embeddings.projection.weight", "head.conv3.weight"),
    ("pretrained.patch_embed.proj.weight", "depth_head.scratch.output_conv2.2.weight"),
)
# Each size by its backbone's width (DINOv2's); a Giant's isn't released, so isn't pinned.
SIZES = {384: "Small", 768: "Base", 1024: "Large"}
FAMILY = "Depth Anything V2"


def depth_kind(tensors: dict[str, Any]) -> tuple[str | None, str]:
    """A depth model's kind and family; ("depth_models", "") for one of a size JIG doesn't
    pin, (None, "") for none."""
    if tensors and all(k.startswith("module.") for k in tensors):
        tensors = {k.removeprefix("module."): v for k, v in tensors.items()}
    for patch, head in FORMATS:
        if patch in tensors and head in tensors:
            size = SIZES.get(int(tensors[patch]["shape"][0]))
            return "depth_models", f"{FAMILY} {size}" if size else ""
    return None, ""
