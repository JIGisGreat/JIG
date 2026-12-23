"""Restore Faces' parts told from their files before they're loaded
(docs/ai/models/editing-images.md#restoring-faces): a face restorer by the tensors Spandrel tells
its architecture by, RetinaFace by its heads' and its backbone's, and YuNet, an ONNX file, by the
outputs OpenCV asks it for, whose names an ONNX file keeps as they're written."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ...messages import Message, Said, msg
from .upscalers import architecture

FACE_RESTORERS = (
    ("GFPGAN", "toRGB.0.weight stylegan_decoder.style_mlp.1.weight"),
    ("RestoreFormer", "quantize.embedding.weight encoder.conv_in.weight quant_conv.weight"),
)
_HEADS = "ClassHead.0.conv1x1.weight BboxHead.0.conv1x1.weight LandmarkHead.0.conv1x1.weight"
DETECTORS = (
    ("RetinaFace ResNet-50", f"body.layer1.0.conv1.weight fpn.output1.0.weight {_HEADS}"),
    ("RetinaFace MobileNet", f"body.stage1.0.0.weight fpn.output1.0.weight {_HEADS}"),
)
ONNX = ".onnx"
# What an ONNX file's header holds in place of tensors: its family, which only YuNet has.
KEY = "__onnx__"
# The outputs OpenCV's FaceDetectorYN asks YuNet for, at each of its three strides.
YUNET = tuple(f"{o}_{s}".encode() for o in ("cls", "obj", "bbox", "kps") for s in (8, 16, 32))
# The most of an ONNX file read: YuNet's is a quarter of a megabyte.
MOST = 16 * 1024 * 1024


class NotYuNet(Said, ValueError):
    """An ONNX file that isn't YuNet's, the one JIG runs."""

    def __init__(self) -> None:
        super().__init__(msg("It isn't YuNet, the only ONNX face detector JIG runs"))

    def of(self, file: str) -> Message:
        return Message("{file} isn't YuNet, the only ONNX face detector JIG runs", file=file)


def face_kind(tensors: dict[str, Any]) -> tuple[str | None, str]:
    """A face restorer's or face detector's kind and architecture; (None, "") for neither."""
    if family := architecture(FACE_RESTORERS, tensors):
        return "face_restorers", family
    if family := architecture(DETECTORS, tensors):
        return "face_detectors", family
    return None, ""


def read_file(path: Path) -> dict[str, Any]:
    """An ONNX file's header as `headers.describe` takes it, `{KEY: "YuNet"}`; a NotYuNet when
    it's another's, or too big to be YuNet."""
    with path.open("rb") as f:
        data = f.read(MOST + 1)
    if len(data) > MOST or not all(name in data for name in YUNET):
        raise NotYuNet()
    return {KEY: "YuNet"}


def describe(header: dict[str, Any]) -> dict[str, Any] | None:
    """What an ONNX file's header (`read_file`'s) says it is; None for another's."""
    family = header.get(KEY)
    if not isinstance(family, str):
        return None
    return {
        "kind": "face_detectors",
        "family": family,
        "parameters": 0,
        "size_label": "",
        "precision": "",
    }
