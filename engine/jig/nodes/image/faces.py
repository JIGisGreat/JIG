"""Restoring faces with models (docs/ai/models/editing-images.md#restoring-faces): Load Face
Restorer and Load Face Detector give a small description of a file in `face_restorers/` or
`face_detectors/`, and Restore Faces finds the faces in a picture with the detector and restores
each with the model, on PyTorch's worker, its progress on the node a face at a time."""

from typing import Any

from ...messages import Message
from ...node import Input, Node, Output, node
from ...suggest import suggestions
from ..common import progress
from .loaders import FILE, _files
from .read import IMAGE


@suggestions("face_restorers")
async def face_restorers(settings: Any, ops: Any) -> list[dict[str, Any]]:
    return await _files(ops, "face_restorers")


@suggestions("face_detectors")
async def face_detectors(settings: Any, ops: Any) -> list[dict[str, Any]]:
    return await _files(ops, "face_detectors")


@node(
    "image.load_face_restorer",
    label="Load Face Restorer",
    category="Image",
    cache=False,
    icon="lucide:box",
    search=("gfpgan", "restoreformer", "face restoration", "spandrel"),
)
class LoadFaceRestorer(Node):
    """A face restorer's file (GFPGAN, RestoreFormer, safetensors or .pth), as a Face Restorer for
    Restore Faces. Loaded when it first runs."""

    file = Input(str, suggest="face_restorers", description=FILE.format(folder="face_restorers"))
    face_restorer = Output("face_restorer")

    async def run(self, file: str) -> dict:
        return {"face_restorer": await self.ctx.ops.face_restorer(file)}


@node(
    "image.load_face_detector",
    label="Load Face Detector",
    category="Image",
    cache=False,
    icon="lucide:box",
    search=("retinaface", "yunet", "face detection", "find faces"),
)
class LoadFaceDetector(Node):
    """A face detector's file (RetinaFace's .pth or safetensors, or YuNet's .onnx), as a Face
    Detector for Restore Faces. Loaded when it first runs."""

    file = Input(str, suggest="face_detectors", description=FILE.format(folder="face_detectors"))
    face_detector = Output("face_detector")

    async def run(self, file: str) -> dict:
        return {"face_detector": await self.ctx.ops.face_detector(file)}


@node(
    "image.restore_faces",
    label="Restore Faces",
    category="Image",
    slow=True,
    icon="lucide:scan-face",
    search=("restore faces", "face restoration", "gfpgan", "fix faces", "enhance faces"),
)
class RestoreFaces(Node):
    """The faces in a picture, found by a face detector, each restored by a face restorer and put
    back where it was, blended in at its edges; the rest of the picture is as it was. Its
    progress on the node a face at a time. A picture with no faces found comes back as it
    was."""

    face_restorer = Input("face_restorer", description="From Load Face Restorer")
    face_detector = Input("face_detector", description="From Load Face Detector")
    image = Input("image", description=IMAGE)
    confidence = Input(
        float,
        default=0.9,
        min=0.05,
        max=1.0,
        subtype="factor",
        description="How sure the detector must be that it's a face, from 0 to 1",
    )
    strength = Input(
        float,
        default=1.0,
        min=0.0,
        max=1.0,
        subtype="factor",
        description="How much of each restored face is put back: 1 all of it, 0 none",
    )
    out = Output("image", id="image", name="Image")
    faces = Output(int, description="How many faces were found")

    async def run(
        self,
        face_restorer: dict,
        face_detector: dict,
        image: str,
        confidence: float,
        strength: float,
    ) -> dict:
        show = progress(self)
        done = await self.ctx.ops.restore_faces(
            face_restorer,
            face_detector,
            image,
            confidence,
            strength,
            lambda i, n: show(i / n, Message("Face {i} of {n}", i=i, n=n)),
            cause=self.ctx.cause,
        )
        return {"image": done["image"], "faces": done["faces"]}
