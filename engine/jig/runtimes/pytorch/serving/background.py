"""Remove Background's model (docs/ai/models/editing-images.md#removing-backgrounds): BiRefNet,
built by JIG's own network (`birefnet.py`) from its weights alone, as Hugging Face's repositories
save them (`model.safetensors`) or as its authors' `.pth` files have them, read with PyTorch's
weights only, so nothing in either runs. A picture is seen squeezed to a square of Resolution's
side, normalized as ImageNet's, and the foreground's odds scaled back to its size: a grey mask,
white the foreground, and the picture with its alpha made the mask's (times any alpha it had)."""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any

import birefnet
import numpy as np
import torch
from networks import Failed
from PIL import Image
from safetensors.torch import load_file
from torch import nn
from torch.nn import functional as F

# ImageNet's mean and spread, which the picture is normalized by, as the backbone was trained.
MEAN = torch.tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1)
STD = torch.tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1)
# Prefixes a training run leaves on every name: a compiled model's and a parallel one's.
PREFIXES = ("_orig_mod.", "module.")
# Each Swin by its width (and Swin-T's depth, against Swin-S's), as said.
SIZES = {192: "Swin-L", 128: "Swin-B", 96: "Swin-T"}


def family(dim: int, depths: list[int]) -> str:
    size = "Swin-S" if dim == 96 and depths[2] > 6 else SIZES.get(dim, f"Swin {dim}")
    return f"BiRefNet {size}"


def load(path: str, dtype: torch.dtype) -> nn.Module:
    """A background model's file as BiRefNet, in system memory, its family said as `family`."""
    try:
        if path.lower().endswith(".pth"):
            sd = torch.load(path, map_location="cpu", weights_only=True)
        else:
            sd = load_file(path)
    except Exception as e:  # a pickle with more than tensors
        raise Failed(400, f"It can't be read as a background model: {e}") from e
    if not isinstance(sd, dict):
        raise Failed(400, "It holds no state dict")
    for prefix in PREFIXES:
        if sd and all(k.startswith(prefix) for k in sd):
            sd = {k.removeprefix(prefix): v for k, v in sd.items()}
    try:
        shape = birefnet.shape(sd)
    except KeyError as e:
        why = "It isn't BiRefNet on a Swin backbone, the background model JIG runs"
        raise Failed(400, why) from e
    with torch.device("meta"):
        model = birefnet.BiRefNet(**shape)
    want = model.state_dict()
    sd = {
        k: v.to(dtype) if v.is_floating_point() and k in want else v
        for k, v in sd.items()
        if not birefnet.UNUSED.search(k)
    }
    missing, unexpected = model.load_state_dict(sd, strict=False, assign=True)
    if missing:
        raise Failed(400, f"its file is missing {len(missing)} weights, such as {missing[0]}")
    if unexpected:
        raise Failed(
            400, f"its file has {len(unexpected)} weights the model hasn't, such as {unexpected[0]}"
        )
    model.family = family(shape["dim"], shape["depths"])  # type: ignore[attr-defined]
    return model.eval().requires_grad_(False)


def describe(model: nn.Module) -> dict[str, Any]:
    return {"architecture": getattr(model, "family", "")}


@torch.inference_mode()
def remove(model: nn.Module, image_path: str, side: int, folder: str) -> dict[str, Any]:
    """A picture's foreground by `model`, seen at `side` × `side`: its mask, a grey PNG, and the
    picture cut out, an RGBA PNG, both of its size, in `folder`."""
    with Image.open(image_path) as im:
        im.load()
        rgba = im.convert("RGBA")
    w, h = rgba.size
    x = torch.from_numpy(np.array(rgba.convert("RGB"))).permute(2, 0, 1)[None].float() / 255
    x = F.interpolate(x, size=(side, side), mode="bilinear", align_corners=False, antialias=True)
    x = (x - MEAN) / STD
    param = next(model.parameters())
    odds = model(x.to(param.device, param.dtype)).float()
    mask = F.interpolate(odds.sigmoid(), (h, w), mode="bilinear", align_corners=False)[0, 0]
    grey = mask.mul(255).round().clamp(0, 255).to(torch.uint8).cpu().numpy()
    alpha = np.asarray(rgba.getchannel("A"), dtype=np.uint16)
    rgba.putalpha(Image.fromarray(((alpha * grey + 127) // 255).astype(np.uint8), "L"))
    name = uuid.uuid4().hex
    mask_path, cut_path = Path(folder) / f"{name}-mask.png", Path(folder) / f"{name}.png"
    Image.fromarray(grey, "L").save(mask_path, "PNG", compress_level=4)
    rgba.save(cut_path, "PNG", compress_level=4)
    return {"image": str(cut_path), "mask": str(mask_path), "width": w, "height": h}
