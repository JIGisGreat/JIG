"""Image model files (docs/ai/models/image-runtime.md#image-model-files): the `.safetensors` files
in the image kinds' folders of `models/` (and the `.pth` files of `upscale_models/`,
`face_restorers/`, `face_detectors/`, `depth_models/`, `background_models/` and `segment_models/`,
SAM 2's `.pt`, and YuNet's `.onnx`, docs/ai/models/editing-images.md#upscaling and the sections
after it), each named by its folder and file (`vae/ae.safetensors`), with what its header says it
is, and whether one would run on this machine before it's downloaded."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from ...messages import Message
from ...paths import IMAGE_MODEL_KINDS
from ...providers import memory
from . import face_parts, headers

SUFFIX = ".safetensors"
# An upscale, face, depth, background or segment model or a face detector may be a `.pth` file
# too, as many are, read without running it (`pth.py`); and a face detector YuNet's ONNX file.
PTH = ".pth"
# SAM 2's authors save theirs as `.pt`, the same format.
PT = ".pt"
PICKLES = (PTH, PT)
UPSCALE = "upscale_models"
FACES = "face_restorers"
DETECTORS = "face_detectors"
DEPTH = "depth_models"
BACKGROUND = "background_models"
SEGMENT = "segment_models"
SPEECH = "speech_models"
MUSIC = "music_models"
MODELS_3D = "3d_models"
IMAGE_ENCODERS = "clip_vision"
SUFFIXES = {
    UPSCALE: (SUFFIX, PTH),
    FACES: (SUFFIX, PTH),
    DETECTORS: (SUFFIX, PTH, face_parts.ONNX),
    DEPTH: (SUFFIX, PTH),
    BACKGROUND: (SUFFIX, PTH),
    SEGMENT: (SUFFIX, PT, PTH),
}
# Every image model file the store takes, of any kind.
IMAGE_SUFFIXES = (SUFFIX, PTH, PT, face_parts.ONNX)
# The kinds whose file is Spandrel's to tell when it's loaded, when its header doesn't say.
SPANDREL = (UPSCALE, FACES)
GB = 1024**3
# The working memory a part needs beside its weights to make a picture of 1,024 × 1,024: its
# activations and the latents (a VAE decoding the whole picture at once needs the most).
# An upscale model's is a tile's, whatever the picture's size, and a face restorer's a face's.
WORKING = {
    "diffusion_models": 3 * GB,
    "checkpoints": 3 * GB,
    "vae": 3 * GB,
    "text_encoders": GB,
    UPSCALE: 2 * GB,
    FACES: GB,
    DETECTORS: GB,
    DEPTH: GB,
    BACKGROUND: 2 * GB,
    SEGMENT: GB,
    SPEECH: GB,
    MUSIC: 2 * GB,
    # TripoSG's lattice and the mesh made of it, at Resolution 512.
    MODELS_3D: 2 * GB,
    IMAGE_ENCODERS: GB,
    # A ControlNet runs beside its diffusion model, its working memory counted as Sample's.
    "controlnet": GB,
}


def is_part(name: str) -> bool:
    """Whether a model's name is an image model's file (`vae/ae.safetensors`), or a checkpoint's
    part (`checkpoints/x.safetensors#vae`), a part the worker loads, rather than a language
    model."""
    kind, _, file = name.partition("/")
    return kind in IMAGE_MODEL_KINDS and bool(file)


def suffixes(kind: str) -> tuple[str, ...]:
    """The files a kind's folder holds."""
    return SUFFIXES.get(kind, (SUFFIX,))


