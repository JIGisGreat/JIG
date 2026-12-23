"""Estimate Depth's model (docs/ai/models/controlnets.md#estimating-depth): Depth Anything V2,
transformers' network built from its size's configuration pinned in `configs.py`, never a
repository's, so no code of a repository's runs. Its weights as transformers saves them (the names
transformers 4 gave them, or 5's), or as its authors' `.pth` files have them, their names mapped
onto transformers' as transformers' own conversion maps them; a `.pth` is read with PyTorch's
weights only, so nothing in it runs. A picture is seen at the size the engine gives (its shorter
side Resolution, each a multiple of 14), as Depth Anything's own code sees it, and its depth (larger
nearer) made 0 to 255 from the nearest and farthest in it, as a grey PNG of the picture's size."""

from __future__ import annotations

import re
import uuid
from pathlib import Path
from typing import Any

import numpy as np
import torch
from configs import DEPTH_ANYTHING_V2
from networks import Failed, needs
from PIL import Image
from safetensors.torch import load_file
from torch import nn
from torch.nn import functional as F

# ImageNet's mean and spread, which the picture is normalized by, as DINOv2 was trained.
MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)
SIZES = {384: "Small", 768: "Base", 1024: "Large"}
PATCH = "backbone.embeddings.patch_embeddings.projection.weight"

# Its authors' names, as transformers' conversion maps them (convert_depth_anything_to_hf.py).
_LAYER = "backbone.encoder.layer"
ORIGINAL = (
    (r"^pretrained\.cls_token$", "backbone.embeddings.cls_token"),
    (r"^pretrained\.mask_token$", "backbone.embeddings.mask_token"),
    (r"^pretrained\.pos_embed$", "backbone.embeddings.position_embeddings"),
    (r"^pretrained\.patch_embed\.proj\.", "backbone.embeddings.patch_embeddings.projection."),
    (r"^pretrained\.blocks\.(\d+)\.ls1\.gamma$", _LAYER + r".\1.layer_scale1.lambda1"),
    (r"^pretrained\.blocks\.(\d+)\.ls2\.gamma$", _LAYER + r".\1.layer_scale2.lambda1"),
    (r"^pretrained\.blocks\.(\d+)\.(norm1|norm2|mlp\.fc1|mlp\.fc2)\.", _LAYER + r".\1.\2."),
    (r"^pretrained\.blocks\.(\d+)\.attn\.proj\.", _LAYER + r".\1.attention.o_proj."),
    (r"^pretrained\.norm\.", "backbone.layernorm."),
    (r"^depth_head\.projects\.(\d)\.", r"neck.reassemble_stage.layers.\1.projection."),
    (r"^depth_head\.resize_layers\.(\d)\.", r"neck.reassemble_stage.layers.\1.resize."),
    (r"^depth_head\.scratch\.output_conv1\.", "head.conv1."),
    (r"^depth_head\.scratch\.output_conv2\.0\.", "head.conv2."),
    (r"^depth_head\.scratch\.output_conv2\.2\.", "head.conv3."),
)
# Each refinement's parts, as the fusion stage names them.
REFINE = {
    "out_conv": "projection",
    "resConfUnit1.conv1": "residual_layer1.convolution1",
    "resConfUnit1.conv2": "residual_layer1.convolution2",
    "resConfUnit2.conv1": "residual_layer2.convolution1",
    "resConfUnit2.conv2": "residual_layer2.convolution2",
}
# Transformers 4's names for the backbone's attention, which 5 renamed.
RENAMED = (
    (".attention.attention.query.", ".attention.q_proj."),
    (".attention.attention.key.", ".attention.k_proj."),
    (".attention.attention.value.", ".attention.v_proj."),
    (".attention.output.dense.", ".attention.o_proj."),
)


def _renamed(key: str) -> str:
    for pattern, to in ORIGINAL:
        if re.search(pattern, key):
            return re.sub(pattern, to, key)
    if m := re.match(r"^depth_head\.scratch\.refinenet(\d)\.(.+)\.(weight|bias)$", key):
        return f"neck.fusion_stage.layers.{4 - int(m[1])}.{REFINE.get(m[2], m[2])}.{m[3]}"
    if m := re.match(r"^depth_head\.scratch\.layer(\d)_rn\.weight$", key):
        return f"neck.convs.{int(m[1]) - 1}.weight"
    for old, new in RENAMED:
        key = key.replace(old, new)
    return key


