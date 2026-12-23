"""An image's annotation layers (docs/editors/annotations.md#on-an-image), Blender's annotation
layers as its Image Editor keeps them: each named, with its colour, thickness and opacity, shown or
hidden, and its strokes, each a run of points.

They're kept by JIG, never in the image's pixels: a file's by its path, a reference's (a run's
result, a resource) by its id, one JSON file each in the data folder's `annotations/`
(`AnnotationStore`). A point is in the image's pixels, X from the left and Y from the bottom, as
Crop and the Image Viewer's Sample count them, so a stroke stays where it was drawn at any zoom.

`draw` puts the shown layers into an image's pixels, as the Image Viewer draws them: each layer's
strokes with round ends and joins, antialiased, at its thickness in pixels, the layer faded by its
opacity as a whole. A picture's colour is mixed in sRGB as the screen shows it; an EXR's in linear
light, premultiplied, as it's stored."""

from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

from .image_colour import as_rgb
from .image_edits import Planes, Unworkable
from .messages import msg
from .srgb import to_linear
from .storage import read_json, write_json

NAME = "Note"  # Blender's first annotation layer's
COLOUR = "#00D3F3"  # the canvases' pen's, near Blender's annotation colour
THICKNESS = 3
THICKNESS_RANGE = (1, 10)  # Blender's
MOST_POINTS = 1_000_000  # an image's numbers in all, so its file stays quick to read
_HEX = re.compile(r"^#?([0-9a-fA-F]{6}|[0-9a-fA-F]{3})$")
_SUFFIX = re.compile(r"^(.*)\.(\d{3})$")
_SUPERSAMPLE = 4  # as many pixels a side drawn for each, for smooth edges
_MOST_DRAWN = 64_000_000  # pixels supersampled for a layer at once


def _hex(value: Any) -> str:
    found = _HEX.match(value.strip()) if isinstance(value, str) else None
    if not found:
        raise Unworkable(
            "A layer's colour is a hex colour such as #00D3F3, not {value}", value=value
        )
    digits = found.group(1)
    if len(digits) == 3:
        digits = "".join(d * 2 for d in digits)
    return "#" + digits.upper()


# What a layer's number that isn't one is told, by its field: a sentence each, as translated.
NOT_A_NUMBER = {
    "thickness": msg("A layer's thickness is a number, not {value}"),
    "opacity": msg("A layer's opacity is a number, not {value}"),
}


def _number(field: str, value: Any, low: float, high: float) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value):
        raise Unworkable(NOT_A_NUMBER[field], value=repr(value))
    return min(max(float(value), low), high)


def _stroke(value: Any) -> list[float]:
    if not isinstance(value, list) or len(value) < 2 or len(value) % 2:
        raise Unworkable("A stroke is a list of X and Y numbers, two or more")
    points = []
    for v in value:
        if isinstance(v, bool) or not isinstance(v, int | float) or not math.isfinite(v):
            raise Unworkable("A stroke's points are numbers, not {value}", value=repr(v))
        points.append(round(float(v), 2))
    return points * 2 if len(points) == 2 else points  # a lone point is a dot, kept twice


def unique(name: str, taken: set[str]) -> str:
    """`name`, or Blender's next free `name.001` if it's taken."""
    if name not in taken:
        return name
    base = m.group(1) if (m := _SUFFIX.match(name)) else name
    n = 1
    while f"{base}.{n:03d}" in taken:
        n += 1
    return f"{base}.{n:03d}"


def checked(value: Any) -> list[dict[str, Any]]:
    """Layers as they're kept, from a list of them or its JSON: each with its name (made unique,
    as Blender's are), colour, thickness, opacity, whether it's hidden and its strokes, what's
    left out given its default. Raises `Unworkable` saying what's wrong."""
    if isinstance(value, str):
        try:
            value = json.loads(value) if value.strip() else []
        except json.JSONDecodeError as e:
            raise Unworkable("The layers aren't JSON: {error}", error=str(e)) from e
    if isinstance(value, dict):
        value = [value]
    if not isinstance(value, list):
        raise Unworkable("The layers are a list of layers, as Read Annotations gives")
    out: list[dict[str, Any]] = []
    taken: set[str] = set()
    count = 0
    for layer in value:
        if not isinstance(layer, dict):
            raise Unworkable("Each layer is an object with its name and strokes")
        name = str(layer.get("name") or NAME).strip()[:64] or NAME
        name = unique(name, taken)
        taken.add(name)
        strokes = layer.get("strokes", [])
        if not isinstance(strokes, list):
            raise Unworkable("A layer's strokes are a list of strokes")
        kept = [_stroke(s) for s in strokes]
        count += sum(len(s) for s in kept)
        if count > MOST_POINTS:
            raise Unworkable("The layers have more than {most} numbers", most=f"{MOST_POINTS:,}")
        out.append(
            {
                "name": name,
                "colour": _hex(layer.get("colour", COLOUR)),
                "thickness": round(
                    _number("thickness", layer.get("thickness", THICKNESS), *THICKNESS_RANGE), 2
                ),
                "opacity": round(_number("opacity", layer.get("opacity", 1.0), 0.0, 1.0), 4),
                "hidden": bool(layer.get("hidden", False)),
                "strokes": kept,
            }
        )
    return out


