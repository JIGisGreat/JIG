"""Math on floats: Math and Clamp; and Map Range and Random Value, on floats, integers or
vectors. Each takes a field as well, and gives one (docs/graph/fields.md#nodes-that-take-a-field),
made by `jig/fields/`."""

import math
import random
from collections.abc import Callable, Iterable

from ... import fields
from ...fields import scalar_ops, vector_ops
from ...node import Input, Node, Output, Property, TypeFrom, node
from ...types import DIMENSIONS, to_vector

# What an output of a node that takes a field is: a field when one comes in.
GIVES = "dependent"


def _divide(a: float, b: float) -> float:
    return a / b if b != 0 else 0.0  # Blender returns 0 where the result is undefined


def _modulo(a: float, b: float) -> float:
    return math.fmod(a, b) if b != 0 else 0.0


def _log(a: float, b: float) -> float:
    return math.log(a, b) if a > 0 and b > 0 and b != 1 else 0.0


def _power(a: float, b: float) -> float:
    try:
        r = a**b
    except OverflowError:
        return math.inf  # float maths overflows to infinity, as in Blender
    except ZeroDivisionError:
        return 0.0
    return r if isinstance(r, float | int) else 0.0  # negative base, fractional exponent


def _floored_modulo(a: float, b: float) -> float:
    return a - math.floor(a / b) * b if b != 0 else 0.0


def _arc(f: Callable[[float], float]) -> Callable[[float, float], float]:
    return lambda a, b: f(a) if -1 <= a <= 1 else 0.0  # Blender's 0 outside -1 to 1


def _snap(a: float, b: float) -> float:
    return math.floor(a / b) * b if b != 0 else 0.0


# Blender's Math operations that take one or two values. One-value operations ignore the
# second input.
OPERATIONS: dict[str, tuple[str, Callable[[float, float], float]]] = {
    "add": ("Add", lambda a, b: a + b),
    "subtract": ("Subtract", lambda a, b: a - b),
    "multiply": ("Multiply", lambda a, b: a * b),
    "divide": ("Divide", _divide),
    "power": ("Power", _power),
    "logarithm": ("Logarithm", _log),
    "sqrt": ("Square Root", lambda a, b: math.sqrt(a) if a > 0 else 0.0),
    "absolute": ("Absolute", lambda a, b: abs(a)),
    "exponent": ("Exponent", lambda a, b: math.exp(min(a, 700.0))),
    "minimum": ("Minimum", min),
    "maximum": ("Maximum", max),
    "less_than": ("Less Than", lambda a, b: 1.0 if a < b else 0.0),
    "greater_than": ("Greater Than", lambda a, b: 1.0 if a > b else 0.0),
    "sign": ("Sign", lambda a, b: float((a > 0) - (a < 0))),
    "round": ("Round", lambda a, b: float(math.floor(a + 0.5))),
    "floor": ("Floor", lambda a, b: float(math.floor(a))),
    "ceil": ("Ceil", lambda a, b: float(math.ceil(a))),
    "truncate": ("Truncate", lambda a, b: float(math.trunc(a))),
    "fraction": ("Fraction", lambda a, b: a - math.floor(a)),
    "modulo": ("Truncated Modulo", _modulo),
    "floored_modulo": ("Floored Modulo", _floored_modulo),
    "snap": ("Snap", _snap),
    "sine": ("Sine", lambda a, b: math.sin(a)),
    "cosine": ("Cosine", lambda a, b: math.cos(a)),
    "tangent": ("Tangent", lambda a, b: math.tan(a)),
    "arcsine": ("Arcsine", _arc(math.asin)),
    "arccosine": ("Arccosine", _arc(math.acos)),
    "arctangent": ("Arctangent", lambda a, b: math.atan(a)),
    "arctan2": ("Arctan2", math.atan2),
    "to_radians": ("To Radians", lambda a, b: math.radians(a)),
    "to_degrees": ("To Degrees", lambda a, b: math.degrees(a)),
}


