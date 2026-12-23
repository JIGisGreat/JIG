"""Selection and per-element inputs (docs/graph/fields.md#nodes-that-take-a-field): the geometry
nodes' Selection and field inputs, each element its own, attributes moved between domains as
Blender's are, and Attribute Statistic's Name migrated to a Named Attribute."""

from __future__ import annotations

import time

import numpy as np
import pytest
from helpers import link, make_ops, node
from test_files import SETTINGS
from test_geometry_operations import kept, placed, ran

from jig.fields import applied, made
from jig.fields import placed as placing
from jig.fields.scalar_ops import COMPARE
from jig.geometry import domains, join, primitives
from jig.geometry.model import Geometry, Instances, Mesh, following
from jig.migrate import migrate

INDEX = made("JIG_index_integer")
X = made("ND_separate3_vector3", output="outx", in_=made("ND_position_vector3"))


def mesh_of(g: Geometry) -> Mesh:
    assert g.mesh is not None
    return g.mesh


def instances_of(g: Geometry) -> Instances:
    assert g.instances is not None
    return g.instances


def below(k: float):
    """A Selection of the elements whose index is under `k`."""
    return COMPARE["less"](made("ND_convert_integer_float", in_=INDEX), k)


def as_vector(v):
    return made("ND_convert_float_vector3", in_=v)


@pytest.fixture(name="ops")
def selection_ops(tmp_path):
    return make_ops(tmp_path, SETTINGS)


def two_quads():
    return mesh_of(primitives.grid(2.0, 1.0, 3, 2))


def _edge_of(m, a, b):
    for i, (p, q) in enumerate(m.edges.tolist()):
        if {p, q} == {a, b}:
            return i
    raise AssertionError((a, b))


def test_attributes_move_between_domains_as_blender_s_do():
    m = two_quads()
    fo, cv = m.face_offsets, m.corner_verts
    nxt = following(fo)
    edge = np.array([_edge_of(m, cv[c], cv[nxt[c]]) for c in range(len(cv))])
    e = np.arange(m.size("edge"), dtype=np.float32)
    face = np.repeat(np.arange(2), 4)
    # An edge's to a face, the mean of the face's edges; to a corner, of the corner's two.
    got = domains.adapted(m, e, "edge", "face")
    assert got.tolist() == pytest.approx([e[edge[face == f]].mean() for f in range(2)])
    prev = np.array([c - 1 if c % 4 else c + 3 for c in range(8)])
    got = domains.adapted(m, e, "edge", "corner")
    assert got.tolist() == pytest.approx(((e[edge] + e[edge[prev]]) / 2).tolist())
    # A face's to an edge, the mean of the faces beside it: the middle edge between both.
    got = domains.adapted(m, np.array([0.0, 1.0], np.float32), "face", "edge")
    middle = int(np.intersect1d(edge[face == 0], edge[face == 1])[0])
    assert got[middle] == 0.5 and sorted(set(got.tolist())) == [0.0, 0.5, 1.0]
    # A corner's to an edge, the mean of the corners at its ends in each face beside it.
    corner = np.arange(8, dtype=np.float32)
    got = domains.adapted(m, corner, "corner", "edge")
    on = [c for c in range(8) if edge[c] == middle]
    want = np.mean([corner[c] for c in on] + [corner[nxt[c]] for c in on])
    assert got[middle] == pytest.approx(want)


def test_a_vector_or_a_colour_made_narrower_as_blender_converts():
    v = np.array([[1.0, 2.0, 6.0]], np.float32)
    assert domains.converted(v, np.dtype(np.float32), 1).tolist() == [3.0]
    assert domains.converted(v, np.dtype(np.float32), 2).tolist() == [[1.0, 2.0]]
    c = np.array([[1.0, 1.0, 1.0, 0.5]], np.float32)
    assert domains.converted(c, np.dtype(np.float32), 1).tolist() == pytest.approx([1.0])


def test_set_position_moves_only_what_selection_picks():
    g = primitives.line(np.zeros(3), np.array([1.0, 0, 0]), 4)
    moved = applied.set_position(g, None, [0.0, 0.0, 1.0], below(2))
    assert mesh_of(moved).positions[:, 2].tolist() == [1, 1, 0, 0]
    two = placed(g, [[0, 0, 0], [5, 0, 0]])
    moved = applied.set_position(two, None, [0.0, 0.0, 1.0], below(1))
    assert instances_of(moved).transforms[:, 2, 3].tolist() == [1, 0]


