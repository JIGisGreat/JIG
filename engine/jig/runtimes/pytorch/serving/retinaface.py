# Written after RetinaFace's network as facexlib (github.com/xinntao/facexlib) and
# Pytorch_Retinaface (github.com/biubug6/Pytorch_Retinaface) have it: Copyright (c) 2020 Xintao Wang
# (facexlib), and Copyright (c) 2019 (Pytorch_Retinaface). MIT License, both; their notices in full
# are in `facexlib.LICENSE` and `pytorch-retinaface.LICENSE`, beside this file.
#
# JIG's changes: written again as JIG's own network, for inference alone, its backbone and widths
# told from the file's tensors.

"""RetinaFace (docs/ai/models/editing-images.md#restoring-faces), the face detector GFPGAN's own
code uses, written here from its paper's network as facexlib and Pytorch_Retinaface have it (both
MIT): a backbone (torchvision's ResNet-50, or MobileNet 0.25), a feature pyramid of three levels, a
context module on each, and heads saying for each anchor whether it's a face, its box and five
points (the eyes, the nose and the mouth's corners). The backbone and widths are told from the
file's tensors, so either's weights load."""

from __future__ import annotations

from typing import Any

import torch
import torch.nn.functional as F
from networks import needs
from torch import nn

# Each level's anchors (two sizes a place, in pixels) and its stride.
SIZES = ((16, 32), (64, 128), (256, 512))
STRIDES = (8, 16, 32)
# How the boxes and points are encoded against the anchors.
VARIANCE = (0.1, 0.2)
# What the backbone was trained on: BGR, less its mean, in 0 to 255.
MEAN = (104.0, 117.0, 123.0)
# Boxes that overlap more than this are one face.
OVERLAP = 0.4


def _conv(cin: int, cout: int, stride: int = 1, leaky: float = 0.0, act: bool = True) -> Any:
    layers: list[nn.Module] = [nn.Conv2d(cin, cout, 3, stride, 1, bias=False), nn.BatchNorm2d(cout)]
    if act:
        layers.append(nn.LeakyReLU(leaky, inplace=True))
    return nn.Sequential(*layers)


def _conv1(cin: int, cout: int, leaky: float) -> nn.Sequential:
    return nn.Sequential(
        nn.Conv2d(cin, cout, 1, 1, 0, bias=False),
        nn.BatchNorm2d(cout),
        nn.LeakyReLU(leaky, inplace=True),
    )


def _depthwise(cin: int, cout: int, stride: int, leaky: float = 0.1) -> nn.Sequential:
    return nn.Sequential(
        nn.Conv2d(cin, cin, 3, stride, 1, groups=cin, bias=False),
        nn.BatchNorm2d(cin),
        nn.LeakyReLU(leaky, inplace=True),
        nn.Conv2d(cin, cout, 1, 1, 0, bias=False),
        nn.BatchNorm2d(cout),
        nn.LeakyReLU(leaky, inplace=True),
    )


class MobileNet(nn.Module):
    """MobileNet 0.25's three stages, as RetinaFace uses them."""

    def __init__(self) -> None:
        super().__init__()
        d = _depthwise
        self.stage1 = nn.Sequential(
            _conv(3, 8, 2, 0.1), d(8, 16, 1), d(16, 32, 2), d(32, 32, 1), d(32, 64, 2), d(64, 64, 1)
        )
        self.stage2 = nn.Sequential(d(64, 128, 2), *(d(128, 128, 1) for _ in range(5)))
        self.stage3 = nn.Sequential(d(128, 256, 2), d(256, 256, 1))

    def forward(self, x: torch.Tensor) -> list[torch.Tensor]:
        a = self.stage1(x)
        b = self.stage2(a)
        return [a, b, self.stage3(b)]


class ResNet(nn.Module):
    """ResNet-50's layers 2 to 4, as RetinaFace uses them."""

    def __init__(self) -> None:
        super().__init__()
        r = needs("torchvision").models.resnet50(weights=None)
        self.conv1, self.bn1, self.relu, self.maxpool = r.conv1, r.bn1, r.relu, r.maxpool
        self.layer1, self.layer2, self.layer3, self.layer4 = r.layer1, r.layer2, r.layer3, r.layer4

    def forward(self, x: torch.Tensor) -> list[torch.Tensor]:
        x = self.layer1(self.maxpool(self.relu(self.bn1(self.conv1(x)))))
        a = self.layer2(x)
        b = self.layer3(a)
        return [a, b, self.layer4(b)]


class Pyramid(nn.Module):
    def __init__(self, widths: list[int], out: int):
        super().__init__()
        leaky = 0.1 if out <= 64 else 0.0
        self.output1 = _conv1(widths[0], out, leaky)
        self.output2 = _conv1(widths[1], out, leaky)
        self.output3 = _conv1(widths[2], out, leaky)
        self.merge1 = _conv(out, out, leaky=leaky)
        self.merge2 = _conv(out, out, leaky=leaky)

    def forward(self, xs: list[torch.Tensor]) -> list[torch.Tensor]:
        a, b, c = self.output1(xs[0]), self.output2(xs[1]), self.output3(xs[2])
        b = self.merge2(b + F.interpolate(c, size=b.shape[2:], mode="nearest"))
        a = self.merge1(a + F.interpolate(b, size=a.shape[2:], mode="nearest"))
        return [a, b, c]


