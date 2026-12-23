# Written after facexlib's face restoration helper (github.com/xinntao/facexlib): Copyright (c) 2020
# Xintao Wang. MIT License; its notice in full is in `facexlib.LICENSE`, beside this file.
#
# JIG's changes: its face template, and how a face is cut out and put back, written again as JIG's
# own steps.

"""Restore Faces' parts and steps (docs/ai/models/editing-images.md#restoring-faces): a face
detector, RetinaFace (`retinaface.py`, on PyTorch) or YuNet (an ONNX file OpenCV runs, on the CPU),
which finds each face and its five points; and a face restorer of Spandrel's (GFPGAN,
RestoreFormer), which restores a face turned upright and cut out at 512 × 512 by those points, as
GFPGAN's own code does. Each face is put back where it was, blended in at its edges, at Strength's
share, so the rest of the picture is as it was. A `.pth` file is read with PyTorch's weights only,
so nothing in it runs."""

from __future__ import annotations

import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import retinaface
import torch
from networks import Failed, needs
from PIL import Image
from safetensors.torch import load_file
from torch import nn

# The side a face is restored at, and where its points go there: FFHQ's, which GFPGAN and the
# other face restorers were trained on.
SIZE = 512
TEMPLATE = np.array(
    [[192.98138, 239.94708], [318.90277, 240.1936], [256.63416, 314.01935],
     [201.26117, 371.41043], [313.08905, 371.15118]], dtype=np.float32,
)  # fmt: skip
# What's outside the picture when a face at its edge is cut out: GFPGAN's grey.
BORDER = (135, 133, 132)
# The longest side a picture is detected at, scaled down to it when it's bigger.
DETECT_SIDE = 2048
# How YuNet's overlapping boxes are made one, and the most faces it gives.
YUNET_OVERLAP = 0.3
YUNET_MOST = 5000


def _cv2() -> Any:
    """OpenCV, imported when it's first used (`networks.needs`), its warnings kept out of the
    engine's log."""
    cv2 = needs("cv2")
    if hasattr(cv2, "utils"):
        cv2.utils.logging.setLogLevel(cv2.utils.logging.LOG_LEVEL_ERROR)
    return cv2


class Detector(nn.Module):
    """A face detector: RetinaFace's network, which moves to the GPU as a part does, or OpenCV's
    YuNet, which has nothing to move."""

    def __init__(self, path: str):
        super().__init__()
        self.net: retinaface.RetinaFace | None = None
        self.yunet: Any = None
        if path.lower().endswith(".onnx"):
            cv2 = _cv2()
            try:
                self.yunet = cv2.FaceDetectorYN.create(path, "", (SIZE, SIZE))
            except cv2.error as e:
                raise Failed(400, "OpenCV can't read it as YuNet's ONNX file") from e
            self.family = "YuNet"
            return
        needs("torchvision")
        try:
            if path.lower().endswith(".pth"):
                sd = torch.load(path, map_location="cpu", weights_only=True)
            else:
                sd = load_file(path)
            self.net = retinaface.build(sd)
        except ValueError as e:
            raise Failed(400, str(e)) from e
        except Exception as e:  # a pickle with more than tensors, or tensors of another network
            raise Failed(400, f"It can't be read as RetinaFace: {e}") from e
        mobile = self.net.fpn.output1[0].in_channels == 64
        self.family = "RetinaFace " + ("MobileNet" if mobile else "ResNet-50")

    def find(self, rgb: np.ndarray, confidence: float) -> list[dict[str, Any]]:
        """The faces in `rgb` (H, W, 3, uint8), each `{box, points, score}`."""
        if self.yunet is not None:
            h, w = rgb.shape[:2]
            self.yunet.setInputSize((w, h))
            self.yunet.setScoreThreshold(confidence)
            self.yunet.setNMSThreshold(YUNET_OVERLAP)
            self.yunet.setTopK(YUNET_MOST)
            _, found = self.yunet.detect(np.ascontiguousarray(rgb[:, :, ::-1]))
            return [
                {
                    "box": [float(f[0]), float(f[1]), float(f[0] + f[2]), float(f[1] + f[3])],
                    "points": f[4:14].reshape(5, 2).astype(float).tolist(),
                    "score": float(f[14]),
                }
                for f in (found if found is not None else [])
            ]
        assert self.net is not None
        device = next(self.net.parameters()).device
        x = torch.from_numpy(rgb.copy()).to(device).permute(2, 0, 1).float()
        return retinaface.detect(self.net, x, confidence)


def describe(detector: Detector) -> dict[str, Any]:
    return {"architecture": detector.family}


