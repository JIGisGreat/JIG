# Written after informative-drawings' generator (github.com/carolineec/informative-drawings):
# Copyright (c) 2022 Caroline Chan. MIT License; its notice in full is in
# `informative-drawings.LICENSE`, beside this file.
#
# JIG's changes: Line Art's network written again as JIG's own, for inference alone.

"""The preprocessors (docs/ai/models/controlnets.md#preprocessing): a picture made into the kind a
ControlNet was trained on, white lines on black, as a grey PNG of its size. Canny's edges are
OpenCV's, on the picture as it is. Line Art's are informative-drawings' generator's (MIT), written
as JIG's own network from its authors', so no code of theirs runs: lllyasviel's weights
(`sk_model.pth`, and `sk_model2.pth`, coarse) read with PyTorch's weights only, seen at the size the
engine gives and drawn back at the picture's. Its model is 17 MB and runs on the CPU, kept loaded in
system memory once it's read, so loading by demand has nothing to count. Soft Edge's and Scribble's
networks are `soft_edge.py`'s, on what's here."""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any

import numpy as np
import torch
from networks import Failed, needs
from PIL import Image
from torch import nn
from torch.nn import functional as F

# The preprocessors' models read, by their file.
models: dict[str, nn.Module] = {}


def rgb(image_path: str) -> np.ndarray:
    with Image.open(image_path) as im:
        im.load()
        return np.asarray(im.convert("RGB"))


def saved(picture: np.ndarray, folder: str) -> dict[str, Any]:
    """A grey picture (height × width) or a colour one (× 3, red first) as a PNG in `folder`."""
    path = Path(folder) / f"{uuid.uuid4().hex}.png"
    Image.fromarray(picture).save(path, "PNG", compress_level=4)
    return {"image": str(path), "width": picture.shape[1], "height": picture.shape[0]}


def canny(image_path: str, low: int, high: int, folder: str) -> dict[str, Any]:
    """A picture's edges by OpenCV's Canny, on its three channels, between thresholds `low` and
    `high`."""
    cv2 = needs("cv2")
    return saved(cv2.Canny(rgb(image_path), low, high), folder)


def seen(picture: np.ndarray, width: int, height: int) -> np.ndarray:
    """`picture` at `width` × `height`, as a model sees it: shrunk by area, or enlarged by
    cubic."""
    cv2 = needs("cv2")
    h, w = picture.shape[:2]
    how = cv2.INTER_AREA if width * height < w * h else cv2.INTER_CUBIC
    return cv2.resize(picture, (width, height), interpolation=how)


def weights(path: str, name: str) -> dict[str, torch.Tensor]:
    """A preprocessor's state dict from its `.pth`, read with PyTorch's weights only: unwrapped
    from a training checkpoint's `state_dict`, and DataParallel's `module.` taken off."""
    try:
        sd = torch.load(path, map_location="cpu", weights_only=True)
    except Exception as e:  # a pickle with more than tensors
        raise Failed(400, f"{name} can't be read: {e}") from e
    if isinstance(sd, dict) and isinstance(sd.get("state_dict"), dict):
        sd = sd["state_dict"]
    if not isinstance(sd, dict):
        raise Failed(400, f"{name} holds no state dict")
    return {k.removeprefix("module."): v for k, v in sd.items()}


def kept(
    path: str, model: nn.Module, sd: dict[str, torch.Tensor], name: str, kind: str
) -> nn.Module:
    """`model` with weights `sd`, kept by its file, or Failed when they aren't `kind`'s."""
    try:
        missing, unexpected = model.load_state_dict(sd, strict=False)
    except RuntimeError as e:  # a tensor of another shape
        raise Failed(400, f"{name} isn't {kind}") from e
    if missing or unexpected:
        raise Failed(400, f"{name} isn't {kind}")
    models[path] = model.eval().requires_grad_(False)
    return models[path]


class _Residual(nn.Module):
    def __init__(self, n: int) -> None:
        super().__init__()
        self.conv_block = nn.Sequential(
            nn.ReflectionPad2d(1),
            nn.Conv2d(n, n, 3),
            nn.InstanceNorm2d(n),
            nn.ReLU(inplace=True),
            nn.ReflectionPad2d(1),
            nn.Conv2d(n, n, 3),
            nn.InstanceNorm2d(n),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return x + self.conv_block(x)


class Generator(nn.Module):
    """informative-drawings' generator: a picture in, its lines out from 0 (a line) to 1, two
    steps down to a quarter of its size, `blocks` residual blocks, and two back up."""

    def __init__(self, blocks: int) -> None:
        super().__init__()
        self.model0 = nn.Sequential(
            nn.ReflectionPad2d(3), nn.Conv2d(3, 64, 7), nn.InstanceNorm2d(64), nn.ReLU(True)
        )
        down: list[nn.Module] = []
        up: list[nn.Module] = []
        for n in (64, 128):
            down += [nn.Conv2d(n, n * 2, 3, 2, 1), nn.InstanceNorm2d(n * 2), nn.ReLU(True)]
        for n in (256, 128):
            up += [nn.ConvTranspose2d(n, n // 2, 3, 2, 1, output_padding=1)]
            up += [nn.InstanceNorm2d(n // 2), nn.ReLU(True)]
        self.model1 = nn.Sequential(*down)
        self.model2 = nn.Sequential(*(_Residual(256) for _ in range(blocks)))
        self.model3 = nn.Sequential(*up)
        self.model4 = nn.Sequential(nn.ReflectionPad2d(3), nn.Conv2d(64, 1, 7), nn.Sigmoid())

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        for part in (self.model0, self.model1, self.model2, self.model3, self.model4):
            x = part(x)
        return x


def line_art_model(path: str) -> nn.Module:
    """Line Art's model from its `.pth`, its residual blocks counted from its weights."""
    if path in models:
        return models[path]
    sd = weights(path, "Line Art's model")
    blocks = len({k.split(".")[1] for k in sd if k.startswith("model2.")})
    kind = "informative-drawings' generator"
    if not blocks:
        raise Failed(400, f"Line Art's model isn't {kind}")
    return kept(path, Generator(blocks), sd, "Line Art's model", kind)


@torch.inference_mode()
def line_art(
    model_path: str, image_path: str, width: int, height: int, folder: str
) -> dict[str, Any]:
    """A picture drawn as lines by Line Art's model, seen at `width` × `height`: white lines on
    black, at the picture's size."""
    model = line_art_model(model_path)
    picture = rgb(image_path)
    h, w = picture.shape[:2]
    x = torch.from_numpy(seen(picture, width, height).astype(np.float32) / 255)
    lines = model(x.permute(2, 0, 1)[None])
    lines = F.interpolate(lines, (h, w), mode="bilinear", align_corners=False)[0, 0]
    grey = (1 - lines).mul(255).round().clamp(0, 255).to(torch.uint8).numpy()
    return saved(grey, folder)


def canny_step(body: dict[str, Any]) -> dict[str, Any]:
    """Canny's step, as the engine asks for it."""
    return canny(str(body["image"]), int(body["low"]), int(body["high"]), str(body["into"]))


def line_art_step(body: dict[str, Any]) -> dict[str, Any]:
    """Line Art's step, as the engine asks for it."""
    w, h = int(body["width"]), int(body["height"])
    return line_art(str(body["model"]), str(body["image"]), w, h, str(body["into"]))
