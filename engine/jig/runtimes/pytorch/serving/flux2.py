"""Flux.2 (docs/ai/models/generating-images.md#flux2): Klein 9B's transformer from its original
names, its VAE, and its latents as the transformer takes them.

A latent JIG keeps is the transformer's: each 2 × 2 of the VAE's 32 channels as 128, normalized
by the VAE's batch norm's running statistics, so Sample works on it as on any family's and VAE
Decode and Encode undo and do that. The transformer sees it as a row of tokens, each with its
place (`ids`), after the prompt's 512, and gives the velocity from the picture to the noise."""

from __future__ import annotations

import json
from typing import Any

import configs
import torch
from networks import Failed, _load, _strip, split_fused
from torch import nn

# The original names of a Klein transformer's layers, diffusers' for each (a fused attention's
# three), outside its blocks and in each double and single block.
TOP = {
    "img_in": "x_embedder",
    "txt_in": "context_embedder",
    "time_in.in_layer": "time_guidance_embed.timestep_embedder.linear_1",
    "time_in.out_layer": "time_guidance_embed.timestep_embedder.linear_2",
    "double_stream_modulation_img.lin": "double_stream_modulation_img.linear",
    "double_stream_modulation_txt.lin": "double_stream_modulation_txt.linear",
    "single_stream_modulation.lin": "single_stream_modulation.linear",
    "final_layer.linear": "proj_out",
    "final_layer.adaLN_modulation.1": "norm_out.linear",
}
DOUBLE: dict[str, str | tuple[str, ...]] = {
    "img_attn.qkv": ("attn.to_q", "attn.to_k", "attn.to_v"),
    "txt_attn.qkv": ("attn.add_q_proj", "attn.add_k_proj", "attn.add_v_proj"),
    "img_attn.norm.query_norm": "attn.norm_q",
    "img_attn.norm.key_norm": "attn.norm_k",
    "img_attn.proj": "attn.to_out.0",
    "img_mlp.0": "ff.linear_in",
    "img_mlp.2": "ff.linear_out",
    "txt_attn.norm.query_norm": "attn.norm_added_q",
    "txt_attn.norm.key_norm": "attn.norm_added_k",
    "txt_attn.proj": "attn.to_add_out",
    "txt_mlp.0": "ff_context.linear_in",
    "txt_mlp.2": "ff_context.linear_out",
}
SINGLE = {
    "linear1": "attn.to_qkv_mlp_proj",
    "linear2": "attn.to_out",
    "norm.query_norm": "attn.norm_q",
    "norm.key_norm": "attn.norm_k",
}


def names(keys: Any) -> dict[str, str | tuple[str, ...]]:
    """Diffusers' name for each layer `keys` name (a fused attention's three)."""
    found: dict[str, str | tuple[str, ...]] = {}
    for key in keys:
        layer = key.rpartition(".")[0]
        if layer in TOP:
            found[layer] = TOP[layer]
            continue
        group, _, rest = layer.partition(".")
        index, _, within = rest.partition(".")
        table: dict[str, Any] = {"double_blocks": DOUBLE, "single_blocks": SINGLE}.get(group, {})
        new = table.get(within)
        if new is None:
            continue
        block = "transformer_blocks" if group == "double_blocks" else "single_transformer_blocks"
        found[layer] = (
            tuple(f"{block}.{index}.{n}" for n in new)
            if isinstance(new, tuple)
            else f"{block}.{index}.{new}"
        )
    return found


def transformer(
    sd: dict[str, torch.Tensor], meta: dict[str, str], dtype: torch.dtype, fp8: bool
) -> nn.Module:
    """Klein 9B's transformer, from its original names; each layer's original name is kept by
    its own (`original_names`, a fused attention's in `fused_names`) for LoRAs that use them."""
    from diffusers.models.transformers.transformer_flux2 import Flux2Transformer2DModel

    sd = _strip(sd, "model.diffusion_model.", "diffusion_model.")
    if "x_embedder.weight" not in sd:
        renamed = names(sd)
        sd = _renamed(sd, renamed)
        meta = _renamed_meta(meta, renamed)
    else:
        renamed = {}
    with torch.device("meta"):
        model = Flux2Transformer2DModel(**configs.FLUX2_KLEIN_9B)
    model = _load(model, sd, meta, dtype, fp8)
    model.original_names = {k: v for k, v in renamed.items() if isinstance(v, str)}
    model.fused_names = {k: v for k, v in renamed.items() if isinstance(v, tuple)}
    return model


def _renamed(
    sd: dict[str, torch.Tensor], renamed: dict[str, str | tuple[str, ...]]
) -> dict[str, torch.Tensor]:
    """`sd` in diffusers' names: a fused attention split in three, a norm's `scale` its
    `weight`, and the last layer's modulation its scale before its shift, as diffusers has it."""
    out: dict[str, torch.Tensor] = {}
    for key, t in sd.items():
        layer, _, suffix = key.rpartition(".")
        new = renamed.get(layer)
        if new is None:
            raise Failed(400, f"its file has a weight Flux.2's transformer hasn't, {key}")
        if suffix == "scale":
            suffix = "weight"
        if isinstance(new, tuple):
            out[f"{layer}.{suffix}"] = t
            continue
        if new == "norm_out.linear" and t.ndim and t.shape[0] % 2 == 0:
            shift, scale = t.chunk(2, dim=0)
            t = torch.cat([scale, shift])
        out[f"{new}.{suffix}"] = t
    for layer, new in renamed.items():
        if isinstance(new, tuple):
            split_fused(out, layer, new)
    return out


