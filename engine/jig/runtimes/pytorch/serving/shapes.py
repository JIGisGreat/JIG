# Written after TripoSG's pipeline (github.com/VAST-AI-Research/TripoSG): Copyright (c) 2025
# VAST-AI-Research and contributors. MIT License; its notice in full is in `triposg.LICENSE`, beside
# this file.
#
# JIG's changes: how its pipeline sees the picture and steps the latent, written again as JIG's own
# steps, the mesh made by JIG's own coarse-to-fine sampling and marching cubes.

"""Generate Geometry's steps (docs/ai/models/sound-and-3d.md#generating-geometry), each on its own
part, as Encode Prompt, Sample and VAE Decode are: the picture seen by DINOv2 (`condition`), a
shape's latent made from noise by TripoSG's transformer (`generate`, `triposg.py`), and the latent
made a mesh by its VAE (`decode`), by marching cubes (`marching.py`) on how far inside the shape
each point of a lattice is.

What each is given is as TripoSG's own pipeline gives it: the picture cut to its foreground by
its alpha, on white, padded square by a tenth of its longer side, then resized to 256 on its
shorter side, cropped to 224 at the centre and normalized as ImageNet's are, DINOv2's whole last
layer its condition; 2,048 tokens of noise, made the shape in Euler steps of its rectified flow
from time 1 to 0 evenly, each guided by the picture against none (zeros) at Guidance; the lattice
in -1.005 to 1.005, Resolution cells a side, sampled at a coarse lattice first and then, at each
finer one, only near where the coarser changes sign, the rest taken from the coarser."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import marching
import numpy as np
import torch
import torch.nn.functional as F
from depth import convert
from devices import measured
from networks import Failed
from PIL import Image
from safetensors.torch import load_file
from steps import read, write
from torch import nn
from triposg import CHANNELS, TOKENS

# DINOv2 Large as TripoSG's image_encoder_dinov2/config.json has it (facebook/dinov2-large's).
DINOV2_LARGE = {
    "hidden_size": 1024,
    "num_attention_heads": 16,
    "num_hidden_layers": 24,
    "mlp_ratio": 4,
    "patch_size": 14,
    "image_size": 518,
    "layerscale_value": 1.0,
    "layer_norm_eps": 1e-6,
    "qkv_bias": True,
    "use_swiglu_ffn": False,
    "hidden_act": "gelu",
}
PATCH = "embeddings.patch_embeddings.projection.weight"
SIZES = {384: "Small", 768: "Base", 1024: "Large", 1536: "Giant"}
# How the picture's seen: its feature extractor's sizes, and ImageNet's mean and spread.
SHORTER, CROP, PAD = 256, 224, 0.1
MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)
# The lattice's bounds, the coarsest lattice's least cells a side, a point near the surface by
# its logit, and the points the VAE takes at once.
BOUND, COARSEST, NEAR = 1.005, 48, 0.95
CHUNK = {"cpu": 8192}
GPU_CHUNK = 65536


def image_encoder(path: str, dtype: torch.dtype) -> nn.Module:
    """An image encoder's file as transformers' DINOv2, in system memory."""
    from transformers import Dinov2Config, Dinov2Model

    try:
        sd = convert(load_file(path))
    except Exception as e:
        raise Failed(400, f"It can't be read as an image encoder: {e}") from e
    width = int(sd[PATCH].shape[0]) if PATCH in sd else 0
    if width != DINOV2_LARGE["hidden_size"] or "embeddings.register_tokens" in sd:
        raise Failed(400, "It isn't DINOv2 Large, the image encoder TripoSG takes")
    with torch.device("meta"):
        model = Dinov2Model(Dinov2Config(**DINOV2_LARGE))
    sd = {k: v.to(dtype) for k, v in sd.items()}
    missing, unexpected = model.load_state_dict(sd, strict=False, assign=True)
    if missing or unexpected:
        raise Failed(400, f"Its weights aren't DINOv2's: {(missing or unexpected)[0]}")
    model.family = f"DINOv2 {SIZES[width]}"  # type: ignore[attr-defined]
    return model.eval().requires_grad_(False)


def _cut(alpha: np.ndarray) -> bool:
    """Whether a picture's alpha cuts out its foreground: a hundredth of it clear and a
    hundredth solid, as TripoSG's pipeline tells."""
    least = alpha.size * 0.01
    return int((alpha < 12.8).sum()) >= least and int((alpha >= 243.2).sum()) >= least