class AnnotationStore:
    """Each image's layers, a JSON file per image named by its key's hash, the key kept in it."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder

    def _file(self, key: str) -> Path:
        return self.folder / (hashlib.sha256(key.encode()).hexdigest()[:40] + ".json")

    def read(self, key: str) -> list[dict[str, Any]]:
        data = read_json(self._file(key))
        if data.get("key") != key:
            return []
        try:
            return checked(data.get("layers", []))
        except Unworkable:
            return []

    def write(self, key: str, layers: list[dict[str, Any]]) -> None:
        """Keep `layers` (already `checked`); none removes the file."""
        path = self._file(key)
        if not layers:
            path.unlink(missing_ok=True)
            return
        self.folder.mkdir(parents=True, exist_ok=True)
        write_json(path, {"key": key, "layers": layers})


# ── Drawn into pixels ────────────────────────────────────────────────────────


def _coverage(layer: dict[str, Any], size: tuple[int, int]) -> tuple[int, int, np.ndarray] | None:
    """How much of each pixel the layer's strokes cover, 0 to 1, in the rectangle they touch:
    its left, its top and the plane. None when they touch none of the image."""
    width, height = size
    thickness = layer["thickness"]
    # Rows count from the top here, as Pillow's do.
    strokes = [[(s[i], height - s[i + 1]) for i in range(0, len(s), 2)] for s in layer["strokes"]]
    if not strokes:
        return None
    reach = thickness / 2 + 1
    xs = [x for s in strokes for x, _ in s]
    ys = [y for s in strokes for _, y in s]
    left, top = max(math.floor(min(xs) - reach), 0), max(math.floor(min(ys) - reach), 0)
    right, bottom = min(math.ceil(max(xs) + reach), width), min(math.ceil(max(ys) + reach), height)
    if right <= left or bottom <= top:
        return None
    w, h = right - left, bottom - top
    k = max(1, min(_SUPERSAMPLE, math.isqrt(_MOST_DRAWN // (w * h))))
    mask = Image.new("L", (w * k, h * k), 0)
    draw = ImageDraw.Draw(mask)
    pen = max(1, round(thickness * k))
    r = thickness * k / 2
    for s in strokes:
        # Pillow puts a point at a pixel's centre, so half a pixel back to its corner.
        pts = [((x - left) * k - 0.5, (y - top) * k - 0.5) for x, y in s]
        if len(pts) > 1:
            draw.line(pts, fill=255, width=pen, joint="curve")
        for x, y in (pts[0], pts[-1]):  # round ends, and a dot
            draw.ellipse((x - r + 0.5, y - r + 0.5, x + r - 0.5, y + r - 0.5), fill=255)
    if k > 1:
        mask = mask.reduce(k)
    return left, top, np.asarray(mask, np.float32) / np.float32(255)


def draw(image: Planes, layers: list[dict[str, Any]]) -> Planes:
    """The image with the shown layers drawn in, in order, the last on top; a grey made colour.
    The same image when none is shown or touches it."""
    shown = [layer for layer in layers if not layer["hidden"] and layer["opacity"] > 0]
    drawn = [(layer, c) for layer in shown if (c := _coverage(layer, image.size))]
    if not drawn:
        return image
    image = as_rgb(image)
    by = {n: p.copy() for n, p in zip(image.names, image.planes, strict=True)}
    if not all(n in by for n in "RGB"):
        raise Unworkable("The image has no colour channels: R, G and B, or Y")
    for layer, (left, top, cover) in drawn:
        h, w = cover.shape
        at = (slice(top, top + h), slice(left, left + w))
        m = cover * np.float32(layer["opacity"])
        rgb = [int(layer["colour"][i : i + 2], 16) / 255 for i in (1, 3, 5)]
        alpha = by.get("A")
        a = None if alpha is None else alpha[at].astype(np.float32)
        if image.exr:
            # Linear and premultiplied: over is the colour times its cover, plus what's under it
            # times what's left.
            colour = to_linear(np.array(rgb, np.float32))
            for n, c in zip("RGB", colour, strict=True):
                by[n][at] = (c * m + by[n][at].astype(np.float32) * (1 - m)).astype(by[n].dtype)
            if alpha is not None and a is not None:
                alpha[at] = (m + a * (1 - m)).astype(alpha.dtype)
            continue
        if a is None:
            for n, c in zip("RGB", rgb, strict=True):
                under = by[n][at].astype(np.float32)
                by[n][at] = np.round(under + (c * 255 - under) * m).astype(np.uint8)
            continue
        a /= 255
        out_a = m + a * (1 - m)
        for n, c in zip("RGB", rgb, strict=True):
            under = by[n][at].astype(np.float32)
            mixed = np.divide(c * 255 * m + under * a * (1 - m), out_a, out=under, where=out_a > 0)
            by[n][at] = np.round(np.clip(mixed, 0, 255)).astype(np.uint8)
        by["A"][at] = np.round(out_a * 255).astype(np.uint8)
    return Planes([by[n] for n in image.names], image.names, image.exr)
