"""A tool's parameters: what a model can give, as JSON Schema, from a node's inputs or a
workflow's interface, and why a tool can't be used when an input is one a model can't fill
(docs/ai/tools/nodes-as-tools.md)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from ..messages import Message
from ..types import DIMENSIONS


@dataclass
class Param:
    """One input of a tool as the model sees it."""

    name: str  # the argument name: the socket's name in snake_case
    socket: str  # the socket id it fills
    type: str
    description: str = ""
    default: Any = None
    options: list[str] | None = None
    # Can be left out even with an empty default: a node input whose node gives it one, such as
    # Create Task's Parent ("" for none).
    optional: bool = False
    # A JSON input that takes only an object: an Update node's Changes (tools.py).
    object: bool = False


# Socket types as JSON Schema; types that aren't here can't be given by a model.
_SCHEMAS: dict[str, dict[str, Any]] = {
    "float": {"type": "number"},
    "int": {"type": "integer"},
    "bool": {"type": "boolean"},
    "string": {"type": "string"},
    "enum": {"type": "string"},
    "colour": {"type": "string", "description": "A colour as #rrggbbaa"},
    **{
        vid: {"type": "array", "items": {"type": "number"}, "minItems": n, "maxItems": n}
        for vid, n in DIMENSIONS.items()
    },
    "json": {},
    "any": {},
    # A recipe a Media node gave, a media file's path, or a list of either to join
    # (`media.recipe` checks it). Typed, so a model sees the object is wanted, not only a path;
    # each choice whole, with the list's items, for services that check schemas strictly.
    "media": {
        "anyOf": [
            {"type": "object"},
            {"type": "string"},
            {"type": "array", "items": {"anyOf": [{"type": "object"}, {"type": "string"}]}},
        ]
    },
    # Geometry as a node gave it (its reference and counts), its reference alone, or a 3D
    # file's path (`Operations.geometry_of`).
    "geometry": {"anyOf": [{"type": "object"}, {"type": "string"}]},
    # A material as a node gave it, its reference alone, or a .mtlx file's path
    # (`Operations.material_of`).
    "material": {"anyOf": [{"type": "object"}, {"type": "string"}]},
    # Notes (`music.normalize` checks them): each its pitch, a number or a name such as C4.
    "notes": {
        "type": "array",
        "items": {
            "type": "object",
            "properties": {
                "pitch": {"anyOf": [{"type": "integer"}, {"type": "string"}]},
                "start": {"type": "number"},
                "length": {"type": "number"},
                "velocity": {"type": "integer"},
                "channel": {"type": "integer"},
            },
            "required": ["pitch"],
        },
    },
    # An image's reference (`image:<id>`) or a picture's path; a list where it takes several.
    "image": {"anyOf": [{"type": "string"}, {"type": "array", "items": {"type": "string"}}]},
}


def fillable(type_id: str) -> bool:
    """Whether a model can give a value of this socket type as JSON."""
    return type_id in _SCHEMAS


def param_schema(p: Param) -> dict[str, Any]:
    s: dict[str, Any] = {"type": "object"} if p.object else dict(_SCHEMAS.get(p.type, {}))
    if p.options:
        s["enum"] = p.options
    if p.description:
        s["description"] = p.description
    if p.default not in (None, ""):
        s["default"] = p.default
    return s


def snake(text: str, fallback: str = "tool") -> str:
    out = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    return out or fallback


def unique(name: str, taken: set[str]) -> str:
    if name not in taken:
        taken.add(name)
        return name
    i = 2
    while f"{name}_{i}" in taken:
        i += 1
    taken.add(f"{name}_{i}")
    return f"{name}_{i}"


Socket = tuple[str, str, str, str, Any, list[str] | None, bool]


def described(sockets: list[Socket]) -> list[dict[str, Any]]:
    """A tool's inputs as the picker lists them."""
    return [
        {
            "socket": sid,
            "name": name,
            "type": type_id,
            "description": description,
            "default": default,
            **({"options": options} if options else {}),
            **({"secret": True} if secret else {}),
        }
        for sid, name, type_id, description, default, options, secret in sockets
    ]


def params_from(sockets: list[Socket], given: dict[str, Any]) -> tuple[list[Param], Message | None]:
    """A tool's parameters from its inputs (id, name, type, description, default, options,
    secret), leaving out those the user set. Returns them and why the tool can't be used, if it
    can't: an input the model can't fill, or a secret one, that isn't set."""
    taken: set[str] = set()
    params = []
    for sid, name, type_id, description, default, options, secret in sockets:
        if sid in given:
            continue
        if secret:
            return [], Message("its input “{name}” is secret, so it has to be set", name=name)
        if not fillable(type_id):
            return [], Message(
                "its input “{name}” takes a {type}, which a model can't give",
                name=name,
                type=type_id,
            )
        params.append(
            Param(unique(snake(name, "value"), taken), sid, type_id, description, default, options)
        )
    return params, None


def interface_params(
    inputs: list[Any], given: dict[str, Any], skip: frozenset[str] = frozenset()
) -> tuple[list[Param], Message | None]:
    """A workflow tool's parameters from its interface inputs: one marked Optional can be left
    out though its default is empty (docs/ai/tools/workflows-as-tools.md)."""
    kept = [s for s in inputs if s.id not in skip]
    sockets: list[Socket] = [
        (s.id, s.name, s.type, s.description, s.default, None, False) for s in kept
    ]
    params, why = params_from(sockets, given)
    optional = {s.id for s in kept if s.optional}
    for p in params:
        p.optional = p.socket in optional
    return params, why


def interface_inputs(inputs: list[Any]) -> list[dict[str, Any]]:
    return described(
        [(s.id, s.name, s.type, s.description, s.default, None, False) for s in inputs]
    )