class Context(nn.Module):
    """SSH's context module: three branches of widening view, side by side."""

    def __init__(self, cin: int, out: int):
        super().__init__()
        leaky = 0.1 if out <= 64 else 0.0
        self.conv3X3 = _conv(cin, out // 2, act=False)
        self.conv5X5_1 = _conv(cin, out // 4, leaky=leaky)
        self.conv5X5_2 = _conv(out // 4, out // 4, act=False)
        self.conv7X7_2 = _conv(out // 4, out // 4, leaky=leaky)
        self.conv7x7_3 = _conv(out // 4, out // 4, act=False)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        five = self.conv5X5_1(x)
        seven = self.conv7x7_3(self.conv7X7_2(five))
        return F.relu(torch.cat([self.conv3X3(x), self.conv5X5_2(five), seven], dim=1))


class Head(nn.Module):
    def __init__(self, width: int, per_anchor: int):
        super().__init__()
        self.per = per_anchor
        self.conv1x1 = nn.Conv2d(width, 2 * per_anchor, 1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        out = self.conv1x1(x).permute(0, 2, 3, 1)
        return out.reshape(out.shape[0], -1, self.per)


class RetinaFace(nn.Module):
    def __init__(self, mobile: bool, out: int):
        super().__init__()
        self.body: nn.Module = MobileNet() if mobile else ResNet()
        widths = [64, 128, 256] if mobile else [512, 1024, 2048]
        self.fpn = Pyramid(widths, out)
        self.ssh1, self.ssh2, self.ssh3 = Context(out, out), Context(out, out), Context(out, out)
        self.ClassHead = nn.ModuleList(Head(out, 2) for _ in range(3))
        self.BboxHead = nn.ModuleList(Head(out, 4) for _ in range(3))
        self.LandmarkHead = nn.ModuleList(Head(out, 10) for _ in range(3))

    def forward(self, x: torch.Tensor) -> tuple[Any, ...]:
        levels = self.fpn(self.body(x))
        feats = [self.ssh1(levels[0]), self.ssh2(levels[1]), self.ssh3(levels[2])]
        boxes = torch.cat([h(f) for h, f in zip(self.BboxHead, feats, strict=True)], 1)
        scores = torch.cat([h(f) for h, f in zip(self.ClassHead, feats, strict=True)], 1)
        points = torch.cat([h(f) for h, f in zip(self.LandmarkHead, feats, strict=True)], 1)
        return boxes, scores.softmax(-1), points, [f.shape[2:] for f in feats]


def build(sd: dict[str, torch.Tensor]) -> RetinaFace:
    """RetinaFace from its tensors (`module.` taken off), its backbone told by their names."""
    if sd and all(k.startswith("module.") for k in sd):
        sd = {k.removeprefix("module."): v for k, v in sd.items()}
    mobile = "body.stage1.0.0.weight" in sd
    if not mobile and "body.layer1.0.conv1.weight" not in sd:
        raise ValueError("It isn't RetinaFace: its backbone is neither MobileNet nor ResNet-50")
    net = RetinaFace(mobile, int(sd["fpn.output1.0.weight"].shape[0]))
    net.load_state_dict(sd)
    return net.eval()


@torch.inference_mode()
def detect(net: RetinaFace, rgb: torch.Tensor, confidence: float) -> list[dict[str, Any]]:
    """The faces in `rgb` (3, H, W, from 0 to 255, on the network's device), each `{box, points,
    score}` in its pixels, most certain first: those scored at least `confidence`, overlapping
    ones as the most certain."""
    p = next(net.parameters())
    _, h, w = rgb.shape
    x = (rgb.flip(0) - torch.tensor(MEAN, device=rgb.device)[:, None, None])[None]
    loc, conf, marks, shapes = net(x.to(p.dtype))
    loc, marks, scores = loc[0].float(), marks[0].float(), conf[0, :, 1].float()
    anchors = _anchors(shapes, h, w, loc.device)
    keep = scores >= confidence
    loc, marks, scores, anchors = loc[keep], marks[keep], scores[keep], anchors[keep]
    centre, size = anchors[:, :2], anchors[:, 2:]
    mid = centre + loc[:, :2] * VARIANCE[0] * size
    wh = size * torch.exp(loc[:, 2:] * VARIANCE[1])
    scale = torch.tensor([w, h], device=loc.device, dtype=torch.float32)
    boxes = torch.cat([mid - wh / 2, mid + wh / 2], 1) * scale.repeat(2)
    points = (centre[:, None] + marks.view(-1, 5, 2) * VARIANCE[0] * size[:, None]) * scale
    kept = needs("torchvision").ops.nms(boxes, scores, OVERLAP)
    return [
        {"box": boxes[i].tolist(), "points": points[i].tolist(), "score": float(scores[i])}
        for i in kept.tolist()
    ]


def _anchors(shapes: list[Any], h: int, w: int, device: torch.device) -> torch.Tensor:
    """Each anchor's centre and size, as fractions of the picture, in the heads' order: by level,
    row, column, then size."""
    found = []
    for (rows, cols), sizes, stride in zip(shapes, SIZES, STRIDES, strict=True):
        ys = (torch.arange(rows, device=device) + 0.5) * stride / h
        xs = (torch.arange(cols, device=device) + 0.5) * stride / w
        cy, cx = torch.meshgrid(ys, xs, indexing="ij")
        for_size = [
            torch.stack([cx, cy, torch.full_like(cx, s / w), torch.full_like(cy, s / h)], -1)
            for s in sizes
        ]
        found.append(torch.stack(for_size, 2).reshape(-1, 4))
    return torch.cat(found)
