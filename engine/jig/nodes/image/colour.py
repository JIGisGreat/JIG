"""The colour nodes, Blender's compositor's: Brightness/Contrast, Hue/Saturation/Value, White
Balance (Color Balance's White Point), Exposure, Gamma, Invert and RGB Curves, over the
`*_image` operations of `image_colour`, and Levels, which measures. Not cached, as an image can
be a path to a file that changes."""

from ... import curves
from ...image_colour import LEVELS_CHANNELS
from ...node import Input, Node, Output, node
from .read import IMAGE


def _factor() -> Input:
    return Input(
        float,
        name="Factor",
        default=1.0,
        min=0.0,
        max=1.0,
        subtype="factor",
        description="How much of the change is used: 0 none, 1 all",
    )


def _image() -> Input:
    return Input("image", description=IMAGE)


def _out() -> Output:
    return Output("image", id="image", name="Image")


@node(
    "image.bright_contrast",
    label="Brightness/Contrast",
    category="Image",
    cache=False,
    icon="lucide:sun",
    search=("brightness", "contrast", "lighten", "darken", "picture", "photo", "adjust"),
)
class BrightContrast(Node):
    """Brighten or darken an image and change its contrast:
    each from -100 to 100, 0 leaving it as it is. Alpha is kept.
    It works in linear light; an EXR stays one, of its channels
    and depth, and any other picture is a PNG of its channels."""

    image = _image()
    brightness = Input(
        float, min=-100.0, max=100.0, description="-100 to 100: more brightens, less darkens"
    )
    contrast = Input(
        float, min=-100.0, max=100.0, description="-100 to 100: more spreads colours apart"
    )
    out = _out()

    async def run(self, image: str, brightness: float, contrast: float) -> dict:
        return {
            "image": await self.ctx.ops.bright_contrast_image(
                image, brightness, contrast, cause=self.ctx.cause
            )
        }


@node(
    "image.hue_saturation_value",
    label="Hue/Saturation/Value",
    category="Image",
    cache=False,
    icon="lucide:palette",
    search=("hue", "saturation", "desaturate", "greyscale", "vibrance", "picture", "photo"),
)
class HueSaturationValue(Node):
    """Change an image's hue, saturation and value: Hue turns
    every hue round the colour wheel (0.5 none, 0 or 1 a half turn), Saturation multiplies how
    colourful it is (0 grey) and Value how bright.
    It works in linear light; an EXR stays one, of its channels
    and depth, and any other picture is a PNG of its channels."""

    image = _image()
    hue = Input(
        float,
        default=0.5,
        min=0.0,
        max=1.0,
        subtype="factor",
        description="0.5 leaves the hue; less or more turns it, 0 and 1 to its opposite",
    )
    saturation = Input(
        float, default=1.0, min=0.0, soft_max=2.0, description="Times the saturation: 0 is grey"
    )
    value = Input(float, default=1.0, min=0.0, soft_max=2.0, description="Times the brightness")
    factor = _factor()
    out = _out()

    async def run(
        self, image: str, hue: float, saturation: float, value: float, factor: float
    ) -> dict:
        made = await self.ctx.ops.hue_saturation_value_image(
            image, hue, saturation, value, factor=factor, cause=self.ctx.cause
        )
        return {"image": made}


@node(
    "image.white_balance",
    label="White Balance",
    category="Image",
    cache=False,
    icon="lucide:thermometer",
    search=("temperature", "tint", "warm", "cool", "colour cast", "kelvin", "picture", "photo"),
)
class WhiteBalance(Node):
    """Correct the colour of the light an image was lit by:
    Temperature in kelvin and Tint are that light's white (lower Temperature is warmer,
    more Tint more magenta), made neutral, so 3200 cools a photo taken under lamps. 6500 and 10
    leave it as it is. A grey image becomes colour.
    It works in linear light; an EXR stays one, of its channels
    and depth, and any other picture is a PNG of its channels."""

    image = _image()
    temperature = Input(
        float,
        default=6500.0,
        min=1800.0,
        soft_max=20000.0,
        step=100.0,
        description="The light's colour temperature in kelvin, 6500 daylight's",
    )
    tint = Input(
        float,
        default=10.0,
        soft_min=-150.0,
        soft_max=150.0,
        description="The light's tint, green below 10 and magenta above",
    )
    factor = _factor()
    out = _out()

    async def run(self, image: str, temperature: float, tint: float, factor: float) -> dict:
        made = await self.ctx.ops.white_balance_image(
            image, temperature, tint, factor=factor, cause=self.ctx.cause
        )
        return {"image": made}