def detect(detector: Detector, image_path: str, confidence: float) -> dict[str, Any]:
    """The faces in a picture, found in it scaled down to DETECT_SIDE when it's bigger, each's
    box and points in the picture's own pixels."""
    with Image.open(image_path) as im:
        im.load()
        picture = im.convert("RGB")
    w, h = picture.size
    s = min(1.0, DETECT_SIDE / max(w, h))
    if s < 1:
        picture = picture.resize((round(w * s), round(h * s)), Image.Resampling.BILINEAR)
    found = detector.find(np.asarray(picture), confidence)
    for f in found:
        f["box"] = [v / s for v in f["box"]]
        f["points"] = [[x / s, y / s] for x, y in f["points"]]
    return {"faces": found, "width": w, "height": h}


def restore(
    model: Any,
    image_path: str,
    faces: list[dict[str, Any]],
    strength: float,
    folder: str,
    on_face: Callable[[int, int], None],
) -> dict[str, Any]:
    """A picture with each of `faces` (as `detect` gives them) restored by face restorer `model` and
    put back at `strength`, as a PNG in `folder`, its alpha as it was. Says each face as it's
    done."""
    with Image.open(image_path) as im:
        im.load()
        if "transparency" in im.info:  # a palette's or a colour's, as a tRNS chunk gives it
            im = im.convert("RGBA")
        alpha = im.getchannel("A") if "A" in im.getbands() else None
        rgb = np.asarray(im.convert("RGB"))
    out = rgb.astype(np.float32)
    param = next(model.model.parameters())
    cv2 = _cv2()
    for i, face in enumerate(faces):
        points = np.array(face["points"], dtype=np.float32).reshape(5, 2)
        m = cv2.estimateAffinePartial2D(points, TEMPLATE * (SIZE / 512), method=cv2.LMEDS)[0]
        if m is not None:
            crop = cv2.warpAffine(
                rgb, m, (SIZE, SIZE), borderMode=cv2.BORDER_CONSTANT, borderValue=BORDER
            )
            x = torch.from_numpy(crop).permute(2, 0, 1)[None].to(param.device, param.dtype) / 255
            _paste(out, _restored(model, x), m, strength)
        on_face(i + 1, len(faces))
    made = Image.fromarray(out.round().clip(0, 255).astype(np.uint8))
    if alpha is not None:
        made.putalpha(alpha)
    path = Path(folder) / f"{uuid.uuid4().hex}.png"
    made.save(path, "PNG", compress_level=4)
    return {"image": str(path), "width": made.width, "height": made.height, "faces": len(faces)}


@torch.inference_mode()
def _restored(model: Any, x: torch.Tensor) -> np.ndarray:
    """A face (1, 3, SIZE, SIZE, from 0 to 1) through `model`, as (SIZE, SIZE, 3) from 0 to 255.
    GFPGAN's network, which Spandrel gives pictures from 0 to 1 though it was trained on -1 to 1,
    is run as GFPGAN's own code runs it, with the noise it was saved with, so a face comes out
    the same each time."""
    if model.architecture.id == "GFPGAN":
        out = model.model(x * 2 - 1, return_rgb=False, randomize_noise=False)[0]
        out = (out + 1) / 2
    else:
        out = model(x)
    return out[0].float().clamp(0, 1).mul(255).permute(1, 2, 0).cpu().numpy()


def _paste(out: np.ndarray, face: np.ndarray, m: np.ndarray, strength: float) -> None:
    """`face`, restored where `m` cut it from, put back into `out` (H, W, 3, float) over the
    region it covers alone: blended across a border a twentieth of its size, as GFPGAN's code
    blends it, and at `strength`."""
    cv2 = _cv2()
    inverse = cv2.invertAffineTransform(m)
    corners = np.array([[0, 0, 1], [SIZE, 0, 1], [0, SIZE, 1], [SIZE, SIZE, 1]], np.float32)
    xy = corners @ inverse.T
    h, w = out.shape[:2]
    x0, y0 = (max(0, int(np.floor(v)) - 2) for v in xy.min(0))
    x1, y1 = min(w, int(np.ceil(xy[:, 0].max())) + 2), min(h, int(np.ceil(xy[:, 1].max())) + 2)
    if x1 <= x0 or y1 <= y0:
        return
    inverse[:, 2] -= (x0, y0)
    size = (x1 - x0, y1 - y0)
    back = cv2.warpAffine(face, inverse, size)
    mask = cv2.warpAffine(np.ones((SIZE, SIZE), np.float32), inverse, size)
    mask = cv2.erode(mask, np.ones((2, 2), np.uint8))
    edge = int(float(mask.sum()) ** 0.5) // 20
    if edge:
        mask = cv2.erode(mask, np.ones((edge * 2, edge * 2), np.uint8))
        mask = cv2.GaussianBlur(mask, (edge * 2 + 1, edge * 2 + 1), 0)
    mask = (mask * strength)[:, :, None]
    region = out[y0:y1, x0:x1]
    region *= 1 - mask
    region += mask * back
