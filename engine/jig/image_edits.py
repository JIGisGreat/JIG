"""Images changed by Crop, Rotate, Flip and Scale (docs/graph/images/editing.md#transforms), as
Blender's compositor changes them, in NumPy.

An image is read as its channels' planes (`Planes`): an EXR's as stored, half or float, its
colour premultiplied by its alpha; any other picture's as Pillow gives them, turned as its EXIF
says, in eight bits a channel, or sixteen for a grey that has them. Moving pixels (a crop, a flip,
a quarter turn) moves them as they are. Filtering them (any other angle, a scale) is done in
floating point: a picture's sRGB made linear and its colour premultiplied first, as Blender's
compositor works, and made back after, so a scaled edge doesn't darken. What's made is written
as it came, losing nothing: an EXR as an EXR of its channels and depth, any other picture as a
PNG of its channels and depth. Save Image's EXR is written here too (`as_exr_file`).

Coordinates are Blender's: X from the left and Y from the bottom, and a positive angle turns
clockwise. Where a rotation or Alpha Crop leaves nothing, the image is transparent, gaining an
alpha channel if it had none; a sixteen-bit grey, which a PNG can't give alpha to here, is black
there instead."""

from __future__ import annotations

import io
import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageOps

from . import exr, images
from .messages import Said
from .srgb import to_linear, to_srgb

FLIP_AXES = [("x", "X"), ("y", "Y"), ("xy", "X & Y")]
INTERPOLATIONS = [("nearest", "Nearest"), ("bilinear", "Bilinear"), ("bicubic", "Bicubic")]
SPACES = [("relative", "Relative"), ("absolute", "Absolute")]
_FILTERS = {
    "nearest": Image.Resampling.NEAREST,
    "bilinear": Image.Resampling.BILINEAR,
    "bicubic": Image.Resampling.BICUBIC,
}
_COLOUR = {"R", "G", "B", "Y"}
_MODES = {"Y": "L", "YA": "LA", "RGB": "RGB", "RGBA": "RGBA"}


class Unworkable(Said, ValueError):
    pass


@dataclass(frozen=True)
class Planes:
    """An image's channels, each (height, width), by their names (R, G, B, A, Y, or an EXR
    layer's own), and whether it's an EXR, else a picture of 8 or 16 bits."""

    planes: list[np.ndarray]
    names: list[str]
    exr: bool

    @property
    def size(self) -> tuple[int, int]:
        height, width = self.planes[0].shape
        return width, height

    def each(self, change: Callable[[np.ndarray], np.ndarray]) -> Planes:
        return replace(self, planes=[np.ascontiguousarray(change(p)) for p in self.planes])


def read(path: Path) -> Planes:
    """An image's planes, an EXR's as stored and a picture's as shown (turned as its EXIF says),
    a palette's made RGB or RGBA, and a float TIFF's kept as float, an EXR's grey."""
    if exr.is_exr(path):
        layer = exr.chosen(exr.layers(path, path.name), "")
        return Planes(list(layer.planes), list(layer.channels), True)
    with images.opened(path, path.name) as source:
        picture = ImageOps.exif_transpose(source)
        mode = picture.mode
        if mode == "F":
            return Planes([np.asarray(picture, np.float32)], ["Y"], True)
        if mode.startswith("I"):
            values = np.asarray(picture).astype(np.int64)
            return Planes([np.clip(values, 0, 65535).astype(np.uint16)], ["Y"], False)
        if mode in ("1", "L"):
            names = "Y"
        elif mode in ("LA", "La"):
            names = "YA"
        elif mode in ("RGBA", "RGBa") or (mode in ("P", "PA") and images.transparent(picture)):
            names = "RGBA"
        else:
            names = "RGB"
        values = np.asarray(picture.convert(_MODES[names]))
    planes = [values] if values.ndim == 2 else [values[..., i] for i in range(values.shape[2])]
    return Planes(planes, list(names), False)


def pixels(path: Path) -> tuple[int, int, bytes]:
    """A float image's values as the Image Viewer reads them (`exr.pixels`): an EXR's first
    layer, or a float TIFF's grey spread to colour, opaque. Any other picture is refused."""
    if exr.is_exr(path):
        return exr.pixels(path)
    image = read(path)
    if not image.exr:
        raise Unworkable("{name} isn't of floats", name=path.name)
    grey = image.planes[0]
    height, width = grey.shape
    out = np.ones((height, width, 4), "<f2")
    out[..., :3] = grey[..., None]
    return width, height, out.tobytes()


