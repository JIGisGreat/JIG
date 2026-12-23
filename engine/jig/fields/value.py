"""The field value (docs/graph/fields.md#the-value): a calculation a geometry node works out for
each element it changes, as Blender's fields, described as a material's inputs are, a shader value
(`materials/value_graph.py`): MaterialX's nodes by id, each its definition by name and its
inputs, a constant or a link to another node, and the output read. What's read from the geometry
is MaterialX's own (`position`, `normal`, `geompropvalue`) or JIG's (`JIG_index_integer`,
`JIG_id_integer`, `JIG_exists_boolean`, `JIG_evaluate_on_domain_*`, another domain's, and the
sampling nodes', another geometry's or other elements'), which no material can take; an operation
MaterialX hasn't is the standard nodes that make it (`scalar_ops.py`, `vector_ops.py`,
`colour_ops.py`).

JIG's sockets carry them as they carry any value; a link that converts one (an Integer into a
Float) puts it through MaterialX's Convert, or the nodes that convert as JIG does (`converted`)."""

from __future__ import annotations

from functools import cache
from typing import Any

from ..materials import values as mx
from ..materials.definitions import node_defs
from ..materials.value_graph import given, nodedef_of

# JIG's own definitions, a field's alone: their inputs and their output's type.
OWN: dict[str, tuple[tuple[str, ...], str | dict[str, str]]] = {
    "JIG_index_integer": ((), "integer"),
    "JIG_id_integer": ((), "integer"),
    "JIG_exists_boolean": (("name",), "boolean"),
    "JIG_gcd_integer": (("in1", "in2"), "integer"),
    "JIG_lcm_integer": (("in1", "in2"), "integer"),
}
# Evaluate on Domain: `in` worked out on `domain`'s elements, then moved to those it's read on.
EVALUATE = "JIG_evaluate_on_domain"
OWN |= {
    f"{EVALUATE}_{t}": (("in", "domain"), t)
    for t in ("float", "integer", "boolean", "vector2", "vector3", "color4")
}
# The sampling nodes' (docs/graph/fields.md#sampling): their inputs, and each output's type.
KINDS = ("float", "integer", "boolean", "vector2", "vector3", "color4")
for t in KINDS:
    OWN |= {
        f"JIG_evaluate_at_index_{t}": (("in", "index", "domain"), t),
        f"JIG_sample_index_{t}": (("geometry", "in", "index", "domain", "clamp"), t),
        f"JIG_sample_nearest_surface_{t}": (
            ("geometry", "in", "group_id", "position", "sample_group_id"),
            {"out": t, "is_valid": "boolean"},
        ),
        f"JIG_sample_uv_surface_{t}": (
            ("geometry", "in", "uv_map", "uv"),
            {"out": t, "is_valid": "boolean"},
        ),
        f"JIG_raycast_{t}": (
            ("geometry", "in", "interpolation", "position", "direction", "length"),
            {"out": t, "is_hit": "boolean", "hit_position": "vector3", "hit_normal": "vector3"}
            | {"hit_distance": "float"},
        ),
    }
for t in ("float", "integer", "vector3"):
    OWN[f"JIG_accumulate_{t}"] = (
        ("in", "group_id", "domain"),
        {"leading": t, "trailing": t, "total": t},
    )
OWN["JIG_sample_nearest_integer"] = (("geometry", "position", "domain"), "integer")
OWN["JIG_proximity_vector3"] = (
    ("geometry", "group_id", "position", "sample_group_id", "domain"),
    {"out": "vector3", "distance": "float", "is_valid": "boolean"},
)
# Where each input of the nodes that look elsewhere is worked out: on the geometry their
# Geometry names (`geometry`) or the one they're worked out on (`same`), in the domain named, or
# given by their `domain` input (`=`); any other input where the node is.
ELSEWHERE: dict[str, dict[str, tuple[str, str]]] = {
    EVALUATE: {"in": ("same", "=")},
    "JIG_evaluate_at_index": {"in": ("same", "=")},
    "JIG_accumulate": {"in": ("same", "="), "group_id": ("same", "=")},
    "JIG_sample_index": {"in": ("geometry", "=")},
    "JIG_sample_nearest": {},
    "JIG_sample_nearest_surface": {"in": ("geometry", "corner"), "group_id": ("geometry", "face")},
    "JIG_sample_uv_surface": {"in": ("geometry", "corner"), "uv_map": ("geometry", "corner")},
    "JIG_proximity": {"group_id": ("geometry", "=")},
    "JIG_raycast": {"in": ("geometry", "corner")},
}
# JIG's socket types a field can be, as MaterialX's types; a Colour is linear, with alpha.
TYPES: dict[str, str] = {
    "float": "float",
    "int": "integer",
    "bool": "boolean",
    "vector2": "vector2",
    "vector3": "vector3",
    "vector4": "vector4",
    "colour": "color4",
}
# Each MaterialX type's width, a scalar's 1.
WIDTHS = {"float": 1, "integer": 1, "boolean": 1, **mx.SIZES}


