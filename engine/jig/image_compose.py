"""Images put together by Mix Image, Alpha Over and Set Alpha
(docs/graph/images/editing.md#compositing), with Blender's compositor's formulas, in NumPy.

They work in linear light, as the colour nodes do (`image_colour`). The first image (Mix's A,
Alpha Over's Background, Set Alpha's Image) is the canvas: the result has its size, and the other
images are placed on it as Blender's compositor places them, their centres together, unscaled,
clear where they don't reach (`placed`). A Mask is an image whose colour, averaged and
premultiplied by its alpha, scales the Factor (or Set Alpha's Alpha) pixel by pixel, as an image
linked to Blender's Factor does.

What's made is an EXR if any image given is one, the others' values made linear and
premultiplied as an EXR's are (`as_exr`), else a picture of the canvas's channels, gaining colour
where it was grey and the other image isn't. Mix and Set Alpha change a picture's colour
straight, as the colour nodes do, and an EXR's premultiplied, as stored; Alpha Over composites
premultiplied, as compositing is done."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

import numpy as np

from . import exr
from .image_colour import Colour, as_rgb, colour_names, from_hsv, hsv, number
from .image_edits import Planes, Unworkable, linear, with_alpha

BLENDS = [
    ("mix", "Mix"),
    ("darken", "Darken"),
    ("multiply", "Multiply"),
    ("burn", "Colour Burn"),
    ("lighten", "Lighten"),
    ("screen", "Screen"),
    ("dodge", "Colour Dodge"),
    ("add", "Add"),
    ("overlay", "Overlay"),
    ("soft_light", "Soft Light"),
    ("linear_light", "Linear Light"),
    ("difference", "Difference"),
    ("exclusion", "Exclusion"),
    ("subtract", "Subtract"),
    ("divide", "Divide"),
    ("hue", "Hue"),
    ("saturation", "Saturation"),
    ("colour", "Colour"),
    ("value", "Value"),
]
ALPHA_MODES = [("apply_mask", "Apply Mask"), ("replace_alpha", "Replace Alpha")]

Plane = np.ndarray | np.float32


def one_of(name: str, value: str, known: list[tuple[str, str]]) -> None:
    ids = [k for k, _ in known]
    if value not in ids:
        raise Unworkable(
            "{name} is one of {known}, not {value}",
            name=name,
            known=", ".join(ids),
            value=repr(value),
        )


def _fraction(name: str, value: float) -> float:
    return min(max(number(name, value), 0.0), 1.0)


def placed(plane: np.ndarray, size: tuple[int, int]) -> np.ndarray:
    """A plane on a canvas of `size` (width, height), their centres together, as Blender's
    compositor places an input on the domain of the node's first: unscaled, cut where it's larger,
    0 where it doesn't reach. An odd difference is taken from the right and the top, so its
    bottom-left stays on a whole pixel, as Blender counts from there."""
    width, height = size
    h, w = plane.shape
    if (w, h) == (width, height):
        return plane
    out = np.zeros((height, width), plane.dtype)
    left, bottom = (width - w) // 2, (height - h) // 2
    top = height - h - bottom  # rows count from the top
    xs, xd = max(-left, 0), max(left, 0)
    ys, yd = max(-top, 0), max(top, 0)
    cw, ch = min(w - xs, width - xd), min(h - ys, height - yd)
    if cw > 0 and ch > 0:
        out[yd : yd + ch, xd : xd + cw] = plane[ys : ys + ch, xs : xs + cw]
    return out


def values(image: Planes, size: tuple[int, int], premultiplied: bool) -> tuple[Colour, np.ndarray]:
    """An image's colour planes (three, or one for grey) and alpha (1 where it has none) in linear
    light as float32, placed on a canvas of `size`: a picture's premultiplied or straight, an
    EXR's as stored."""
    floats, _ = linear(image, premultiply=premultiplied)
    by = dict(zip(image.names, floats, strict=True))
    colour = [placed(by[n], size) for n in colour_names(image)]
    alpha = by.get("A")
    if alpha is None:
        alpha = np.ones_like(floats[0])
    return colour, placed(alpha, size)


def mask(image: Planes | None, size: tuple[int, int]) -> Plane:
    """A Mask's value per pixel, as Blender makes a colour a number: its colour's average,
    premultiplied, so where it's clear it's 0; 1 everywhere when there's none."""
    if image is None:
        return np.float32(1)
    colour, _ = values(image, size, premultiplied=True)
    return colour[0] if len(colour) == 1 else (colour[0] + colour[1] + colour[2]) / np.float32(3)


