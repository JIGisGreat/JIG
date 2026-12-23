"""Field outputs and domains (docs/graph/fields.md#field-outputs): what a node works out kept on
the geometry as an anonymous attribute its output reads (the primitives' UV Map and Top, Side and
Bottom, Distribute Points on Faces' Normal and Rotation, Mesh Boolean's Intersecting Edges,
Capture Attribute's), and Evaluate on Domain."""

from __future__ import annotations

import numpy as np
from helpers import link, node
from test_fields_selection import INDEX, mesh_of, selection_ops  # noqa: F401
from test_geometry_boolean import cube
from test_geometry_operations import kept, placed, ran

from jig.fields import Context, captured, evaluated, made
from jig.fields import placed as placing
from jig.geometry import named, primitives
from jig.geometry.boolean import boolean
from jig.geometry.gltf_write import semantic
from jig.geometry.model import anonymous, attributes
from jig.geometry.round import cone
from jig.geometry.transform import euler, eulers, toward

FLOAT_INDEX = made("ND_convert_integer_float", in_=INDEX)


def on_domain(value, domain: str, mx_type: str = "float"):
    return made(f"JIG_evaluate_on_domain_{mx_type}", in_=value, domain=domain)


def test_evaluate_on_domain_moves_a_field_from_one_domain_to_another():
    g = primitives.grid(2.0, 1.0, 3, 2)  # two quads side by side
    points = Context(g, "point")
    got = evaluated(on_domain(FLOAT_INDEX, "face"), points, "float")
    # Each point the mean of its faces': the middle column is both's.
    x = mesh_of(g).positions[:, 0]
    assert got[x < 0].tolist() == [0, 0] and got[x > 0].tolist() == [1, 1]
    assert got[x == 0].tolist() == [0.5, 0.5]
    # A Boolean by Blender's rules: a face is true when all its points are.
    low = made("ND_ifgreater_boolean", value1=0.5, value2=made("ND_separate3_vector3",
        output="outx", in_=made("ND_position_vector3")))  # fmt: skip
    faces = evaluated(on_domain(low, "point", "boolean"), Context(g, "face"), "boolean")
    assert faces.tolist() == [True, False]
    # On its own domain it's as it was; between the mesh and instances, 0.
    same = evaluated(on_domain(FLOAT_INDEX, "point"), points, "float")
    assert same.tolist() == list(range(6))
    two = placed(g, [[0, 0, 0], [5, 0, 0]])
    across = evaluated(on_domain(FLOAT_INDEX, "point"), Context(two, "instance"), "float")
    assert across.tolist() == [0, 0]
    # Nested, each worked out in its own domain.
    twice = on_domain(on_domain(FLOAT_INDEX, "face"), "point")
    assert evaluated(twice, Context(g, "face"), "float").tolist() == [0.25, 0.75]


def test_a_cone_s_top_side_and_bottom_are_blender_s():
    names = {"top": ".anonymous_t", "side": ".anonymous_s", "bottom": ".anonymous_b"}
    m = mesh_of(cone(8, 2, 1, 1.0, 1.0, 2.0, "ngon", names))
    top, side, bottom = (m.attributes[names[k]] for k in ("top", "side", "bottom"))
    assert (top.domain, side.domain, bottom.domain) == ("face", "face", "face")
    assert (top.data.sum(), side.data.sum(), bottom.data.sum()) == (1, 16, 1)
    assert not (top.data & side.data).any() and not (bottom.data & side.data).any()
    # A tip and an open end are points: the tip, and the end's ring.
    m = mesh_of(cone(8, 1, 1, 0.0, 1.0, 2.0, "none", names))
    assert m.attributes[names["top"]].domain == "point"
    tip = m.positions[m.attributes[names["top"]].data]
    assert tip.tolist() == [[0, 0, 1]]
    ring = m.attributes[names["bottom"]]
    assert ring.domain == "point" and ring.data.sum() == 8
    assert (m.positions[ring.data][:, 2] == -1).all()
    # Asked for none, none is kept.
    assert not any(anonymous(k) for k in mesh_of(cone(8, 1, 1, 1, 1, 2, "ngon")).attributes)