def picture(path: str) -> torch.Tensor:
    """The picture as DINOv2 sees it for TripoSG (1 × 3 × 224 × 224)."""
    with Image.open(path) as im:
        im.load()
        rgba = np.asarray(im.convert("RGBA"))
    alpha = rgba[..., 3]
    rgb = rgba[..., :3].astype(np.float32) / 255
    if _cut(alpha):
        a = alpha.astype(np.float32)[..., None] / 255
        rgb = rgb * a + (1 - a)
        rows, cols = np.nonzero(alpha)
        rgb = rgb[rows.min() : rows.max() + 1, cols.min() : cols.max() + 1]
    h, w = rgb.shape[:2]
    across = int(max(w, h) * PAD)
    side = int(across + abs(w - h) / 2)
    pad = ((side, side), (across, across)) if w > h else ((across, across), (side, side))
    rgb = np.pad(rgb, (*pad, (0, 0)), constant_values=1.0)
    im = Image.fromarray((rgb * 255).astype(np.uint8))
    w, h = im.size
    size = (SHORTER, int(SHORTER * h / w)) if w <= h else (int(SHORTER * w / h), SHORTER)
    im = im.resize(size, Image.Resampling.BICUBIC)
    left, top = (size[0] - CROP) // 2, (size[1] - CROP) // 2
    x = np.asarray(im.crop((left, top, left + CROP, top + CROP))).astype(np.float32) / 255
    return torch.from_numpy((x - MEAN) / STD).permute(2, 0, 1)[None]


def condition(part: Any, body: dict[str, Any]) -> dict[str, Any]:
    """The picture's DINOv2 tokens (257 × 1,024), kept as a tensor file."""
    p, done = part(body, "encoder"), {}
    encoder = p.need("clip_vision")
    param = next(encoder.parameters())
    with measured(done), torch.inference_mode():
        pixels = picture(str(body["image"])).to(param.device, param.dtype)
        seen = encoder(pixel_values=pixels).last_hidden_state[0]
        done["condition"] = write(body["into"], {"condition": seen.float()}, {"encoder": p.name})
    return done


def generate(part: Any, body: dict[str, Any], on_step: Any) -> dict[str, Any]:
    """A shape's latent (2,048 × 64) from `seed`'s noise in `steps` steps, seeing the picture's
    condition at `guidance`, said a step at a time."""
    p, done = part(body, "model"), {}
    model = p.need("3d_models")
    param = next(model.parameters())
    device, dtype = param.device, param.dtype
    steps, guidance = int(body["steps"]), float(body["guidance"])
    with measured(done), torch.inference_mode():
        tensors, _ = read(body["condition"])
        seen = tensors["condition"][None].to(device, dtype)
        guided = guidance > 1
        if guided:
            seen = torch.cat([torch.zeros_like(seen), seen])
        made = torch.Generator(device=device).manual_seed(int(body["seed"]))
        x = torch.randn((1, TOKENS, CHANNELS), generator=made, device=device, dtype=dtype)
        times = [1 - i / steps for i in range(steps)] + [0.0]
        on_step(0, steps)
        for i in range(steps):
            t = torch.full((len(seen),), times[i] * 1000, device=device)
            v = model(x.expand(len(seen), -1, -1), t, seen).float()
            if guided:
                none, given = v.chunk(2)
                v = none + guidance * (given - none)
            x = (x.float() + (times[i] - times[i + 1]) * v).to(dtype)
            on_step(i + 1, steps)
        done["latent"] = write(body["into"], {"latent": x[0].float()}, {"steps": str(steps)})
    return done


