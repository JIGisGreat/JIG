"""Images' colour changed by Brightness/Contrast, Hue/Saturation/Value, White Balance,
Exposure, Gamma, Invert and RGB Curves, and measured by Levels
(docs/graph/images/editing.md#colour), with Blender's compositor's formulas, in NumPy.

Each works on an image's colour in linear light, as Blender's compositor does: an EXR's R, G
and B (or Y) as stored, premultiplied, as Blender's nodes take them; a picture's sRGB made
linear, straight rather than premultiplied, so a half-clear edge changes as the opaque does, and
made back after, clipped to what it holds. Alpha and any other channels are kept. A grey stays
grey but for White Balance, and RGB Curves whose channels differ, which make it RGB (a
sixteen-bit grey eight-bit RGB, as Pillow writes no deeper RGB). What's made is written as
`image_edits` writes it."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import replace

import numpy as np

from . import curves, exr
from .image_edits import Planes, Unworkable, linear, with_alpha
from .srgb import to_linear
from .types import colour_channels

LEVELS_CHANNELS = [
    ("combined", "Combined"),
    ("red", "Red"),
    ("green", "Green"),
    ("blue", "Blue"),
    ("luminance", "Luminance"),
]
_BT709 = (0.2126, 0.7152, 0.0722)
# Linear Rec.709 to CIE XYZ, D65, as JIG's linear light is Rec.709's, as Blender's is by default.
_TO_XYZ = np.array(
    [
        [0.4124564, 0.3575761, 0.1804375],
        [0.2126729, 0.7151522, 0.0721750],
        [0.0193339, 0.1191920, 0.9503041],
    ]
)
_BRADFORD = np.array(
    [[0.8951, 0.2664, -0.1614], [-0.7502, 1.7135, 0.0367], [0.0389, -0.0685, 1.0296]]
)
# Blender's Planckian locus (blenlib's math_color.cc): mired, its u and v, and its isotherm's slope.
_LOCUS = np.array(
    [
        (0, 0.18006, 0.26352, -0.24341), (10, 0.18066, 0.26589, -0.25479),
        (20, 0.18133, 0.26846, -0.26876), (30, 0.18208, 0.27119, -0.28539),
        (40, 0.18293, 0.27407, -0.30470), (50, 0.18388, 0.27709, -0.32675),
        (60, 0.18494, 0.28021, -0.35156), (70, 0.18611, 0.28342, -0.37915),
        (80, 0.18740, 0.28668, -0.40955), (90, 0.18880, 0.28997, -0.44278),
        (100, 0.19032, 0.29326, -0.47888), (125, 0.19462, 0.30141, -0.58204),
        (150, 0.19962, 0.30921, -0.70471), (175, 0.20525, 0.31647, -0.84901),
        (200, 0.21142, 0.32312, -1.0182), (225, 0.21807, 0.32909, -1.2168),
        (250, 0.22511, 0.33439, -1.4512), (275, 0.23247, 0.33904, -1.7298),
        (300, 0.24010, 0.34308, -2.0637), (325, 0.24792, 0.34655, -2.4681),
        (350, 0.25591, 0.34951, -2.9641), (375, 0.26400, 0.35200, -3.5814),
        (400, 0.27218, 0.35407, -4.3633), (425, 0.28039, 0.35577, -5.3762),
        (450, 0.28863, 0.35714, -6.7262), (475, 0.29685, 0.35823, -8.5955),
        (500, 0.30505, 0.35907, -11.324), (525, 0.31320, 0.35968, -15.628),
        (550, 0.32129, 0.36011, -23.325), (575, 0.32931, 0.36038, -40.770),
        (600, 0.33724, 0.36051, -116.45),
    ]
)  # fmt: skip
NEUTRAL = (6500.0, 10.0)  # Blender's White Point default, its own D65

Colour = list[np.ndarray]


def number(name: str, value: float) -> float:
    if not math.isfinite(value):
        raise Unworkable("{name} is a number, not {value}", name=name, value=value)
    return value


def colour_names(image: Planes) -> list[str]:
    if all(n in image.names for n in "RGB"):
        return ["R", "G", "B"]
    if "Y" in image.names:
        return ["Y"]
    raise Unworkable("The image has no colour channels: R, G and B, or Y")


def _changed(image: Planes, change: Callable[[Colour], Colour], factor: float = 1.0) -> Planes:
    """The image with its colour planes, in linear light, changed and mixed in by `factor`."""
    factor = min(max(number("Factor", factor), 0.0), 1.0)
    if factor == 0:
        return image
    idx = [image.names.index(n) for n in colour_names(image)]
    floats, back = linear(image, premultiply=False)
    before = [floats[i] for i in idx]
    after = change(before)
    if factor < 1:
        after = [b + (a - b) * np.float32(factor) for b, a in zip(before, after, strict=True)]
    for i, plane in zip(idx, after, strict=True):
        floats[i] = plane.astype(np.float32, copy=False)
    return replace(image, planes=[np.ascontiguousarray(p) for p in back(floats)])


def bright_contrast(image: Planes, brightness: float, contrast: float) -> Planes:
    """Blender's Brightness/Contrast, each from -100 to 100: colour times a multiplier, plus an
    offset."""
    bright = number("Brightness", brightness) / 100
    delta = number("Contrast", contrast) / 200
    if brightness == 0 and contrast == 0:
        return image
    if contrast > 0:
        mul = 1 / max(1 - delta * 2, np.finfo(np.float32).eps)
        offset = mul * (bright - delta)
    else:
        mul = max(1 + delta * 2, 0.0)
        offset = mul * bright - delta
    m, o = np.float32(mul), np.float32(offset)
    return _changed(image, lambda c: [p * m + o for p in c])


def hsv(r: np.ndarray, g: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, ...]:
    """Hue (from 0 to 6 less 1), saturation and value, each a new plane, in as few passes as
    NumPy allows, as a photo's are 24 million pixels."""
    high = np.maximum(np.maximum(r, g), b)
    chroma = high - np.minimum(np.minimum(r, g), b)
    over = np.divide(np.float32(1), chroma, out=np.zeros_like(chroma), where=chroma > 0)
    h = np.where(high == r, g - b, np.where(high == g, b - r + 2 * chroma, r - g + 4 * chroma))
    h *= over
    s = np.divide(chroma, high, out=np.zeros_like(chroma), where=high > 0)
    return h, s, high


