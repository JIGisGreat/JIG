"""The compositing nodes, Blender's compositor's: Mix Image (Blender's Mix), Alpha Over and Set
Alpha over `image_compose`, and Separate Colour and Combine Colour over `image_channels`, each
over its `*_image` operation. Not cached, as an image can be a path to a file that changes."""

from ...image_channels import MODES, NAMES, YCC_MODES
from ...image_compose import ALPHA_MODES, BLENDS
from ...node import Input, Node, Output, node
from .read import IMAGE

MASK = (
    "An image whose brightness (0 where it's clear) scales {what} pixel by pixel, placed on "
    "the first image by their centres. Empty: {what} everywhere"
)
CHANNEL = (
    "A grey image, such as one of Separate Colour's, or a colour one, averaged. Empty: {empty}"
)


def _factor(description: str = "How much of the change is used: 0 none, 1 all") -> Input:
    return Input(
        float,
        name="Factor",
        default=1.0,
        min=0.0,
        max=1.0,
        subtype="factor",
        description=description,
    )


def _mask(what: str) -> Input:
    return Input("image", default="", description=MASK.format(what=what))


def _out() -> Output:
    return Output("image", id="image", name="Image")


def _mode() -> Input:
    return Input(
        "enum",
        options=MODES,
        default="rgb",
        description="The colour model: RGB, HSV, HSL, YCbCr or YUV",
    )


def _ycc_mode() -> Input:
    return Input(
        "enum",
        name="YCbCr Mode",
        options=YCC_MODES,
        default="itu709",
        usage_by_menu=("mode", "ycc"),
        description="YCbCr's standard: ITU 601, ITU 709 or JPEG's full range",
    )


@node(
    "image.mix",
    label="Mix Image",
    category="Image",
    cache=False,
    icon="lucide:blend",
    search=("blend", "multiply", "screen", "overlay", "combine", "layer", "composite", "photo"),
)
class MixImage(Node):
    """Blend image B onto image A: Blend is one of its modes (Mix,
    Darken, Multiply, Colour Burn, Lighten, Screen, Colour Dodge, Add, Overlay, Soft Light,
    Linear Light, Difference, Exclusion, Subtract, Divide, Hue, Saturation, Colour, Value), by
    Factor times the Mask. The result is A's size and keeps A's alpha; B is placed on it by their
    centres. Use Alpha also scales the factor by B's alpha; Clamp keeps the colour from 0 to 1.
    It works in linear light; an EXR given makes an EXR, and
    otherwise it's a PNG."""

    blend = Input(
        "enum",
        options=BLENDS,
        default="mix",
        description="How B is blended onto A: mix, multiply, screen, overlay, add, and the rest",
    )
    use_alpha = Input(
        bool, description="Scale the factor by B's alpha, so B's clear parts don't mix"
    )
    clamp = Input(bool, description="Keep the colour from 0 to 1")
    factor = _factor("How much of B is blended in: 0 none, 1 all")
    mask = _mask("the factor")
    a = Input("image", name="A", description=f"The image blended onto. {IMAGE}")
    b = Input("image", name="B", description=f"The image blended in. {IMAGE}")
    out = _out()

    async def run(
        self,
        blend: str,
        use_alpha: bool,
        clamp: bool,
        factor: float,
        mask: str,
        a: str,
        b: str,
    ) -> dict:
        made = await self.ctx.ops.mix_image(
            a,
            b,
            blend=blend,
            factor=factor,
            mask=mask,
            use_alpha=use_alpha,
            clamp=clamp,
            cause=self.ctx.cause,
        )
        return {"image": made}


@node(
    "image.alpha_over",
    label="Alpha Over",
    category="Image",
    cache=False,
    icon="lucide:layers",
    search=("overlay", "composite", "layer", "paste", "place", "watermark", "transparent"),
)
class AlphaOver(Node):
    """Lay the foreground image over the background by its alpha, by
    Factor times the Mask. The result is the background's size; the foreground is placed on it
    by their centres. The foreground's colour is taken as premultiplied, as a picture's is once
    read; Convert Premultiplied takes it as straight, for an EXR stored so, and Premultiplied goes
    between the two.
    It works in linear light; an EXR given makes an EXR, and
    otherwise it's a PNG."""

    convert_premultiplied = Input(
        bool, description="Take the foreground's colour as straight, not premultiplied"
    )
    premultiplied = Input(
        float,
        min=0.0,
        max=1.0,
        subtype="factor",
        description="Between premultiplied (0) and straight (1), unless Convert Premultiplied",
    )
    factor = _factor("How much of the foreground is laid over: 0 none, 1 all")
    mask = _mask("the factor")
    background = Input("image", description=f"The image laid over. {IMAGE}")
    foreground = Input("image", description=f"The image laid on top. {IMAGE}")
    out = _out()

    async def run(
        self,
        convert_premultiplied: bool,
        premultiplied: float,
        factor: float,
        mask: str,
        background: str,
        foreground: str,
    ) -> dict:
        made = await self.ctx.ops.alpha_over_image(
            background,
            foreground,
            factor=factor,
            mask=mask,
            convert_premultiplied=convert_premultiplied,
            premultiplied=premultiplied,
            cause=self.ctx.cause,
        )
        return {"image": made}


