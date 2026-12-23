"""What a field output reads (docs/graph/fields.md#field-outputs): a value a node works out as it
makes or changes a geometry (what Capture Attribute captures, a primitive's UV Map and Top,
Distribute Points on Faces' Normal, Mesh Boolean's Intersecting Edges), stored on the geometry
as an anonymous attribute, Blender's, and the field that reads it there. Its name is the node's
and the output's, so it's the same each run and two nodes' never meet; it goes with the geometry
as any attribute does, moved to the domain it's read in, and is never listed or written to a
file (`geometry.model.anonymous`). A node stores one only when something uses the output."""

from __future__ import annotations

import hashlib
from typing import Any

from ..geometry.model import ANONYMOUS
from .value import made

# What `geompropvalue` gives where there's no attribute, by MaterialX's type.
DEFAULTS: dict[str, Any] = {"float": 0.0, "integer": 0, "boolean": False}
DEFAULTS |= {"vector2": [0.0, 0.0], "vector3": [0.0, 0.0, 0.0], "color4": [0.0, 0.0, 0.0, 0.0]}


def name_for(node: str, output: str) -> str:
    """The anonymous attribute a node's output reads: its path's and the output's."""
    digest = hashlib.sha256(f"{node}\0{output}".encode()).hexdigest()[:16]
    return ANONYMOUS + digest


def reading(name: str, mx_type: str) -> dict[str, Any]:
    """The field of the attribute `name`, of a MaterialX type, 0 where there's none."""
    return made(f"ND_geompropvalue_{mx_type}", geomprop=name, default=DEFAULTS[mx_type])
