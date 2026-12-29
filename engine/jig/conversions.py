"""Conversions: which output types link into which input types, and a value converted along a
link, as Blender's implicit conversions."""

from __future__ import annotations

import json
from typing import Any

from . import curves, marks
from .coercion import Converter, colour_channels, to_list, to_vector
from .materials import values as mx
from .music import notes
from .socket_types import DIMENSIONS
from .srgb import to_srgb


def _mean(v: list[float]) -> float:
    return sum(v) / len(v) if v else 0.0


def _colour_to_vector(value: Any, n: int) -> list[float]:
    """A colour's channels from 0 to 1: red, green and blue, and alpha for 4D; opaque black
    for what isn't a colour."""
    channels = colour_channels(value) or (0, 0, 0, 255)
    return [c / 255 for c in channels[:n]]


def _vector_to_colour(value: Any) -> str:
    """A vector as a colour: x, y and z as red, green and blue from 0 to 1, w as alpha (opaque
    without one), as Blender's vector to colour."""
    v = value if isinstance(value, list) else []
    rgba = [*(v[:3] + [0.0] * (3 - len(v[:3]))), v[3] if len(v) > 3 else 1.0]
    return "#" + "".join(f"{round(min(max(float(c), 0.0), 1.0) * 255):02x}" for c in rgba)


def _vector_conversions() -> dict[tuple[str, str], Converter]:
    out: dict[tuple[str, str], Converter] = {}
    for vid, n in DIMENSIONS.items():
        for src in ("float", "int", "bool", "json"):
            out[(src, vid)] = lambda v, n=n: to_vector(v, n)
        out[(vid, "float")] = lambda v: _mean(v)
        out[(vid, "int")] = lambda v: int(_mean(v))
        out[(vid, "bool")] = lambda v: any(c != 0 for c in v)
        out[(vid, "string")] = lambda v: json.dumps(v)
        out[(vid, "json")] = lambda v: v
        for other, m in DIMENSIONS.items():
            if other != vid:
                out[(vid, other)] = lambda v, m=m: to_vector(v, m)
        if n > 2:
            out[("colour", vid)] = lambda v, n=n: _colour_to_vector(v, n)
            out[(vid, "colour")] = _vector_to_colour
    # A number as a grey, opaque, as Blender's float to colour (linear, as Blender's).
    for src in ("float", "int", "bool"):
        out[(src, "colour")] = _grey
    return out


def _grey(value: Any) -> str:
    c = round(to_srgb(float(value or 0)) * 255)
    return f"#{c:02x}{c:02x}{c:02x}ff"


def _json_to_chart(value: Any) -> dict[str, Any]:
    """JSON as a chart: an object of ECharts options, or JSON text of one."""
    if isinstance(value, str):
        value = json.loads(value) if value.strip() else {}
    if not isinstance(value, dict):
        raise TypeError("a chart is an object of ECharts options")
    return value


def _json_to_messages(value: Any) -> list[dict[str, Any]]:
    """A JSON list of messages as a history, so the list nodes work on one
    (docs/ai/context.md#message-nodes); one message alone is a history of one."""
    if isinstance(value, str):
        value = json.loads(value) if value.strip() else []
    if isinstance(value, dict):
        value = [value]
    if not isinstance(value, list) or not all(
        isinstance(m, dict) and isinstance(m.get("role"), str) for m in value
    ):
        raise TypeError("a history is a list of messages, each with a role")
    return value


# (from, to) -> converter. Identity links and links to or from `any` are always allowed.
CONVERSIONS: dict[tuple[str, str], Converter] = {
    ("int", "float"): float,
    ("bool", "float"): float,
    ("float", "int"): int,
    ("bool", "int"): int,
    ("float", "bool"): bool,
    ("int", "bool"): bool,
    ("float", "string"): str,
    ("int", "string"): str,
    ("bool", "string"): lambda v: "true" if v else "false",
    ("enum", "string"): str,
    ("string", "enum"): str,
    ("json", "string"): lambda v: v if isinstance(v, str) else json.dumps(v, ensure_ascii=False),
    ("string", "messages"): lambda v: [{"role": "user", "content": v}] if v else [],
    ("string", "media"): lambda v: v,
    # A path is an image, as it's Media (docs/graph/images/image-values.md#references).
    ("string", "image"): lambda v: v,
    # And a 3D file's geometry, a .mtlx file's a material (docs/nodes/materials.md).
    **{("string", t): (lambda v: v) for t in ("geometry", "material")},
    # Pictures as a list, which Images to Video takes (docs/nodes/media/README.md).
    ("image", "json"): lambda v: v,
    ("string", "model"): str,
    ("model", "string"): str,
    ("media", "json"): lambda v: v,
    ("messages", "json"): lambda v: v,
    ("json", "messages"): _json_to_messages,
    ("json", "chart"): _json_to_chart,
    ("chart", "json"): lambda v: v,
    ("tools", "json"): lambda v: v,
    ("skills", "json"): lambda v: v,
    ("sigmas", "json"): lambda v: v,
    ("json", "curve"): curves.normalize,
    ("json", "marks"): marks.normalize,
    ("marks", "json"): lambda v: v,
    ("json", "notes"): notes.normalize,
    ("notes", "json"): lambda v: v,
    ("curve", "json"): lambda v: v,
    # A List is JSON's list, and text its lines or a JSON list in it
    # (docs/graph/model.md#sockets-and-types).
    ("list", "json"): lambda v: v,
    ("json", "list"): to_list,
    ("string", "list"): to_list,
    ("list", "string"): lambda v: json.dumps(v, ensure_ascii=False),
    ("json", "sigmas"): lambda v: v,
    **_vector_conversions(),
    **mx.conversions(),
}


# A list linked into a multi-input socket of these types is taken as its items, each a slot of
# its own, rather than as one value: a List of text into Join Strings' Strings joins its strings
# (docs/graph/nodes/special-sockets.md#multi-input-sockets). Each item is converted as JSON.
SPREAD_FROM = frozenset({"list", "json", "any"})
SPREAD_INTO = frozenset({"string"})


def spreads(src: str, dst: str) -> bool:
    """Whether a list arriving over a link from `src` into a multi-input socket of `dst` is
    taken as its items."""
    return src in SPREAD_FROM and dst in SPREAD_INTO


def can_convert(src: str, dst: str) -> bool:
    return src == dst or src == "any" or dst == "any" or (src, dst) in CONVERSIONS


def internal_link_priority(src: str, dst: str) -> int:
    """How well an input of type `src` passes through to an output of type `dst` on a muted
    node: same type 2, convertible 1, through `any` 0, unrelated -1."""
    if src == dst:
        return 2
    if (src, dst) in CONVERSIONS:
        return 1
    return 0 if can_convert(src, dst) else -1


def convert(value: Any, src: str, dst: str) -> Any:
    """Convert a value along one link hop. Callers have already checked `can_convert`."""
    if src == dst or src == "any" or dst == "any" or value is None:
        return value
    fn = CONVERSIONS.get((src, dst))
    return fn(value) if fn else value