def _renamed_meta(
    meta: dict[str, str], renamed: dict[str, str | tuple[str, ...]]
) -> dict[str, str]:
    """The metadata's quantized layers in diffusers' names too."""
    raw = meta.get("_quantization_metadata")
    if not raw:
        return meta
    data = json.loads(raw)
    layers = {}
    for name, fmt in (data.get("layers") or {}).items():
        layer = name.removeprefix("model.diffusion_model.").removeprefix("diffusion_model.")
        new = renamed.get(layer, layer)
        for n in new if isinstance(new, tuple) else (new,):
            layers[n] = fmt
    return {**meta, "_quantization_metadata": json.dumps({**data, "layers": layers})}


def predict(model: Any, x: torch.Tensor, sigma: float, states: torch.Tensor) -> torch.Tensor:
    """The picture the transformer sees in latent `x` at `sigma`, prompted by `states` (one
    for each in the batch): it's given `x` as a row of tokens after the prompt's, each with its
    place, (0, row, column, 0), the prompt's (0, 0, 0, index), and the sigma as its time."""
    dtype = next(model.parameters()).dtype
    b, c, h, w = x.shape
    tokens = x.reshape(b, c, h * w).transpose(1, 2).to(dtype)
    zero = torch.zeros(1, dtype=torch.long)
    img_ids = torch.cartesian_prod(zero, torch.arange(h), torch.arange(w), zero)
    txt_ids = torch.cartesian_prod(zero, zero, zero, torch.arange(states.shape[1]))
    out = model(
        hidden_states=tokens,
        encoder_hidden_states=states.to(x.device, dtype),
        timestep=torch.full((b,), sigma, device=x.device, dtype=dtype),
        img_ids=img_ids.to(x.device),
        txt_ids=txt_ids.to(x.device),
        guidance=None,
        return_dict=False,
    )[0]
    velocity = out.float().transpose(1, 2).reshape(b, c, h, w)
    return x - sigma * velocity


# ── The VAE ─────────────────────────────────────────────────────────────────


def vae(sd: dict[str, torch.Tensor], dtype: torch.dtype) -> nn.Module:
    """Flux.2's VAE from its original names (or diffusers'), its batch norm's statistics too."""
    from diffusers import AutoencoderKLFlux2
    from diffusers.loaders.single_file_utils import convert_ldm_vae_checkpoint

    sd = _strip(sd, "vae.", "first_stage_model.")
    if not any(k.startswith("encoder.down_blocks.") for k in sd):
        bn = {k: sd.pop(k) for k in [k for k in sd if k.startswith("bn.")]}
        # Its file keeps the convolutions either side of its latents in the encoder and decoder.
        for old, new in (
            ("encoder.quant_conv.", "quant_conv."),
            ("decoder.post_quant_conv.", "post_quant_conv."),
        ):
            for k in [k for k in sd if k.startswith(old)]:
                sd[new + k.removeprefix(old)] = sd.pop(k)
        sd = convert_ldm_vae_checkpoint(sd, configs.FLUX2_VAE) | bn
    with torch.device("meta"):
        model = AutoencoderKLFlux2(**configs.FLUX2_VAE)
    return _load(model, sd, {}, dtype)


def _statistics(vae: Any, like: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
    mean = vae.bn.running_mean.view(1, -1, 1, 1).to(like.device, like.dtype)
    std = torch.sqrt(vae.bn.running_var.view(1, -1, 1, 1) + vae.config.batch_norm_eps)
    return mean, std.to(like.device, like.dtype)


def unpacked(vae: Any, z: torch.Tensor) -> torch.Tensor:
    """A latent as the VAE decodes it: its normalizing undone, each of its 128 channels' 2 × 2
    back in place, 32 channels twice as big."""
    mean, std = _statistics(vae, z)
    z = z * std + mean
    b, c, h, w = z.shape
    z = z.reshape(b, c // 4, 2, 2, h, w).permute(0, 1, 4, 2, 5, 3)
    return z.reshape(b, c // 4, h * 2, w * 2)


def packed(vae: Any, z: torch.Tensor) -> torch.Tensor:
    """What the VAE encodes, as the transformer takes it: each 2 × 2 as 128 channels,
    normalized."""
    b, c, h, w = z.shape
    z = z.reshape(b, c, h // 2, 2, w // 2, 2).permute(0, 1, 3, 5, 2, 4)
    z = z.reshape(b, c * 4, h // 2, w // 2)
    mean, std = _statistics(vae, z)
    return (z - mean) / std
