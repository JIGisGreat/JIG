"""The math nodes and the vector types (docs/nodes/math.md#vectors)."""

import pytest
from helpers import link, node, run_root, sock
from test_registry import _node_desc

from jig import default_registry
from jig.agents import Param, param_schema
from jig.nodes.math.integer import _power
from jig.types import coerce, colour_channels, convert

V3 = {"properties": {"dimensions": "vector3"}}


def vector_math(tmp_path, operation, a, b=(0, 0, 0), c=(0, 0, 0), dims="vector3", **values):
    out, _ = run_root(
        [
            node(
                "m",
                "math.vector_math",
                properties={"dimensions": dims},
                values={"operation": operation, "a": list(a), "b": list(b), "c": list(c), **values},
            )
        ],
        [link("m", "vector", "out", "v"), link("m", "value", "out", "f")],
        [sock("v", dims), sock("f", "float")],
        tmp_path,
    )
    return out


@pytest.mark.parametrize(
    ("value", "src", "dst", "expected"),
    [
        # A number fills every component, as Blender's float to vector.
        (2.5, "float", "vector3", [2.5, 2.5, 2.5]),
        (True, "bool", "vector2", [1.0, 1.0]),
        # A vector to a number is its components' mean, to a boolean whether any isn't 0.
        ([1.0, 2.0, 6.0], "vector3", "float", 3.0),
        ([0.0, 0.0], "vector2", "bool", False),
        # Between dimensions, cut or filled with zeros.
        ([1.0, 2.0, 3.0, 4.0], "vector4", "vector2", [1.0, 2.0]),
        ([1.0, 2.0], "vector2", "vector4", [1.0, 2.0, 0.0, 0.0]),
        # A colour's channels from 0 to 1, alpha for 4D; and back, opaque without a w.
        ("#ff000080", "colour", "vector4", [1.0, 0.0, 0.0, 128 / 255]),
        ("#00ff00ff", "colour", "vector3", [0.0, 1.0, 0.0]),
        ("#0f08", "colour", "vector4", [0.0, 1.0, 0.0, 136 / 255]),
        ("#00f", "colour", "vector4", [0.0, 0.0, 1.0, 1.0]),
        ("black", "colour", "vector4", [0.0, 0.0, 0.0, 1.0]),
        ([1.0, 0.5, 2.0], "vector3", "colour", "#ff80ffff"),
        # JSON: a list or an object's x, y, z and w, anything not a number 0.
        ([1, "two", 3], "json", "vector3", [1.0, 0.0, 3.0]),
        ({"x": 1, "y": 2}, "json", "vector3", [1.0, 2.0, 0.0]),
        ([1.0, 2.0], "vector2", "string", "[1.0, 2.0]"),
    ],
)
def test_vectors_convert_as_blender_s_do(value, src, dst, expected):
    assert convert(value, src, dst) == expected


@pytest.mark.parametrize(
    ("value", "channels"),
    [
        ("#f00", (255, 0, 0, 255)),
        ("#f008", (255, 0, 0, 136)),
        ("#204080", (32, 64, 128, 255)),
        (" #20408000 ", (32, 64, 128, 0)),
        ("#ff", None),
        ("#12345", None),
        ("#ggg", None),
        ("black", None),
        (None, None),
    ],
)
def test_a_colour_is_read_in_each_of_its_forms(value, channels):
    assert colour_channels(value) == channels


def test_a_vector_widget_value_is_coerced_to_its_dimensions():
    assert coerce([1, 2], "vector3") == [1.0, 2.0, 0.0]
    assert coerce([1, 2, 3, 4], "vector2") == [1.0, 2.0]
    assert all(isinstance(x, float) for x in coerce([1, 2], "vector2"))


