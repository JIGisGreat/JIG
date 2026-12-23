"""A field worked out in NumPy over one domain of a geometry (docs/graph/fields.md#where-its-
worked-out): each node of the description once, its inputs first, a stack rather than recursion,
each value an array of a row for each element, or one row for all of them while it's a constant.

Each MaterialX node does what its definition says, as its GLSL writes it; one undefined for a
value (the square root of a negative, 0 divided by 0) gives 0, as Blender's do. A node MaterialX
defines as a node graph is its graph's nodes (`expanded.py`), its patterns and images their own
(`pattern_eval.py`, `image_eval.py`). The nodes that look elsewhere (Evaluate on
Domain, the sampling nodes) work their inputs out in another domain or on another geometry
(`elsewhere.py`), each node kept by where it's worked out."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import numpy as np

from ..geometry.normals import unit
from ..materials import graphs
from ..materials import values as mx
from ..materials.definitions import node_defs
from ..materials.value_graph import is_link
from . import colour_eval, elsewhere, image_eval, noise, pattern_eval, sources
from .context import Context
from .elsewhere import Where
from .expanded import expanded
from .value import OWN, WIDTHS, is_field, output_type

A = np.ndarray
# The furthest from 0 a float made an integer goes, short of where int64 overflows.
BIGGEST = float(2**63 - 2**10)
Inputs = dict[str, Any]


def _row(value: Any, mx_type: str) -> A:
    """A constant as one row: (1, width)."""
    if mx_type == "boolean":
        return np.array([[bool(value)]])
    if mx_type == "integer":
        return np.array([[int(value)]], np.int64)
    return np.asarray(value, np.float64).reshape(1, -1)


def _defaults(nodedef: str) -> dict[str, tuple[str, Any]]:
    """Each input's type and value where the description leaves it out."""
    if nodedef in OWN:
        return {}
    found = node_defs()[nodedef]
    return {p.name: (p.type, mx.parsed(p.value, p.type)) for p in found.inputs}


def _select(cond: A, a: A, b: A) -> A:
    return np.where(cond, a, b)


def _quiet(f: Callable[..., A]) -> Callable[..., A]:
    def g(*args: A) -> A:
        with np.errstate(all="ignore"):
            return f(*args)

    return g


def _binary(f: Callable[[A, A], A]) -> Callable[[Inputs, Context], A]:
    q = _quiet(f)
    return lambda i, c: q(i["in1"], i["in2"])


def _unary(f: Callable[[A], A]) -> Callable[[Inputs, Context], A]:
    q = _quiet(f)
    return lambda i, c: q(i["in"])


def _if(test: Callable[[A, A], A]) -> Callable[[Inputs, Context], A]:
    def f(i: Inputs, c: Context) -> A:
        cond = test(i["value1"], i["value2"])
        return _select(cond, i["in1"], i["in2"]) if "in1" in i else cond

    return f


def _dot(a: A, b: A) -> A:
    return np.sum(a * b, axis=1, keepdims=True)


def _cross(a: A, b: A) -> A:
    x, y = np.broadcast_arrays(a, b)
    return np.cross(x, y)


def _refract(i: Inputs, c: Context) -> A:
    v, n, eta = i["in"], i["normal"], i["ior"]
    d = _dot(n, v)
    k = 1 - eta * eta * (1 - d * d)
    out = eta * v - (eta * d + np.sqrt(np.maximum(k, 0))) * n
    return np.where(k < 0, 0.0, out)


def _attribute(i: Inputs, c: Context, mx_type: str) -> A:
    found = c.attribute(str(i["geomprop"]), mx_type)
    return i["default"] if found is None else found


def _random(i: Inputs, c: Context, integer: bool) -> A:
    x = i["in"].astype(np.float64) * (1.0 if integer else 4096.0)
    x, seed = np.broadcast_arrays(x, i["seed"].astype(np.float64))
    cell = noise.cell_noise(np.concatenate([x, seed], axis=1))
    t = np.clip(cell, 0.0, 1.0)
    return i["min"] + t * (i["max"] - i["min"])


def _extract(a: A, k: int) -> A:
    return a[:, k : k + 1]


def _gcd(i: Inputs, c: Context) -> A:
    return np.gcd(i["in1"], i["in2"])


def _lcm(i: Inputs, c: Context) -> A:
    return np.lcm(i["in1"], i["in2"])


