"""Restoring faces (docs/ai/models/editing-images.md#restoring-faces): Load Face Restorer and Load
Face Detector describe a file in `face_restorers/` or `face_detectors/` as the image loaders
describe theirs, and Restore Faces readies each on JIG's connection in turn, as a step of making a
picture is readied: the detector to find the faces, then the face restorer to restore each, which
PyTorch's worker puts back into the picture and writes as a PNG, kept as an image. A picture with no
faces found is given back as it came."""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from .. import provenance
from .base import Cause, Invalid, OperationsBase
from .part_kinds import _part, _remove

# The side a face is restored at, which a face restorer's working memory is counted by.
FACE = 512
# The longest side a picture is detected at (the worker scales a bigger one down to it).
DETECT_SIDE = 2048


class FaceOps(OperationsBase):
    # `GenerateOps'` and `ImageOps'`.
    image_part: Callable[..., Awaitable[dict[str, Any]]]
    _picture: Callable[[str, Cause | None], Awaitable[tuple[Path, dict[str, Any]]]]
    _step: Callable[..., Awaitable[Any]]
    keep_image: Callable[..., str]
    made_of: Callable[..., Awaitable[provenance.Made | None]]

    async def face_restorer(self, file: str) -> dict[str, Any]:
        """Load Face Restorer's description of face restorer `file` (`GFPGANv1.4.pth`, or
        `face_restorers/GFPGANv1.4.pth`); nothing is loaded until Restore Faces needs it."""
        return await self.image_part("face_restorers", file)

    async def face_detector(self, file: str) -> dict[str, Any]:
        """Load Face Detector's description of face detector `file` (RetinaFace's `.pth`, or
        YuNet's `.onnx`, in `face_detectors/`)."""
        return await self.image_part("face_detectors", file)

    async def restore_faces(
        self,
        model: Any,
        detector: Any,
        image: str,
        confidence: float = 0.9,
        strength: float = 1.0,
        on_face: Callable[[int, int], None] = lambda i, n: None,
        *,
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """Restore Faces: `image` with each face `detector` finds (scored at least `confidence`)
        restored by face restorer `model` and put back at `strength`, as an image, with how many
        faces were found. Says each face as it's done."""
        restorer = _part(model, "face_restorers")
        finder = _part(detector, "face_detectors")
        if not 0 < confidence <= 1:
            raise Invalid("Confidence is more than 0 and at most 1")
        if not 0 <= strength <= 1:
            raise Invalid("Strength is from 0 to 1")
        path, seen = await self._picture(image, cause)
        w, h = seen["width"], seen["height"]
        scale = min(1.0, DETECT_SIDE / max(w, h, 1))
        found = await self._step(
            finder,
            "/detect_faces",
            int(w * scale) * int(h * scale),
            lambda: self.pytorch.run(
                "/detect_faces",
                {"detector": finder["file"], "image": str(path), "confidence": confidence},
            ),
        )
        faces = found.get("faces") or []
        if not faces or not strength:
            return {"image": image, "faces": len(faces)}
        folder = self.paths.tmp / f"faces-{uuid.uuid4().hex[:8]}"
        folder.mkdir(parents=True, exist_ok=True)
        body = {
            "model": restorer["file"],
            "image": str(path),
            "faces": faces,
            "strength": strength,
            "into": str(folder),
        }
        try:
            done = await self._step(
                restorer,
                "/restore_faces",
                FACE * FACE,
                lambda: self.pytorch.stream("/restore_faces", body, on_face),
            )
            mark = provenance.Made("edited", (provenance.model_name(restorer["file"]),))
            mark = mark.then(given) if (given := await self.made_of(image)) else mark
            made = await asyncio.to_thread(
                lambda: self.keep_image(Path(done["image"]).read_bytes(), made=mark)
            )
            return {"image": made, "faces": len(faces)}
        finally:
            await asyncio.to_thread(_remove, folder)