@pytest.mark.parametrize(
    ("operation", "args", "vector", "value"),
    [
        ("add", {"a": (1, 2, 3), "b": (1, 1, 1)}, [2.0, 3.0, 4.0], 0.0),
        ("divide", {"a": (1, 2, 3), "b": (2, 0, 1)}, [0.5, 0.0, 3.0], 0.0),
        ("multiply_add", {"a": (1, 2, 3), "b": (2, 2, 2), "c": (1, 0, 0)}, [3.0, 4.0, 6.0], 0.0),
        ("cross_product", {"a": (1, 0, 0), "b": (0, 1, 0)}, [0.0, 0.0, 1.0], 0.0),
        ("project", {"a": (1, 1, 0), "b": (2, 0, 0)}, [1.0, 0.0, 0.0], 0.0),
        ("reflect", {"a": (1, -1, 0), "b": (0, 1, 0)}, [1.0, 1.0, 0.0], 0.0),
        ("faceforward", {"a": (0, 0, 1), "b": (0, 0, 1), "c": (0, 0, 1)}, [0.0, 0.0, -1.0], 0.0),
        ("dot_product", {"a": (1, 2, 3), "b": (4, 5, 6)}, [0.0, 0.0, 0.0], 32.0),
        ("distance", {"a": (1, 1, 1), "b": (1, 4, 5)}, [0.0, 0.0, 0.0], 5.0),
        ("length", {"a": (3, 4, 0)}, [0.0, 0.0, 0.0], 5.0),
        ("scale", {"a": (1, 2, 3), "scale": 2.0}, [2.0, 4.0, 6.0], 0.0),
        ("normalize", {"a": (0, 0, 0)}, [0.0, 0.0, 0.0], 0.0),
        ("normalize", {"a": (0, 3, 4)}, [0.0, 0.6, 0.8], 0.0),
        ("wrap", {"a": (5, -1, 0.5), "b": (2, 2, 2), "c": (0, 0, 0)}, [1.0, 1.0, 0.5], 0.0),
        ("snap", {"a": (2.7, -0.5, 1), "b": (1, 1, 0)}, [2.0, -1.0, 0.0], 0.0),
        ("fraction", {"a": (1.25, -0.25, 0)}, [0.25, 0.75, 0.0], 0.0),
    ],
)
def test_vector_math(tmp_path, operation, args, vector, value):
    out = vector_math(tmp_path, operation, **args)
    assert out["v"] == pytest.approx(vector)
    assert out["f"] == pytest.approx(value)


def test_vector_math_works_in_each_dimension(tmp_path):
    out = vector_math(tmp_path, "add", (1, 2), (3, 4), dims="vector2")
    assert out["v"] == [4.0, 6.0]
    out = vector_math(tmp_path, "length", (1, 1, 1, 1), dims="vector4")
    assert out["f"] == 2.0
    # The cross product is 3D's: a 2D one has nothing left once z is dropped.
    assert vector_math(tmp_path, "cross_product", (1, 0), (0, 1), dims="vector2")["v"] == [0, 0]


def test_refract_bends_and_reflects_totally_past_the_critical_angle(tmp_path):
    straight = vector_math(tmp_path, "refract", (0, 0, -1), (0, 0, 1), ior=1.0)
    assert straight["v"] == pytest.approx([0.0, 0.0, -1.0])
    grazing = vector_math(tmp_path, "refract", (1, 0, -0.01), (0, 0, 1), ior=1.5)
    assert grazing["v"] == [0.0, 0.0, 0.0]


def test_combine_and_separate_xyz_follow_their_dimensions(tmp_path):
    out, _ = run_root(
        [
            node(
                "c",
                "math.combine_xyz",
                properties={"dimensions": "vector2"},
                values={"x": 1.0, "y": 2.0, "z": 9.0},
            ),
            node("s", "math.separate_xyz", properties={"dimensions": "vector4"}),
        ],
        [
            link("c", "vector", "out", "v"),
            # 2D into 4D fills z and w with zeros.
            link("c", "vector", "s", "vector"),
            link("s", "x", "out", "x"),
            link("s", "w", "out", "w"),
        ],
        [sock("v", "vector2"), sock("x", "float"), sock("w", "float")],
        tmp_path,
    )
    assert out == {"v": [1.0, 2.0], "x": 1.0, "w": 0.0}