def test_set_shade_smooth_and_set_material_on_the_faces_selection_picks():
    g = applied.shaded(primitives.grid(2.0, 1.0, 3, 2), "face", True, True)
    sharp = mesh_of(applied.shaded(g, "face", False, below(1))).attributes["sharp_face"]
    assert sharp.data.tolist() == [True, False]
    past = COMPARE["greater"](made("ND_convert_integer_float", in_=INDEX), 0.5)
    smooth = applied.shaded(g, "face", past, True)
    assert mesh_of(smooth).attributes["sharp_face"].data.tolist() == [True, False]
    assert "sharp_face" not in mesh_of(applied.shaded(g, "face", True, True)).attributes
    some = mesh_of(applied.faces_given(g, "<m/>", below(1)))
    assert some.materials == ["", "<m/>"]
    assert some.attributes["material_index"].data.tolist() == [1, 0]
    again = mesh_of(applied.faces_given(Geometry(some), "<m/>", below(2)))
    assert again.materials == ["<m/>"] and "material_index" not in again.attributes


def test_store_named_attribute_keeps_what_selection_leaves_out():
    g = primitives.line(np.zeros(3), np.array([1.0, 0, 0]), 4)
    first = applied.stored(g, "n", "point", "float", 1.0, True)
    second = applied.stored(first, "n", "point", "float", 5.0, below(2))
    assert mesh_of(second).attributes["n"].data.tolist() == [5, 5, 1, 1]
    fresh = applied.stored(g, "m", "point", "float", 5.0, below(1))
    assert mesh_of(fresh).attributes["m"].data.tolist() == [5, 0, 0, 0]


def test_instances_moved_turned_and_scaled_each_by_its_own():
    g = placed(primitives.cube(np.ones(3), 2, 2, 2), [[0, 0, 0], [5, 0, 0], [9, 0, 0]])
    up = as_vector(made("ND_convert_integer_float", in_=INDEX))
    t = instances_of(placing.moved_instances("translate", g, below(2), up, False)).transforms
    assert t[:, 2, 3].tolist() == [0, 1, 0] and t[:, 0, 3].tolist() == [0, 6, 9]
    # Each one's own value gives what that value gives it alone.
    spin = made("ND_multiply_vector3FA", in1=up, in2=45.0)
    each = instances_of(placing.moved_instances("rotate", g, True, spin, [0.0, 0, 0], True))
    for i in range(3):
        alone = placing.moved_instances("rotate", g, True, [45.0 * i] * 3, [0.0, 0, 0], True)
        np.testing.assert_allclose(each.transforms[i], instances_of(alone).transforms[i], atol=1e-9)
    grown = placing.moved_instances("scale", g, below(1), [2.0, 2, 2], [0.0, 0, 0], True)
    assert np.diag(instances_of(grown).transforms[0])[:3].tolist() == [2, 2, 2]
    assert np.diag(instances_of(grown).transforms[1])[:3].tolist() == [1, 1, 1]


def test_realize_instances_realizes_only_what_selection_picks():
    cube = primitives.cube(np.ones(3), 2, 2, 2)
    g = placed(cube, [[0, 0, 0], [5, 0, 0], [9, 0, 0]])
    limits = placing.realize_limits(g, below(2), True, 0)
    made_ = join.realize(g, limits=limits)
    assert mesh_of(made_).size("point") == 16 and len(instances_of(made_)) == 1
    assert instances_of(made_).transforms[0, 0, 3] == 9
    nested = placed(g, [[0, 0, 0], [0, 9, 0]])
    top = join.realize(nested, limits=placing.realize_limits(nested, True, False, 0))
    assert top.mesh is None and len(instances_of(top)) == 6