def as_exr(image: Planes) -> Planes:
    """A picture as an EXR's half floats: its colour made linear and premultiplied by its alpha,
    as an EXR's is stored; an EXR as it is."""
    if image.exr:
        return image
    floats, _ = linear(image, premultiply=True)
    by = dict(zip(image.names, floats, strict=True))
    names = exr.ordered(image.names)
    return Planes([by[n].astype(np.float16) for n in names], names, True)


def _canvas(first: Planes, other: Planes) -> Planes:
    """The first image ready to take the other: an EXR if either is, coloured if the other is."""
    if other.exr:
        first = as_exr(first)
    return as_rgb(first) if len(colour_names(other)) == 3 else first


def _rebuilt(image: Planes, floats: list[np.ndarray], back: Callable) -> Planes:
    shape = floats[0].shape
    full = [np.broadcast_to(np.asarray(p, np.float32), shape) for p in floats]
    return replace(image, planes=[np.ascontiguousarray(p) for p in back(full)])


def _clipped_divide(top: np.ndarray, bottom: np.ndarray, fill: float) -> np.ndarray:
    return np.divide(top, bottom, out=np.full_like(top, fill), where=bottom != 0)


def _burn(a: np.ndarray, b: np.ndarray, f: Plane) -> np.ndarray:
    tmp = 1 - f + f * b
    out = np.clip(1 - _clipped_divide(1 - a, tmp, 0), 0, 1)
    return np.where(tmp <= 0, np.float32(0), out)


def _dodge(a: np.ndarray, b: np.ndarray, f: Plane) -> np.ndarray:
    tmp = 1 - f * b
    out = np.where(tmp <= 0, np.float32(1), np.minimum(_clipped_divide(a, tmp, 1), 1))
    return np.where(a != 0, out, a)


def _overlay(a: np.ndarray, b: np.ndarray, f: Plane) -> np.ndarray:
    return np.where(a < 0.5, a * (1 - f + 2 * f * b), 1 - (1 - f + 2 * f * (1 - b)) * (1 - a))


# Blender's ramp_blend, each channel on its own: A, B and the factor.
_CHANNELWISE: dict[str, Callable[[np.ndarray, np.ndarray, Plane], np.ndarray]] = {
    "mix": lambda a, b, f: a + (b - a) * f,
    "darken": lambda a, b, f: a + (np.minimum(a, b) - a) * f,
    "multiply": lambda a, b, f: a * (1 - f + f * b),
    "burn": _burn,
    "lighten": lambda a, b, f: np.maximum(a, b * f),
    "screen": lambda a, b, f: 1 - (1 - f + f * (1 - b)) * (1 - a),
    "dodge": _dodge,
    "add": lambda a, b, f: a + f * b,
    "overlay": _overlay,
    "soft_light": lambda a, b, f: (1 - f) * a + f * ((1 - a) * b * a + a * (1 - (1 - b) * (1 - a))),
    "linear_light": lambda a, b, f: a + f * (2 * b - 1),
    "difference": lambda a, b, f: a + (np.abs(a - b) - a) * f,
    "exclusion": lambda a, b, f: np.maximum(a + (b - 2 * a * b) * f, 0),
    "subtract": lambda a, b, f: a - f * b,
    "divide": lambda a, b, f: np.where(b != 0, a + (_clipped_divide(a, b, 0) - a) * f, a),
}


def _value_and_saturation(c: Colour) -> tuple[np.ndarray, np.ndarray]:
    """HSV's value and saturation, without the hue, which costs the most."""
    high = np.maximum(np.maximum(c[0], c[1]), c[2])
    chroma = high - np.minimum(np.minimum(c[0], c[1]), c[2])
    return high, np.divide(chroma, high, out=np.zeros_like(chroma), where=high > 0)


def _by_hsv(blend: str, a: Colour, b: Colour, f: Plane) -> Colour:
    """Blender's Hue, Saturation, Colour and Value, through each colour's HSV: one image's whole,
    the other's value and saturation alone."""
    if blend in ("value", "saturation"):
        ha, sa, va = hsv(*a)
        ha = (ha / np.float32(6)) % 1
        vb, sb = _value_and_saturation(b)
        if blend == "value":
            return from_hsv(ha, sa, va + (vb - va) * f)
        made = from_hsv(ha, sa + (sb - sa) * f, va)
        return [np.where(sa != 0, m, p) for m, p in zip(made, a, strict=True)]
    hb, sb, _ = hsv(*b)
    hb = (hb / np.float32(6)) % 1
    va, sa = _value_and_saturation(a)
    target = from_hsv(hb, sa if blend == "hue" else sb, va)
    f = np.where(sb != 0, f, np.float32(0))  # a grey B has no hue to give
    return [p + (t - p) * f for t, p in zip(target, a, strict=True)]