def test_capture_attribute_keeps_what_was_there_while_the_geometry_changes(ops, tmp_path):
    line = kept(ops, primitives.line(np.zeros(3), np.array([1.0, 0, 0]), 4))
    nodes = [
        node("p", "geometry.position"),
        node("c", "geometry.capture_attribute", properties={"data_type": "vector3"},
             values={"geometry": line}),
        node("s", "geometry.set_position", values={"offset": [0, 0, 5]}),
        node("n", "geometry.store_named_attribute", properties={"data_type": "vector3"},
             values={"name": "was"}),
    ]  # fmt: skip
    links = [
        link("p", "position", "c", "value"),
        link("c", "geometry", "s", "geometry"),
        link("s", "geometry", "n", "geometry"),
        link("c", "attribute", "n", "value"),
    ]
    _, g = ran(ops, tmp_path, nodes, links)
    m = mesh_of(g)
    assert m.positions[:, 2].tolist() == [5, 5, 5, 5]
    assert m.attributes["was"].data[:, 2].tolist() == [0, 0, 0, 0]
    assert m.attributes["was"].data[:, 0].tolist() == [0, 1, 2, 3]
    # Kept anonymously: on the geometry, but never listed or written.
    hidden = [k for k in m.attributes if anonymous(k)]
    assert len(hidden) == 1 and semantic(hidden[0], m.attributes[hidden[0]]) is None
    assert {a["name"] for a in attributes(g)} == {"position", "was"}
    assert mesh_of(named.removed(g, named.matching("*", True))).attributes.keys() >= set(hidden)
    # Its Attribute unlinked, nothing is captured: the geometry passes as it came.
    plain = [node("n", "geometry.capture_attribute", values={"geometry": line})]
    value, g = ran(ops, tmp_path, plain, [])
    assert value == line and not any(anonymous(k) for k in mesh_of(g).attributes)


def test_a_primitive_s_uv_map_is_a_field(ops, tmp_path):
    nodes = [
        node("g", "geometry.grid"),
        node("n", "geometry.store_named_attribute", properties={"data_type": "vector3"},
             values={"name": "uv", "domain": "corner"}),
    ]  # fmt: skip
    links = [link("g", "mesh", "n", "geometry"), link("g", "uv_map", "n", "value")]
    _, g = ran(ops, tmp_path, nodes, links)
    m = mesh_of(g)
    uv = m.attributes["uv"].data
    assert np.allclose(uv[:, :2], m.attributes["UVMap"].data) and not uv[:, 2].any()


def test_distributed_points_face_their_faces():
    names = {"normal": ".anonymous_n", "rotation": ".anonymous_r"}
    up = mesh_of(placing.spread(primitives.grid(2.0, 2.0, 3, 3), lambda _: None, True, 50.0, 0,
        named=names))  # fmt: skip
    assert np.allclose(up.attributes[names["normal"]].data, [0, 0, 1])
    assert np.allclose(up.attributes[names["rotation"]].data, 0)
    box = mesh_of(placing.spread(primitives.cube(np.ones(3), 2, 2, 2), lambda _: None, True,
        200.0, 3, named=names))  # fmt: skip
    normal = box.attributes[names["normal"]].data.astype(np.float64)
    # Each the face it's on: out along the axis it's furthest along.
    p = box.positions
    out = np.zeros_like(normal)
    axis = np.abs(p).argmax(axis=1)
    out[np.arange(len(p)), axis] = np.sign(p[np.arange(len(p)), axis])
    assert np.allclose(normal, out, atol=1e-6)
    # Rotation turns Z to the normal, as Instance on Points takes it.
    z = eulers(box.attributes[names["rotation"]].data)[:, :, 2]
    assert np.allclose(z, normal, atol=1e-5)