def convert(sd: dict[str, torch.Tensor]) -> dict[str, torch.Tensor]:
    """A file's weights by transformers 5's names: its authors' fused attention split in three,
    and every name mapped."""
    if sd and all(k.startswith("module.") for k in sd):
        sd = {k.removeprefix("module."): v for k, v in sd.items()}
    out: dict[str, torch.Tensor] = {}
    for key, t in sd.items():
        if m := re.match(r"^pretrained\.blocks\.(\d+)\.attn\.qkv\.(weight|bias)$", key):
            for name, part in zip(("q", "k", "v"), t.chunk(3, dim=0), strict=True):
                out[f"{_LAYER}.{m[1]}.attention.{name}_proj.{m[2]}"] = part
        else:
            out[_renamed(key)] = t
    return out


def load(path: str, dtype: torch.dtype) -> nn.Module:
    """A depth model's file as transformers' network, in system memory, its family said as
    `family`."""
    from transformers import DepthAnythingConfig, DepthAnythingForDepthEstimation, Dinov2Config

    try:
        if path.lower().endswith(".pth"):
            raw = torch.load(path, map_location="cpu", weights_only=True)
        else:
            raw = load_file(path)
    except Exception as e:  # a pickle with more than tensors
        raise Failed(400, f"It can't be read as a depth model: {e}") from e
    if not isinstance(raw, dict):
        raise Failed(400, "It holds no state dict")
    sd = convert(raw)
    if PATCH not in sd:
        raise Failed(400, "It isn't Depth Anything V2, the depth model JIG runs")
    width = int(sd[PATCH].shape[0])
    if width not in DEPTH_ANYTHING_V2:
        raise Failed(400, f"It's a Depth Anything {width} wide, of a size JIG doesn't run")
    c = DEPTH_ANYTHING_V2[width]
    backbone = Dinov2Config(
        hidden_size=width,
        num_attention_heads=c["heads"],
        num_hidden_layers=c["layers"],
        patch_size=14,
        image_size=518,
        out_indices=c["out"],
        apply_layernorm=True,
        reshape_hidden_states=False,
    )
    config = DepthAnythingConfig(
        backbone_config=backbone,
        reassemble_hidden_size=width,
        patch_size=14,
        fusion_hidden_size=c["fusion"],
        neck_hidden_sizes=c["neck"],
    )
    with torch.device("meta"):
        model = DepthAnythingForDepthEstimation(config)
    want = model.state_dict()
    # The mask token is for training alone: a file without it is given zeros.
    if "backbone.embeddings.mask_token" in want:
        sd.setdefault("backbone.embeddings.mask_token", torch.zeros(want[PATCH].shape[0]))
    sd = {
        k: v.to(dtype).reshape(want[k].shape) if k in want and v.is_floating_point() else v
        for k, v in sd.items()
    }
    missing, unexpected = model.load_state_dict(sd, strict=False, assign=True)
    if missing:
        raise Failed(400, f"its file is missing {len(missing)} weights, such as {missing[0]}")
    if unexpected:
        raise Failed(
            400, f"its file has {len(unexpected)} weights the model hasn't, such as {unexpected[0]}"
        )
    model.family = f"Depth Anything V2 {SIZES[width]}"  # type: ignore[attr-defined]
    return model.eval().requires_grad_(False)


def describe(model: nn.Module) -> dict[str, Any]:
    return {"architecture": getattr(model, "family", "")}


@torch.inference_mode()
def estimate(model: nn.Module, image_path: str, width: int, height: int, folder: str) -> dict:
    """A picture's depth by `model`, seen at `width` × `height`, as a grey PNG of the picture's
    size in `folder`: white nearest, black farthest."""
    with Image.open(image_path) as im:
        im.load()
        rgb = np.asarray(im.convert("RGB"))
    h, w = rgb.shape[:2]
    cv2 = needs("cv2")
    x = cv2.resize(rgb.astype(np.float32) / 255, (width, height), interpolation=cv2.INTER_CUBIC)
    x = (x - MEAN) / STD
    param = next(model.parameters())
    pixels = torch.from_numpy(x).permute(2, 0, 1)[None].to(param.device, param.dtype)
    depth = model(pixel_values=pixels).predicted_depth
    depth = F.interpolate(depth[:, None].float(), (h, w), mode="bilinear", align_corners=True)
    depth = depth[0, 0]
    lo, hi = depth.min(), depth.max()
    depth = (depth - lo) / (hi - lo) if hi > lo else torch.zeros_like(depth)
    grey = depth.mul(255).round().clamp(0, 255).to(torch.uint8).cpu().numpy()
    path = Path(folder) / f"{uuid.uuid4().hex}.png"
    Image.fromarray(grey, "L").save(path, "PNG", compress_level=4)
    return {"image": str(path), "width": w, "height": h}