def from_hsv(h: np.ndarray, s: np.ndarray, v: np.ndarray) -> Colour:
    """Blender's hsv_to_rgb, `h` from 0 to 1."""
    h6 = h * np.float32(6)
    sv = s * v
    made = []
    for centre, sign in ((3, 1), (2, -1), (4, -1)):
        n = np.abs(h6 - np.float32(centre))
        n = n - np.float32(1) if sign > 0 else np.float32(2) - n
        np.clip(n, 0, 1, out=n)
        n -= np.float32(1)
        n *= sv
        n += v
        made.append(n)
    return made


def hue_saturation_value(
    image: Planes, hue: float, saturation: float, value: float, factor: float = 1.0
) -> Planes:
    """Blender's Hue/Saturation/Value: Hue turns the hue (0.5 is none, 0 and 1 a half turn),
    Saturation and Value multiply, the colour kept at 0 or more."""
    for name, v in (("Hue", hue), ("Saturation", saturation), ("Value", value)):
        number(name, v)
    if hue == 0.5 and saturation == 1 and value == 1:
        return image

    def change(c: Colour) -> Colour:
        if len(c) == 1:  # grey has no hue or saturation
            return [np.maximum(c[0] * np.float32(value), 0)]
        h, s, v = hsv(*c)
        h = (h / np.float32(6) + np.float32(hue + 0.5)) % np.float32(1)
        s *= np.float32(saturation)
        v *= np.float32(value)
        return [np.maximum(p, 0, out=p) for p in from_hsv(h, s, v)]

    return _changed(image, change, factor)


