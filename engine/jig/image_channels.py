"""An image's channels taken apart by Separate Colour and put together by Combine Colour
(docs/graph/images/editing.md#compositing), in Blender's colour models: RGB, HSV, HSL, YCbCr and
YUV, with Blender's formulas, in linear light.

A channel is a grey image: an EXR's an EXR of its depth, as stored (premultiplied); a picture's
a sixteen-bit grey PNG, its colour straight, which Combine Colour gives back losslessly, but for
YUV's U and V, which go below 0, kept as float EXRs. Combine Colour's channels are each a grey or
a colour (averaged, as Blender makes a colour a number), placed on the first one given as
`image_compose.placed` places them; a channel not given is 0, and Alpha 1. It makes an EXR if any
channel is one, else an eight-bit picture, RGB, or RGBA when Alpha is given."""

from __future__ import annotations

import numpy as np

from .image_colour import Colour, colour_names, from_hsv, hsv
from .image_compose import one_of, values
from .image_edits import Planes, Unworkable, linear

MODES = [("rgb", "RGB"), ("hsv", "HSV"), ("hsl", "HSL"), ("ycc", "YCbCr"), ("yuv", "YUV")]
YCC_MODES = [("itu601", "ITU 601"), ("itu709", "ITU 709"), ("jpeg", "JPEG")]
CHANNELS = ("red", "green", "blue", "alpha")
# The colour channels' names in each mode but RGB's, as Blender's sockets are named.
NAMES = {
    "red": {"hsv": "Hue", "hsl": "Hue", "ycc": "Y", "yuv": "Y"},
    "green": {"hsv": "Saturation", "hsl": "Saturation", "ycc": "Cb", "yuv": "U"},
    "blue": {"hsv": "Value", "hsl": "Lightness", "ycc": "Cr", "yuv": "V"},
}

# blenlib's rgb_to_ycc and ycc_to_rgb, on 0 to 255: each row's weights of R, G and B (or of Y,
# Cb and Cr less their offsets), and the offsets.
_TO_YCC = {
    "itu601": ([[0.257, 0.504, 0.098], [-0.148, -0.291, 0.439], [0.439, -0.368, -0.071]], 16),
    "itu709": ([[0.183, 0.614, 0.062], [-0.101, -0.338, 0.439], [0.439, -0.399, -0.040]], 16),
    "jpeg": ([[0.299, 0.587, 0.114], [-0.16874, -0.33126, 0.5], [0.5, -0.41869, -0.08131]], 0),
}
_FROM_YCC = {
    "itu601": ([[1.164, 0, 1.596], [1.164, -0.392, -0.813], [1.164, 2.017, 0]], 16),
    "itu709": ([[1.164, 0, 1.793], [1.164, -0.213, -0.534], [1.164, 2.115, 0]], 16),
    "jpeg": ([[1, 0, 1.402], [1, -0.34414, -0.71414], [1, 1.772, 0]], 0),
}
# blenlib's rgb_to_yuv and yuv_to_rgb, BT.709's, as Blender's compositor uses.
_TO_YUV = [[0.2126, 0.7152, 0.0722], [-0.09991, -0.33609, 0.436], [0.615, -0.55861, -0.05639]]
_FROM_YUV = [[1, 0, 1.28033], [1, -0.21482, -0.38059], [1, 2.12798, 0]]


def _times(m: list[list[float]], c: Colour) -> Colour:
    zero = np.zeros_like(c[0])
    return [sum((np.float32(w) * p for w, p in zip(row, c, strict=True)), zero) for row in m]


def _hsl(r: np.ndarray, g: np.ndarray, b: np.ndarray) -> Colour:
    """blenlib's rgb_to_hsl."""
    high = np.maximum(np.maximum(r, g), b)
    low = np.minimum(np.minimum(r, g), b)
    d = high - low
    light = np.minimum((high + low) / 2, 1)
    total = np.where(light > 0.5, 2 - high - low, high + low)
    s = np.divide(d, total, out=np.zeros_like(d), where=(d != 0) & (total != 0))
    h, _, _ = hsv(r, g, b)
    return [(h / np.float32(6)) % 1, s, light]


def _from_hsl(h: np.ndarray, s: np.ndarray, light: np.ndarray) -> Colour:
    """blenlib's hsl_to_rgb."""
    chroma = (1 - np.abs(2 * light - 1)) * s
    h6 = h * np.float32(6)
    made = []
    for centre, sign in ((3, 1), (2, -1), (4, -1)):
        n = np.abs(h6 - np.float32(centre))
        n = np.clip(n - 1 if sign > 0 else 2 - n, 0, 1)
        made.append((n - np.float32(0.5)) * chroma + light)
    return made


def _to_mode(c: Colour, mode: str, ycc: str) -> Colour:
    if mode == "hsv":
        h, s, v = hsv(*c)
        return [(h / np.float32(6)) % 1, s, v]
    if mode == "hsl":
        return _hsl(*c)
    if mode == "ycc":
        m, offset = _TO_YCC[ycc]
        y, cb, cr = _times(m, [p * np.float32(255) for p in c])
        return [(y + offset) / np.float32(255), (cb + 128) / np.float32(255), (cr + 128) / 255]
    if mode == "yuv":
        return _times(_TO_YUV, c)
    return c


