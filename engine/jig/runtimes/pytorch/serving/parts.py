"""The worker's parts (docs/ai/models/image-runtime.md): a model file's network by its name,
built as its family's (`networks.py`) with its weights as stored (`quant.py`), in system memory
or on the GPU (Apple's has no fp8: its fp8 weights are made the compute type as they load). An
upscale model and a face restorer are Spandrel's (`upscale.py`), a face detector RetinaFace or YuNet
(`faces.py`), a depth model Depth Anything (`depth.py`), a background model BiRefNet
(`background.py`), a segment model SAM 2 (`segment.py`) and a speech model Whisper
(`speech.py`), which hears, or Phonon (`speaking.py`), which speaks, a music model ACE-Step
1.5 (`ace_step.py`), a 3D model TripoSG (`triposg.py`) and an image encoder DINOv2 (`shapes.py`):
none of these has a family the image nodes' steps run."""

from __future__ import annotations

from typing import Any

import ace_step
import background
import depth
import faces
import networks
import quant
import segment
import shapes
import speaking
import speech
import torch
import triposg
import upscale
from devices import CPU, DTYPE, MPS
from networks import Failed
from safetensors import safe_open

# The kinds Spandrel builds, and what each is for (its purposes, as Spandrel names them).
SPANDREL = {"upscale_models": upscale.PURPOSES, "face_restorers": ("FaceSR",)}
# What each kind that isn't the image nodes' is for, as said.
ONLY = {
    "upscale_models": "an upscale model: it only upscales",
    "face_restorers": "a face restorer: it only restores faces",
    "face_detectors": "a face detector: it only finds faces",
    "depth_models": "a depth model: it only estimates depth",
    "background_models": "a background model: it only removes backgrounds",
    "segment_models": "a segment model: it only segments",
    "speech_models": "a speech model: it only transcribes or speaks",
    "music_models": "a music model: it only makes music",
    "3d_models": "a 3D model: it only makes shapes",
    "clip_vision": "an image encoder: it only sees pictures for a 3D model",
}
# The kinds that are a network of their own, each by its loader.
OWN = {
    "music_models": ace_step.load,
    "3d_models": triposg.load,
    "clip_vision": shapes.image_encoder,
}


class Part:
    """A file's network, built and loaded into system memory: a checkpoint's part from the
    tensors whose names start with its `prefixes`."""

    def __init__(self, body: dict[str, Any]):
        self.name = str(body["name"])
        self.path = str(body["path"])
        self.kind = str(body.get("kind") or "")
        self.weight = str(body.get("weight") or "stored")
        self.spandrel: Any = None  # an upscale model's or face restorer's descriptor
        self.detector: faces.Detector | None = None
        self.depth: Any = None
        self.background: Any = None
        self.segment: Any = None
        self.speech: Any = None
        self.own: Any = None  # a music model, 3D model or image encoder
        self.family: networks.Family | None = None
        if self.kind in SPANDREL:
            self.spandrel = upscale.load(self.path, DTYPE, SPANDREL[self.kind])
            self.module = self.spandrel.model
            self._sized()
            return
        if self.kind == "depth_models":
            self.depth = self.module = depth.load(self.path, DTYPE)
            self._sized()
            return
        if self.kind == "background_models":
            self.background = self.module = background.load(self.path, DTYPE)
            self._sized()
            return
        if self.kind == "segment_models":
            self.segment = self.module = segment.load(self.path, DTYPE)
            self._sized()
            return
        if self.kind == "speech_models":
            loader = speaking if speaking.is_phonon(self.path) else speech
            self.speech = self.module = loader.load(self.path, DTYPE)
            self._sized()
            return
        if self.kind in OWN:
            self.own = self.module = OWN[self.kind](self.path, DTYPE)
            self._sized()
            return
        if self.kind == "face_detectors":
            self.detector = faces.Detector(self.path)
            self.module = self.detector.to(DTYPE)
            self._sized()
            return
        self.family = networks.family(self.kind, str(body.get("family") or ""))
        if MPS and self.weight == "fp8":
            raise Failed(400, "Apple's GPU has no fp8: load it with its weights as stored")
        prefixes = tuple(body.get("prefixes") or ("",))
        with safe_open(self.path, "pt") as f:
            meta = f.metadata() or {}
            sd = {k: f.get_tensor(k) for k in f.keys() if k.startswith(prefixes)}  # noqa: SIM118
        self.module = networks.build(
            self.kind, self.family.name, sd, meta, DTYPE, self.weight == "fp8"
        )
        del sd
        if MPS:
            quant.widen(self.module)
        self._sized()

    def _sized(self) -> None:
        held = [*self.module.parameters(), *self.module.buffers()]
        self.size = sum(t.numel() * t.element_size() for t in held)
        self.device = CPU

    def need_family(self) -> networks.Family:
        """Its family, for the image nodes' steps, which the other kinds have none of."""
        if self.family is None:
            raise Failed(400, f"{self.name} is {ONLY.get(self.kind, 'not for this step')}")
        return self.family

    def need(self, kind: str) -> Any:
        """Its upscale model's or face restorer's descriptor, its face detector, or its depth,
        background, segment or speech model, for `kind`'s step."""
        others = {
            "face_detectors": self.detector,
            "depth_models": self.depth,
            "background_models": self.background,
            "segment_models": self.segment,
            "speech_models": self.speech,
            **dict.fromkeys(OWN, self.own),
        }
        found = others.get(kind, self.spandrel)
        if self.kind != kind or found is None:
            raise Failed(400, f"{self.name} isn't {ONLY[kind].split(':')[0]}")
        return found

    def to(self, device: torch.device) -> None:
        self.module.to(device)
        self.device = device

    def describe(self) -> dict[str, Any]:
        on = "cpu" if self.device == CPU else "gpu"
        found = {
            "name": self.name,
            "path": self.path,
            "size": self.size,
            "device": on,
            "weight": self.weight,
        }
        if self.detector is not None:
            return found | faces.describe(self.detector)
        if self.depth is not None:
            return found | depth.describe(self.depth)
        if self.background is not None:
            return found | background.describe(self.background)
        if self.segment is not None:
            return found | segment.describe(self.segment)
        if self.speech is not None or self.own is not None:
            held = self.speech if self.speech is not None else self.own
            return found | {"architecture": getattr(held, "family", "")}
        return found | (upscale.describe(self.spandrel) if self.spandrel else {})
