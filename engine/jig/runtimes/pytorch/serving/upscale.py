"""Upscale Image's models (docs/ai/models/editing-images.md#upscaling): a file in `upscale_models/`
built by Spandrel, which tells its architecture from its tensors (ESRGAN, SwinIR, HAT, DAT, SPAN and
the rest of those it has under permissive licences), and a picture run through it a tile at a
time, so a big picture needs no more of the GPU than a tile does. Tiles overlap and are blended
where they meet, and on running out of memory the tile is halved and the picture started again.
A `.pth` file is read with PyTorch's weights only, so nothing in it runs."""

from __future__ import annotations

import pickle
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

import torch
from networks import Failed, needs
from PIL import Image
from safetensors.torch import load_file

# What Upscale Image runs: models that make a picture larger, and those that clean one up at
# its size (a scale of 1). Spandrel's face restorers (Restore Faces') and inpainting aren't these.
PURPOSES = ("SR", "Restoration")
# What each purpose is for, as said.
FOR = {
    "SR": "upscaling",
    "Restoration": "upscaling",
    "FaceSR": "restoring faces",
    "Inpainting": "inpainting",
}
# A tile's side before the model, how much tiles overlap, and the smallest tried.
TILE = 512
OVERLAP = 32
SMALLEST = 64
# The side of the picture a model is tried on when it's loaded to compute in less than fp32.
TRIAL = 16


def load(path: str, dtype: torch.dtype, purposes: tuple[str, ...] = PURPOSES) -> Any:
    """A file's model as Spandrel describes it, in system memory, computing in `dtype` when its
    architecture can and a small picture runs through it so, else in fp32; refused when it
    isn't for one of `purposes`."""
    spandrel = needs("spandrel")
    try:
        if path.lower().endswith(".pth"):
            sd = torch.load(path, map_location="cpu", weights_only=True)
        else:
            sd = load_file(path)
        sd = spandrel.canonicalize_state_dict(sd)
        model = spandrel.ModelLoader().load_from_state_dict(sd)
    except spandrel.UnsupportedModelError as e:
        raise Failed(400, "Spandrel doesn't know this model's architecture") from e
    except pickle.UnpicklingError as e:  # more than tensors in a .pth: nothing of it is run
        raise Failed(400, "It holds more than a model's weights, so it isn't read") from e
    except Exception as e:  # a broken file, or tensors Spandrel can't build its network from
        raise Failed(400, f"It can't be read as a model: {e}") from e
    if not isinstance(model, spandrel.ImageModelDescriptor) or model.purpose not in purposes:
        what, task = FOR.get(model.purpose, model.purpose), FOR[purposes[0]]
        raise Failed(400, f"It's {model.architecture.name}, a model for {what}, not {task}")
    supported = {torch.bfloat16: model.supports_bfloat16, torch.float16: model.supports_half}
    chosen = dtype if supported.get(dtype, True) else torch.float32
    model.to(chosen)
    model.eval()
    if chosen != torch.float32 and not _runs(model):
        model.to(torch.float32)
    return model


def _runs(model: Any) -> bool:
    """Whether `model` runs a small picture in the type it's in. Spandrel says some
    architectures compute in bf16 that make a part in fp32 and fail when it meets the rest
    (ATD's attention mask), so the claim is tried rather than trusted."""
    param = next(model.model.parameters())
    x = torch.rand(1, model.input_channels, TRIAL, TRIAL, dtype=param.dtype)
    try:
        with torch.inference_mode():
            model(x)
    except RuntimeError:
        return False
    return True


def describe(model: Any) -> dict[str, Any]:
    return {"architecture": model.architecture.name, "scale": model.scale}