@node("math.math", label="Math", category="Math")
class Math(Node):
    """One of many operations on one or two numbers. Those that take one (Square
    Root, Sine, Round…) use only the first Value. A result that's undefined, such as dividing by
    zero, is 0."""

    operation = Input(
        "enum",
        options=[(k, label) for k, (label, _) in OPERATIONS.items()],
        description="What to do with the values",
    )
    a = Input(float, default=0.5, name="Value", description="The first value", field=True)
    b = Input(
        float,
        default=0.5,
        name="Value",
        description="The second value. Operations on one value ignore it",
        field=True,
    )
    clamp = Input(bool, description="Clamp the result to 0–1")
    result = Output(float, name="Value", field=GIVES)

    def run(self, operation: str, a: float, b: float, clamp: bool) -> dict:
        if fields.any_field(a, b):
            return {"result": scalar_ops.math_field(operation, a, b, bool(clamp))}
        value = OPERATIONS[operation][1](a, b)
        if clamp:
            value = min(max(value, 0.0), 1.0)
        return {"result": value}


@node("math.clamp", label="Clamp", category="Math")
class Clamp(Node):
    """Keep a value between Min and Max. If Min is above Max, they're swapped."""

    value = Input(float, default=1.0, description="The value to clamp", field=True)
    min = Input(float, default=0.0, description="The lowest it can be", field=True)
    max = Input(float, default=1.0, description="The highest it can be", field=True)
    result = Output(float, field=GIVES)

    def run(self, value: float, min: float, max: float) -> dict:
        if fields.any_field(value, min, max):
            return {"result": scalar_ops.clamp_field(value, min, max)}
        lo, hi = (min, max) if min <= max else (max, min)  # Blender's Min Max mode
        return {"result": lo if value < lo else hi if value > hi else value}


# The data types Map Range and Random Value work in, as Blender's. Vectors are worked number by
# number.
NUMBERS = [
    ("float", "Float"),
    ("int", "Integer"),
    ("vector2", "Vector 2D"),
    ("vector3", "Vector 3D"),
    ("vector4", "Vector 4D"),
]

INTERPOLATIONS = [
    ("linear", "Linear"),
    ("stepped", "Stepped Linear"),
    ("smoothstep", "Smooth Step"),
    ("smootherstep", "Smoother Step"),
]

# Clamp is for the interpolations that can leave the range; the smooth steps never do.
CLAMPED = ["linear", "stepped"]


def _round(x: float) -> int:
    # Halves away from zero, as Integer Math's Divide Round.
    return int(math.copysign(math.floor(abs(x) + 0.5), x))


def _map(numbers: Iterable[float], how: str, clamp: bool) -> float:
    # Value, From Min, From Max, To Min, To Max and Steps.
    v, f0, f1, t0, t1, steps = numbers
    t = (v - f0) / (f1 - f0) if f1 != f0 else 0.0
    if how == "stepped":
        t = math.floor(t * (steps + 1)) / steps if steps > 0 else 0.0
    elif how in ("smoothstep", "smootherstep"):
        t = min(max(t, 0.0), 1.0)
        t = t * t * (3 - 2 * t) if how == "smoothstep" else t * t * t * (t * (t * 6 - 15) + 10)
    r = t0 + t * (t1 - t0)
    if clamp and how in CLAMPED:
        lo, hi = (t0, t1) if t0 <= t1 else (t1, t0)
        r = min(max(r, lo), hi)
    return r