def is_field(value: Any) -> bool:
    return mx.is_shader_value(value)


def made(nodedef: str, output: str = "out", **inputs: Any) -> dict[str, Any]:
    """A node of the description, given its inputs (`in_` for MaterialX's `in`)."""
    return mx.node_value(nodedef, {k.removesuffix("_"): v for k, v in inputs.items()}, output)


@cache
def output_type(nodedef: str, output: str = "out") -> str:
    """The MaterialX type a definition's output is."""
    if nodedef in OWN:
        found = OWN[nodedef][1]
        return found[output] if isinstance(found, dict) else found
    found = node_defs().get(nodedef)
    if found is None:
        raise KeyError(nodedef)
    return next(p.type for p in found.outputs if p.name == output)


def type_of(value: Any, socket: str | None = None) -> str:
    """The MaterialX type a value is: a field's output's, a constant's its socket's."""
    if is_field(value):
        return output_type(nodedef_of(value), value["output"])
    if socket is not None and socket in TYPES:
        return TYPES[socket]
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, list):
        return f"vector{len(value)}"
    return "float"


def constant(value: Any, socket: str) -> Any:
    """A socket's constant as a field's input of its type: a Colour linear, with alpha."""
    return mx.constant(value, TYPES.get(socket, "float"))


def any_field(*values: Any) -> bool:
    return any(is_field(v) for v in values)


# Links between sockets a field crosses, each through MaterialX's Convert or what makes it.
def _float(v: Any, source: str) -> Any:
    """A field of a number or a vector as a float, as JIG's links make one: a vector its mean.
    A colour, which no link of JIG's makes a Float but a MaterialX input of one may be given, is
    its channels' mean, alpha too."""
    if source == "float":
        return v
    if source in ("integer", "boolean"):
        return made(f"ND_convert_{source}_float", in_=v)
    if source.startswith("color"):  # a colour's mean as its vector's
        v, source = made(f"ND_convert_{source}_vector{source[-1]}", in_=v), f"vector{source[-1]}"
    n = WIDTHS[source]
    return made(f"ND_dotproduct_{source}", in1=v, in2=[1 / n] * n)


def truncated(v: Any) -> Any:
    """A float field cut toward zero, an integer, as JIG's Float to Integer."""
    whole = made("ND_ifgreatereq_float", value1=v, value2=0.0, in1=_floor(v), in2=_ceil(v))
    return made("ND_floor_integer", in_=whole)


def _floor(v: Any) -> Any:
    return made("ND_floor_float", in_=v)


def _ceil(v: Any) -> Any:
    return made("ND_ceil_float", in_=v)


def converted(value: Any, source_socket: str, target_socket: str) -> Any:
    """A field given along a link from one socket type to another, as `types.convert` gives a
    constant; a socket type no field is passes it as it is, and the compiler refuses that link
    (docs/graph/fields.md#where-a-field-goes)."""
    if not is_field(value) or source_socket == target_socket:
        return value
    target = TYPES.get(target_socket)
    return value if target is None else retyped(value, target)


def retyped(value: Any, target: str) -> Any:
    """A field made a MaterialX type, as JIG's links convert: a vector a float by its mean, a
    float an integer cut toward zero, a number a colour grey and opaque, the rest through
    MaterialX's Convert. A MaterialX input given a field of another type takes it so."""
    if not is_field(value):
        return value
    source = type_of(value)
    if source == target:
        return value
    inner = given(value, "in")
    if nodedef_of(value) == f"ND_convert_{type_of(inner)}_{source}" and source == "color4":
        return retyped(inner, target)  # a link's Colour, made the input's own type at once
    if target == "float":
        return _float(value, source)
    if target == "integer":
        if source == "boolean":
            return made("ND_convert_boolean_integer", in_=value)
        return truncated(_float(value, source))
    if target == "boolean":
        if source == "integer":
            return made("ND_convert_integer_boolean", in_=value)
        zero = made("ND_ifequal_boolean", value1=_magnitude(value, source), value2=0.0)
        return made("ND_logical_not", in_=zero)
    if target == "color4" and source in ("float", "integer", "boolean"):
        value, source = made("ND_convert_" + source + "_color3", in_=value), "color3"
    if f"ND_convert_{source}_{target}" not in node_defs():  # a colour's vector by its vector3
        value, source = made(f"ND_convert_{source}_vector3", in_=value), "vector3"
    return made(f"ND_convert_{source}_{target}", in_=value)


def _magnitude(v: Any, source: str) -> Any:
    if source in ("float", "integer"):
        return made("ND_absval_float", in_=_float(v, source))
    if source.startswith("color"):
        v, source = made(f"ND_convert_{source}_vector{source[-1]}", in_=v), f"vector{source[-1]}"
    return made(f"ND_magnitude_{source}", in_=v)