def write(image: Planes, level: int = 1, header: Mapping[str, Any] | None = None) -> bytes:
    """An EXR as one of its channels and depths (`exr.kept`), with `header`'s attributes (a
    model's mark), any other picture as a PNG of its channels, compressed at `level` (1, the
    least, as a step's image is passed on)."""
    if image.exr:
        return exr.kept(exr.Layer("", image.names, image.planes), header)
    planes = image.planes
    stacked = planes[0] if len(planes) == 1 else np.dstack(planes)
    out = io.BytesIO()
    Image.fromarray(np.ascontiguousarray(stacked)).save(out, "PNG", compress_level=level)
    return out.getvalue()


def as_exr_file(
    path: Path,
    depth: str = "half",
    compression: str = "zip",
    header: Mapping[str, Any] | None = None,
) -> bytes:
    """An image as Save Image writes an EXR (`exr.written`): an EXR's channels as they are, a
    picture's colour made linear and premultiplied by its alpha, as an EXR's is stored; with
    `header`'s attributes (a model's mark) written in the same pass."""
    image = read(path)
    if image.exr:
        return exr.written(exr.Layer("", image.names, image.planes), depth, compression, header)
    floats, _ = linear(image, premultiply=True)
    by = dict(zip(image.names, floats, strict=True))
    names = exr.ordered(image.names)
    return exr.written(exr.Layer("", names, [by[n] for n in names]), depth, compression, header)


def _most(image: Planes) -> int:
    """The most pixels an image of its kind may have, as `images` keeps them."""
    return exr.limit() if image.exr else Image.MAX_IMAGE_PIXELS or 1 << 40


def _fits(image: Planes, width: int, height: int) -> None:
    if width * height > _most(image):
        raise Unworkable(
            "{width} × {height} is more pixels than JIG keeps", width=width, height=height
        )


def with_alpha(image: Planes) -> Planes:
    """The image with an alpha channel, opaque, if it had none (a 16-bit grey keeps none)."""
    if "A" in image.names or (not image.exr and image.planes[0].dtype == np.uint16):
        return image
    first = image.planes[0]
    opaque = np.full(first.shape, 1 if image.exr else 255, first.dtype)
    names = [*image.names, "A"]
    if image.exr:
        names = exr.ordered(names)
    planes = dict(zip([*image.names, "A"], [*image.planes, opaque], strict=True))
    return Planes([planes[n] for n in names], names, image.exr)


def flip(image: Planes, axis: str) -> Planes:
    """Mirrored: X left and right, Y top and bottom, XY both."""
    if axis not in ("x", "y", "xy"):
        raise Unworkable("Axis is x, y or xy, not {axis}", axis=repr(axis))
    axes = {"x": (1,), "y": (0,), "xy": (0, 1)}[axis]
    return image.each(lambda p: np.flip(p, axes))


def crop(image: Planes, x: int, y: int, width: int, height: int, alpha: bool = False) -> Planes:
    """The part of the image whose bottom-left corner is X, Y (from the bottom-left), Width by
    Height, 0 to the edge, and within the image. With `alpha` the size is kept, and the rest
    made transparent, as Blender's Alpha Crop."""
    w, h = image.size
    left, bottom = max(0, x), max(0, y)
    right = w if width <= 0 else min(w, x + width)
    top = h if height <= 0 else min(h, y + height)
    if right <= left or top <= bottom:
        raise Unworkable(
            "The crop is outside the image, which is {width} × {height}", width=w, height=h
        )
    rows, cols = slice(h - top, h - bottom), slice(left, right)
    if not alpha:
        return image.each(lambda p: p[rows, cols])

    def outside(p: np.ndarray) -> np.ndarray:
        kept = np.zeros_like(p)
        kept[rows, cols] = p[rows, cols]
        return kept

    return with_alpha(image).each(outside)


