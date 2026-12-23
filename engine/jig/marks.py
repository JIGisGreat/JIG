"""The Marks socket's value (docs/ai/models/editing-images.md#segmenting): what's marked on a
picture for Segment, drawn in the Image Viewer, as points and boxes in the picture's pixels, X from
the left and Y from the bottom as Sample and Crop count them.

A value is `{"points": [[x, y, 1], [x, y, 0]], "boxes": [[x1, y1, x2, y2]]}`: a point's third
number 1 to include what's under it and 0 to leave it out, a box any two opposite corners."""

from __future__ import annotations

import json
import math
from typing import Any


def default() -> dict[str, list[list[float]]]:
    return {"points": [], "boxes": []}


def _numbers(item: Any, n: int) -> list[float]:
    if not isinstance(item, (list, tuple)) or len(item) < n:
        raise TypeError(f"each is a list of {n} numbers")
    out = [float(v) for v in item[:n]]
    if not all(math.isfinite(v) for v in out):
        raise ValueError("a mark's numbers are finite")
    return out


def normalize(value: Any) -> dict[str, list[list[float]]]:
    """Marks from JSON (an object, or its text): each point `[x, y, 1 or 0]` (included when it
    has no third number), each box `[left, bottom, right, top]`; a TypeError or ValueError for
    anything else."""
    if isinstance(value, str):
        value = json.loads(value) if value.strip() else {}
    if value is None:
        return default()
    if not isinstance(value, dict):
        raise TypeError("marks are an object of points and boxes")
    points = []
    for p in value.get("points") or []:
        x, y = _numbers(p, 2)
        label = 0.0 if len(p) > 2 and not p[2] else 1.0
        points.append([x, y, label])
    boxes = []
    for b in value.get("boxes") or []:
        x1, y1, x2, y2 = _numbers(b, 4)
        boxes.append([min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)])
    return {"points": points, "boxes": boxes}


def from_top(marks: dict[str, list[list[float]]], height: int) -> dict[str, list[list[float]]]:
    """Marks counted from a picture's top left, as the model's network counts: Y turned over,
    a box `[left, top, right, bottom]`."""
    points = [[x, height - y, label] for x, y, label in marks["points"]]
    boxes = [[x1, height - y2, x2, height - y1] for x1, y1, x2, y2 in marks["boxes"]]
    return {"points": points, "boxes": boxes}