def upscale(
    model: Any,
    image_path: str,
    folder: str,
    most: int,
    on_tile: Callable[[int, int], None],
    out_of_memory: Callable[[BaseException], bool],
    give_back: Callable[[], None],
) -> dict[str, Any]:
    """A picture through `model`, as a PNG file in `folder`, its alpha (if it has one) scaled
    by Lanczos beside it; refused when it would have more pixels than `most`, the most the
    engine reads. Says each tile as it's done."""
    with Image.open(image_path) as im:
        im.load()
        if "transparency" in im.info:  # a palette's or a colour's, as a tRNS chunk gives it
            im = im.convert("RGBA")
        alpha = im.getchannel("A") if "A" in im.getbands() else None
        picture = im.convert("L" if model.input_channels == 1 else "RGB")
    w, h, s = picture.width, picture.height, model.scale
    if w * s * h * s > most:
        size = f"{w * s:,} × {h * s:,}"
        raise Failed(400, f"At {s}×, it would be {size}, more pixels than JIG reads ({most:,})")
    param = next(model.model.parameters())
    x = torch.frombuffer(bytearray(picture.tobytes()), dtype=torch.uint8)
    x = x.reshape(h, w, -1).permute(2, 0, 1)[None].float().div_(255)
    tile = TILE if model.tiling == needs("spandrel").ModelTiling.SUPPORTED else max(w, h)
    while True:
        try:
            out = _tiled(model, x, tile, param.device, param.dtype, on_tile)
            break
        except Exception as e:
            if not out_of_memory(e) or tile <= SMALLEST:
                raise
            give_back()
            tile = max(SMALLEST, min(tile, max(w, h)) // 2)
    pixels = out[0].mul_(255).round_().clamp_(0, 255).to(torch.uint8).permute(1, 2, 0).numpy()
    made = Image.fromarray(pixels[..., 0] if pixels.shape[2] == 1 else pixels)
    if alpha is not None:
        made = made.convert("RGBA" if made.mode == "RGB" else "LA")
        made.putalpha(alpha.resize(made.size, Image.Resampling.LANCZOS))
    path = Path(folder) / f"{uuid.uuid4().hex}.png"
    made.save(path, "PNG", compress_level=4)
    return {"image": str(path), "width": made.width, "height": made.height}


def _tiled(
    model: Any,
    x: torch.Tensor,
    tile: int,
    device: torch.device,
    dtype: torch.dtype,
    on_tile: Callable[[int, int], None],
) -> torch.Tensor:
    """`x` (1, C, H, W, from 0 to 1, in system memory) through `model` in tiles of `tile`
    pixels a side, overlapping, each weighted down to nothing across the overlap where it
    meets another, so the seams don't show; the whole in system memory, in fp32."""
    _, _, h, w = x.shape
    s = model.scale
    ys, xs = _starts(h, tile), _starts(w, tile)
    out = torch.zeros(1, model.output_channels, h * s, w * s)
    weight = torch.zeros(1, 1, h * s, w * s)
    n, i = len(ys) * len(xs), 0
    for top in ys:
        for left in xs:
            bottom, right = min(top + tile, h), min(left + tile, w)
            piece = x[:, :, top:bottom, left:right].to(device, dtype)
            got = model(piece).float().cpu()
            ramp = _ramp(got.shape[2:], (top > 0, bottom < h, left > 0, right < w), OVERLAP * s)
            out[:, :, top * s : bottom * s, left * s : right * s] += got * ramp
            weight[:, :, top * s : bottom * s, left * s : right * s] += ramp
            i += 1
            on_tile(i, n)
    return out.div_(weight.clamp_(min=1e-6))


def _starts(size: int, tile: int) -> list[int]:
    """Where each tile starts along a side of `size`, overlapping by OVERLAP, the last ending at
    the side's end."""
    if size <= tile:
        return [0]
    step = tile - OVERLAP
    starts = list(range(0, size - tile, step))
    return [*starts, size - tile]


def _ramp(shape: torch.Size, edges: tuple[bool, bool, bool, bool], width: int) -> torch.Tensor:
    """A tile's weights: 1 inside, falling across `width` pixels at each edge that meets another
    tile (top, bottom, left, right), never quite to 0."""
    h, w = shape
    ys, xs = torch.ones(h), torch.ones(w)
    fall = torch.linspace(1 / (width + 1), 1, width + 1)[:-1] if width else torch.ones(0)
    top, bottom, left, right = edges
    for on, line, flip in (
        (top, ys, False),
        (bottom, ys, True),
        (left, xs, False),
        (right, xs, True),
    ):
        k = min(width, len(line))
        if on and k:
            part = fall[:k] if not flip else fall[:k].flip(0)
            if flip:
                line[-k:] = torch.minimum(line[-k:], part)
            else:
                line[:k] = torch.minimum(line[:k], part)
    return (ys[:, None] * xs[None, :])[None, None]