def _white(temperature: float, tint: float) -> np.ndarray:
    """Blender's whitepoint_from_temp_tint: the XYZ (Y 1) of a white on the Planckian locus at
    `temperature` kelvin, moved off it by `tint` (3000 is 1 in uv)."""
    mired = min(max(1e6 / temperature, 0.0), 600.0)
    i = max(1, int(np.searchsorted(_LOCUS[:, 0], mired, side="left")))
    low, high = _LOCUS[i - 1], _LOCUS[i]
    f = (mired - low[0]) / (high[0] - low[0])
    uv = low[1:3] + (high[1:3] - low[1:3]) * f
    iso0 = np.array([1.0, low[3]]) / math.hypot(1.0, low[3])
    iso1 = np.array([1.0, high[3]]) / math.hypot(1.0, high[3])
    iso = iso0 + (iso1 - iso0) * f
    uv = uv - iso / np.linalg.norm(iso) * tint / 3000
    d = 2 * uv[0] - 8 * uv[1] + 4
    x, y = 3 * uv[0] / d, 2 * uv[1] / d
    return np.array([x / y, 1.0, (1 - x - y) / y])


def white_matrix(temperature: float, tint: float) -> np.ndarray:
    """Linear Rec.709 adapted, by Bradford's as Blender's, from the white of `temperature` and
    `tint` to Blender's neutral (6500 K, tint 10)."""
    source = _BRADFORD @ _white(temperature, tint)
    target = _BRADFORD @ _white(*NEUTRAL)
    adapt = np.linalg.inv(_BRADFORD) @ np.diag(target / source) @ _BRADFORD
    return np.linalg.inv(_TO_XYZ) @ adapt @ _TO_XYZ


def as_rgb(image: Planes) -> Planes:
    """A grey made R, G and B, a sixteen-bit one's in eight bits."""
    if colour_names(image) != ["Y"]:
        return image
    by = dict(zip(image.names, image.planes, strict=True))
    y = by.pop("Y")
    if not image.exr and y.dtype == np.uint16:
        y = np.round(y / 257).astype(np.uint8)
    by = {"R": y, "G": y.copy(), "B": y.copy(), **by}
    names = exr.ordered(list(by)) if image.exr else list(by)
    return Planes([by[n] for n in names], names, image.exr)


def white_balance(image: Planes, temperature: float, tint: float, factor: float = 1.0) -> Planes:
    """Blender's Color Balance by White Point, its output Blender's neutral: Temperature (in
    kelvin, 1,800 or more) and Tint are the white the image was lit by, made neutral."""
    if number("Temperature", temperature) < 1000:
        raise Unworkable("Temperature is 1000 kelvin or more, not {value}", value=temperature)
    if (temperature, number("Tint", tint)) == NEUTRAL:
        return image
    m = white_matrix(temperature, tint).astype(np.float32)
    return _changed(
        as_rgb(image),
        lambda c: [m[i, 0] * c[0] + m[i, 1] * c[1] + m[i, 2] * c[2] for i in range(3)],
        factor,
    )


def exposure(image: Planes, stops: float) -> Planes:
    """Blender's Exposure: colour times 2 to the power of `stops`."""
    if number("Exposure", stops) == 0:
        return image
    times = np.float32(2.0**stops)
    return _changed(image, lambda c: [p * times for p in c])


def gamma(image: Planes, power: float) -> Planes:
    """Blender's Gamma: colour above 0 raised to `power` (more than 1 darkens), the rest kept."""
    if number("Gamma", power) <= 0:
        raise Unworkable("Gamma is more than 0, not {value}", value=power)
    if power == 1:
        return image
    g = np.float32(power)
    return _changed(image, lambda c: [np.where(p > 0, np.maximum(p, 0) ** g, p) for p in c])


def invert(image: Planes, colour: bool = True, alpha: bool = False, factor: float = 1.0) -> Planes:
    """Blender's Invert: colour made 1 minus itself, and alpha with `alpha`, mixed in by
    `factor`."""
    factor = min(max(number("Factor", factor), 0.0), 1.0)
    if alpha and factor > 0:
        image = with_alpha(image)
        if "A" in image.names:
            i = image.names.index("A")
            floats, back = linear(image, premultiply=False)
            floats[i] = floats[i] + (1 - 2 * floats[i]) * np.float32(factor)
            image = replace(image, planes=[np.ascontiguousarray(p) for p in back(floats)])
    if not colour:
        return image
    return _changed(image, lambda c: [1 - p for p in c], factor)