def lattices(cells: int) -> list[int]:
    """The lattices sampled in turn, each twice as fine as the one before, to `cells` a side."""
    out = [cells]
    while out[-1] % 2 == 0 and out[-1] // 2 >= COARSEST:
        out.append(out[-1] // 2)
    return out[::-1]


def _grown(mask: torch.Tensor) -> torch.Tensor:
    """`mask` with each point's 26 neighbours."""
    m = mask[None, None].to(torch.float16 if mask.is_cuda else torch.float32)
    return F.max_pool3d(m, 3, stride=1, padding=1)[0, 0] > 0


def _near(grid: torch.Tensor) -> torch.Tensor:
    """The points near the surface: those whose sign differs from a neighbour's, or whose logit
    is small, and their neighbours."""
    inside = grid > 0
    near = grid.abs() < NEAR
    for axis in range(3):
        changes = inside.narrow(axis, 1, inside.shape[axis] - 1) != inside.narrow(
            axis, 0, inside.shape[axis] - 1
        )
        near.narrow(axis, 1, near.shape[axis] - 1).logical_or_(changes)
        near.narrow(axis, 0, near.shape[axis] - 1).logical_or_(changes)
    return _grown(near)


def _points(at: torch.Tensor, cells: int) -> torch.Tensor:
    return at.float() * (2 * BOUND / cells) - BOUND


def decode(part: Any, body: dict[str, Any], on_step: Any) -> dict[str, Any]:
    """The latent as a mesh, its vertices (in -1.005 to 1.005, Y up) and triangles kept as a
    NumPy file in `into`, said a lattice at a time."""
    p, done = part(body, "vae"), {}
    if p.family is None or p.family.name != "TripoSG":
        raise Failed(400, f"{p.name} isn't TripoSG's VAE")
    vae = p.module
    param = next(vae.parameters())
    device, dtype = param.device, param.dtype
    chunk = CHUNK.get(device.type, GPU_CHUNK)
    sizes = lattices(int(body["resolution"]))
    with measured(done), torch.inference_mode():
        tensors, _ = read(body["latent"])
        cached = vae.keys(tensors["latent"][None].to(device, dtype))

        def field(points: torch.Tensor) -> torch.Tensor:
            return torch.cat([vae.occupancy(c, cached).float() for c in points.split(chunk)])

        on_step(0, len(sizes))
        n = sizes[0]
        axis = torch.arange(n + 1, device=device)
        every = torch.stack(torch.meshgrid(axis, axis, axis, indexing="ij"), -1).view(-1, 3)
        grid = field(_points(every, n)).view(n + 1, n + 1, n + 1)
        del every
        on_step(1, len(sizes))
        for i, n in enumerate(sizes[1:]):
            fine = torch.zeros((n + 1,) * 3, dtype=torch.bool, device=device)
            fine[::2, ::2, ::2] = _near(grid)
            fine = _grown(fine)
            grid = F.interpolate(
                grid[None, None], (n + 1,) * 3, mode="trilinear", align_corners=True
            )
            grid = grid[0, 0]
            grid[fine] = field(_points(torch.nonzero(fine), n))
            del fine
            on_step(i + 2, len(sizes))
        vertices, faces = marching.surface(grid)
        del grid
    if not len(faces):
        raise Failed(400, "TripoSG made no shape of it: try another Seed, or more Steps")
    path = Path(body["into"]) / "shape.npz"
    np.savez(
        path,
        vertices=(vertices * (2 * BOUND / n) - BOUND).cpu().numpy().astype(np.float32),
        faces=faces.cpu().numpy().astype(np.int32),
    )
    return done | {"mesh": str(path), "vertices": len(vertices), "faces": len(faces)}