def test_points_made_with_each_their_own_position_radius_and_rotation():
    p = primitives.line(np.zeros(3), np.array([1.0, 0, 0]), 4)
    radius = made("ND_convert_integer_float", in_=INDEX)
    pts = mesh_of(placing.to_points(p, "vertices", below(3), None, radius))
    assert pts.attributes["radius"].data.tolist() == [0, 1, 2]
    made_ = mesh_of(placing.points(3, as_vector(made("ND_convert_integer_float", in_=INDEX)), 0.5))
    assert made_.positions[:, 2].tolist() == [0, 1, 2]
    cube = primitives.cube(np.ones(3), 2, 2, 2)
    turn = as_vector(made("ND_multiply_float", in1=X, in2=0.0))
    on = instances_of(placing.on_points(p, cube, False, below(2), None, turn, [1.0, 1.0, 2.0]))
    assert len(on) == 2 and on.transforms[:, 2, 2].tolist() == [2, 2]
    scaled = instances_of(placing.on_points(p, cube, False, True, None, [0.0] * 3, as_vector(X)))
    assert np.diag(scaled.transforms[3])[:3].tolist() == [3, 3, 3]


def test_points_spread_only_where_selection_and_density_say():
    g = primitives.grid(2.0, 1.0, 3, 2)
    every = placing.spread(g, lambda _: None, True, 200.0, 0)
    some = placing.spread(g, lambda _: None, below(4), 200.0, 0)
    assert len(mesh_of(every).positions) > 300 and (mesh_of(some).positions[:, 0] < 0).all()
    none = placing.spread(g, lambda _: None, True, made("ND_multiply_float", in1=X, in2=0.0), 0)
    assert none.mesh is None or not none.mesh.size("point")
    thinned = placing.spread(g, lambda _: None, below(4), 400.0, 0, 0.0, 1.0)
    assert (mesh_of(thinned).positions[:, 0] < 0.5).all()


def test_selection_in_a_workflow(ops, tmp_path):
    line = kept(ops, primitives.line(np.zeros(3), np.array([1.0, 0, 0]), 4))
    nodes = [
        node("i", "geometry.index"),
        node("c", "logic.compare", values={"operation": "less", "b": 2}),
        node("n", "geometry.set_position", values={"geometry": line, "offset": [0, 0, 1]}),
    ]
    links = [link("i", "index", "c", "a"), link("c", "result", "n", "selection")]
    _, g = ran(ops, tmp_path, nodes, links)
    assert mesh_of(g).positions[:, 2].tolist() == [1, 1, 0, 0]


def test_attribute_statistic_s_name_becomes_a_named_attribute():
    doc = {
        "version": 12,
        "groups": {
            "root": {
                "nodes": [
                    {"id": "s", "type": "geometry.attribute_statistic", "position": [0, 0],
                     "properties": {"data_type": "vector3"}, "values": {"name": "UVMap"}},
                    {"id": "t", "type": "geometry.attribute_statistic", "values": {"name": ""}},
                    {"id": "u", "type": "geometry.attribute_statistic"},
                    {"id": "str", "type": "input.string"},
                ],
                "links": [{"id": "l", "from": ["str", "string"], "to": ["u", "name"]}],
            }
        },
    }  # fmt: skip
    got = migrate(doc)["groups"]["root"]
    named = {n["id"]: n for n in got["nodes"] if n["type"] == "geometry.named_attribute"}
    assert set(named) == {"s_named_1", "u_named_1"}
    assert named["s_named_1"]["values"] == {"name": "UVMap"}
    assert named["s_named_1"]["properties"] == {"data_type": "vector3"}
    ends = {(lk["from"][0], lk["to"][0], lk["to"][1]) for lk in got["links"]}
    assert ("str", "u_named_1", "name") in ends and ("s_named_1", "s", "attribute") in ends
    assert ("u_named_1", "u", "attribute") in ends
    assert "name" not in got["nodes"][0]["values"]


def test_a_selection_of_a_million_points_moves_them_in_a_moment():
    g = primitives.grid(10.0, 10.0, 1000, 1000)
    t = time.perf_counter()
    moved = applied.set_position(g, None, as_vector(X), below(500_000))
    took = time.perf_counter() - t
    assert moved.mesh is not None and took < 5, took
    instances = placed(primitives.cube(np.ones(3), 2, 2, 2), np.zeros((100_000, 3)))
    t = time.perf_counter()
    turned = placing.moved_instances("rotate", instances, True, as_vector(X), [0.0] * 3, True)
    took = time.perf_counter() - t
    assert len(instances_of(turned)) == 100_000 and took < 5, took
