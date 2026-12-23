"""Math on vectors of 2, 3 or 4 numbers: Vector Math, Combine XYZ, Separate XYZ. Each takes a
field as well, and gives one (docs/graph/fields.md#nodes-that-take-a-field)."""

import math
from collections.abc import Callable

from ... import fields
from ...fields import vector_ops
from ...node import Input, Node, Output, Property, TypeFrom, node
from ...types import DIMENSIONS as SIZES
from ...types import to_vector
from ..common import DIMENSIONS
from .scalar import GIVES, _divide, _modulo, _power, _snap

Vec = list[float]

# Z for 3D and 4D, W for 4D: hidden for the others.
Z = ("dimensions", ["vector3", "vector4"])
W = ("dimensions", "vector4")


def _each(f: Callable[[float, float], float]) -> Callable[[Vec, Vec], Vec]:
    return lambda a, b: [f(x, y) for x, y in zip(a, b, strict=True)]


def _dot(a: Vec, b: Vec) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


def _length(a: Vec) -> float:
    return math.sqrt(_dot(a, a))


def _scale(a: Vec, s: float) -> Vec:
    return [x * s for x in a]


def _normalize(a: Vec) -> Vec:
    n = _length(a)
    return _scale(a, 1 / n) if n else [0.0] * len(a)


def _cross(a: Vec, b: Vec) -> Vec:
    # Defined in 3D: a 2D vector is taken with z = 0, a 4D one without w, and the result fitted
    # back.
    (ax, ay, az), (bx, by, bz) = to_vector(a, 3), to_vector(b, 3)
    return to_vector([ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx], len(a))


def _project(a: Vec, b: Vec) -> Vec:
    d = _dot(b, b)
    return _scale(b, _dot(a, b) / d) if d else [0.0] * len(a)


def _reflect(a: Vec, b: Vec) -> Vec:
    n = _normalize(b)
    return [x - 2 * _dot(n, a) * y for x, y in zip(a, n, strict=True)]


def _refract(a: Vec, b: Vec, ior: float) -> Vec:
    n = _normalize(b)
    d = _dot(n, a)
    k = 1 - ior * ior * (1 - d * d)
    if k < 0:
        return [0.0] * len(a)
    return [ior * x - (ior * d + math.sqrt(k)) * y for x, y in zip(a, n, strict=True)]


def _wrap(value: float, hi: float, lo: float) -> float:
    span = hi - lo
    return value - span * math.floor((value - lo) / span) if span else lo


def _safe(f: Callable[[float], float]) -> Callable[[float], float]:
    def g(x: float) -> float:
        try:
            return f(x)
        except (ValueError, OverflowError):
            return 0.0

    return g


# Blender's Vector Math operations, in its order. Each takes A, B, C, Scale and IOR and gives a
# vector or a value.
Op = Callable[[Vec, Vec, Vec, float, float], Vec | float]


def _unary(f: Callable[[float], float]) -> Op:
    return lambda a, b, c, s, i: [_safe(f)(x) for x in a]


OPERATIONS: dict[str, tuple[str, Op]] = {
    "add": ("Add", lambda a, b, c, s, i: _each(lambda x, y: x + y)(a, b)),
    "subtract": ("Subtract", lambda a, b, c, s, i: _each(lambda x, y: x - y)(a, b)),
    "multiply": ("Multiply", lambda a, b, c, s, i: _each(lambda x, y: x * y)(a, b)),
    "divide": ("Divide", lambda a, b, c, s, i: _each(_divide)(a, b)),
    "multiply_add": (
        "Multiply Add",
        lambda a, b, c, s, i: [x * y + z for x, y, z in zip(a, b, c, strict=True)],
    ),
    "cross_product": ("Cross Product", lambda a, b, c, s, i: _cross(a, b)),
    "project": ("Project", lambda a, b, c, s, i: _project(a, b)),
    "reflect": ("Reflect", lambda a, b, c, s, i: _reflect(a, b)),
    "refract": ("Refract", lambda a, b, c, s, i: _refract(a, b, i)),
    "faceforward": (
        "Faceforward",
        lambda a, b, c, s, i: a if _dot(c, b) < 0 else _scale(a, -1),
    ),
    "dot_product": ("Dot Product", lambda a, b, c, s, i: _dot(a, b)),
    "distance": (
        "Distance",
        lambda a, b, c, s, i: _length(_each(lambda x, y: x - y)(a, b)),
    ),
    "length": ("Length", lambda a, b, c, s, i: _length(a)),
    "scale": ("Scale", lambda a, b, c, s, i: _scale(a, s)),
    "normalize": ("Normalize", lambda a, b, c, s, i: _normalize(a)),
    "absolute": ("Absolute", _unary(abs)),
    "power": ("Power", lambda a, b, c, s, i: _each(_power)(a, b)),
    "sign": ("Sign", _unary(lambda x: float((x > 0) - (x < 0)))),
    "minimum": ("Minimum", lambda a, b, c, s, i: _each(min)(a, b)),
    "maximum": ("Maximum", lambda a, b, c, s, i: _each(max)(a, b)),
    "floor": ("Floor", _unary(lambda x: float(math.floor(x)))),
    "ceil": ("Ceil", _unary(lambda x: float(math.ceil(x)))),
    "fraction": ("Fraction", _unary(lambda x: x - math.floor(x))),
    "modulo": ("Truncated Modulo", lambda a, b, c, s, i: _each(_modulo)(a, b)),
    "wrap": (
        "Wrap",
        lambda a, b, c, s, i: [_wrap(x, y, z) for x, y, z in zip(a, b, c, strict=True)],
    ),
    "snap": ("Snap", lambda a, b, c, s, i: _each(_snap)(a, b)),
    "sine": ("Sine", _unary(math.sin)),
    "cosine": ("Cosine", _unary(math.cos)),
    "tangent": ("Tangent", _unary(math.tan)),
}

