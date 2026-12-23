"""Load Image and Image Info."""

from ...node import Input, Node, Output, node
from ..common import RELATIVE

PATH = (
    "A PNG, JPEG, WebP, GIF, BMP, TIFF or EXR file, or an image resource (image:<id>), such as one "
    f"from List Resources. {RELATIVE}"
)
# An Image input's value, as a model gives it.
IMAGE = "An image's reference (image:<id>), from the node or tool that made it, or a file's path"
WIDTH = "In pixels, as it's shown: a photo turned as it says"


@node(
    "image.load",
    label="Load Image",
    category="Image",
    cache=False,
    icon="lucide:image",
    search=("picture", "photo", "open", "import", "png", "jpeg", "exr", "layer", "hdr"),
)
class LoadImage(Node):
    """A picture file as an Image, read and copied into the cache, so the run's results don't
    change when the file does, or an image resource as it is. GIF gives its first frame. An EXR
    keeps its floating-point values, one layer of it: Layer's, one of Image Info's Layers, or
    with Layer empty its unnamed channels, else its first layer."""

    path = Input(str, subtype="file_path", picture="any", description=PATH)
    layer = Input(
        str,
        description="An EXR file's layer, as Image Info lists them (diffuse, beauty.normal); "
        "empty for its unnamed channels, else its first",
    )
    image = Output("image")
    width = Output(int, description=WIDTH)
    height = Output(int, description=WIDTH)

    async def run(self, path: str, layer: str) -> dict:
        ref, info = await self.ctx.ops.load_image(path, layer=layer, cause=self.ctx.cause)
        return {"image": ref, "width": info["width"], "height": info["height"]}


@node(
    "image.info",
    label="Image Info",
    category="Image",
    cache=False,
    icon="lucide:image",
    search=("picture", "photo", "size", "resolution", "dimensions", "alpha", "transparent"),
)
class ImageInfo(Node):
    """What an image is: its width and height in pixels (a photo turned as its EXIF says), its
    format (png, jpg, webp, gif, bmp, tiff or exr), its file's size in bytes, whether any of it
    is transparent, its channels and depth, and an EXR file's layers, for Load Image's Layer."""

    image = Input("image", description=IMAGE)
    width = Output(int, description=WIDTH)
    height = Output(int, description=WIDTH)
    format = Output(
        str, description="png, jpg, webp, gif, bmp, tiff or exr, as Save Image names them"
    )
    size = Output(int, description="The file's size in bytes")
    has_transparency = Output(bool, description="Whether any pixel shows what's behind it")
    channels = Output(str, description="RGBA, RGB, Y (grey), YA, or an EXR layer's own (XYZ)")
    depth = Output(str, description="8, 16 or 32 bits a channel, or half or float (an EXR's)")
    layers = Output(
        "json", description="An EXR file's layers by name, for Load Image's Layer; else empty"
    )

    async def run(self, image: str) -> dict:
        return await self.ctx.ops.image_info(image, cause=self.ctx.cause)