CATEGORIES: dict[str, Callable[[Inputs, Context], A]] = {
    "add": _binary(np.add),
    "subtract": _binary(np.subtract),
    "multiply": _binary(np.multiply),
    "divide": _binary(np.divide),
    "modulo": _binary(lambda a, b: a - b * np.floor(a / b)),
    "power": _binary(np.power),
    "min": _binary(np.minimum),
    "max": _binary(np.maximum),
    "absval": _unary(np.abs),
    "floor": _unary(np.floor),
    "ceil": _unary(np.ceil),
    "round": _unary(lambda a: np.floor(a + 0.5)),
    "fract": _unary(lambda a: a - np.floor(a)),
    "sign": _unary(np.sign),
    "sin": _unary(np.sin),
    "cos": _unary(np.cos),
    "tan": _unary(np.tan),
    "sqrt": _unary(np.sqrt),
    "ln": _unary(np.log),
    "exp": _unary(np.exp),
    "clamp": lambda i, c: np.minimum(np.maximum(i["in"], i["low"]), i["high"]),
    "ifgreater": _if(np.greater),
    "ifgreatereq": _if(np.greater_equal),
    "ifequal": _if(np.equal),
    "and": _binary(np.logical_and),
    "or": _binary(np.logical_or),
    "xor": _binary(np.logical_xor),
    "not": _unary(np.logical_not),
    "dotproduct": _binary(_dot),
    "crossproduct": _binary(_cross),
    "normalize": _unary(unit),
    "magnitude": _unary(lambda a: np.linalg.norm(a, axis=1, keepdims=True)),
    "distance": _binary(lambda a, b: np.linalg.norm(a - b, axis=1, keepdims=True)),
    "reflect": lambda i, c: i["in"] - 2 * _dot(i["normal"], i["in"]) * i["normal"],
    "refract": _quiet(_refract),
    "extract": lambda i, c: _extract(i["in"], int(i["index"].reshape(-1)[0])),
    "position": lambda i, c: c.position,
    "normal": lambda i, c: c.normal,
    "texcoord": lambda i, c: c.texcoord(int(i["index"].reshape(-1)[0])),
    "JIG_index": lambda i, c: c.index[:, None],
    "JIG_id": lambda i, c: c.id[:, None],
    "JIG_exists": lambda i, c: np.array([[c.exists(str(i["name"]))]]),
    "JIG_gcd": _gcd,
    "JIG_lcm": _lcm,
    **colour_eval.CATEGORIES,
    **pattern_eval.CATEGORIES,
}
# Those whose output's type changes what they give.
TYPED = {**pattern_eval.TYPED, "image": image_eval.image, "hextiledimage": image_eval.hextiled}
TYPED["geomcolor"] = lambda i, c, out: c.colour(int(i["index"].reshape(-1)[0]))[:, : WIDTHS[out]]
# Those `_node` works out itself.
SPECIAL = {"separate2", "separate3", "separate4", "combine2", "combine3", "combine4", "convert"}
SPECIAL |= {"geompropvalue", "randomfloat"}
# MaterialX's names for each output of the nodes that give a vector's components.
COMPONENTS = {"outx": 0, "outy": 1, "outz": 2, "outw": 3, "outr": 0, "outg": 1, "outb": 2}
COMPONENTS["outa"] = 3


def _category(nodedef: str) -> str:
    if nodedef in OWN:
        return nodedef.rsplit("_", 1)[0]
    return node_defs()[nodedef].node


def native(nodedef: str) -> bool:
    """Whether a node is worked out as it is, not as its node graph's nodes: MaterialX's own
    GLSL ones, and Random Float, whose graph is its cell noise."""
    if nodedef in OWN:
        return True
    category = node_defs()[nodedef].node
    if nodedef in graphs.graphs() and category != "randomfloat":
        return False
    return category in CATEGORIES or category in TYPED or category in SPECIAL


def _converted(i: Inputs, out: str) -> A:
    """MaterialX's Convert: a number made every component, a vector padded with zeros (a
    colour's alpha 1) or cut short."""
    a = i["in"]
    width = WIDTHS[out]
    if a.shape[1] == width:
        return a
    if a.shape[1] == 1:
        return np.repeat(a.astype(np.float64), width, axis=1)
    padded = np.zeros((a.shape[0], width))
    k = min(width, a.shape[1])
    padded[:, :k] = a[:, :k]
    if out == "color4" and a.shape[1] < 4:
        padded[:, 3] = 1.0
    return padded


