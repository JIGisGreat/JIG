"""Upscaling a picture with a model (docs/ai/models/editing-images.md#upscaling): Load Upscale Model
gives a small description of a file in `upscale_models/`, and Upscale Image runs a picture through
it on PyTorch's worker, a tile at a time, its progress on the node."""

from typing import Any

from ...messages import Message
from ...node import Input, Node, Output, node
from ...suggest import suggestions
from ..common import progress
from .loaders import FILE, _files
from .read import IMAGE


@suggestions("upscale_models")
async def upscale_models(settings: Any, ops: Any) -> list[dict[str, Any]]:
    return await _files(ops, "upscale_models")


@node(
    "image.load_upscale_model",
    label="Load Upscale Model",
    category="Image",
    cache=False,
    icon="lucide:box",
    search=("esrgan", "real-esrgan", "swinir", "spandrel", "super resolution", "upscaler"),
)
class LoadUpscaleModel(Node):
    """An upscale model's file (Real-ESRGAN, SwinIR, HAT, DAT and the others Spandrel knows,
    safetensors or .pth), as an Upscale Model for Upscale Image. Loaded when it first runs."""

    file = Input(str, suggest="upscale_models", description=FILE.format(folder="upscale_models"))
    upscale_model = Output("upscale_model")

    async def run(self, file: str) -> dict:
        return {"upscale_model": await self.ctx.ops.upscale_model(file)}


@node(
    "image.upscale_image",
    label="Upscale Image",
    category="Image",
    slow=True,
    icon="lucide:scaling",
    search=("upscale", "super resolution", "enlarge", "esrgan", "denoise", "restore"),
)
class UpscaleImage(Node):
    """A picture made larger by an upscale model, by its scale (4× for a 4× model), or cleaned
    up at its size by one of scale 1; run a tile at a time, so a big picture fits on the GPU,
    its progress on the node. Scale it after for another size."""

    upscale_model = Input("upscale_model", description="From Load Upscale Model")
    image = Input("image", description=IMAGE)
    out = Output("image", id="image", name="Image")

    async def run(self, upscale_model: dict, image: str) -> dict:
        show = progress(self)
        made = await self.ctx.ops.upscale_image(
            upscale_model,
            image,
            lambda i, n: show(i / n, Message("Tile {i} of {n}", i=i, n=n)),
            cause=self.ctx.cause,
        )
        return {"image": made}
