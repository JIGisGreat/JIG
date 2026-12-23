"""JIG's math nodes on fields, as MaterialX's standard nodes (docs/graph/fields.md#nodes-that-
take-a-field): Math, Clamp, Map Range, Integer Math, Compare, Boolean Math and Switch. Each gives
what the node gives for one value, element by element: an operation MaterialX has with Blender's
meaning is its node, and one it hasn't, or has another way (Blender's 0 for a division by zero,
its truncated modulo), the nodes that make Blender's. Integer Math works in floats, as MaterialX
adds and subtracts integers alone."""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any

from .value import constant, is_field, made, truncated

F = Any  # a float field or constant


def f(op: str, **inputs: Any) -> dict[str, Any]:
    """A float node of MaterialX's."""
    return made(f"ND_{op}_float", **inputs)


def when(test: str, value1: Any, value2: Any, yes: Any, no: Any, kind: str = "float") -> Any:
    """`yes` where `value1` is greater than (`ifgreater`), at least (`ifgreatereq`) or equal to
    (`ifequal`) `value2`, else `no`."""
    return made(f"ND_{test}_{kind}", value1=value1, value2=value2, in1=yes, in2=no)


def safe_divide(a: F, b: F) -> Any:
    """A divided by B, 0 where B is 0, as Blender's Divide."""
    return when("ifequal", b, 0.0, 0.0, f("divide", in1=a, in2=b))


def trunc(a: F) -> Any:
    """A cut toward zero, a float."""
    return when("ifgreatereq", a, 0.0, f("floor", in_=a), f("ceil", in_=a))


def positive(a: F, yes: Any) -> Any:
    """`yes` where A is above 0, else 0, as Blender's undefined results."""
    return when("ifgreater", a, 0.0, yes, 0.0)


def truncated_modulo(a: F, b: F) -> Any:
    """C's fmod: what's left of A, with A's sign; 0 where B is 0."""
    left = f("subtract", in1=a, in2=f("multiply", in1=b, in2=trunc(safe_divide(a, b))))
    return when("ifequal", b, 0.0, 0.0, left)


def _power(a: F, b: F) -> Any:
    """A to the power B; 0 for 0 to a negative power, and where it isn't a number."""
    raised = f("power", in1=a, in2=b)
    return when("ifequal", a, 0.0, when("ifgreater", 0.0, b, 0.0, raised), raised)


def _log(a: F, b: F) -> Any:
    inner = positive(b, safe_divide(f("ln", in_=a), f("ln", in_=b)))
    return positive(a, inner)


def _arc(op: str, a: F) -> Any:
    """An inverse sine or cosine, 0 outside -1 to 1, as Blender's."""
    return when("ifgreater", f("absval", in_=a), 1.0, 0.0, f(op, in_=a))


MATH: dict[str, Callable[[F, F], Any]] = {
    "add": lambda a, b: f("add", in1=a, in2=b),
    "subtract": lambda a, b: f("subtract", in1=a, in2=b),
    "multiply": lambda a, b: f("multiply", in1=a, in2=b),
    "divide": safe_divide,
    "power": lambda a, b: _power(a, b),
    "logarithm": _log,
    "sqrt": lambda a, b: positive(a, f("sqrt", in_=a)),
    "absolute": lambda a, b: f("absval", in_=a),
    "exponent": lambda a, b: f("exp", in_=f("min", in1=a, in2=700.0)),
    "minimum": lambda a, b: f("min", in1=a, in2=b),
    "maximum": lambda a, b: f("max", in1=a, in2=b),
    "less_than": lambda a, b: when("ifgreater", b, a, 1.0, 0.0),
    "greater_than": lambda a, b: when("ifgreater", a, b, 1.0, 0.0),
    "sign": lambda a, b: f("sign", in_=a),
    "round": lambda a, b: f("floor", in_=f("add", in1=a, in2=0.5)),
    "floor": lambda a, b: f("floor", in_=a),
    "ceil": lambda a, b: f("ceil", in_=a),
    "truncate": lambda a, b: trunc(a),
    "fraction": lambda a, b: f("fract", in_=a),
    "modulo": truncated_modulo,
    "floored_modulo": lambda a, b: when("ifequal", b, 0.0, 0.0, f("modulo", in1=a, in2=b)),
    "snap": lambda a, b: f("multiply", in1=f("floor", in_=safe_divide(a, b)), in2=b),
    "sine": lambda a, b: f("sin", in_=a),
    "cosine": lambda a, b: f("cos", in_=a),
    "tangent": lambda a, b: f("tan", in_=a),
    "arcsine": lambda a, b: _arc("asin", a),
    "arccosine": lambda a, b: _arc("acos", a),
    "arctangent": lambda a, b: f("atan2", iny=a, inx=1.0),
    "arctan2": lambda a, b: f("atan2", iny=a, inx=b),
    "to_radians": lambda a, b: f("multiply", in1=a, in2=math.pi / 180),
    "to_degrees": lambda a, b: f("multiply", in1=a, in2=180 / math.pi),
}


def math_field(operation: str, a: F, b: F, clamp: bool) -> Any:
    out = MATH[operation](a, b)
    return f("clamp", in_=out, low=0.0, high=1.0) if clamp else out


def clamp_field(value: F, lo: F, hi: F) -> Any:
    """Clamp, its ends swapped where Min is above Max."""
    low, high = f("min", in1=lo, in2=hi), f("max", in1=lo, in2=hi)
    return f("clamp", in_=value, low=low, high=high)


def round_away(a: F) -> Any:
    """A rounded, halves away from zero, a float."""
    return f(
        "multiply",
        in1=f("sign", in_=a),
        in2=f("floor", in_=f("add", in1=f("absval", in_=a), in2=0.5)),
    )