def _typed(a: A, mx_type: str) -> A:
    if mx_type == "integer":
        if a.dtype.kind != "f":
            return a.astype(np.int64, copy=False)
        return np.clip(np.nan_to_num(a, nan=0.0), -BIGGEST, BIGGEST).astype(np.int64)
    if mx_type == "boolean":
        return a.astype(np.bool_)
    a = a.astype(np.float64, copy=False)
    return np.where(np.isnan(a), 0.0, a)


def _node(nodedef: str, output: str, given: Inputs, c: Context) -> A:
    category = _category(nodedef)
    out = output_type(nodedef, output)
    if category in ("separate2", "separate3", "separate4"):
        k = COMPONENTS[output]
        return given["in"][:, k : k + 1].astype(np.float64)
    if category == "combine2" or category == "combine3" or category == "combine4":
        n = int(category[-1])
        given_parts = [given[f"in{k}"] for k in range(1, n + 1)]
        rows = max(p.shape[0] for p in given_parts)  # each its own width: a colour and alpha
        parts = [np.broadcast_to(p, (rows, p.shape[1])) for p in given_parts]
        return np.concatenate(parts, axis=1).astype(np.float64)
    if category == "convert":
        return _typed(_converted(given, out), out)
    if category == "geompropvalue":
        return _typed(_attribute(given, c, out), out)
    if category == "randomfloat":
        return _random(given, c, nodedef.endswith("_integer"))
    if category in TYPED:
        return _typed(TYPED[category](given, c, out), out)
    return _typed(CATEGORIES[category](given, c), out)


def evaluated(value: Any, c: Context, mx_type: str) -> A:
    """A field, or a constant, on each element of the context: (n,) for a scalar, (n, k) for a
    vector, of the type's NumPy type."""
    rows = _walk(expanded(value, native), c) if is_field(value) else _row(value, mx_type)
    rows = _typed(np.broadcast_to(rows, (c.size, rows.shape[1])), mx_type)
    return rows[:, 0] if rows.shape[1] == 1 else rows


# A node's output where it's worked out: its id, the output, and where.
Key = tuple[str, str, Where]


def _walk(root: dict[str, Any], c: Context) -> A:
    """Each node's output once in each place it's worked out, its inputs first: in the
    context's, and the inputs of the nodes that look elsewhere where they say
    (`elsewhere.where_of`)."""
    contexts: dict[Where, Context] = {(None, c.domain): c}

    def within(where: Where) -> Context:
        if where not in contexts:
            source, domain = where
            g = c.geometry if source is None else sources.current().geometry(source)
            contexts[where] = Context(g, domain)
        return contexts[where]

    nodes = root["nodes"]
    memo: dict = {}
    done: dict[Key, A] = {}
    start: Key = (root["nodename"], root["output"], (None, c.domain))
    stack: list[tuple[Key, bool]] = [(start, False)]
    while stack:
        key, ready = stack.pop()
        if key in done:
            continue
        nid, output, where = key
        node = nodes[nid]
        inputs = node["inputs"]
        if not ready:
            stack.append((key, True))
            for name, v in inputs.items():
                if is_link(v):
                    up = (v["nodename"], v["output"], elsewhere.where_of(node, name, where))
                    if up not in done:
                        stack.append((up, False))
            continue
        nodedef = node["nodedef"]
        given: Inputs = {}
        for name, (mx_type, default) in _defaults(nodedef).items():
            given[name] = default if mx_type in ("string", "filename") else None
            if default is not None and mx_type not in ("string", "filename"):
                given[name] = _row(default, mx_type)
        for name, v in inputs.items():
            if is_link(v):
                given[name] = done[
                    (v["nodename"], v["output"], elsewhere.where_of(node, name, where))
                ]
            elif isinstance(v, str):
                given[name] = v
            else:
                given[name] = _row(v, _input_type(nodedef, name, v))
        if elsewhere.looks_elsewhere(nodedef):
            made = elsewhere.worked_out(node, output, given, where, within, memo)
            done[key] = _typed(made, output_type(nodedef, output))
        else:
            done[key] = _node(nodedef, output, given, within(where))
    return done[start]


def _input_type(nodedef: str, name: str, value: Any) -> str:
    if nodedef not in OWN:
        for p in node_defs()[nodedef].inputs:
            if p.name == name:
                return p.type
    if isinstance(value, bool):
        return "boolean"
    return "integer" if isinstance(value, int) else "float"
