"""ControlNets told from their files before they're loaded
(docs/ai/models/controlnets.md#controlnets), as ComfyUI tells them: Stable Diffusion's in the
original names (`control_model.input_hint_block…`, as lllyasviel's and ComfyUI's are) or diffusers'
(`controlnet_cond_embedding…`), the model they're for by its context's width or XL's added
embedding, xinsir's Union for it by its task embedding (`union_types`), and Z-Image's by its control
layers. The family is the model's it's for. Flux's and Stable Diffusion 3's, which JIG doesn't run,
are told by their transformer's ControlNet blocks or picture input and given no family, so they're
listed as ControlNets rather than diffusion models."""

from __future__ import annotations

from typing import Any

# The original names' picture input and the width of a first attention's context, and diffusers'.
ORIGINAL = ("input_hint_block.0.weight", "input_blocks.1.1.transformer_blocks.0.attn2.to_k.weight")
DIFFUSERS = (
    "controlnet_cond_embedding.conv_in.weight",
    "down_blocks.0.attentions.0.transformer_blocks.0.attn2.to_k.weight",
)
# Stable Diffusion XL's added embedding (the picture's size and CLIP-G's pooled output), in each.
XL = ("label_emb.0.0.weight", "add_embedding.linear_1.weight")
# Stable Diffusion's families by their context's width.
CONTEXTS = {768: "Stable Diffusion 1.5", 1024: "Stable Diffusion 2"}
# A transformer's ControlNet, in diffusers' names or XLabs': InstantX's, Shakker's and diffusers'
# for Flux (`controlnet_x_embedder`, `controlnet_single_blocks`), XLabs' and MistoLine's (their
# `controlnet_blocks` beside Flux's `double_blocks`), and Stable Diffusion 3's and 3.5's
# (`pos_embed_input`, their picture's patch embedding).
TRANSFORMER = (
    "controlnet_x_embedder.",
    "controlnet_blocks.",
    "controlnet_single_blocks.",
    "pos_embed_input.",
)


def controlnet_kind(tensors: dict[str, Any]) -> tuple[str | None, str]:
    """A ControlNet's kind and family, ("controlnet", "") for one for a model JIG doesn't know;
    (None, "") for none."""
    if any(k.startswith("control_model.") for k in tensors):
        tensors = {k.removeprefix("control_model."): v for k, v in tensors.items()}
    if any(k.startswith(("control_all_x_embedder.", "control_layers.")) for k in tensors):
        return "controlnet", "Z-Image"
    if any(k.startswith(TRANSFORMER) for k in tensors):
        return "controlnet", ""
    for picture, attention in (ORIGINAL, DIFFUSERS):
        if picture not in tensors:
            continue
        if any(k in tensors for k in XL):
            return "controlnet", "Stable Diffusion XL"
        width = tensors.get(attention, {}).get("shape", [0, 0])[-1]
        return "controlnet", CONTEXTS.get(int(width), "")
    return None, ""


def union_types(tensors: dict[str, Any]) -> int:
    """How many types of picture a Union ControlNet was trained on, each a row of its task
    embedding (xinsir's 6, its ProMax 8); 0 for another ControlNet."""
    embedding = tensors.get("task_embedding") or tensors.get("control_model.task_embedding")
    return int(embedding["shape"][0]) if embedding else 0
