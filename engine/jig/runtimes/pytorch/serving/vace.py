"""Wan 2.1 VACE (docs/ai/models/video.md#wan-vace): Wan 2.1's transformer with VACE's blocks beside
some of its layers (`wan.py`), which make the video follow control frames.

Wan VACE to Video's step makes what those blocks see, as ComfyUI's WanVaceToVideo makes it: the
control frames scaled to cover the video and cut at their middle, grey where there are fewer than
its frames, split by their masks (white where the video is made, black where the frame is kept, all
white for none) into the part kept and the part made, each encoded by Wan 2.1's VAE; and the masks,
each 8 × 8 of their pixels as 64 channels, at the latent's frames: 96 channels in all. A reference
picture is encoded as one more frame before them, with no mask, which Sample drops after (`trim`).

The conditionings carry it (`conditionings.py`, the engine's). At each step VACE's blocks see it
with the video, and their hints, times its Strength, are added to the transformer's layers; a row
whose conditioning carries none is given nothing at strength 0, as ComfyUI gives it."""

from __future__ import annotations

import json
from typing import Any

import networks
import torch
import wan_vae
from networks import Failed
from PIL import Image
from torch.nn import functional as F

# The pixels on each side of a latent's, which VACE takes its mask's as channels.
STRIDE = 8


def _pictures(paths: list[str], width: int, height: int, mode: str) -> torch.Tensor:
    """Each picture in `paths` scaled to cover `width` × `height` and cut at its middle, as
    `(pictures, channels, height, width)` from 0 to 1; `mode` is Pillow's, RGB or L (a mask)."""
    found = []
    for path in paths:
        with Image.open(path) as im:
            p = im.convert(mode)
        scale = max(width / p.width, height / p.height)
        size = (max(width, round(p.width * scale)), max(height, round(p.height * scale)))
        p = p.resize(size, Image.Resampling.BILINEAR)
        left, top = (p.width - width) // 2, (p.height - height) // 2
        p = p.crop((left, top, left + width, top + height))
        x = torch.frombuffer(bytearray(p.tobytes()), dtype=torch.uint8).reshape(height, width, -1)
        found.append(x.permute(2, 0, 1).float() / 255)
    if not found:
        return torch.zeros(0, 3 if mode == "RGB" else 1, height, width)
    return torch.stack(found)


def _padded(x: torch.Tensor, length: int, value: float) -> torch.Tensor:
    """`x`'s first `length` pictures, and more of `value` after when it has fewer."""
    x = x[:length]
    if len(x) < length:
        x = torch.cat([x, x.new_full((length - len(x), *x.shape[1:]), value)])
    return x


def _encoded(vae: Any, frames: torch.Tensor) -> torch.Tensor:
    """Pictures (`(frames, 3, height, width)`, 0 to 1) as a video's latent, normalized."""
    p = next(vae.parameters())
    return wan_vae.encoded(vae, (frames * 2 - 1).transpose(0, 1)[None].to(p.device, p.dtype))


def context(vae: Any, body: dict[str, Any]) -> tuple[torch.Tensor, int]:
    """What VACE's blocks see of `body`'s control `frames` and their `masks` (paths, either may
    be empty) at `width` × `height` × `length` frames, `(1, 96, latent frames, height / 8,
    width / 8)`, and how many latent frames Sample drops after: 1 with a `reference` picture."""
    if not wan_vae.is_vae(vae) or vae.config.z_dim != 16:
        raise Failed(400, "Wan VACE to Video needs Wan 2.1's VAE")
    w, h, length = int(body["width"]), int(body["height"]), int(body["length"])
    if w % STRIDE or h % STRIDE or length < 1:
        raise Failed(400, f"Wan VACE's Width and Height are multiples of {STRIDE}")
    with torch.inference_mode():
        # Only the first `length` of each are opened: the rest aren't followed.
        shown, masks = (list(body.get(k) or [])[:length] for k in ("frames", "masks"))
        video = _padded(_pictures(shown, w, h, "RGB"), length, 0.5) - 0.5
        mask = _padded(_pictures(masks, w, h, "L"), length, 1.0)
        kept, made = video * (1 - mask) + 0.5, video * mask + 0.5
        z = torch.cat([_encoded(vae, kept), _encoded(vae, made)], 1)
        hm, wm = h // STRIDE, w // STRIDE
        m = mask[:, 0].reshape(length, hm, STRIDE, wm, STRIDE).permute(2, 4, 0, 1, 3)
        m = m.reshape(1, STRIDE * STRIDE, length, hm, wm)
        m = F.interpolate(m, size=(z.shape[2], hm, wm), mode="nearest-exact")
        trim = 0
        if body.get("reference"):
            r = _encoded(vae, _pictures([body["reference"]], w, h, "RGB"))
            z = torch.cat([torch.cat([r, torch.zeros_like(r)], 1), z], 2)
            m = torch.cat([m.new_zeros(1, STRIDE * STRIDE, 1, hm, wm), m], 2)
            trim = 1
        return torch.cat([z, m.to(z)], 1), trim


def carried(
    tensors: dict[str, torch.Tensor], meta: dict[str, str], family: networks.Family
) -> dict[str, Any]:
    """The control frames a conditioning carries, what VACE's blocks see of them and their
    Strength; refused for a model that isn't Wan 2.1 VACE."""
    if "VACE" not in family.name:
        raise Failed(
            400,
            f"This conditioning carries Wan VACE's control frames: {family.name} doesn't follow "
            "them, Wan 2.1 VACE does",
        )
    found = json.loads(meta["vace"])
    return {"context": tensors[found["tensor"]].float(), "strength": float(found["strength"])}


def control(
    model: Any, family: networks.Family, conds: list[dict[str, Any]], x: torch.Tensor
) -> dict[str, torch.Tensor] | None:
    """What VACE's blocks are given with latent `x`, its rows' conditionings' control frames and
    each one's Strength for each block: zeros at strength 0 for a row whose carries none. None for
    a model that isn't VACE's."""
    if "VACE" not in family.name:
        return None
    contexts, strengths = [], []
    for cond in conds:
        found = cond.get("vace")
        if found is None:
            contexts.append(torch.zeros(1, model.config.vace_in_channels, *x.shape[2:]))
            strengths.append(0.0)
            continue
        if found["context"].shape[2:] != x.shape[2:]:
            raise Failed(
                400,
                "Wan VACE's control frames aren't the latent's size and length: link Wan VACE to "
                "Video's Latent into Sample",
            )
        contexts.append(found["context"])
        strengths.append(found["strength"])
    layers = len(model.config.vace_layers)
    scale = torch.tensor(strengths).view(1, -1, 1, 1).expand(layers, -1, 1, 1)
    return {"control_hidden_states": torch.cat(contexts), "control_hidden_states_scale": scale}
