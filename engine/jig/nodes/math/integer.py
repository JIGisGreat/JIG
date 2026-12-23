"""Math on whole numbers: Integer Math, on fields too (docs/graph/fields.md#nodes-that-take-a-
field)."""

import math
from collections.abc import Callable

from ... import fields
from ...fields import scalar_ops
from ...node import Input, Node, Output, node
from .scalar import GIVES

# The largest and smallest 64-bit integers, where a power too big to hold stops.
BIGGEST = 2**63 - 1
SMALLEST = -(2**63)


def _divide(a: int, b: int) -> int:
    # Toward zero, as C's: Blender's Divide.
    if b == 0:
        return 0
    q = abs(a) // abs(b)
    return q if (a < 0) == (b < 0) else -q


def _divide_round(a: int, b: int) -> int:
    # Halves away from zero, as Blender's round().
    if b == 0:
        return 0
    q, r = divmod(abs(a), abs(b))
    q += 2 * r >= abs(b)
    return q if (a < 0) == (b < 0) else -q


def _modulo(a: int, b: int) -> int:
    # Truncated: the sign of A, as C's %.
    return a - b * _divide(a, b) if b != 0 else 0


def _power(a: int, b: int) -> int:
    if b < 0:
        # A fraction, cut to its whole part: 0 but for 1 and -1. 0 to a negative is undefined.
        return a**b if a in (1, -1) else 0
    if abs(a) > 1 and b * math.log2(abs(a)) >= 63:
        return BIGGEST if a > 0 or b % 2 == 0 else SMALLEST
    return a**b


# Blender's Integer Math operations, in its order. Each takes A, B and C.
OPERATIONS: dict[str, tuple[str, Callable[[int, int, int], int]]] = {
    "add": ("Add", lambda a, b, c: a + b),
    "subtract": ("Subtract", lambda a, b, c: a - b),
    "multiply": ("Multiply", lambda a, b, c: a * b),
    "divide": ("Divide", lambda a, b, c: _divide(a, b)),
    "multiply_add": ("Multiply Add", lambda a, b, c: a * b + c),
    "absolute": ("Absolute", lambda a, b, c: abs(a)),
    "negate": ("Negate", lambda a, b, c: -a),
    "power": ("Power", lambda a, b, c: _power(a, b)),
    "minimum": ("Minimum", lambda a, b, c: min(a, b)),
    "maximum": ("Maximum", lambda a, b, c: max(a, b)),
    "sign": ("Sign", lambda a, b, c: (a > 0) - (a < 0)),
    "divide_round": ("Divide Round", lambda a, b, c: _divide_round(a, b)),
    "divide_floor": ("Divide Floor", lambda a, b, c: a // b if b != 0 else 0),
    "divide_ceil": ("Divide Ceil", lambda a, b, c: -(-a // b) if b != 0 else 0),
    "floored_modulo": ("Floored Modulo", lambda a, b, c: a % b if b != 0 else 0),
    "modulo": ("Truncated Modulo", lambda a, b, c: _modulo(a, b)),
    "gcd": ("Greatest Common Divisor", lambda a, b, c: math.gcd(a, b)),
    "lcm": ("Least Common Multiple", lambda a, b, c: math.lcm(a, b)),
}

ONE = ["absolute", "negate", "sign"]


@node("math.integer_math", label="Integer Math", category="Math")
class IntegerMath(Node):
    """An operation on whole numbers. Divide drops what's left over
    (toward zero); Divide Round, Divide Floor and Divide Ceil round as they say. Absolute, Negate
    and Sign use only the first Value, and Multiply Add uses the third. A division by zero is 0."""

    operation = Input(
        "enum",
        options=[(k, label) for k, (label, _) in OPERATIONS.items()],
        description="What to do with the values",
    )
    a = Input(int, name="Value", description="The first value", field=True)
    b = Input(
        int,
        name="Value",
        description="The second value: what the first is divided by, raised to, compared with…",
        usage_by_menu=("operation", [k for k in OPERATIONS if k not in ONE]),
        field=True,
    )
    c = Input(
        int,
        name="Value",
        description="The third value, Multiply Add's addend",
        usage_by_menu=("operation", "multiply_add"),
        field=True,
    )
    result = Output(int, name="Value", field=GIVES)

    def run(self, operation: str, a: int, b: int, c: int) -> dict:
        if fields.any_field(a, b, c):
            return {"result": scalar_ops.INTEGER[operation](a, b, c)}
        return {"result": OPERATIONS[operation][1](a, b, c)}