class Files:
    """The image model files in `models`, their headers read once per version of each."""

    def __init__(self, models: Path):
        self.models = models
        self._headers: dict[tuple[Path, int, float], dict[str, Any] | Message] = {}

    def listed(self) -> list[dict[str, Any]]:
        """Each file, `{name, folder, path, size, modified}`, those in a kind's folders too."""
        found = []
        for kind in IMAGE_MODEL_KINDS:
            folder = self.models / kind
            files = (
                [f for s in suffixes(kind) for f in folder.rglob(f"*{s}")]
                if folder.is_dir()
                else []
            )
            for f in sorted(files):
                if entry := _entry(kind, folder, f):
                    found.append(entry)
        return found

    def get(self, name: str) -> dict[str, Any] | None:
        """One of `listed()` by its name, found where the name says rather than by listing the
        folders, as a run asks for each part it loads."""
        kind, _, rest = name.partition("/")
        parts = rest.split("/")
        if kind not in IMAGE_MODEL_KINDS or not rest.endswith(suffixes(kind)):
            return None
        if any(p in ("", ".", "..") or "\\" in p for p in parts):
            return None
        folder = self.models / kind
        return _entry(kind, folder, folder.joinpath(*parts))

    async def describe(self, f: dict[str, Any]) -> dict[str, Any]:
        """What one of `listed()` is (`headers.describe`), with `error` when its header can't be
        read, and `misplaced` when it's in another kind's folder."""
        key = (f["path"], f["size"], f["modified"])
        if key not in self._headers:
            try:
                header = await asyncio.to_thread(headers.read_file, f["path"])
                self._headers[key] = headers.describe(header)
            except headers.UNREADABLE as e:
                self._headers[key] = e.of(f["path"].name)
            except OSError as e:
                self._headers[key] = Message(
                    "{file} can't be read: {error}", file=f["path"].name, error=e
                )
        got = self._headers[key]
        if isinstance(got, Message):
            return {**unknown(), "error": str(got), "error_said": got.said()}
        kind = got["kind"]
        if kind is None and f["folder"] in SPANDREL:  # Spandrel's to tell when it's loaded
            return {**got, "kind": f["folder"], "error": None, "misplaced": False}
        return {**got, "error": None, "misplaced": bool(kind and kind != f["folder"])}


def unknown() -> dict[str, Any]:
    return {
        "kind": None,
        "family": "",
        "parameters": 0,
        "size_label": "",
        "precision": "",
        "misplaced": False,
    }


def place(
    shape: dict[str, Any],
    size: int,
    gpus: list[dict[str, Any]],
    ram: dict[str, int] | None,
    free: int = 0,
) -> dict[str, Any] | None:
    """Whether a file runs on this machine (docs/ai/models/image-runtime.md#image-model-files),
    counting what's in use on the GPU but could be unloaded for it (`free`) as free: `where` is
    `gpu`, `fp8` (it fits loaded as fp8), `partly` (some of it in system memory, slower), `cpu` (no
    GPU), `none` or `unknown` (this machine's memory can't be read). The parts run one at a time, so
    each must fit alone, with the working memory of a picture of 1,024 × 1,024. None for a LoRA,
    which is added to its model's weights, and for a file of no kind JIG knows.
    With one pool (`memory.unified`, Apple's GPU), which has no fp8, an fp8 file takes twice its
    size, there's no `fp8`, and `partly` is what fits in the system's memory, the GPU's too."""
    kind = shape.get("kind")
    if kind not in WORKING:
        return None
    one = memory.unified(gpus)
    if one and shape.get("precision") == "fp8":
        size *= 2
    need = size + WORKING[kind]
    available = ram["available"] if ram else None
    if not gpus:
        if available is None:
            return {"where": "unknown"}
        return {"where": "cpu" if size <= available else "none"}
    used = sum(g["used"] for g in gpus)
    room = max(0, sum(g["total"] for g in gpus) - max(0, used - free))
    if need <= room:
        return {"where": "gpu"}
    narrows = kind in ("diffusion_models", "checkpoints") and shape.get("precision") in headers.WIDE
    if not one and narrows and shape.get("parameters", 0) + WORKING[kind] <= room:
        return {"where": "fp8"}
    if available is None:
        return {"where": "unknown"}
    either = available if one else room + available
    return {"where": "partly" if size <= either else "none"}


def _entry(kind: str, folder: Path, f: Path) -> dict[str, Any] | None:
    """A file of `kind`'s folder as `listed()` gives it; None when it isn't a file."""
    try:
        if not f.is_file():
            return None
        st = f.stat()
    except OSError:
        return None
    return {
        "name": f"{kind}/{f.relative_to(folder).as_posix()}",
        "folder": kind,
        "path": f,
        "size": st.st_size,
        "modified": st.st_mtime,
    }