def test_rotations_toward_a_normal_turn_z_to_it():
    n = np.random.default_rng(1).normal(size=(500, 3))
    n = np.vstack([n / np.linalg.norm(n, axis=1, keepdims=True), [[0, 0, 1], [0, 0, -1]]])
    assert np.allclose(eulers(toward(n))[:, :, 2], n, atol=1e-9)
    assert np.allclose(toward(np.array([[1.0, 0, 0], [0, 1, 0]])), [[90, 0, 90], [-90, 0, 0]])
    # A turn about Y takes X toward -Z, as a right hand turns.
    assert np.allclose(euler(np.array([0.0, 90, 0])) @ [1, 0, 0], [0, 0, -1])


def test_mesh_boolean_s_intersecting_edges_are_where_they_cut():
    m = mesh_of(boolean("union", None, [cube(size=2.0), cube((1, 1, 1), 2.0)], ".anonymous_i"))
    found = m.attributes[".anonymous_i"]
    assert found.domain == "edge" and found.data.any()
    ends = m.positions[m.edges[found.data]].reshape(-1, 3)
    # Each on both cubes' surfaces.
    assert np.allclose(np.abs(ends).max(axis=1), 1) and np.allclose(np.abs(ends - 1).max(axis=1), 1)
    apart = mesh_of(boolean("union", None, [cube(), cube((5, 0, 0))], ".anonymous_i"))
    assert not apart.attributes[".anonymous_i"].data.any()
    plain = mesh_of(boolean("union", None, [cube(), cube((5, 0, 0))]))
    assert ".anonymous_i" not in plain.attributes


def test_a_field_output_s_name_is_its_node_s():
    a, b = captured.name_for("root/c", "attribute"), captured.name_for("root/d", "attribute")
    assert a != b and anonymous(a) and a == captured.name_for("root/c", "attribute")


def test_field_outputs_in_a_workflow(ops, tmp_path):
    # Cylinder's Top as Set Position's Selection lifts its top ring.
    nodes = [
        node("c", "geometry.cylinder", values={"vertices": 8}),
        node("n", "geometry.set_position", values={"offset": [0, 0, 1]}),
    ]
    links = [link("c", "mesh", "n", "geometry"), link("c", "top", "n", "selection")]
    _, g = ran(ops, tmp_path, nodes, links)
    assert sorted(set(mesh_of(g).positions[:, 2].tolist())) == [-1, 2]
    # Distribute's Rotation turns each instance to its face; Mesh Boolean's edges a field.
    nodes = [
        node("u", "geometry.uv_sphere", values={"segments": 8, "rings": 4}),
        node("d", "geometry.distribute_points_on_faces", values={"density": 5}),
        node("i", "geometry.instance_on_points",
             values={"instance": kept(ops, primitives.cube(np.ones(3), 2, 2, 2))}),
        node("x", "geometry.cube", values={"size": [1.5, 1.5, 1.5]}),
        node("b", "geometry.mesh_boolean", properties={"operation": "union"}),
        node("n", "geometry.set_shade_smooth", values={"domain": "edge", "shade_smooth": False}),
    ]  # fmt: skip
    links = [
        link("u", "mesh", "d", "mesh"),
        link("d", "points", "i", "points"),
        link("d", "rotation", "i", "rotation"),
        link("u", "mesh", "b", "mesh_2"),
        link("x", "mesh", "b", "mesh_2"),
        link("b", "mesh", "n", "geometry"),
        link("b", "intersecting_edges", "n", "selection"),
    ]
    _, g = ran(ops, tmp_path, nodes, links)
    # The cube's corner pokes out of the sphere: the edges round it are where they cut.
    sharp = mesh_of(g).attributes["sharp_edge"].data
    assert 0 < sharp.sum() < len(sharp)
    nodes, links = nodes[:3] + [node("n", "geometry.realize_instances")], links[:3]
    _, g = ran(ops, tmp_path, nodes, [*links, link("i", "instances", "n", "geometry")])
    assert mesh_of(g).size("point") > 0
