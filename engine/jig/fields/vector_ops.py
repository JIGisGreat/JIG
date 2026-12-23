"""JIG's vector nodes on fields, and Random Value's and Map Range's types, as MaterialX's standard
nodes (docs/graph/fields.md#nodes-that-take-a-field): Vector Math, Combine XYZ and Separate XYZ.
An operation Blender works out component by component with a meaning of its own (a division by
zero 0) is made of each component's float nodes, separated and combined again."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .scalar_ops import (
    MATH,
    as_float,
    f,
    map_range_field,
    round_away,
    safe_divide,
    truncated_modulo,
    when,
    whole,
)
from .value import is_field, made

V = Any  # a vector field or constant


def vec(n: int) -> str:
    return f"vector{n}"


def component(v: V, k: int, n: int) -> Any:
    """One of a vector's numbers."""
    if not is_field(v):
        return float(v[k]) if isinstance(v, list) else float(v)
    return made(f"ND_separate{n}_{vec(n)}", output="out" + "xyzw"[k], in_=v)


def combined(n: int, parts: list[Any]) -> dict[str, Any]:
    return made(f"ND_combine{n}_{vec(n)}", **{f"in{k + 1}": p for k, p in enumerate(parts)})


def each(n: int, op: Callable[..., Any], *vectors: V) -> dict[str, Any]:
    """`op` on each component of the vectors, combined again."""
    return combined(n, [op(*(component(v, k, n) for v in vectors)) for k in range(n)])


def _v(op: str, n: int, **inputs: Any) -> dict[str, Any]:
    return made(f"ND_{op}_{vec(n)}", **inputs)


def _scaled(a: V, s: Any, n: int) -> dict[str, Any]:
    return made(f"ND_multiply_{vec(n)}FA", in1=a, in2=s)


def _dot(a: V, b: V, n: int) -> dict[str, Any]:
    return _v("dotproduct", n, in1=a, in2=b)


def _resized(v: V, n: int, m: int) -> Any:
    """A vector of `n` as one of `m`, through MaterialX's Convert."""
    if n == m:
        return v
    if not is_field(v):
        return (list(v) + [0.0] * m)[:m]
    return made(f"ND_convert_{vec(n)}_{vec(m)}", in_=v)


def _cross(a: V, b: V, n: int) -> Any:
    made3 = made("ND_crossproduct_vector3", in1=_resized(a, n, 3), in2=_resized(b, n, 3))
    return _resized(made3, 3, n)


def _project(a: V, b: V, n: int) -> Any:
    return _scaled(b, safe_divide(_dot(a, b, n), _dot(b, b, n)), n)


def _reflect(a: V, b: V, n: int) -> Any:
    unit = _v("normalize", n, in_=b)
    return _v(
        "subtract", n, in1=a, in2=_scaled(unit, f("multiply", in1=_dot(unit, a, n), in2=2.0), n)
    )


def _refract(a: V, b: V, ior: Any, n: int) -> Any:
    unit = _resized(_v("normalize", n, in_=b), n, 3)
    return _resized(made("ND_refract_vector3", in_=_resized(a, n, 3), normal=unit, ior=ior), 3, n)


def _wrap(v: Any, hi: Any, lo: Any) -> Any:
    span = f("subtract", in1=hi, in2=lo)
    steps = f("floor", in_=safe_divide(f("subtract", in1=v, in2=lo), span))
    return when(
        "ifequal", span, 0.0, lo, f("subtract", in1=v, in2=f("multiply", in1=span, in2=steps))
    )


def _faceforward(a: V, b: V, c: V, n: int) -> Any:
    return made(
        f"ND_ifgreatereq_{vec(n)}", value1=_dot(c, b, n), value2=0.0, in1=_scaled(a, -1.0, n), in2=a
    )


Op = Callable[[V, V, V, Any, Any, int], Any]


def _plain(op: str) -> Op:
    return lambda a, b, c, s, i, n: _v(op, n, in1=a, in2=b)


def _one(op: str) -> Op:
    return lambda a, b, c, s, i, n: _v(op, n, in_=a)


def _per(op: str) -> Op:
    return lambda a, b, c, s, i, n: each(n, lambda x, y: MATH[op](x, y), a, b)


