"""Fields written into a material (docs/graph/fields.md#fields-into-materials): a field linked into
a MaterialX input is its nodes, as a material's are, but what it reads that a material can't
(JIG's own Index, ID or sampling, an anonymous attribute a field output keeps) is worked out on
the geometry Set Material is given and stored there, a point attribute named for what it is,
which the material reads as MaterialX's `geompropvalue`."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from ..geometry.model import ANONYMOUS
from ..materials.value_graph import Table, is_link, link, pruned
from .value import OWN, output_type

PREFIX = "field_"
# The socket type each MaterialX type is stored as.
STORED = {"float": "float", "integer": "int", "boolean": "bool", "color3": "colour"}
STORED |= {"color4": "colour", "vector2": "vector2", "vector3": "vector3", "vector4": "vector4"}


def _own(node: dict[str, Any]) -> bool:
    """Whether a material can't take a node: JIG's own, or one reading an anonymous attribute."""
    if node["nodedef"] in OWN:
        return True
    name = node["inputs"].get("geomprop")
    return node["nodedef"].startswith("ND_geompropvalue_") and str(name).startswith(ANONYMOUS)


def name_for(field: dict[str, Any]) -> str:
    """The attribute a field is stored as: named for what it is, so the same field is the same
    attribute, and Save Geometry writes it as any other."""
    text = json.dumps(field, sort_keys=True, default=str)
    return PREFIX + hashlib.sha256(text.encode()).hexdigest()[:12]


def stored(root: dict[str, Any]) -> tuple[dict[str, Any], dict[str, tuple[dict[str, Any], str]]]:
    """A shader value with each link to a node a material can't take made a link to MaterialX's
    `geompropvalue` of the attribute it's stored as; and each attribute's field and socket type.
    Its nodes remade in order, each after those it links to; `root` is left as it is."""
    found: dict[str, tuple[dict[str, Any], str]] = {}
    order = pruned(root["nodes"], root["nodename"], root["output"])["nodes"]
    if _own(order[root["nodename"]]):
        return root, found
    table = Table()
    made: dict[str, str] = {}
    for nid, node in order.items():
        if _own(node):
            continue
        inputs: dict[str, Any] = {}
        for key, given in node["inputs"].items():
            if not is_link(given):
                inputs[key] = given
                continue
            up, output = given["nodename"], given["output"]
            if not _own(order[up]):
                inputs[key] = link(made[up], output)
                continue
            field = pruned(order, up, output)
            kind = output_type(order[up]["nodedef"], output)
            name = name_for(field)
            found[name] = (field, STORED[kind])
            inputs[key] = table.add(f"ND_geompropvalue_{kind}", {"geomprop": name})
        made[nid] = table.add(node["nodedef"], inputs)["nodename"]
    return table.value(link(made[root["nodename"]], root["output"])), found