def _level(name: str, value: str) -> np.ndarray:
    """A Black or White Level's red, green and blue in linear light, as Blender's colours are."""
    channels = colour_channels(value)
    if channels is None:
        raise Unworkable("{name} is a colour, not {value}", name=name, value=repr(value))
    return to_linear(np.array(channels[:3], np.float32) / 255).astype(np.float64)


def _film_like(c: Colour, combined: curves.Table) -> Colour:
    """Blender's Film-like tone: the combined curve on each pixel's highest and lowest channels,
    the middle one kept where it was between them."""
    r, g, b = c
    lo, hi = np.minimum(np.minimum(r, g), b), np.maximum(np.maximum(r, g), b)
    mid = np.maximum(np.minimum(r, g), np.minimum(b, np.maximum(r, g)))
    new_lo, new_hi = combined.evaluate(lo), combined.evaluate(hi)
    spread = hi - lo
    ratio = np.divide(new_hi - new_lo, spread, out=np.zeros_like(new_lo), where=spread > 0)
    new_mid = new_lo + (mid - lo) * ratio
    return [np.where(p == hi, new_hi, np.where(p == lo, new_lo, new_mid)) for p in c]


def rgb_curves(
    image: Planes,
    curve: object,
    factor: float = 1.0,
    black: str = "#000000",
    white: str = "#ffffff",
) -> Planes:
    """Blender's RGB Curves: each channel made (c - Black Level) / (White Level - Black Level),
    then put through its own curve and the combined curve (C) after it; with Film-like tone, the
    combined curve alone (`_film_like`)."""
    mapping = curves.normalize(curve, "rgb")
    low, high = _level("Black Level", black), _level("White Level", white)
    film = mapping["tone"] == "film_like"
    used = "c" if film else "crgb"
    plain = all(mapping["curves"][k] == curves.line() for k in used)
    if plain and not low.any() and (high == 1).all():
        return image
    same = film or all(mapping["curves"][k] == mapping["curves"]["r"] for k in "gb")
    if not (same and np.ptp(low) == 0 and np.ptp(high) == 0):
        image = as_rgb(image)
    scale = 1 / np.maximum(high - low, 1e-5)
    t = curves.tables(mapping)
    channel = {k: t["c"] if film else curves.premultiplied(t[k], t["c"]) for k in "rgb"}

    def change(c: Colour) -> Colour:
        balanced = [(p - low[i]) * scale[i] for i, p in enumerate(c)]
        if film and len(c) == 3:
            made = _film_like(balanced, t["c"])
        else:
            made = [channel[k].evaluate(p) for k, p in zip("rgb", balanced, strict=False)]
        return [p.astype(np.float32) for p in made]

    return _changed(image, change, factor)


def levels(image: Planes, channel: str = "combined") -> dict[str, float]:
    """Blender's Levels: the Mean, Standard Deviation, Minimum and Maximum of one channel over
    every pixel, in linear light. Combined and Luminance are both Rec.709's luminance, as
    Blender's default configuration has them."""
    known = [c for c, _ in LEVELS_CHANNELS]
    if channel not in known:
        raise Unworkable(
            "Channel is one of {known}, not {value}", known=", ".join(known), value=repr(channel)
        )
    names = colour_names(image)
    floats, _ = linear(image, premultiply=False)
    c = [floats[image.names.index(n)] for n in names]
    if len(c) == 1:
        values = c[0]
    elif channel in ("red", "green", "blue"):
        values = c[["red", "green", "blue"].index(channel)]
    else:
        values = sum(p * np.float32(w) for p, w in zip(c, _BT709, strict=True))
    values = np.asarray(values)
    return {
        "mean": float(values.mean(dtype=np.float64)),
        "std_dev": float(values.std(dtype=np.float64)),
        "minimum": float(values.min()),
        "maximum": float(values.max()),
    }
