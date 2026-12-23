"""Coercion: a value made to match its socket type, as widgets and JSON give values that aren't
quite it (an int for a float, text for a boolean), and the readings of vectors and colours that
conversions share."""

from __future__ import annotations

import json
import math
import re
from collections.abc import Callable
from typing import Any

from . import marks
from .music import notes
from .socket_types import DIMENSIONS

Converter = Callable[[Any], Any]


def to_vector(value: Any, n: int) -> list[float]:
    """Any value as a vector of `n` numbers: a number in every component (Blender's float to
    vector), a list cut to `n` or filled with zeros, an object's x, y, z and w. Anything that
    isn't a number is 0."""

    def number(v: Any) -> float:
        try:
            f = float(v)
        except (TypeError, ValueError):
            return 0.0
        return 0.0 if math.isnan(f) else f

    if isinstance(value, bool | int | float):
        return [number(value)] * n
    if isinstance(value, dict):
        value = [value.get(k, 0) for k in "xyzw"]
    if isinstance(value, list | tuple):
        out = [number(v) for v in list(value)[:n]]
        return out + [0.0] * (n - len(out))
    return [0.0] * n


def colour_channels(value: Any) -> tuple[int, int, int, int] | None:
    """A colour's red, green, blue and alpha from 0 to 255, from `#rgb`, `#rgba`, `#rrggbb` or
    `#rrggbbaa` (opaque without alpha), or None for anything else."""
    text = str(value or "").strip().removeprefix("#")
    if not re.fullmatch(r"[0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8}", text):
        return None
    if len(text) < 6:
        text = "".join(c * 2 for c in text)
    text += "ff" if len(text) == 6 else ""
    r, g, b, a = (int(text[i : i + 2], 16) for i in range(0, 8, 2))
    return r, g, b, a


def to_list(value: Any) -> list[Any]:
    """Any value as a List (docs/graph/model.md#sockets-and-types): a list as it is; text holding
    a JSON list that list, and other text its lines, empty ones left out, as Lines reads a list;
    nothing an empty list; anything else a list of it alone."""
    if isinstance(value, list | tuple):
        return list(value)
    if value is None:
        return []
    if isinstance(value, str):
        text = value.strip()
        if text.startswith("["):
            try:
                parsed = json.loads(text)
            except ValueError:
                parsed = None
            if isinstance(parsed, list):
                return parsed
        return [line.strip() for line in value.splitlines() if line.strip()]
    return [value]


def _to_bool(value: Any) -> bool:
    # bool("off") is True; text from widgets, JSON or older workflows means what it says.
    if isinstance(value, str):
        return value.strip().lower() in ("true", "on", "yes", "1")
    return bool(value)


_COERCE: dict[str, Converter] = {
    "float": float,
    "int": int,
    "bool": _to_bool,
    "string": str,
    "enum": str,
    "model": str,
    "marks": marks.normalize,
    "notes": notes.normalize,
    "list": to_list,
    **{vid: (lambda v, n=n: to_vector(v, n)) for vid, n in DIMENSIONS.items()},
}


def coerce(value: Any, type_id: str) -> Any:
    """Make a value match its socket type. Widget values arrive as JSON, so a float socket
    can receive `10` (an int); Python would then compute with ints, not floats."""
    fn = _COERCE.get(type_id)
    if fn is None or value is None:
        return value
    if type_id == "float" and isinstance(value, float):
        return value
    try:
        return fn(value)
    except (TypeError, ValueError, OverflowError):  # Overflow: an infinity made an int
        return value