def _from_mode(c: Colour, mode: str, ycc: str) -> Colour:
    if mode == "hsv":
        return from_hsv(*c)
    if mode == "hsl":
        return _from_hsl(*c)
    if mode == "ycc":
        m, offset = _FROM_YCC[ycc]
        y, cb, cr = (p * np.float32(255) for p in c)
        made = _times(m, [y - offset, cb - 128, cr - 128])
        return [p / np.float32(255) for p in made]
    if mode == "yuv":
        return _times(_FROM_YUV, c)
    return c


def _check(mode: str, ycc: str) -> None:
    one_of("Mode", mode, MODES)
    one_of("YCbCr Mode", ycc, YCC_MODES)


def _grey(image: Planes, plane: np.ndarray, signed: bool) -> Planes:
    """A channel as a grey image: an EXR's of the image's depth, a picture's a sixteen-bit PNG,
    or a float EXR when it goes below 0."""
    if image.exr:
        return Planes([plane.astype(image.planes[0].dtype)], ["Y"], True)
    if signed:
        return Planes([plane.astype(np.float32)], ["Y"], True)
    deep = Planes([np.zeros(plane.shape, np.uint16)], ["Y"], False)
    _, back = linear(deep, premultiply=False)
    return Planes(back([plane.astype(np.float32)]), ["Y"], False)


def _bytes_apart(image: Planes) -> dict[str, Planes]:
    """An eight-bit picture's RGB channels as sixteen-bit greys by table, as `_grey` makes them,
    since its colour is sRGB's already and its alpha needs only 256 values made so."""
    by = dict(zip(image.names, image.planes, strict=True))
    colour = [by[n] for n in colour_names(image)]
    alpha = by.get("A")
    made = [Planes([p.astype(np.uint16) * np.uint16(257)], ["Y"], False) for p in (colour * 3)[:3]]
    a = np.full(colour[0].shape, 65535, np.uint16) if alpha is None else _alpha_table()[alpha]
    return dict(zip(CHANNELS, [*made, Planes([a], ["Y"], False)], strict=True))


def _alpha_table() -> np.ndarray:
    """Each eight-bit alpha as a sixteen-bit grey holding it in linear light."""
    deep = Planes([np.zeros((1, 256), np.uint16)], ["Y"], False)
    _, back = linear(deep, premultiply=False)
    return back([np.arange(256, dtype=np.float32).reshape(1, 256) / np.float32(255)])[0][0]


def separate(image: Planes, mode: str = "rgb", ycc: str = "itu709") -> dict[str, Planes]:
    """Blender's Separate Colour: Red, Green, Blue (or the mode's channels) and Alpha, each a
    grey image (`_grey`)."""
    _check(mode, ycc)
    if mode == "rgb" and not image.exr and image.planes[0].dtype == np.uint8:
        return _bytes_apart(image)
    colour, alpha = values(image, image.size, premultiplied=False)
    if len(colour) == 1:
        colour = colour * 3
    made = _to_mode(colour, mode, ycc)
    signed = mode == "yuv"
    return {
        "red": _grey(image, made[0], False),
        "green": _grey(image, made[1], signed),
        "blue": _grey(image, made[2], signed),
        "alpha": _grey(image, alpha, False),
    }


def combine(channels: dict[str, Planes | None], mode: str = "rgb", ycc: str = "itu709") -> Planes:
    """Blender's Combine Colour: an image of the four channels given in `channels` (by
    `CHANNELS`' names), each one's colour averaged, in the mode's colour model."""
    _check(mode, ycc)
    given = [c for c in (channels.get(k) for k in CHANNELS) if c is not None]
    if not given:
        raise Unworkable("Combine Colour needs at least one channel")
    size = given[0].size
    is_exr = any(c.exr for c in given)
    planes = []
    for k in CHANNELS:
        image = channels.get(k)
        if image is None:
            planes.append(np.full((size[1], size[0]), 1 if k == "alpha" else 0, np.float32))
            continue
        colour, _ = values(image, size, premultiplied=False)
        planes.append(colour[0] if len(colour) == 1 else sum(colour) / np.float32(3))
    rgb = [np.asarray(p, np.float32) for p in _from_mode(planes[:3], mode, ycc)]
    alpha = channels.get("alpha") is not None
    names = ["R", "G", "B", "A"] if alpha else ["R", "G", "B"]
    made = [*rgb, planes[3]] if alpha else rgb
    if is_exr:
        half = all(c.planes[0].dtype == np.float16 for c in given if c.exr)
        kind = np.float16 if half else np.float32
        return Planes([p.astype(kind) for p in made], names, True)
    blank = Planes([np.zeros((size[1], size[0]), np.uint8) for _ in names], names, False)
    _, back = linear(blank, premultiply=False)
    return Planes(back(made), names, False)