def test_a_number_linked_into_a_vector_fills_it_and_a_vector_into_a_number_averages(tmp_path):
    out, _ = run_root(
        [
            node("n", "input.value", values={"value": 2.0}),
            node("v", "input.vector", **V3, values={"vector": [1, 2, 6]}),
            node("m", "math.vector_math", **V3, values={"operation": "add"}),
        ],
        [
            link("n", "value", "m", "a"),
            link("v", "vector", "m", "b"),
            link("m", "vector", "out", "sum"),
            link("v", "vector", "out", "mean"),
        ],
        [sock("sum", "vector3"), sock("mean", "float")],
        tmp_path,
    )
    assert out == {"sum": [3.0, 4.0, 8.0], "mean": 3.0}


def test_sockets_say_which_dimensions_and_operations_use_them():
    """usage_by_menu names a property as well as an enum input, and hides outputs too
    (docs/graph/nodes/menus-and-panels.md#inputs-a-menu-uses)."""
    sep = _node_desc(default_registry(), "math.separate_xyz")
    outs = {o["id"]: o for o in sep["outputs"]}
    assert outs["w"]["usage_by_menu"] == {"menu": "dimensions", "values": ["vector4"]}
    assert "usage_by_menu" not in outs["x"]
    vm = _node_desc(default_registry(), "math.vector_math")
    value = next(o for o in vm["outputs"] if o["id"] == "value")
    assert value["usage_by_menu"]["values"] == ["dot_product", "distance", "length"]


def test_a_model_gives_a_vector_as_a_list_of_its_numbers():
    schema = param_schema(Param(name="v", socket="v", type="vector2"))
    assert schema == {"type": "array", "items": {"type": "number"}, "minItems": 2, "maxItems": 2}


def integer_math(tmp_path, operation, a=0, b=0, c=0):
    out, _ = run_root(
        [node("m", "math.integer_math", values={"operation": operation, "a": a, "b": b, "c": c})],
        [link("m", "result", "out", "v")],
        [sock("v", "int")],
        tmp_path,
    )
    return out["v"]


@pytest.mark.parametrize(
    ("operation", "args", "expected"),
    [
        ("add", (2, 3), 5),
        ("multiply_add", (2, 3, 4), 10),
        # Divide drops the remainder toward zero, as C's; the rounding divisions round as named.
        ("divide", (-7, 2), -3),
        ("divide", (7, 0), 0),
        ("divide_floor", (-7, 2), -4),
        ("divide_ceil", (-7, 2), -3),
        ("divide_ceil", (7, 2), 4),
        ("divide_round", (7, 2), 4),
        ("divide_round", (-7, 2), -4),
        ("divide_round", (5, 3), 2),
        # Truncated has the sign of A, floored that of B.
        ("modulo", (-7, 3), -1),
        ("floored_modulo", (-7, 3), 2),
        ("floored_modulo", (7, 0), 0),
        ("absolute", (-4,), 4),
        ("negate", (4,), -4),
        ("sign", (-9,), -1),
        ("power", (2, 10), 1024),
        ("power", (2, -1), 0),
        ("power", (-1, -3), -1),
        ("power", (0, -1), 0),
        ("minimum", (3, -2), -2),
        ("gcd", (12, -18), 6),
        ("lcm", (4, 6), 12),
    ],
)
def test_integer_math(tmp_path, operation, args, expected):
    assert integer_math(tmp_path, operation, *args) == expected


def test_a_power_too_big_for_64_bits_stops_at_the_largest_or_smallest():
    # Not hours of arithmetic. (A run's results past 2**53 are shown as text.)
    assert _power(10, 10**9) == 2**63 - 1
    assert _power(-2, 10**9 + 1) == -(2**63)
    assert _power(-2, 10**9) == 2**63 - 1
    assert _power(2, 62) == 2**62


def test_integer_math_hides_the_values_an_operation_doesnt_use():
    desc = _node_desc(default_registry(), "math.integer_math")
    ins = {i["id"]: i for i in desc["inputs"]}
    assert "absolute" not in ins["b"]["usage_by_menu"]["values"]
    assert ins["c"]["usage_by_menu"]["values"] == ["multiply_add"]
    assert desc["outputs"][0]["type"] == "int"


def one_node(tmp_path, type_, out_type, output, data_type="float", **values):
    out, _ = run_root(
        [node("n", type_, properties={"data_type": data_type}, values=values)],
        [link("n", output, "out", "v")],
        [sock("v", out_type)],
        tmp_path,
    )
    return out["v"]


