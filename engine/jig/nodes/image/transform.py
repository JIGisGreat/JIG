"""Crop, Rotate, Flip and Scale, Blender's compositor's Transform nodes, over the `crop_image`,
`rotate_image`, `flip_image` and `scale_image` operations. Not cached, as an image can be a path
to a file that changes."""

from ...image_edits import FLIP_AXES, INTERPOLATIONS, SPACES
from ...node import Input, Node, Output, node
from .read import IMAGE


def _interpolation() -> Input:
    return Input(
        "enum",
        options=INTERPOLATIONS,
        default="bilinear",
        description="How pixels between pixels are found: nearest keeps them sharp, bicubic is "
        "smoothest",
    )


@node(
    "image.crop",
    label="Crop",
    category="Image",
    cache=False,
    icon="lucide:crop",
    search=("cut", "trim", "picture", "photo", "region", "rectangle"),
)
class Crop(Node):
    """Cut an image to a rectangle: X and Y its bottom-left corner in pixels, counted from the
    image's bottom-left, Width and Height its size, 0 to the image's edge.
    Alpha Crop keeps the image's size and makes the rest transparent. An EXR stays one, of its
    channels and depth, in floating point; any other picture is a PNG of its channels."""

    image = Input("image", description=IMAGE)
    x = Input(int, name="X", min=0, description="The left edge, in pixels from the left")
    y = Input(int, name="Y", min=0, description="The bottom edge, in pixels from the bottom")
    width = Input(int, min=0, soft_max=4096, description="Pixels; 0 to the right edge")
    height = Input(int, min=0, soft_max=4096, description="Pixels; 0 to the top edge")
    alpha_crop = Input(
        bool, description="Keep the image's size, with what's outside the rectangle transparent"
    )
    out = Output("image", id="image", name="Image")

    async def run(
        self, image: str, x: int, y: int, width: int, height: int, alpha_crop: bool
    ) -> dict:
        made = await self.ctx.ops.crop_image(
            image, x, y, width, height, alpha_crop=alpha_crop, cause=self.ctx.cause
        )
        return {"image": made}


@node(
    "image.rotate",
    label="Rotate",
    category="Image",
    cache=False,
    icon="lucide:rotate-cw",
    search=("turn", "spin", "angle", "straighten", "picture", "photo"),
)
class Rotate(Node):
    """Turn an image about its centre by Degrees, clockwise; negative turns
    it the other way. A quarter turn moves the pixels as they are. The canvas keeps its size,
    cutting the corners off, unless Expand grows it to hold the whole image; where it's empty
    it's transparent. An EXR stays one, of its channels and depth, in floating point; any other
    picture is a PNG of its channels."""

    image = Input("image", description=IMAGE)
    degrees = Input(
        float,
        default=0.0,
        soft_min=-180.0,
        soft_max=180.0,
        step=1.0,
        description="Clockwise; negative turns it counter-clockwise",
    )
    expand = Input(bool, description="Grow the canvas to hold the whole image turned")
    interpolation = _interpolation()
    out = Output("image", id="image", name="Image")

    async def run(self, image: str, degrees: float, expand: bool, interpolation: str) -> dict:
        made = await self.ctx.ops.rotate_image(
            image, degrees, expand=expand, interpolation=interpolation, cause=self.ctx.cause
        )
        return {"image": made}


@node(
    "image.flip",
    label="Flip",
    category="Image",
    cache=False,
    icon="lucide:flip-horizontal-2",
    search=("mirror", "reverse", "picture", "photo"),
)
class Flip(Node):
    """Mirror an image: X left and right, Y top and bottom, X & Y both (a half turn). An EXR
    stays one, of its channels and depth; any other picture is a PNG of its channels."""

    image = Input("image", description=IMAGE)
    axis = Input(
        "enum",
        options=FLIP_AXES,
        default="x",
        description="x mirrors left and right, y top and bottom, xy both",
    )
    out = Output("image", id="image", name="Image")

    async def run(self, image: str, axis: str) -> dict:
        return {"image": await self.ctx.ops.flip_image(image, axis, cause=self.ctx.cause)}


@node(
    "image.scale",
    label="Scale",
    category="Image",
    cache=False,
    icon="lucide:scaling",
    search=("resize", "size", "resolution", "shrink", "enlarge", "thumbnail", "picture", "photo"),
)
class Scale(Node):
    """Resize an image. Space Relative multiplies its width by X and its height by Y (0.5 is
    half); Absolute makes it X by Y pixels, a 0 keeping its shape from the other. Interpolation
    finds the new pixels, in linear light, so a picture's edges don't darken. An EXR stays one,
    of its channels and depth, in floating point; any other picture is a PNG of its channels."""

    image = Input("image", description=IMAGE)
    space = Input(
        "enum",
        options=SPACES,
        default="relative",
        description="relative: X and Y multiply the size; absolute: X and Y are pixels",
    )
    x = Input(
        float,
        name="X",
        default=1.0,
        min=0.0,
        soft_max=4.0,
        step=0.1,
        description="Relative: times the width. Absolute: the width in pixels, 0 "
        "keeping the shape from Y",
    )
    y = Input(
        float,
        name="Y",
        default=1.0,
        min=0.0,
        soft_max=4.0,
        step=0.1,
        description="Relative: times the height. Absolute: the height in pixels, 0 "
        "keeping the shape from X",
    )
    interpolation = _interpolation()
    out = Output("image", id="image", name="Image")

    async def run(self, image: str, space: str, x: float, y: float, interpolation: str) -> dict:
        made = await self.ctx.ops.scale_image(
            image, x, y, space=space, interpolation=interpolation, cause=self.ctx.cause
        )
        return {"image": made}
