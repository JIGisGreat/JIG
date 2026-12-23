"""Generate Geometry's three files told from their headers
(docs/ai/models/sound-and-3d.md#generating-geometry), as TripoSG's repository saves them in
diffusers' and transformers' names: its 3D model, the transformer, by its time embedding and its
picture's keys; its VAE by its decoder's queries of points; and its image encoder, DINOv2, by its
layer scales, which a ViT hasn't, its size by its width."""

from __future__ import annotations

from typing import Any

FAMILY = "TripoSG"
MODEL = ("time_proj.linear_1.weight", "blocks.0.attn2.to_k.weight", "proj_in.weight")
VAE = ("decoder.proj_query.weight", "post_quant.weight")
PATCH = "embeddings.patch_embeddings.projection.weight"
SCALE = "encoder.layer.0.layer_scale1.lambda1"
DINOV2 = {384: "Small", 768: "Base", 1024: "Large", 1536: "Giant"}
ENCODER = "DINOv2 Large"


def shape_kind(tensors: dict[str, Any]) -> tuple[str | None, str]:
    """A 3D model's, its VAE's or an image encoder's kind and family; (None, "") for none."""
    if all(k in tensors for k in MODEL):
        return "3d_models", FAMILY
    if all(k in tensors for k in VAE):
        return "vae", FAMILY
    if (patch := tensors.get(PATCH)) is not None and SCALE in tensors:
        size = DINOV2.get(int(patch["shape"][0]))
        registers = " with registers" if "embeddings.register_tokens" in tensors else ""
        return "clip_vision", f"DINOv2 {size}{registers}" if size else "DINOv2"
    return None, ""
