"""Wan's VAEs (docs/ai/models/video.md#wan-21, #wan-22-ti2v): 2.1's, whose latents are 16 channels
an eighth of the picture's sides, and 2.2's, 48 channels a sixteenth, which sees the picture as 2 ×
2 patches of it; each makes a latent frame of the first frame and of every four after. Both are
diffusers' network, from the original names (ComfyUI's files) or diffusers'.

A latent JIG keeps is normalized by the VAE's mean and deviation for each channel, as the
transformer takes it, so VAE Decode and Encode undo and do that. VAE Decode decodes a latent frame
at a time, the VAE's cache carrying what each needs of those before, and writes each frame as it
comes, so a long video takes no more memory than a frame."""

from __future__ import annotations

import re
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

import configs
import torch
from networks import _load, _strip
from PIL import Image
from torch import nn

CONFIGS = {"Wan 2.1": configs.WAN21_VAE, "Wan 2.2": configs.WAN22_VAE}
# 2.2's residual blocks' parts, in the original names and diffusers'.
RESNET = (
    ("residual.0.", "norm1."),
    ("residual.2.", "conv1."),
    ("residual.3.", "norm2."),
    ("residual.6.", "conv2."),
    ("shortcut.", "conv_shortcut."),
)
SAMPLED = re.compile(r"(down|up)samples\.(\d+)\.(?:down|up)samples\.(\d+)\.(.*)")


def vae(sd: dict[str, torch.Tensor], dtype: torch.dtype, name: str = "Wan 2.1") -> nn.Module:
    """Wan's VAE `name`, 2.1's or 2.2's, from its original names or diffusers'."""
    from diffusers import AutoencoderKLWan
    from diffusers.loaders.single_file_utils import convert_wan_vae_to_diffusers

    sd = _strip(sd, "vae.", "first_stage_model.")
    if "decoder.conv_in.weight" not in sd:
        sd = _names_22(sd) if name == "Wan 2.2" else convert_wan_vae_to_diffusers(sd)
    with torch.device("meta"):
        model = AutoencoderKLWan(**CONFIGS[name])
    return _load(model, sd, {}, dtype)


def _names_22(sd: dict[str, torch.Tensor]) -> dict[str, torch.Tensor]:
    """2.2's original names as diffusers names them, which diffusers' own conversion for a single
    file doesn't do (its script for the repository does)."""
    return {_name_22(k): v for k, v in sd.items()}


def _name_22(key: str) -> str:
    if key.startswith(("conv1.", "conv2.")):
        return ("quant_conv." if key[4] == "1" else "post_quant_conv.") + key[6:]
    side, rest = key.split(".", 1)
    found = SAMPLED.fullmatch(rest)
    if found:
        way, block, place, tail = found.groups()
        blocks = f"{side}.{way}_blocks.{block}"
        if tail.startswith(("resample.", "time_conv.")):
            return f"{blocks}.{way}sampler.{tail}"
        return f"{blocks}.resnets.{place}.{_resnet(tail)}"
    if rest.startswith("middle.1."):
        return f"{side}.mid_block.attentions.0.{rest[9:]}"
    if rest.startswith(("middle.0.", "middle.2.")):
        return f"{side}.mid_block.resnets.{int(rest[7]) // 2}.{_resnet(rest[9:])}"
    if rest.startswith("head.0."):
        return f"{side}.norm_out.{rest[7:]}"
    if rest.startswith("head.2."):
        return f"{side}.conv_out.{rest[7:]}"
    if rest.startswith("conv1."):
        return f"{side}.conv_in.{rest[6:]}"
    return key


def _resnet(tail: str) -> str:
    for old, new in RESNET:
        if tail.startswith(old):
            return new + tail[len(old) :]
    return tail


def is_vae(module: Any) -> bool:
    return type(module).__name__ == "AutoencoderKLWan"


def _statistics(vae: Any, like: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
    mean = torch.tensor(vae.config.latents_mean).view(1, -1, 1, 1, 1)
    std = torch.tensor(vae.config.latents_std).view(1, -1, 1, 1, 1)
    return mean.to(like.device, like.dtype), std.to(like.device, like.dtype)


def decode(
    vae: Any, z: torch.Tensor, folder: str, frame: Callable[[int, int], None] | None = None
) -> list[str]:
    """Each frame of each video in latent `z` (a picture's latent is a video of one frame), a
    PNG file in `folder`, decoded a latent frame at a time; `frame(i, n)` after each."""
    from diffusers.models.autoencoders.autoencoder_kl_wan import unpatchify

    if z.ndim == 4:
        z = z.unsqueeze(2)
    dtype = next(vae.parameters()).dtype
    device = next(vae.parameters()).device
    patch = vae.config.patch_size
    files: list[str] = []
    total = z.shape[0] * z.shape[2]
    for b, one in enumerate(z):
        mean, std = _statistics(vae, one[None])
        x = vae.post_quant_conv((one[None] * std + mean).to(device, dtype))
        vae.clear_cache()
        try:
            for i in range(x.shape[2]):
                vae._conv_idx = [0]
                out = vae.decoder(
                    x[:, :, i : i + 1],
                    feat_cache=vae._feat_map,
                    feat_idx=vae._conv_idx,
                    first_chunk=i == 0,
                )
                if patch:
                    out = unpatchify(out, patch_size=patch)
                for picture in out[0].float().clamp(-1, 1).unbind(1):
                    files.append(_png(picture, folder))
                if frame:
                    frame(b * z.shape[2] + i + 1, total)
        finally:
            vae.clear_cache()
    return files


def _png(picture: torch.Tensor, folder: str) -> str:
    pixels = ((picture + 1) * 127.5).round().to(torch.uint8).permute(1, 2, 0).cpu().numpy()
    path = Path(folder) / f"{uuid.uuid4().hex}.png"
    Image.fromarray(pixels).save(path, "PNG", compress_level=4)
    return str(path)


def encoded(vae: Any, x: torch.Tensor) -> torch.Tensor:
    """A picture (`x`, -1 to 1) as a video's first frame's latent, or a video's frames
    (`(batch, 3, frames, height, width)`) as its latent, normalized."""
    z = vae.encode(x if x.ndim == 5 else x.unsqueeze(2)).latent_dist.mode().float()
    mean, std = _statistics(vae, z)
    return (z - mean) / std
