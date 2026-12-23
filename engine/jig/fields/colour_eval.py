"""MaterialX's nodes that JIG's colour and trigonometry nodes give, worked out in NumPy as
`evaluate.py` works out the rest (docs/graph/fields.md#where-its-worked-out): Mix, RGB to HSV and
back, as Blender's, and the inverse sines. Each takes and gives an array of a row an element."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import numpy as np

from ..image_colour import from_hsv, hsv

A = np.ndarray
Inputs = dict[str, Any]


def _quiet(f: Callable[[A], A]) -> Callable[[Inputs, Any], A]:
    def g(i: Inputs, c: Any) -> A:
        with np.errstate(all="ignore"):
            return f(i["in"])

    return g


def _rgb_to_hsv(i: Inputs, c: Any) -> A:
    a = i["in"].astype(np.float64)
    h, s, v = hsv(a[:, 0], a[:, 1], a[:, 2])
    out = np.stack([(h / 6.0) % 1.0, s, v], axis=1)
    return np.concatenate([out, a[:, 3:]], axis=1)


def _hsv_to_rgb(i: Inputs, c: Any) -> A:
    a = i["in"].astype(np.float64)
    out = np.stack(from_hsv(a[:, 0] % 1.0, a[:, 1], a[:, 2]), axis=1)
    return np.concatenate([out, a[:, 3:]], axis=1)


def _atan2(i: Inputs, c: Any) -> A:
    return np.arctan2(i["iny"], i["inx"])


def _mix(i: Inputs, c: Any) -> A:
    return i["fg"] * i["mix"] + i["bg"] * (1 - i["mix"])


CATEGORIES: dict[str, Callable[[Inputs, Any], A]] = {
    "asin": _quiet(np.arcsin),
    "acos": _quiet(np.arccos),
    "atan2": _atan2,
    "mix": _mix,
    "rgbtohsv": _rgb_to_hsv,
    "hsvtorgb": _hsv_to_rgb,
}