VECTOR: dict[str, Op] = {
    "add": _plain("add"),
    "subtract": _plain("subtract"),
    "multiply": _plain("multiply"),
    "divide": _per("divide"),
    "multiply_add": lambda a, b, c, s, i, n: _v(
        "add", n, in1=_v("multiply", n, in1=a, in2=b), in2=c
    ),
    "cross_product": lambda a, b, c, s, i, n: _cross(a, b, n),
    "project": lambda a, b, c, s, i, n: _project(a, b, n),
    "reflect": lambda a, b, c, s, i, n: _reflect(a, b, n),
    "refract": lambda a, b, c, s, i, n: _refract(a, b, i, n),
    "faceforward": lambda a, b, c, s, i, n: _faceforward(a, b, c, n),
    "dot_product": lambda a, b, c, s, i, n: _dot(a, b, n),
    "distance": lambda a, b, c, s, i, n: _v("distance", n, in1=a, in2=b),
    "length": lambda a, b, c, s, i, n: _v("magnitude", n, in_=a),
    "scale": lambda a, b, c, s, i, n: _scaled(a, s, n),
    "normalize": _one("normalize"),
    "absolute": _one("absval"),
    "power": _per("power"),
    "sign": _one("sign"),
    "minimum": _plain("min"),
    "maximum": _plain("max"),
    "floor": _one("floor"),
    "ceil": _one("ceil"),
    "fraction": _one("fract"),
    "modulo": lambda a, b, c, s, i, n: each(n, truncated_modulo, a, b),
    "wrap": lambda a, b, c, s, i, n: each(n, _wrap, a, b, c),
    "snap": _per("snap"),
    "sine": _one("sin"),
    "cosine": _one("cos"),
    "tangent": _one("tan"),
}


def vector_field(operation: str, n: int, a: V, b: V, c: V, scale: Any, ior: Any) -> Any:
    return VECTOR[operation](a, b, c, scale, ior, n)


def separate_field(v: V, n: int) -> dict[str, Any]:
    """Separate XYZ's outputs, X, Y, Z and W, each a field."""
    return {"xyzw"[k]: component(v, k, n) for k in range(n)}


def map_range_typed(data_type: str, how: str, args: list[Any], clamp: bool) -> Any:
    """Map Range of any of its types: a vector's numbers each mapped, an integer rounded."""
    if data_type.startswith("vector"):
        n = int(data_type[-1])
        return each(n, lambda *xs: map_range_field(how, list(xs), clamp), *args)
    if data_type == "int":
        floats = [as_float(a) for a in args]
        return whole(round_away(map_range_field(how, floats, clamp)))
    return map_range_field(how, args, clamp)


def _seeded(seed: Any, k: int) -> Any:
    if k == 0:
        return seed
    return made("ND_add_integer", in1=seed, in2=k) if is_field(seed) else int(seed) + k


def _random(element: Any, lo: Any, hi: Any, seed: Any) -> dict[str, Any]:
    return made("ND_randomfloat_integer", in_=element, min=lo, max=hi, seed=seed)


def random_field(
    data_type: str, element: Any, lo: Any, hi: Any, probability: Any, seed: Any
) -> Any:
    """Random Value for each element, by its ID (`element`) and Seed, MaterialX's Random Float:
    an integer from Min to Max, both included; a Boolean true as often as Probability says; a
    vector's numbers each with a seed of its own."""
    if data_type == "bool":
        return made(
            "ND_ifgreater_boolean", value1=probability, value2=_random(element, 0.0, 1.0, seed)
        )
    if data_type == "int":
        low = made("ND_min_float", in1=as_float(lo), in2=as_float(hi))
        high = made("ND_max_float", in1=as_float(lo), in2=as_float(hi))
        top = f("add", in1=high, in2=1.0)
        picked = f("min", in1=_random(element, low, top, seed), in2=high)
        return made("ND_floor_integer", in_=picked)
    if data_type.startswith("vector"):
        n = int(data_type[-1])
        parts = [
            _random(element, component(lo, k, n), component(hi, k, n), _seeded(seed, k))
            for k in range(n)
        ]
        return combined(n, parts)
    return _random(element, lo, hi, seed)
