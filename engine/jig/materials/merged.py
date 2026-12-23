"""MaterialX's nodes that JIG's own now are (docs/nodes/materials.md#merged-with-jigs-nodes): its
math, conditional, channel and compositing nodes, which JIG's Math, Vector Math, Mix and the rest
give as MaterialX's nodes when a field or shader value comes in. Each is kept as a node, so a
workflow made before keeps running, but left out of the Add menu, search and agents' list
(`legacy`), as Blender keeps its old Mix RGB. What JIG's node each of their Types became is the
workflow format's step's, kept as data beside it (`migrate_materials.json`)."""

from __future__ import annotations

MERGED = frozenset(
    {"add", "subtract", "multiply", "divide", "power", "min", "max", "modulo", "invert"}
    | {"absval", "floor", "ceil", "fract", "round", "sign", "sqrt", "exp", "ln"}
    | {"sin", "cos", "tan", "asin", "acos", "atan2"}
    | {"normalize", "magnitude", "distance", "dotproduct", "crossproduct", "reflect", "refract"}
    | {"clamp", "remap", "smoothstep", "mix", "plus", "minus", "difference", "screen"}
    | {"ifgreater", "ifgreatereq", "ifequal", "and", "or", "xor", "not"}
    | {"combine2", "combine3", "combine4", "separate2", "separate3", "separate4", "convert"}
)


def legacy(node: str) -> bool:
    """Whether a MaterialX node is one JIG's own nodes now are."""
    return node in MERGED
