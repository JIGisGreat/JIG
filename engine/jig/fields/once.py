"""A field that reads nothing of the elements it's worked out on, worked out once as the
constant of its socket: Sample Index's value at one Index, and JIG's colour nodes and Mix given
only constants, which describe their work as a field's so it's the same either way
(docs/graph/fields.md#the-value)."""

from __future__ import annotations

from typing import Any

import numpy as np

from ..geometry import primitives
from ..materials import values as mx
from .context import Context
from .evaluate import evaluated
from .value import TYPES


def constant(socket: str, row: np.ndarray) -> Any:
    """A field's value worked out once, as its socket's constant: a colour in sRGB."""
    if socket == "colour":
        return mx.shown([float(c) for c in row], "color4")
    if socket in ("vector2", "vector3", "vector4"):
        return [float(c) for c in row]
    return {"float": float, "int": int, "bool": bool}[socket](row.reshape(-1)[0])


def worked_once(value: Any, socket: str) -> Any:
    """The field's one value, on a geometry of one point; a sampled geometry is read from the
    sources set (`sources.worked`)."""
    one = primitives.points(1, np.zeros(3), 0.0)
    got = evaluated(value, Context(one, "point"), TYPES[socket])
    return constant(socket, np.asarray(got[0]).reshape(-1))