@node(
    "image.exposure",
    label="Exposure",
    category="Image",
    cache=False,
    icon="lucide:aperture",
    search=("stops", "brighten", "darken", "ev", "picture", "photo"),
)
class Exposure(Node):
    """Change an image's exposure in stops: each stop doubles its light,
    and -1 halves it.
    It works in linear light; an EXR stays one, of its channels
    and depth, and any other picture is a PNG of its channels."""

    image = _image()
    exposure = Input(
        float, soft_min=-10.0, soft_max=10.0, description="Stops: 1 doubles the light, -1 halves it"
    )
    out = _out()

    async def run(self, image: str, exposure: float) -> dict:
        return {"image": await self.ctx.ops.exposure_image(image, exposure, cause=self.ctx.cause)}


@node(
    "image.gamma",
    label="Gamma",
    category="Image",
    cache=False,
    icon="lucide:sun-dim",
    search=("midtones", "curve", "picture", "photo"),
)
class Gamma(Node):
    """Raise an image's colour to the power of Gamma: more than 1 darkens
    the midtones and less brightens them, leaving black and white.
    It works in linear light; an EXR stays one, of its channels
    and depth, and any other picture is a PNG of its channels."""

    image = _image()
    gamma = Input(
        float,
        default=1.0,
        min=0.001,
        soft_max=10.0,
        description="The power: above 1 darkens the midtones",
    )
    out = _out()

    async def run(self, image: str, gamma: float) -> dict:
        return {"image": await self.ctx.ops.gamma_image(image, gamma, cause=self.ctx.cause)}


@node(
    "image.invert",
    label="Invert",
    category="Image",
    cache=False,
    icon="lucide:contrast",
    search=("negative", "inverse", "reverse", "picture", "photo"),
)
class Invert(Node):
    """Make an image's negative: each channel 1 minus itself in linear
    light, its colour with Invert Colour and its alpha with Invert Alpha.
    It works in linear light; an EXR stays one, of its channels
    and depth, and any other picture is a PNG of its channels."""

    image = _image()
    factor = _factor()
    invert_colour = Input(bool, default=True, description="Invert the colour")
    invert_alpha = Input(bool, description="Invert the alpha, so what's clear becomes opaque")
    out = _out()

    async def run(self, image: str, factor: float, invert_colour: bool, invert_alpha: bool) -> dict:
        made = await self.ctx.ops.invert_image(
            image, colour=invert_colour, alpha=invert_alpha, factor=factor, cause=self.ctx.cause
        )
        return {"image": made}


@node(
    "image.rgb_curves",
    label="RGB Curves",
    category="Image",
    cache=False,
    icon="lucide:spline",
    search=("curves", "tone curve", "levels", "contrast", "grade", "colour", "picture", "photo"),
)
class RGBCurves(Node):
    """Change an image's tones with curves: each channel made 0 at
    Black Level and 1 at White Level, then put through its own curve (R, G or B) and the
    combined curve (C) after it. Film-like tone uses the combined curve alone, keeping hues.
    It works in linear light; an EXR stays one, of its channels
    and depth, and any other picture is a PNG of its channels."""

    curve = Input(
        "curve",
        default=curves.default("rgb"),
        subtype="rgb",
        description="The curves: C for every channel, then R, G and B for each",
    )
    image = _image()
    factor = _factor()
    black_level = Input(
        "colour",
        default="#000000ff",
        description="The colour made black: each channel's 0",
    )
    white_level = Input(
        "colour",
        default="#ffffffff",
        description="The colour made white: each channel's 1",
    )
    out = _out()

    async def run(
        self, curve: dict, image: str, factor: float, black_level: str, white_level: str
    ) -> dict:
        made = await self.ctx.ops.rgb_curves_image(
            image, curve, factor=factor, black=black_level, white=white_level, cause=self.ctx.cause
        )
        return {"image": made}


@node(
    "image.levels",
    label="Levels",
    category="Image",
    cache=False,
    icon="lucide:chart-column",
    search=("histogram", "mean", "average", "brightness", "statistics", "picture", "photo"),
)
class Levels(Node):
    """Measure an image: one channel's Mean, Standard Deviation, Minimum
    and Maximum over every pixel, in linear light (a picture's sRGB made linear), so 0.18 is
    middle grey. Combined and Luminance are both its Rec.709 luminance."""

    image = _image()
    channel = Input(
        "enum",
        options=LEVELS_CHANNELS,
        default="combined",
        description="The channel measured: combined, red, green, blue or luminance",
    )
    mean = Output(float, description="The channel's average")
    std_dev = Output(float, name="Std Dev", description="How far it's spread from the mean")
    minimum = Output(float)
    maximum = Output(float)

    async def run(self, image: str, channel: str) -> dict:
        return await self.ctx.ops.image_levels(image, channel, cause=self.ctx.cause)