def map_range(tmp_path, data_type="float", out_type="float", **values):
    return one_node(tmp_path, "math.map_range", out_type, "result", data_type, **values)


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        ({"value": 0.5, "to_max": 10.0}, 5.0),
        # Clamped by default; From Min = From Max gives To Min.
        ({"value": 2.0, "to_max": 10.0}, 10.0),
        ({"value": 2.0, "to_max": 10.0, "clamp": False}, 20.0),
        ({"value": 0.5, "from_max": 0.0, "to_min": 3.0}, 3.0),
        # Stepped Linear: Steps equal steps, as Blender's floor(t × (steps + 1)) / steps.
        ({"interpolation": "stepped", "value": 0.3, "steps": 4.0}, 0.25),
        ({"interpolation": "stepped", "value": 0.3, "steps": 0.0}, 0.0),
        # The smooth steps ease, and never leave the range, so Clamp doesn't apply.
        ({"interpolation": "smoothstep", "value": 0.25}, 0.15625),
        ({"interpolation": "smootherstep", "value": 0.25}, 0.103515625),
        ({"interpolation": "smoothstep", "value": 2.0, "clamp": False}, 1.0),
    ],
)
def test_map_range(tmp_path, values, expected):
    assert map_range(tmp_path, **values) == pytest.approx(expected)


def test_map_range_works_on_integers_and_vectors(tmp_path):
    # An integer result is rounded, halves away from zero.
    assert map_range(tmp_path, "int", "int", value=1, from_max=4, to_max=10) == 3
    assert map_range(tmp_path, "int", "int", value=1, from_max=4, to_max=-10) == -3
    out = map_range(
        tmp_path, "vector3", "vector3", value=[0.5, 2.0, 1.0], from_max=[1, 4, 2], to_max=10.0
    )
    assert out == pytest.approx([5.0, 5.0, 5.0])


def test_a_property_typed_default_fits_its_type():
    """A number default fills a vector and is an integer for Integer
    (docs/graph/nodes/writing-nodes.md#socket-types-driven-by-a-property)."""
    reg = default_registry()
    spec = reg.nodes["math.map_range"]
    from_max = next(i for i in spec.inputs if i.id == "from_max")
    assert reg.input_default(spec, from_max, {"data_type": "vector2"}) == [1.0, 1.0]
    assert reg.input_default(spec, from_max, {"data_type": "int"}) == 1
    assert reg.input_default(spec, from_max, {}) == 1.0


def random_value(tmp_path, data_type="float", out_type="float", **values):
    return one_node(tmp_path, "math.random_value", out_type, "value", data_type, **values)


def test_random_value_by_data_type(tmp_path):
    # Float keeps the numbers seeds gave before data types.
    import random

    assert random_value(tmp_path, seed=7) == random.Random(7).uniform(0.0, 1.0)
    ints = {random_value(tmp_path, "int", "int", min=3, max=1, seed=s) for s in range(60)}
    assert ints == {1, 2, 3}
    v = random_value(tmp_path, "vector3", "vector3", min=[0, 10, 5], max=[1, 11, 5], seed=3)
    assert 0 <= v[0] <= 1 and 10 <= v[1] <= 11 and v[2] == 5
    assert random_value(tmp_path, "bool", "bool", probability=1.0, seed=3) is True
    assert random_value(tmp_path, "bool", "bool", probability=0.0, seed=3) is False
    flips = [random_value(tmp_path, "bool", "bool", seed=s) for s in range(40)]
    assert True in flips and False in flips


def test_random_value_and_map_range_hide_what_their_types_dont_use():
    rv = {i["id"]: i for i in _node_desc(default_registry(), "math.random_value")["inputs"]}
    assert "bool" not in rv["max"]["usage_by_menu"]["values"]
    assert rv["probability"]["usage_by_menu"] == {"menu": "data_type", "values": ["bool"]}
    assert rv["max"]["default"] == 1.0
    mr = {i["id"]: i for i in _node_desc(default_registry(), "math.map_range")["inputs"]}
    assert mr["steps"]["usage_by_menu"]["values"] == ["stepped"]
    assert mr["clamp"]["usage_by_menu"]["values"] == ["linear", "stepped"]