@node(
    "image.set_alpha",
    label="Set Alpha",
    category="Image",
    cache=False,
    icon="lucide:eraser",
    search=("alpha", "mask", "transparent", "cut out", "matte", "opacity"),
)
class SetAlpha(Node):
    """Set an image's alpha: Apply Mask multiplies it by Alpha times the
    Mask, Replace Alpha makes it that, so a grey image linked to Mask cuts the image out. An
    image without alpha gains it.
    It works in linear light; an EXR stays one, and any other
    picture is a PNG."""

    mode = Input(
        "enum",
        options=ALPHA_MODES,
        default="apply_mask",
        description="Apply Mask multiplies the alpha, Replace Alpha replaces it",
    )
    image = Input("image", description=IMAGE)
    alpha = Input(
        float,
        default=1.0,
        min=0.0,
        max=1.0,
        subtype="factor",
        description="The alpha: 0 clear, 1 opaque",
    )
    mask = _mask("Alpha")
    out = _out()

    async def run(self, mode: str, image: str, alpha: float, mask: str) -> dict:
        return {
            "image": await self.ctx.ops.set_alpha_image(
                image, alpha, mask=mask, mode=mode, cause=self.ctx.cause
            )
        }


@node(
    "image.separate_colour",
    label="Separate Colour",
    category="Image",
    cache=False,
    icon="lucide:split",
    search=("channels", "split", "red", "green", "blue", "alpha", "hsv", "mask", "rgb"),
)
class SeparateColour(Node):
    """Split an image into its channels: Red, Green, Blue and
    Alpha, or with Mode the channels of HSV, HSL, YCbCr or YUV, each a grey image, so one can be
    a mask. A picture's channels are 16-bit grey PNGs (YUV's U and V, which go below 0, are EXRs);
    an EXR's are EXRs."""

    mode = _mode()
    ycc_mode = _ycc_mode()
    image = Input("image", description=IMAGE)
    red = Output("image", names_by_menu=("mode", NAMES["red"]), description="The first channel")
    green = Output(
        "image", names_by_menu=("mode", NAMES["green"]), description="The second channel"
    )
    blue = Output("image", names_by_menu=("mode", NAMES["blue"]), description="The third channel")
    alpha = Output("image", description="The alpha, white where the image has none")

    async def run(self, mode: str, ycc_mode: str, image: str) -> dict:
        return await self.ctx.ops.separate_colour_image(
            image, mode=mode, ycc_mode=ycc_mode, cause=self.ctx.cause
        )


@node(
    "image.combine_colour",
    label="Combine Colour",
    category="Image",
    cache=False,
    icon="lucide:merge",
    search=("channels", "join", "red", "green", "blue", "alpha", "hsv", "rgb"),
)
class CombineColour(Node):
    """Make an image of channels: Red, Green, Blue and Alpha, or
    with Mode the channels of HSV, HSL, YCbCr or YUV, each a grey image, at least one given. The
    result is the first one's size, the others placed on it by their centres; a channel not given
    is 0, and Alpha 1. Any EXR given makes an EXR; otherwise it's an 8-bit PNG, with alpha when
    Alpha is given."""

    mode = _mode()
    ycc_mode = _ycc_mode()
    red = Input(
        "image",
        default="",
        names_by_menu=("mode", NAMES["red"]),
        description=CHANNEL.format(empty="0"),
    )
    green = Input(
        "image",
        default="",
        names_by_menu=("mode", NAMES["green"]),
        description=CHANNEL.format(empty="0"),
    )
    blue = Input(
        "image",
        default="",
        names_by_menu=("mode", NAMES["blue"]),
        description=CHANNEL.format(empty="0"),
    )
    alpha = Input("image", default="", description=CHANNEL.format(empty="1, opaque"))
    out = _out()

    async def run(
        self,
        mode: str,
        ycc_mode: str,
        red: str,
        green: str,
        blue: str,
        alpha: str,
    ) -> dict:
        made = await self.ctx.ops.combine_colour_image(
            red, green, blue, alpha, mode=mode, ycc_mode=ycc_mode, cause=self.ctx.cause
        )
        return {"image": made}
