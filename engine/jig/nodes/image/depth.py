"""Estimating depth (docs/ai/models/controlnets.md#estimating-depth): Load Depth Model gives a small
description of a file in `depth_models/`, and Estimate Depth runs a picture through it on
PyTorch's worker, giving a grey picture of how near each part is."""

from typing import Any

from ...node import Input, Node, Output, node
from ...suggest import suggestions
from .loaders import FILE, _files
from .read import IMAGE


@suggestions("depth_models")
async def depth_models(settings: Any, ops: Any) -> list[dict[str, Any]]:
    return await _files(ops, "depth_models")


@node(
    "image.load_depth_model",
    label="Load Depth Model",
    category="Image",
    cache=False,
    icon="lucide:box",
    search=("depth anything", "depth estimation", "monocular depth"),
)
class LoadDepthModel(Node):
    """A depth model's file (Depth Anything V2, Small, Base or Large, as Hugging Face's
    safetensors or its authors' .pth), as a Depth Model for Estimate Depth. Loaded when it
    first runs."""

    file = Input(str, suggest="depth_models", description=FILE.format(folder="depth_models"))
    depth_model = Output("depth_model")

    async def run(self, file: str) -> dict:
        return {"depth_model": await self.ctx.ops.depth_model(file)}


@node(
    "image.estimate_depth",
    label="Estimate Depth",
    category="Image",
    slow=True,
    icon="lucide:mountain",
    search=("depth", "depth map", "depth anything", "controlnet", "disparity", "z depth"),
)
class EstimateDepth(Node):
    """How near each part of a picture is, as a grey picture of its size: white nearest, black
    farthest, from the nearest and farthest in it, not in metres."""

    depth_model = Input("depth_model", description="From Load Depth Model")
    image = Input("image", description=IMAGE)
    resolution = Input(
        int,
        default=518,
        min=140,
        max=2044,
        description="The shorter side the model sees the picture at, rounded to 14: more is "
        "finer and slower",
    )
    out = Output("image", id="depth", name="Depth")

    async def run(self, depth_model: dict, image: str, resolution: int) -> dict:
        return {
            "depth": await self.ctx.ops.estimate_depth(
                depth_model, image, resolution, cause=self.ctx.cause
            )
        }