def linear(
    image: Planes, premultiply: bool = True
) -> tuple[list[np.ndarray], Callable[[list[np.ndarray]], list[np.ndarray]]]:
    """The planes as float32, a picture's made linear (and premultiplied, to filter), and how to
    make planes changed from them back into the image's own, clipped to what it holds."""
    if image.exr:
        kinds = [p.dtype for p in image.planes]
        floats = [p.astype(np.float32) for p in image.planes]
        return floats, lambda out: [o.astype(k) for o, k in zip(out, kinds, strict=True)]
    deep = image.planes[0].dtype == np.uint16
    top = 65535 if deep else 255
    by = dict(zip(image.names, image.planes, strict=True))
    alpha = by["A"].astype(np.float32) / top if "A" in by else None
    floats = []
    for name, p in zip(image.names, image.planes, strict=True):
        if name == "A":
            floats.append(alpha)
            continue
        v = to_linear(p.astype(np.float32) / top) if deep else _LINEAR8[p]
        floats.append(v * alpha if alpha is not None and premultiply else v)

    def back(out: list[np.ndarray]) -> list[np.ndarray]:
        a = np.clip(out[image.names.index("A")], 0, 1) if "A" in by and premultiply else None
        made = []
        for name, v in zip(image.names, out, strict=True):
            if name != "A":
                if a is not None:
                    v = np.divide(v, a, out=np.zeros_like(v), where=a > 0)
                v = np.clip(v, 0, 1)
                if not deep:  # by a table of linear values in 65,536 steps, 0.4 s sooner
                    made.append(_SRGB8[np.round(v * 65535).astype(np.uint16)])
                    continue
                v = to_srgb(v)
            made.append(np.round(np.clip(v, 0, 1) * top).astype(np.uint16 if deep else np.uint8))
        return made

    return floats, back


# Every byte's linear value, and every linear value in 65,536 steps as a byte, sRGB's.
_LINEAR8 = to_linear(np.arange(256, dtype=np.float32) / 255)
_SRGB8 = np.round(to_srgb(np.arange(65536, dtype=np.float32) / 65535) * 255).astype(np.uint8)


def _filtered(image: Planes, change: Callable[[Image.Image], Image.Image]) -> Planes:
    """Each plane changed as a float picture of Pillow's, in linear light."""
    floats, back = linear(image)
    out = [np.asarray(change(Image.fromarray(f)), np.float32) for f in floats]
    return replace(image, planes=[np.ascontiguousarray(p) for p in back(out)])


def _filter(interpolation: str) -> Image.Resampling:
    if interpolation not in _FILTERS:
        known = ", ".join(_FILTERS)
        raise Unworkable(
            "Interpolation is one of {known}, not {value}", known=known, value=repr(interpolation)
        )
    return _FILTERS[interpolation]


def rotate(
    image: Planes, degrees: float, expand: bool = False, interpolation: str = "bilinear"
) -> Planes:
    """Turned clockwise by `degrees`, about its centre. A quarter turn's pixels are moved as they
    are, the canvas turning with them when it's square or `expand`; any other angle keeps the
    canvas, or with `expand` grows it to hold the whole image, transparent where it's empty."""
    resample = _filter(interpolation)
    if not math.isfinite(degrees):
        raise Unworkable("Degrees is a number, not {degrees}", degrees=degrees)
    turns = degrees / 90
    w, h = image.size
    if abs(turns - round(turns)) < 1e-9:
        k = round(turns) % 4
        if k == 0:
            return image
        if k == 2 or expand or w == h:
            return image.each(lambda p: np.rot90(p, -k))
    if expand:
        r = math.radians(degrees)
        c, s = abs(math.cos(r)), abs(math.sin(r))
        _fits(image, math.ceil(w * c + h * s), math.ceil(w * s + h * c))
    return _filtered(
        with_alpha(image),
        lambda p: p.rotate(-degrees, resample, expand=expand, fillcolor=0),
    )


def scaled_size(size: tuple[int, int], space: str, x: float, y: float) -> tuple[int, int]:
    """The size Scale makes: Relative, the image's times X and Y; Absolute, X by Y in pixels, a
    0 keeping the image's shape from the other."""
    w, h = size
    if not (math.isfinite(x) and math.isfinite(y)):
        raise Unworkable("X and Y are numbers, not {x} and {y}", x=x, y=y)
    if space == "relative":
        if x <= 0 or y <= 0:
            raise Unworkable("Relative X and Y are more than 0, not {x} and {y}", x=x, y=y)
        return max(1, round(w * x)), max(1, round(h * y))
    if space != "absolute":
        raise Unworkable("Space is relative or absolute, not {space}", space=repr(space))
    if x < 0 or y < 0 or (x == 0 and y == 0):
        raise Unworkable("Absolute X and Y are pixels, one of them more than 0")
    width = round(x) if x else round(w * y / h)
    height = round(y) if y else round(h * x / w)
    return max(1, width), max(1, height)


def scale(image: Planes, space: str, x: float, y: float, interpolation: str = "bilinear") -> Planes:
    """Scaled to `scaled_size` through `interpolation`, in linear light; Bilinear and Bicubic
    average what a smaller image covers, as Pillow does."""
    resample = _filter(interpolation)
    width, height = scaled_size(image.size, space, x, y)
    if (width, height) == image.size:
        return image
    _fits(image, width, height)
    return _filtered(image, lambda p: p.resize((width, height), resample))