def map_range_field(how: str, args: list[Any], clamp: bool) -> Any:
    """Map Range on floats, as `nodes/math/scalar.py`'s `_map`: Value, From Min, From Max, To
    Min, To Max and Steps."""
    v, f0, f1, t0, t1, steps = args
    t: Any = safe_divide(f("subtract", in1=v, in2=f0), f("subtract", in1=f1, in2=f0))
    if how == "stepped":
        stepped = f("floor", in_=f("multiply", in1=t, in2=f("add", in1=steps, in2=1.0)))
        t = positive(steps, safe_divide(stepped, steps))
    elif how in ("smoothstep", "smootherstep"):
        t = f("clamp", in_=t, low=0.0, high=1.0)
        tt = f("multiply", in1=t, in2=t)
        if how == "smoothstep":
            t = f("multiply", in1=tt, in2=f("subtract", in1=3.0, in2=f("multiply", in1=t, in2=2.0)))
        else:
            inner = f(
                "add",
                in1=f(
                    "multiply",
                    in1=t,
                    in2=f("subtract", in1=f("multiply", in1=t, in2=6.0), in2=15.0),
                ),
                in2=10.0,
            )
            t = f("multiply", in1=f("multiply", in1=tt, in2=t), in2=inner)
    r = f("add", in1=t0, in2=f("multiply", in1=t, in2=f("subtract", in1=t1, in2=t0)))
    if clamp and how in ("linear", "stepped"):
        r = clamp_field(r, t0, t1)
    return r


def as_float(v: Any) -> Any:
    """An integer field or constant as a float."""
    return made("ND_convert_integer_float", in_=v) if is_field(v) else float(v)


def whole(v: Any) -> Any:
    """A float field that holds a whole number, as an integer."""
    return made("ND_round_integer", in_=v)


def _int(op: Callable[[F, F, F], Any]) -> Callable[[Any, Any, Any], Any]:
    return lambda a, b, c: whole(op(as_float(a), as_float(b), as_float(c)))


INTEGER: dict[str, Callable[[Any, Any, Any], Any]] = {
    "add": lambda a, b, c: made("ND_add_integer", in1=a, in2=b),
    "subtract": lambda a, b, c: made("ND_subtract_integer", in1=a, in2=b),
    "multiply": _int(lambda a, b, c: f("multiply", in1=a, in2=b)),
    "divide": lambda a, b, c: truncated(safe_divide(as_float(a), as_float(b))),
    "multiply_add": _int(lambda a, b, c: f("add", in1=f("multiply", in1=a, in2=b), in2=c)),
    "absolute": _int(lambda a, b, c: f("absval", in_=a)),
    "negate": lambda a, b, c: made("ND_subtract_integer", in1=0, in2=a),
    "power": lambda a, b, c: truncated(_power(as_float(a), as_float(b))),
    "minimum": _int(lambda a, b, c: f("min", in1=a, in2=b)),
    "maximum": _int(lambda a, b, c: f("max", in1=a, in2=b)),
    "sign": _int(lambda a, b, c: f("sign", in_=a)),
    "divide_round": _int(lambda a, b, c: round_away(safe_divide(a, b))),
    "divide_floor": lambda a, b, c: made(
        "ND_floor_integer", in_=safe_divide(as_float(a), as_float(b))
    ),
    "divide_ceil": lambda a, b, c: made(
        "ND_ceil_integer", in_=safe_divide(as_float(a), as_float(b))
    ),
    "floored_modulo": _int(lambda a, b, c: when("ifequal", b, 0.0, 0.0, f("modulo", in1=a, in2=b))),
    "modulo": _int(lambda a, b, c: truncated_modulo(a, b)),
    "gcd": lambda a, b, c: made("JIG_gcd_integer", in1=a, in2=b),
    "lcm": lambda a, b, c: made("JIG_lcm_integer", in1=a, in2=b),
}


def _test(test: str, a: F, b: F) -> Any:
    return made(f"ND_{test}_boolean", value1=a, value2=b)


COMPARE: dict[str, Callable[[F, F], Any]] = {
    "less": lambda a, b: _test("ifgreater", b, a),
    "less_equal": lambda a, b: _test("ifgreatereq", b, a),
    "greater": lambda a, b: _test("ifgreater", a, b),
    "greater_equal": lambda a, b: _test("ifgreatereq", a, b),
    "equal": lambda a, b: _test("ifequal", a, b),
    "not_equal": lambda a, b: made("ND_logical_not", in_=_test("ifequal", a, b)),
}

BOOLEAN: dict[str, Callable[[Any, Any], Any]] = {
    "and": lambda a, b: made("ND_logical_and", in1=a, in2=b),
    "or": lambda a, b: made("ND_logical_or", in1=a, in2=b),
    "not": lambda a, b: made("ND_logical_not", in_=a),
    "xor": lambda a, b: made("ND_logical_xor", in1=a, in2=b),
}

# The Switch types a field picks between, as MaterialX's.
SWITCHED = {
    "float": "float",
    "int": "integer",
    "vector2": "vector2",
    "vector3": "vector3",
    "vector4": "vector4",
    "colour": "color4",
}


def switch_field(data_type: str, switch: Any, false: Any, true: Any) -> Any:
    """True's value where Switch is on, False's where it's off."""
    if data_type == "bool":
        on = made("ND_logical_and", in1=switch, in2=true)
        off = made("ND_logical_and", in1=made("ND_logical_not", in_=switch), in2=false)
        return made("ND_logical_or", in1=on, in2=off)
    kind = SWITCHED[data_type]
    if kind == "color4":
        false, true = (v if is_field(v) else constant(v, "colour") for v in (false, true))
    return made(f"ND_ifequal_{kind}B", value1=switch, value2=True, in1=true, in2=false)
