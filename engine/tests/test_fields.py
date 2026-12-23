"""Fields (docs/graph/fields.md): the value, its working out in NumPy against what the math nodes
give for one value, the geometry nodes that take one, and the compiler's refusal of one where it
can't go."""

from __future__ import annotations

import asyncio
import math
import random

import numpy as np
import pytest
from helpers import OUT, group, link, make_ops, node, sock, workflow
from test_files import SETTINGS, run_root

from jig.compiler import compile_workflow
from jig.fields import Context, evaluated, made, value
from jig.fields.scalar_ops import BOOLEAN, COMPARE, INTEGER, MATH, map_range_field
from jig.fields.vector_ops import VECTOR, random_field
from jig.geometry import primitives
from jig.geometry.model import Attribute as Attr
from jig.geometry.model import Geometry, Mesh
from jig.materials.definitions import node_defs
from jig.nodes.math import integer, scalar, vector
from jig.registry import default_registry

INDEX = made("JIG_index_integer")


@pytest.fixture(name="ops")
def fields_ops(tmp_path):
    return make_ops(tmp_path, SETTINGS)


def points(values: list[float]) -> Context:
    """A context of one point for each value, its X the value."""
    return Context(_cloud([[v, 0.0, 0.0] for v in values]), "point")


def _cloud(rows: list[list[float]]) -> Geometry:
    return Geometry(Mesh(attributes={"position": Attr("point", np.array(rows, np.float32))}))


X = made("ND_separate3_vector3", output="outx", in_=made("ND_position_vector3"))
SAMPLES = [-2.5, -1.0, -0.5, 0.0, 0.25, 1.0, 2.0, 3.75]  # as float32 holds them


def _nodedefs(v, found: set[str]) -> None:
    stack = [v]
    while stack:
        x = stack.pop()
        if value.is_field(x):
            found.update(n["nodedef"] for n in x["nodes"].values())


def test_every_definition_the_operations_name_is_materialx_s_or_jig_s():
    found: set[str] = set()
    for op in MATH.values():
        _nodedefs(op(X, X), found)
    for op in INTEGER.values():
        _nodedefs(op(INDEX, INDEX, INDEX), found)
    for op in (*COMPARE.values(), *BOOLEAN.values()):
        _nodedefs(op(X, X), found)
    for n in (2, 3, 4):
        v = made(f"ND_convert_float_vector{n}", in_=X)
        for op in VECTOR.values():
            _nodedefs(op(v, v, v, X, X, n), found)
    for t in ("float", "int", "bool", "vector2", "vector3", "vector4"):
        _nodedefs(random_field(t, INDEX, X, X, X, INDEX), found)
    assert {d for d in found if not d.startswith("JIG_")} <= set(node_defs())


@pytest.mark.parametrize("op", list(scalar.OPERATIONS))
def test_math_on_a_field_gives_what_math_gives_for_each_value(op):
    c = points(SAMPLES)
    for b in (0.0, 2.0, -1.5):
        got = evaluated(MATH[op](X, b), c, "float")
        want = [scalar.OPERATIONS[op][1](a, b) for a in SAMPLES]
        want = [0.0 if math.isnan(w) else w for w in want]
        np.testing.assert_allclose(got, want, atol=1e-6, err_msg=f"{op} by {b}")


@pytest.mark.parametrize("op", list(integer.OPERATIONS))
def test_integer_math_on_a_field_gives_what_it_gives_for_each_value(op):
    c = points([0.0] * 9)
    a = made("ND_subtract_integer", in1=INDEX, in2=4)  # -4 to 4
    for b in (3, -2, 0):
        got = evaluated(INTEGER[op](a, b, 5), c, "integer")
        want = [integer.OPERATIONS[op][1](k - 4, b, 5) for k in range(9)]
        assert list(got) == want, f"{op} by {b}"


@pytest.mark.parametrize("op", list(vector.OPERATIONS))
def test_vector_math_on_a_field_gives_what_it_gives_for_each_value(op):
    rng = random.Random(4)
    vs = [[rng.uniform(-3, 3) for _ in range(3)] for _ in range(6)]
    c = Context(_cloud(vs), "point")
    b, cc = [0.5, -2.0, 0.0], [1.0, 1.5, -0.5]
    got = evaluated(VECTOR[op](made("ND_position_vector3"), b, cc, 1.5, 1.45, 3), c, "vector3")
    out = [vector.OPERATIONS[op][1](a, b, cc, 1.5, 1.45) for a in vs]
    if op in vector.VALUES:
        got = evaluated(VECTOR[op](made("ND_position_vector3"), b, cc, 1.5, 1.45, 3), c, "float")
    np.testing.assert_allclose(got, np.array(out), rtol=1e-4, atol=1e-5, err_msg=op)


