"""A recipe's steps as FFmpeg's filters (docs/nodes/media/README.md): its trims as one window,
Transform's steps, a speed for sound, and a frame fitted to a size."""

from __future__ import annotations

import math
from typing import Any

from .reading import Invalid


def _window(steps: list[dict[str, Any]]) -> tuple[float, float | None]:
    """Every trim as one: where it starts in the source, and where it ends (None: the end).
    Each trim counts from the start of what the last left."""
    start, end = 0.0, None
    for s in steps:
        if s["op"] != "trim":
            continue
        new_end = start + s["end"] if s["end"] is not None else None
        start += s["start"]
        if new_end is not None:
            end = new_end if end is None else min(end, new_end)
    return start, end


def _picture(s: dict[str, Any], w: int, h: int) -> tuple[list[str], int, int]:
    """One of Transform's steps as FFmpeg's video filters, and the frame's size after it."""
    op = s["op"]
    if op == "scale":
        sw, sh = s["width"], s["height"]
        if sw < 0 or sh < 0:
            raise Invalid("Scale's Width and Height are 0 or more")
        if not sw and not sh:
            return [], w, h
        # 0 keeps the shape, from the other; FFmpeg's -2 keeps it even, as encoders need.
        if w and h:
            nw = sw or max(2, round(w * sh / h / 2) * 2)
            nh = sh or max(2, round(h * sw / w / 2) * 2)
        else:
            nw, nh = sw, sh
        return [f"scale={sw or -2}:{sh or -2}"], nw, nh
    if op == "crop":
        x, y, cw, ch = s["x"], s["y"], s["width"], s["height"]
        if min(x, y, cw, ch) < 0:
            raise Invalid("Crop's X, Y, Width and Height are 0 or more")
        cw = cw or w - x
        ch = ch or h - y
        if w and h and (x + cw > w or y + ch > h or cw <= 0 or ch <= 0):
            raise Invalid(
                "Crop's {cw}×{ch} at {x}, {y} goes past the frame, which is {w}×{h} there",
                cw=cw,
                ch=ch,
                x=x,
                y=y,
                w=w,
                h=h,
            )
        return [f"crop={cw}:{ch}:{x}:{y}"], cw, ch
    if op == "rotate":
        angle = s["angle"] % 360
        # Counter-clockwise, as Blender's Rotate node turns a picture.
        if angle == 0:
            return [], w, h
        if angle == 90:
            return ["transpose=cclock"], h, w
        if angle == 180:
            return ["hflip,vflip"], w, h
        if angle == 270:
            return ["transpose=clock"], h, w
        return [f"rotate={-math.radians(angle):.6f}:fillcolor=black"], w, h
    return [{"x": "hflip", "y": "vflip", "xy": "hflip,vflip"}[s["axis"]]], w, h


def atempo(factor: float) -> list[str]:
    """Speed for sound, its pitch kept: FFmpeg's atempo, chained below its least, a half."""
    out = []
    while factor < 0.5:
        out.append("atempo=0.5")
        factor /= 0.5
    return [*out, f"atempo={factor:.6g}"]


def _fit(w: int, h: int) -> list[str]:
    """A frame of any size fitted inside w×h, its shape kept and the rest black.

    Pad works its sizes out for each frame: Images to Video keeps its graph as it is when a
    picture's size differs, and since FFmpeg 8.1 a filter refuses a frame of another size
    than it was set up for.
    """
    return [
        f"scale={w}:{h}:force_original_aspect_ratio=decrease",
        f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:eval=frame",
    ]