# Which operations use each input, and which give a value rather than a vector.
ONE = ["length", "normalize", "absolute", "sign", "floor", "ceil", "fraction"]
ONE += ["sine", "cosine", "tangent", "scale"]
USES_C = ["multiply_add", "faceforward", "wrap"]
VALUES = ["dot_product", "distance", "length"]


@node("math.vector_math", label="Vector Math", category="Math")
class VectorMath(Node):
    """An operation on vectors, number by number (Add, Multiply, Floor…) or
    on whole vectors (Cross Product, Normalize…). Dot Product, Distance and Length give a Value,
    the rest a Vector. A number that's undefined, such as one divided by zero, is 0."""

    dimensions = Property(options=DIMENSIONS, default="vector3")
    operation = Input(
        "enum",
        options=[(k, label) for k, (label, _) in OPERATIONS.items()],
        description="What to do with the vectors",
    )
    a = Input(TypeFrom("dimensions"), name="Vector", description="The first vector", field=True)
    b = Input(
        TypeFrom("dimensions"),
        name="Vector",
        description="The second vector: what A is divided by, projected on, reflected off…",
        usage_by_menu=("operation", [k for k in OPERATIONS if k not in ONE]),
        field=True,
    )
    c = Input(
        TypeFrom("dimensions"),
        name="Vector",
        description="The third vector: Multiply Add's addend, Wrap's minimum, Faceforward's "
        "reference",
        usage_by_menu=("operation", USES_C),
        field=True,
    )
    scale = Input(
        float,
        default=1.0,
        description="What Scale multiplies the vector by",
        usage_by_menu=("operation", "scale"),
        field=True,
    )
    ior = Input(
        float,
        default=1.45,
        name="IOR",
        description="Refract's ratio of indices of refraction",
        usage_by_menu=("operation", "refract"),
        field=True,
    )
    vector = Output(
        TypeFrom("dimensions"),
        usage_by_menu=("operation", [k for k in OPERATIONS if k not in VALUES]),
        field=GIVES,
    )
    value = Output(float, usage_by_menu=("operation", VALUES), field=GIVES)

    def run(
        self, dimensions: str, operation: str, a: Vec, b: Vec, c: Vec, scale: float, ior: float
    ) -> dict:
        n = SIZES[dimensions]
        if fields.any_field(a, b, c, scale, ior):
            made = vector_ops.vector_field(operation, n, a, b, c, scale, ior)
            gives_value = operation in VALUES
            return {
                "vector": [0.0] * n if gives_value else made,
                "value": made if gives_value else 0.0,
            }
        a, b, c = to_vector(a, n), to_vector(b, n), to_vector(c, n)
        result = OPERATIONS[operation][1](a, b, c, scale, ior)
        if isinstance(result, list):
            return {"vector": result, "value": 0.0}
        return {"vector": [0.0] * n, "value": result}


@node("math.combine_xyz", label="Combine XYZ", category="Math")
class CombineXYZ(Node):
    """A vector from its numbers: X and Y, Z for 3D and 4D, W for 4D."""

    dimensions = Property(options=DIMENSIONS, default="vector3")
    x = Input(float, name="X", description="The first number", field=True)
    y = Input(float, name="Y", description="The second number", field=True)
    z = Input(
        float, name="Z", description="The third number, for 3D and 4D", usage_by_menu=Z, field=True
    )
    w = Input(float, name="W", description="The fourth number, for 4D", usage_by_menu=W, field=True)
    vector = Output(TypeFrom("dimensions"), field=GIVES)

    def run(self, dimensions: str, x: float, y: float, z: float, w: float) -> dict:
        n = SIZES[dimensions]
        if fields.any_field(*[x, y, z, w][:n]):
            return {"vector": vector_ops.combined(n, [x, y, z, w][:n])}
        return {"vector": [x, y, z, w][: SIZES[dimensions]]}


@node("math.separate_xyz", label="Separate XYZ", category="Math")
class SeparateXYZ(Node):
    """A vector's numbers: X and Y, Z for 3D and 4D, W for 4D."""

    dimensions = Property(options=DIMENSIONS, default="vector3")
    vector = Input(TypeFrom("dimensions"), description="The vector to take apart", field=True)
    x = Output(float, name="X", field=GIVES)
    y = Output(float, name="Y", field=GIVES)
    z = Output(float, name="Z", usage_by_menu=Z, field=GIVES)
    w = Output(float, name="W", usage_by_menu=W, field=GIVES)

    def run(self, dimensions: str, vector: Vec) -> dict:
        if fields.is_field(vector):
            return {"x": 0.0, "y": 0.0, "z": 0.0, "w": 0.0} | vector_ops.separate_field(
                vector, SIZES[dimensions]
            )
        x, y, z, w = to_vector(vector, 4)
        return {"x": x, "y": y, "z": z, "w": w}