def test_compare_boolean_math_and_map_range_on_fields():
    c = points(SAMPLES)
    assert list(evaluated(COMPARE["less_equal"](X, 0.25), c, "boolean")) == [
        v <= 0.25 for v in SAMPLES
    ]
    big = COMPARE["greater"](X, 0.0)
    either = BOOLEAN["xor"](big, COMPARE["less"](X, -1.0))
    assert list(evaluated(either, c, "boolean")) == [(v > 0) != (v < -1) for v in SAMPLES]
    for how in ("linear", "stepped", "smoothstep", "smootherstep"):
        got = evaluated(map_range_field(how, [X, -1.0, 2.0, 10.0, 20.0, 4.0], True), c, "float")
        want = [scalar._map((v, -1.0, 2.0, 10.0, 20.0, 4.0), how, True) for v in SAMPLES]
        np.testing.assert_allclose(got, want, atol=1e-9, err_msg=how)


def test_random_value_gives_each_element_its_own_by_its_id_the_same_each_time():
    c = points([0.0] * 1000)
    got = evaluated(random_field("float", INDEX, 2.0, 5.0, 0.5, 7), c, "float")
    assert got.min() >= 2.0 and got.max() <= 5.0 and len(set(got.tolist())) > 990
    again = evaluated(random_field("float", INDEX, 2.0, 5.0, 0.5, 7), c, "float")
    assert (got == again).all()
    other = evaluated(random_field("float", INDEX, 2.0, 5.0, 0.5, 8), c, "float")
    assert (got != other).any()
    ints = evaluated(random_field("int", INDEX, 1, 3, 0.5, 0), c, "integer")
    assert set(ints.tolist()) == {1, 2, 3}
    yes = evaluated(random_field("bool", INDEX, 0, 1, 0.25, 0), c, "boolean")
    assert 180 < yes.sum() < 320


def test_a_link_converts_a_field_as_it_converts_one_value():
    c = points(SAMPLES)
    as_int = value.converted(X, "float", "int")
    assert list(evaluated(as_int, c, "integer")) == [int(v) for v in SAMPLES]
    as_bool = value.converted(X, "float", "bool")
    assert list(evaluated(as_bool, c, "boolean")) == [bool(v) for v in SAMPLES]
    pos = made("ND_position_vector3")
    np.testing.assert_allclose(evaluated(value.converted(pos, "vector3", "float"), c, "float"),
                               [v / 3 for v in SAMPLES])  # fmt: skip
    assert value.converted(X, "float", "float") is X


def test_what_the_geometry_has_is_read_in_the_domain_asked_for():
    g = primitives.grid(2.0, 2.0, 3, 3)
    faces = Context(g, "face")
    np.testing.assert_allclose(evaluated(made("ND_normal_vector3"), faces, "vector3"),
                               np.tile([0.0, 0.0, 1.0], (4, 1)))  # fmt: skip
    centres = evaluated(made("ND_position_vector3"), faces, "vector3")
    np.testing.assert_allclose(np.sort(centres[:, 0]), [-0.5, -0.5, 0.5, 0.5])
    uv = made("ND_geompropvalue_vector2", geomprop="UVMap", default=[0.0, 0.0])
    assert evaluated(uv, Context(g, "corner"), "vector2").shape == (16, 2)
    missing = made("ND_geompropvalue_float", geomprop="nothing", default=0.0)
    assert (evaluated(missing, faces, "float") == 0).all()
    exists = made("JIG_exists_boolean", name="UVMap")
    assert evaluated(exists, faces, "boolean").all()
    assert list(evaluated(made("JIG_id_integer"), faces, "integer")) == [0, 1, 2, 3]


def _geometry(ops, out):
    return asyncio.run(ops.geometry_of(out))


def _waves():
    """A grid, each point moved up by the sine of its X: Set Position's Offset a field."""
    return [
        node("grid", "geometry.grid", values={"vertices_x": 5, "vertices_y": 5}),
        node("pos", "geometry.position"),
        node("sep", "math.separate_xyz"),
        node("sin", "math.math", values={"operation": "sine"}),
        node("comb", "math.combine_xyz"),
        node("set", "geometry.set_position"),
    ], [
        link("grid", "mesh", "set", "geometry"),
        link("pos", "position", "sep", "vector"),
        link("sep", "x", "sin", "a"),
        link("sin", "result", "comb", "z"),
        link("comb", "vector", "set", "offset"),
        link("set", "geometry", "out", "x"),
    ]


def test_set_position_moves_each_point_by_its_own_offset(ops, tmp_path):
    nodes, links = _waves()
    out, _ = run_root(nodes, links, [sock("x", "geometry")], tmp_path, ops=ops)
    p = _geometry(ops, out["x"]).mesh.positions
    np.testing.assert_allclose(p[:, 2], np.sin(p[:, 0]), atol=1e-6)


