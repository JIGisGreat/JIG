"""CLIP's text encoders as transformers has them (`networks.py` builds them): CLIP-L, Stable
Diffusion 1.5's, and Stable Diffusion XL's two, CLIP-L and CLIP-G."""

from __future__ import annotations

from typing import Any

import configs
import networks
import torch
from torch import nn


def clip(sd: dict[str, torch.Tensor], config: dict[str, Any], dtype: torch.dtype) -> nn.Module:
    """CLIP's text model with its projection (`text_embeds`, CLIP-G's pooled output), in
    transformers' names."""
    from transformers import CLIPTextConfig, CLIPTextModelWithProjection

    for key in ("text_model.embeddings.position_ids", "logit_scale"):
        sd.pop(key, None)
    with torch.device("meta"):
        model = CLIPTextModelWithProjection(CLIPTextConfig(**config))
    if "text_projection.weight" not in sd:
        # CLIP-L's isn't used, and a file of its text model alone hasn't one.
        sd["text_projection.weight"] = torch.eye(config["hidden_size"])
    networks._load(model, sd, {}, dtype)
    # Its positions are made, not loaded.
    model.text_model.embeddings.register_buffer(
        "position_ids", torch.arange(config["max_position_embeddings"])[None], persistent=False
    )
    return model


class Clips(nn.Module):
    """Stable Diffusion XL's two text encoders, CLIP-L and CLIP-G."""

    def __init__(self, clip_l: nn.Module, clip_g: nn.Module):
        super().__init__()
        self.clip_l = clip_l
        self.clip_g = clip_g


def clips(sd: dict[str, torch.Tensor], dtype: torch.dtype) -> nn.Module:
    """A Stable Diffusion XL checkpoint's two text encoders, CLIP-G's from OpenCLIP's names."""
    from diffusers.loaders.single_file_utils import convert_open_clip_checkpoint

    l_prefix, g_prefix = "conditioner.embedders.0.transformer.", "conditioner.embedders.1.model."
    clip_l = {k.removeprefix(l_prefix): v for k, v in sd.items() if k.startswith(l_prefix)}
    clip_g = convert_open_clip_checkpoint(None, sd, prefix=g_prefix)
    sd.clear()
    return Clips(clip(clip_l, configs.CLIP_L, dtype), clip(clip_g, configs.CLIP_G, dtype))