def mix(
    a: Planes,
    b: Planes,
    blend: str = "mix",
    factor: float = 1.0,
    masked: Planes | None = None,
    use_alpha: bool = False,
    clamp: bool = False,
) -> Planes:
    """Blender's Mix: B blended onto A's colour by `blend`, by Factor (times the Mask, and B's
    alpha with `use_alpha`), clamped to 0 to 1 with `clamp`; A's alpha kept."""
    one_of("Blend", blend, BLENDS)
    factor = _fraction("Factor", factor)
    if factor == 0:
        return a
    a = _canvas(a, b)
    names = colour_names(a)
    floats, back = linear(a, premultiply=False)
    idx = [a.names.index(n) for n in names]
    before = [floats[i] for i in idx]
    colour, alpha = values(b, a.size, premultiplied=a.exr)
    if len(colour) < len(before):
        colour = colour * 3
    f = np.float32(factor) * mask(masked, a.size)
    if use_alpha:
        f = f * alpha
    if blend in _CHANNELWISE:
        after = [_CHANNELWISE[blend](p, q, f) for p, q in zip(before, colour, strict=True)]
    elif len(before) == 3:
        after = _by_hsv(blend, before, colour, f)
    else:  # a grey has no hue or saturation: only Value changes one
        after = [_CHANNELWISE["mix"](before[0], colour[0], f)] if blend == "value" else before
    if clamp:
        after = [np.clip(p, 0, 1) for p in after]
    for i, plane in zip(idx, after, strict=True):
        floats[i] = plane
    return _rebuilt(a, floats, back)


def alpha_over(
    background: Planes,
    foreground: Planes,
    factor: float = 1.0,
    masked: Planes | None = None,
    convert_premultiplied: bool = False,
    premultiplied: float = 0.0,
) -> Planes:
    """Blender's Alpha Over: the foreground over the background by its alpha, times Factor and
    the Mask. Its colour is taken as premultiplied; `convert_premultiplied` takes it as straight,
    and `premultiplied` goes between the two, as Blender's Premultiplied does."""
    factor = _fraction("Factor", factor)
    x = 1.0 if convert_premultiplied else _fraction("Premultiplied", premultiplied)
    if factor == 0:
        return background
    bg = _canvas(background, foreground)
    floats, back = linear(bg, premultiply=True)
    colour, alpha = values(foreground, bg.size, premultiplied=True)
    if len(colour) < len(colour_names(bg)):
        colour = colour * 3
    f = np.float32(factor) * mask(masked, bg.size)
    behind = 1 - f * alpha
    over = f * (1 - x + alpha * x) if x else f
    for i, n in enumerate(colour_names(bg)):
        j = bg.names.index(n)
        floats[j] = behind * floats[j] + over * colour[i]
    if "A" in bg.names:
        j = bg.names.index("A")
        floats[j] = behind * floats[j] + f * alpha
    return _rebuilt(bg, floats, back)


def set_alpha(
    image: Planes, alpha: float = 1.0, masked: Planes | None = None, mode: str = "apply_mask"
) -> Planes:
    """Blender's Set Alpha: Apply Mask multiplies the alpha by Alpha (times the Mask), Replace
    Alpha makes it that. An EXR's colour, premultiplied, is multiplied with it by Apply Mask, as
    Blender's is, and kept by Replace Alpha."""
    one_of("Mode", mode, ALPHA_MODES)
    alpha = _fraction("Alpha", alpha)
    if masked is None and mode == "apply_mask" and alpha == 1:
        return image
    if not image.exr and image.planes[0].dtype == np.uint16:  # PNG's 16-bit grey takes no alpha
        image = image.each(lambda p: np.round(p / 257).astype(np.uint8))
    image = with_alpha(image)
    m = np.float32(alpha) * mask(masked, image.size)
    floats, back = linear(image, premultiply=False)
    a = image.names.index("A")
    if mode == "replace_alpha":
        floats[a] = np.broadcast_to(m, floats[a].shape).astype(np.float32)
    else:
        shown = colour_names(image) if image.exr else []
        for i in [a, *(image.names.index(n) for n in shown)]:
            floats[i] = floats[i] * m
    return _rebuilt(image, floats, back)
