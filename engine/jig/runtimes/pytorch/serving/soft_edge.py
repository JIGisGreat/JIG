# HED's network is written after `annotator/hed` of lllyasviel's ControlNet
# (github.com/lllyasviel/ControlNet), whose licence names no copyright holder; its author is Lvmin
# Zhang (lllyasviel).
#
# Licensed under the Apache License, Version 2.0 (the "License"); you may not use this file except
# in compliance with the License. You may obtain a copy of the License at
# http://www.apache.org/licenses/LICENSE-2.0 (and in `controlnet.LICENSE`, beside this file). Unless
# required by applicable law or agreed to in writing, software distributed under the License is
# distributed on an "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or
# implied. See the License for the specific language governing permissions and limitations under the
# License.
#
# Modified by JIG: HED's network written again as JIG's own, for inference alone.

"""Soft Edge and Scribble (docs/ai/models/controlnets.md#preprocessing): a picture's soft edges by
HED, as a grey PNG of its size, white edges on black, written as JIG's own network from its
author's, so no code of theirs runs: lllyasviel's `ControlNetHED.pth` (his Apache-2.0 HED), read
with PyTorch's weights only. Safe steps the edges as
ControlNet's own does, and Scribble thins them to lines of one width, as ControlNet 1.1's scribble
preprocessors do. They run on the CPU, kept loaded as Line Art's model is (`preprocess.py`)."""

from __future__ import annotations

from typing import Any

import numpy as np
import torch
from networks import Failed, needs
from preprocess import kept, models, rgb, saved, seen, weights
from torch import nn
from torch.nn import functional as F


def _edges(edges: list[torch.Tensor], h: int, w: int) -> torch.Tensor:
    return torch.cat(
        [F.interpolate(e, (h, w), mode="bilinear", align_corners=False) for e in edges], 1
    )


class _Stage(nn.Module):
    """One of HED's stages: its convolutions, and its edges projected to one channel."""

    def __init__(self, cin: int, cout: int, layers: int) -> None:
        super().__init__()
        self.convs = nn.Sequential(
            *(nn.Conv2d(cout if i else cin, cout, 3, padding=1) for i in range(layers))
        )
        self.projection = nn.Conv2d(cout, 1, 1)

    def forward(self, x: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
        for conv in self.convs:
            x = F.relu(conv(x))
        return x, self.projection(x)


class HED(nn.Module):
    """lllyasviel's HED: a VGG's five stages on the picture's pixels (0 to 255), each one's edges
    at the picture's size, averaged, from 0 to 1 (an edge)."""

    def __init__(self) -> None:
        super().__init__()
        self.norm = nn.Parameter(torch.zeros(1, 3, 1, 1))
        spec = ((3, 64, 2), (64, 128, 2), (128, 256, 3), (256, 512, 3), (512, 512, 3))
        for i, (cin, cout, layers) in enumerate(spec, 1):
            setattr(self, f"block{i}", _Stage(cin, cout, layers))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        h, w = x.shape[2:]
        x, edges = x - self.norm, []
        for i in range(1, 6):
            x, edge = getattr(self, f"block{i}")(F.max_pool2d(x, 2) if i > 1 else x)
            edges.append(edge)
        return torch.sigmoid(_edges(edges, h, w).mean(1, keepdim=True))


NETWORKS = {
    "hed": ("HED's model", "lllyasviel's HED", HED),
}


def soft_edge_model(kind: str, path: str) -> nn.Module:
    """HED's model (`kind`) from its `.pth`."""
    if path in models:
        return models[path]
    if kind not in NETWORKS:
        raise Failed(400, f"There's no soft edge model {kind}")
    name, network, build = NETWORKS[kind]
    return kept(path, build(), weights(path, name), name, network)


def _thinned(grey: np.ndarray) -> np.ndarray:
    """Soft edges as Scribble's lines, as ControlNet 1.1's scribble preprocessors make them:
    blurred, kept where they're the brightest across in one of four directions and bright enough,
    then blurred and made black and white, at the size they're seen at (scaled back to the
    picture's after, smoothly, as ControlNet's own app scales them)."""
    cv2 = needs("cv2")
    x = cv2.GaussianBlur(grey.astype(np.float32), (0, 0), 3.0)
    ridge = np.zeros_like(x)
    for line in ([[0, 0, 0], [1, 1, 1], [0, 0, 0]], [[0, 1, 0]] * 3, np.eye(3), np.eye(3)[::-1]):
        np.putmask(ridge, cv2.dilate(x, kernel=np.array(line, np.uint8)) == x, x)
    lines = np.where(ridge > 127, 255, 0).astype(np.uint8)
    lines = cv2.GaussianBlur(lines, (0, 0), 3.0)
    return np.where(lines > 4, 255, 0).astype(np.uint8)


@torch.inference_mode()
def soft_edge(
    kind: str,
    model_path: str,
    image_path: str,
    width: int,
    height: int,
    safe: bool,
    scribble: bool,
    folder: str,
) -> dict[str, Any]:
    """A picture's soft edges by HED (`kind`), seen at `width` × `height`: stepped with
    `safe`, thinned to Scribble's lines with `scribble`, white on black at the picture's size."""
    model = soft_edge_model(kind, model_path)
    picture = rgb(image_path)
    h, w = picture.shape[:2]
    x = torch.from_numpy(seen(picture, width, height).astype(np.float32)).permute(2, 0, 1)[None]
    edge = model(x)[0, 0].numpy()
    if safe:  # faint edges dropped, the rest in two steps
        edge = np.floor(edge * 3) / 2
    grey = (edge * 255).clip(0, 255).astype(np.uint8)
    if scribble:
        grey = _thinned(grey)
    cv2 = needs("cv2")
    return saved(cv2.resize(grey, (w, h), interpolation=cv2.INTER_LINEAR), folder)


def step(body: dict[str, Any]) -> dict[str, Any]:
    """Soft Edge's or Scribble's step, as the engine asks for it."""
    w, h, flags = int(body["width"]), int(body["height"]), (body["safe"], body["scribble"])
    model, image, into = str(body["model"]), str(body["image"]), str(body["into"])
    return soft_edge(str(body["kind"]), model, image, w, h, *map(bool, flags), into)
