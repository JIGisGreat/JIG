"""Removing backgrounds (docs/ai/models/editing-images.md#removing-backgrounds): Load Background
Model gives a small description of a file in `background_models/`, and Remove Background runs a
picture through it on PyTorch's worker, giving the picture cut out and its mask."""

from typing import Any

from ...node import Input, Node, Output, node
from ...suggest import suggestions
from .loaders import FILE, _files
from .read import IMAGE


@suggestions("background_models")
async def background_models(settings: Any, ops: Any) -> list[dict[str, Any]]:
    return await _files(ops, "background_models")


@node(
    "image.load_background_model",
    label="Load Background Model",
    category="Image",
    cache=False,
    icon="lucide:box",
    search=("birefnet", "background removal", "segmentation", "matting"),
)
class LoadBackgroundModel(Node):
    """A background model's file (BiRefNet on a Swin backbone, BiRefNet Lite too, as Hugging
    Face's safetensors or its authors' .pth), as a Background Model for Remove Background.
    Loaded when it first runs."""

    file = Input(
        str, suggest="background_models", description=FILE.format(folder="background_models")
    )
    background_model = Output("background_model")

    async def run(self, file: str) -> dict:
        return {"background_model": await self.ctx.ops.background_model(file)}


@node(
    "image.remove_background",
    label="Remove Background",
    category="Image",
    slow=True,
    icon="lucide:scissors",
    search=("background", "cut out", "remove bg", "matte", "mask", "birefnet", "transparent"),
)
class RemoveBackground(Node):
    """Cut a picture's subject out of its background: the picture with its alpha clear where the
    background was, and the Mask, a grey picture of its size, white the subject."""

    background_model = Input("background_model", description="From Load Background Model")
    image = Input("image", description=IMAGE)
    resolution = Input(
        int,
        default=1024,
        min=256,
        max=2560,
        description="The square the model sees the picture squeezed to, its side rounded to 32: "
        "1024 for most models, 2048 for BiRefNet HR",
    )
    out = Output("image", id="image", name="Image")
    mask = Output("image", id="mask", name="Mask")

    async def run(self, background_model: dict, image: str, resolution: int) -> dict:
        return await self.ctx.ops.remove_background(
            background_model, image, resolution, cause=self.ctx.cause
        )