@node("math.map_range", label="Map Range", category="Math")
class MapRange(Node):
    """Map a value from one range to another: From Min becomes To Min and From Max becomes To Max.
    Linear maps in proportion, Stepped Linear in Steps equal steps, and Smooth Step and Smoother
    Step ease in and out. Floats, integers (the result rounded) or vectors, number by number."""

    data_type = Property(options=NUMBERS, default="float")
    interpolation = Input(
        "enum", options=INTERPOLATIONS, description="How the value moves between the ends"
    )
    value = Input(TypeFrom("data_type"), default=1.0, description="The value to map", field=True)
    from_min = Input(
        TypeFrom("data_type"), default=0.0, description="The low end of its range", field=True
    )
    from_max = Input(
        TypeFrom("data_type"), default=1.0, description="The high end of its range", field=True
    )
    to_min = Input(
        TypeFrom("data_type"), default=0.0, description="What From Min becomes", field=True
    )
    to_max = Input(
        TypeFrom("data_type"), default=1.0, description="What From Max becomes", field=True
    )
    steps = Input(
        TypeFrom("data_type"),
        default=4.0,
        description="How many steps Stepped Linear takes",
        usage_by_menu=("interpolation", "stepped"),
        field=True,
    )
    clamp = Input(
        bool,
        default=True,
        description="Keep the result between To Min and To Max",
        usage_by_menu=("interpolation", CLAMPED),
    )
    result = Output(TypeFrom("data_type"), field=GIVES)

    def run(
        self, data_type, interpolation, value, from_min, from_max, to_min, to_max, steps, clamp
    ) -> dict:
        args = (value, from_min, from_max, to_min, to_max, steps)
        if fields.any_field(*args):
            made = vector_ops.map_range_typed(data_type, interpolation, list(args), bool(clamp))
            return {"result": made}
        if data_type in DIMENSIONS:
            vectors = [to_vector(a, DIMENSIONS[data_type]) for a in args]
            numbers = zip(*vectors, strict=True)
            return {"result": [_map(xs, interpolation, clamp) for xs in numbers]}
        result = _map((float(a) for a in args), interpolation, clamp)
        return {"result": _round(result) if data_type == "int" else result}


@node("math.random_value", label="Random Value", category="Math")
class RandomValue(Node):
    """A random value between Min and Max, or for Boolean, true as often as Probability says. The
    same seed always gives the same value; change it for another. An integer can be Min, Max or
    anything between; a vector's numbers are each picked between Min's and Max's. Given a field,
    it gives one: a value for each element, by its ID (each element's own, unless ID is
    linked)."""

    data_type = Property(options=[*NUMBERS, ("bool", "Boolean")], default="float")
    min = Input(
        TypeFrom("data_type"),
        default=0.0,
        description="The lowest it can be",
        usage_by_menu=("data_type", [k for k, _ in NUMBERS]),
        field=True,
    )
    max = Input(
        TypeFrom("data_type"),
        default=1.0,
        description="The highest it can be",
        usage_by_menu=("data_type", [k for k, _ in NUMBERS]),
        field=True,
    )
    probability = Input(
        float,
        default=0.5,
        min=0.0,
        max=1.0,
        subtype="factor",
        description="How often it's true, from 0 (never) to 1 (always)",
        usage_by_menu=("data_type", "bool"),
        field=True,
    )
    id = Input(
        int,
        default=None,
        name="ID",
        hide_value=True,
        field=True,
        description="What tells values apart: an ID or Index field gives each element its own. "
        "Empty, each element's ID, where any input is a field",
    )
    seed = Input(int, default=0, description="The same seed gives the same value", field=True)
    value = Output(TypeFrom("data_type"), field=GIVES)

    def run(self, data_type: str, min, max, probability: float, id, seed: int) -> dict:
        if fields.any_field(min, max, probability, id, seed):
            element = fields.made("JIG_id_integer") if id is None else id
            made = vector_ops.random_field(data_type, element, min, max, probability, seed)
            return {"value": made}
        rng = random.Random(seed if id is None else hash((seed, int(id))))
        if data_type == "bool":
            return {"value": rng.random() < probability}
        if data_type == "int":
            lo, hi = sorted((int(min), int(max)))
            return {"value": rng.randint(lo, hi)}
        if data_type in DIMENSIONS:
            n = DIMENSIONS[data_type]
            pairs = zip(to_vector(min, n), to_vector(max, n), strict=True)
            return {"value": [rng.uniform(lo, hi) for lo, hi in pairs]}
        return {"value": rng.uniform(float(min), float(max))}