def test_store_named_attribute_stores_each_element_s_own_value(ops, tmp_path):
    nodes = [
        node("grid", "geometry.grid", values={"vertices_x": 3, "vertices_y": 3}),
        node("index", "geometry.index"),
        node("store", "geometry.store_named_attribute",
             properties={"data_type": "int"}, values={"name": "n", "domain": "face"}),
    ]  # fmt: skip
    links = [
        link("grid", "mesh", "store", "geometry"),
        link("index", "index", "store", "value"),
        link("store", "geometry", "out", "x"),
    ]
    out, _ = run_root(nodes, links, [sock("x", "geometry")], tmp_path, ops=ops)
    a = _geometry(ops, out["x"]).mesh.attributes["n"]
    assert a.domain == "face" and a.data.tolist() == [0, 1, 2, 3]


def _issues(nodes, links, outputs):
    doc = workflow({"root": group([*nodes, OUT], links, outputs=outputs)})
    return [i.message for i in compile_workflow(doc, default_registry()).issues]


def test_a_field_where_one_value_goes_is_refused_when_it_compiles():
    nodes = [node("pos", "geometry.position"), node("t", "geometry.transform"),
             node("grid", "geometry.grid")]  # fmt: skip
    links = [
        link("grid", "mesh", "t", "geometry"),
        link("pos", "position", "t", "translation"),
        link("t", "geometry", "out", "x"),
    ]
    found = _issues(nodes, links, [sock("x", "geometry")])
    assert found == ["Transform Geometry takes one value in Translation, not a field: link it to "
                     "a node that works one out"]  # fmt: skip
    # Through a Math, which gives a field when one comes in, and out of the workflow.
    nodes = [node("i", "geometry.index"), node("m", "math.math")]
    links = [link("i", "index", "m", "a"), link("m", "result", "out", "x")]
    assert _issues(nodes, links, [sock("x", "float")]) == [
        "The workflow's output x can't be a field"
    ]
    # Math given one value gives one value.
    nodes = [node("m", "math.math")]
    assert _issues(nodes, [link("m", "result", "out", "x")], [sock("x", "float")]) == []


def test_a_switch_of_a_type_no_field_is_refuses_one_when_it_compiles():
    index = node("i", "geometry.index")
    for data_type, refused in (("string", True), ("float", False)):
        sw = node("s", "logic.switch", properties={"data_type": data_type})
        links = [link("i", "index", "s", "true"), link("s", "output", "out", "x")]
        found = _issues([index, sw], links, [sock("x", data_type)])
        assert any(m.startswith("Switch takes one value in True") for m in found) == refused


def test_a_zone_s_items_refuse_a_field_its_body_may_use_one(ops, tmp_path):
    state = [{"id": "g", "name": "Geometry", "type": "geometry"}]
    nodes = [
        node("grid", "geometry.grid", values={"vertices_x": 3, "vertices_y": 3}),
        node("ri", "logic.repeat_input", pair="ro", values={"iterations": 2}),
        node("ro", "logic.repeat_output", items={"state": state}),
        node("pos", "geometry.position"),
        node("up", "math.vector_math", values={"operation": "scale", "scale": 0.5}),
        node("set", "geometry.set_position"),
    ]
    links = [
        link("grid", "mesh", "ri", "g"),
        link("ri", "g", "set", "geometry"),
        link("pos", "position", "up", "a"),
        link("up", "vector", "set", "offset"),
        link("set", "geometry", "ro", "g"),
        link("ro", "g", "out", "x"),
    ]
    out, _ = run_root(nodes, links, [sock("x", "geometry")], tmp_path, ops=ops)
    p = _geometry(ops, out["x"]).mesh.positions
    np.testing.assert_allclose(np.abs(p[:, 0]).max(), 1.125)  # 0.5 × 1.5 × 1.5
    state = [{"id": "f", "name": "Value", "type": "float"}]
    nodes = [
        node("ri", "logic.repeat_input", pair="ro"),
        node("ro", "logic.repeat_output", items={"state": state}),
        node("i", "geometry.index"),
        node("m", "math.math"),
    ]
    links = [
        link("i", "index", "m", "a"),
        link("m", "result", "ro", "f"),
        link("ro", "f", "out", "x"),
    ]
    assert len(_issues(nodes, links, [sock("x", "float")])) == 1


def test_a_million_points_moved_by_a_field_in_a_moment():
    g = primitives.grid(10.0, 10.0, 1000, 1000)
    from jig.fields import applied

    offset = VECTOR["scale"](made("ND_normal_vector3"), 0, 0, MATH["sine"](X, 0), 0, 3)
    import time

    t = time.perf_counter()
    moved = applied.set_position(g, None, offset)
    took = time.perf_counter() - t
    assert moved.mesh is not None and len(moved.mesh.positions) == 1_000_000
    assert took < 5, took
