"""MaterialX's values as JIG's nodes pass them (docs/nodes/materials.md#the-nodes): its types as
JIG's own socket types, a constant from a widget or a link, and a node's output, a shader value,
MaterialX's nodes by id and the output read (`value_graph.py`), as a field is
(docs/graph/fields.md#the-value).
JIG's colours are sRGB, as it shows them; MaterialX's are linear, so a colour is made linear on its
way in, and a default shown sRGB."""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any

from ..coercion import colour_channels, to_vector
from ..srgb import to_linear, to_srgb
from .value_graph import is_shader_value as is_shader_value
from .value_graph import node_value as node_value

# MaterialX's types and the socket types their inputs and outputs are, JIG's own, as Blender's
# shader and geometry sockets are one set; a colour of three or four is a Colour. A uniform string
# with options is a menu; a matrix has no socket and isn't made.
VALUES: dict[str, str] = {
    "float": "float",
    "integer": "int",
    "boolean": "bool",
    "color3": "colour",
    "color4": "colour",
    "vector2": "vector2",
    "vector3": "vector3",
    "vector4": "vector4",
}
SOCKETS: dict[str, str] = {
    **VALUES,
    "surfaceshader": "shader",
    "material": "material",
    "filename": "image",
    "string": "string",
}
# The types a node's output may be: those a shader value carries.
OUTPUTS = frozenset(SOCKETS) - {"filename", "string"}
SIZES = {"vector2": 2, "vector3": 3, "vector4": 4, "color3": 3, "color4": 4}


def parsed(text: str | None, mx_type: str) -> Any:
    """A value as MaterialX writes it (`"0.8, 0.8, 0.8"`, `"true"`) as JIG holds a constant of
    the type: a number, a Boolean, a list of numbers or text."""
    if text is None:
        return None
    if mx_type == "float":
        return float(text)
    if mx_type == "integer":
        return int(text)
    if mx_type == "boolean":
        return text.strip().lower() == "true"
    if mx_type in SIZES:
        return [float(p) for p in text.split(",")]
    return text


def written(value: Any, mx_type: str) -> str:
    """A constant as MaterialX writes it, the other way to `parsed`."""
    if mx_type == "boolean":
        return "true" if value else "false"
    if isinstance(value, list):
        return ", ".join(f"{float(v):g}" for v in value)
    if mx_type == "float":
        return f"{float(value):g}"
    return str(value)


def shown(value: Any, mx_type: str) -> Any:
    """A constant as an input's widget shows it: a colour as `#rrggbb(aa)` in sRGB, the rest as
    they are."""
    if mx_type in ("color3", "color4") and isinstance(value, list):
        rgb = [round(to_srgb(float(c)) * 255) for c in value[:3]]
        alpha = round(min(max(float(value[3]), 0.0), 1.0) * 255) if len(value) > 3 else 255
        return "#" + "".join(f"{c:02x}" for c in [*rgb, alpha])
    return value


def constant(value: Any, mx_type: str) -> Any:
    """A value given to an input of `mx_type` as its constant, from its widget or a linked Float,
    Colour or Vector: a colour made linear from sRGB, alpha kept for a colour of four; a number
    made every component of a vector, as Blender's float to vector; text as it is."""
    if mx_type == "float":
        f = float(value or 0)
        return 0.0 if math.isnan(f) else f
    if mx_type == "integer":
        return int(value or 0)
    if mx_type == "boolean":
        return bool(value)
    if mx_type in SIZES:
        n = SIZES[mx_type]
        if isinstance(value, str) and mx_type.startswith("color"):
            r, g, b, a = colour_channels(value) or (0, 0, 0, 255)
            return [*(to_linear(c / 255) for c in (r, g, b)), a / 255][:n]
        out = to_vector(value, n)
        if mx_type == "color4" and not (isinstance(value, list) and len(value) > 3):
            out[3] = 1.0  # a colour of three, or a number, is opaque
        return out
    return "" if value is None else str(value)


def conversions() -> dict[tuple[str, str], Callable[[Any], Any]]:
    """The links into a Shader input, for `conversions.py` (docs/nodes/materials.md#the-
    nodes): a value's shader value put through MaterialX's `convert`, as Blender converts a colour
    into a shader. A constant gives nothing, as an unlinked Shader input."""

    def shader(v: Any) -> Any:
        if not is_shader_value(v):
            return {}
        from ..fields.value import type_of

        return node_value(f"ND_convert_{type_of(v)}_surfaceshader", {"in": v})

    return {(t, "shader"): shader for t in dict.fromkeys(VALUES.values())}
