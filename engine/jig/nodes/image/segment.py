"""Segmenting (docs/ai/models/editing-images.md#segmenting): Load Segment Model gives a small
description of a file in `segment_models/`, and Segment runs a picture through it on PyTorch's
worker with what's marked on it, giving the mask of what's found and the picture cut out by it."""

from typing import Any

from ...node import Input, Node, Output, node
from ...suggest import suggestions
from .loaders import FILE, _files
from .read import IMAGE


@suggestions("segment_models")
async def segment_models(settings: Any, ops: Any) -> list[dict[str, Any]]:
    return await _files(ops, "segment_models")


@node(
    "image.load_segment_model",
    label="Load Segment Model",
    category="Image",
    cache=False,
    icon="lucide:box",
    search=("sam", "sam 2", "segment anything", "segmentation", "mask"),
)
class LoadSegmentModel(Node):
    """A segment model's file (SAM 2 or 2.1, Tiny to Large, as Hugging Face's safetensors or its
    authors' .pt), as a Segment Model for Segment. Loaded when it first runs."""

    file = Input(str, suggest="segment_models", description=FILE.format(folder="segment_models"))
    segment_model = Output("segment_model")

    async def run(self, file: str) -> dict:
        return {"segment_model": await self.ctx.ops.segment_model(file)}


@node(
    "image.segment",
    label="Segment",
    category="Image",
    slow=True,
    icon="lucide:square-dashed-mouse-pointer",
    search=("segment anything", "sam", "select", "cut out", "mask", "object", "matte"),
)
class Segment(Node):
    """Find the objects marked on a picture: the Mask, a grey picture of its size, white what's
    found, and the picture with its alpha clear everywhere else. Each box is an object, with the
    points inside it; the points in no box are one more."""

    segment_model = Input("segment_model", description="From Load Segment Model")
    image = Input("image", description=IMAGE)
    marks = Input(
        "marks",
        description="Points on what to include (or leave out) and boxes round objects, drawn "
        "on the picture in the Image Viewer: Draw opens it",
    )
    out = Output("image", id="image", name="Image")
    mask = Output("image", id="mask", name="Mask")

    async def run(self, segment_model: dict, image: str, marks: Any) -> dict:
        return await self.ctx.ops.segment(segment_model, image, marks, cause=self.ctx.cause)
