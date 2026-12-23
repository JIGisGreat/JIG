"""Blender's geometry operations and instance nodes
(docs/nodes/geometry/making-geometry.md#transforms): Transform Geometry, Join Geometry, Bounding
Box, Set Position, Realize Instances, and Translate, Rotate and Scale Instances, as Blender's move,
join and realize."""

from __future__ import annotations

import numpy as np
import pytest
from helpers import link, make_ops, node, sock
from test_files import SETTINGS, run_root

from jig import geometry
from jig.geometry import (
    Attribute,
    Geometry,
    Instances,
    Mesh,
    domains,
    join,
    primitives,
    round,
    transform,
)


@pytest.fixture(name="ops")
def operations_ops(tmp_path):
    return make_ops(tmp_path, SETTINGS)


def ran(ops, tmp_path, nodes, links, output="geometry") -> tuple[dict, Geometry]:
    out, _ = run_root(
        nodes, [*links, link("n", output, "out", "geometry")], [sock("geometry", "geometry")],
        tmp_path, ops=ops,
    )  # fmt: skip
    value = out["geometry"]
    found = ops.geometries.find(geometry.geometry_id(value["geometry"]))
    assert found is not None
    return value, geometry.from_bytes(found.read_bytes())


def kept(ops, g: Geometry) -> dict:
    return ops.keep_geometry(g)


def placed(ref: Geometry, offsets, attrs=None) -> Geometry:
    """Instances of `ref`, each moved by one of `offsets`."""
    n = len(offsets)
    t = np.tile(np.eye(4, dtype=np.float32), (n, 1, 1))
    t[:, :3, 3] = offsets
    return Geometry(
        instances=Instances(
            [ref], np.zeros(n, np.int32), t, [f"i{k}" for k in range(n)], attrs or {}
        )
    )


def test_transform_geometry_scales_turns_then_moves(ops, tmp_path):
    cube = kept(ops, primitives.cube(np.array([2.0, 1.0, 1.0]), 2, 2, 2))
    _, made = ran(ops, tmp_path, [node("n", "geometry.transform", values={
        "geometry": cube, "translation": [0, 0, 5], "rotation": [0, 0, 90], "scale": [1, 3, 1],
    })], [])  # fmt: skip
    assert made.mesh is not None
    p = made.mesh.positions
    # 2 by 3 after scaling, turned a quarter about Z: 3 by 2, then up 5.
    assert np.allclose(p.min(axis=0), [-1.5, -1, 4.5]) and np.allclose(p.max(axis=0), [1.5, 1, 5.5])
    # Unchanged, the value passes through as it came.
    out, _ = run_root(
        [node("n", "geometry.transform", values={"geometry": cube})],
        [link("n", "geometry", "out", "geometry")],
        [sock("geometry", "geometry")],
        tmp_path,
        ops=ops,
    )  # fmt: skip
    assert out["geometry"] == cube


def test_transforming_turns_normals_and_places_instances():
    m = transform.matrix(np.array([1.0, 2, 3]), np.array([90.0, 0, 0]), np.array([1.0, 1, -1]))
    mesh = primitives.grid(1, 1, 2, 2).mesh
    assert mesh is not None
    mesh.attributes["custom_normal"] = Attribute("point", np.tile([0, 0, 1.0], (4, 1)))
    moved = transform.transformed(Geometry(mesh=mesh), m).mesh
    assert moved is not None
    # Up, mirrored on Z, is down; down, turned a quarter about X, is +Y.
    assert np.allclose(moved.attributes["custom_normal"].data, [0, 1, 0], atol=1e-6)
    g = transform.transformed(placed(Geometry(mesh=mesh), [[1, 0, 0]]), m)
    assert g.instances is not None
    assert np.allclose(g.instances.transforms[0][:3, 3], [2, 2, 3])


def test_join_geometry_keeps_each_parts_attributes_and_materials():
    cube = primitives.cube(np.ones(3), 2, 2, 2)
    points = primitives.points(2, np.zeros(3), 0.5)
    assert cube.mesh is not None and points.mesh is not None
    cube.mesh.materials = ["red"]
    cube.mesh.attributes["material_index"] = Attribute("face", np.zeros(6, np.int32))
    # The same name a point's in one, a corner's in the other: a corner's in both.
    points.mesh.attributes[primitives.UV] = Attribute("point", np.array([[0.1, 0.2]] * 2))
    joined = join.join([points, cube]).mesh
    assert joined is not None
    assert (joined.size("point"), joined.size("face")) == (10, 6)
    assert joined.attributes[primitives.UV].domain == "corner"
    radius = joined.attributes["radius"].data
    assert radius.tolist() == [0.5, 0.5] + [0.0] * 8
    # The points' part has no materials: an empty slot, as Blender gives it.
    assert joined.materials == ["", "red"]
    assert joined.attributes["material_index"].data.tolist() == [1] * 6
    assert joined.corner_verts.min() == 2 and len(joined.edges) == 12


def test_join_geometry_node_joins_links_in_order(ops, tmp_path):
    value, made = ran(ops, tmp_path, [
        node("a", "geometry.cube"), node("b", "geometry.ico_sphere"),
        node("n", "geometry.join"),
    ], [link("a", "mesh", "n", "geometry"), link("b", "mesh", "n", "geometry")])  # fmt: skip
    assert (value["points"], value["faces"]) == (8 + 12, 6 + 20)
    assert made.mesh is not None and np.allclose(made.mesh.positions[:8].max(), 0.5)


def test_join_keeps_each_placed_geometry_once():
    cube = primitives.cube(np.ones(3), 2, 2, 2)
    a, b = placed(cube, [[0, 0, 0]]), placed(cube, [[1, 0, 0], [2, 0, 0]])
    joined = join.join([a, b]).instances
    assert joined is not None and len(joined.references) == 1 and len(joined) == 3
    assert joined.names == ["i0", "i0", "i1"]


def test_realize_instances_copies_each_placed_mesh(ops, tmp_path):
    cube = primitives.cube(np.ones(3), 2, 2, 2)
    colour = {"colour": Attribute("instance", np.array([1.0, 2.0, 3.0], np.float32))}
    inner = placed(cube, [[0, 0, 0], [0, 0, 10], [0, 0, 20]], colour)
    outer = placed(inner, [[0, 0, 0], [100, 0, 0]])
    assert geometry.counts(join.realize(outer)) == {**geometry.counts(outer), "instances": 0}
    realized = join.realize(outer).mesh
    assert realized is not None
    # Each instance's attribute given to its copy's points.
    assert realized.attributes["colour"].domain == "point"
    assert (
        realized.attributes["colour"].data.tolist()
        == [1.0] * 8 + [2.0] * 8 + [3.0] * 8 + [1.0] * 8 + [2.0] * 8 + [3.0] * 8
    )
    assert np.allclose(realized.positions[-8:].mean(axis=0), [100, 0, 20])
    # Depth 0 realizes the top level only: what it placed is placed in its place.
    top = join.realize(outer, 1)
    assert top.mesh is None and top.instances is not None and len(top.instances) == 6
    assert np.allclose(top.instances.transforms[-1][:3, 3], [100, 0, 20])

    value, _ = ran(ops, tmp_path, [node("n", "geometry.realize_instances", values={
        "geometry": kept(ops, outer), "realize_all": False, "depth": 1,
    })], [])  # fmt: skip
    assert (value["points"], value["instances"]) == (48, 0)


def test_bounding_box_with_and_without_radius(ops, tmp_path):
    points = kept(ops, primitives.points(3, np.array([1.0, 2, 3]), 0.5))
    out, _ = run_root(
        [node("n", "geometry.bounding_box", values={"geometry": points})],
        [link("n", "min", "out", "low"), link("n", "max", "out", "high"),
         link("n", "bounding_box", "out", "box")],
        [sock("low", "vector3"), sock("high", "vector3"), sock("box", "geometry")],
        tmp_path, ops=ops,
    )  # fmt: skip
    assert out["low"] == [0.5, 1.5, 2.5] and out["high"] == [1.5, 2.5, 3.5]
    assert (out["box"]["points"], out["box"]["faces"]) == (8, 6)
    out, _ = run_root(
        [node("n", "geometry.bounding_box", values={"geometry": points, "use_radius": False})],
        [link("n", "min", "out", "low")], [sock("low", "vector3")], tmp_path, ops=ops,
    )  # fmt: skip
    assert out["low"] == [1.0, 2.0, 3.0]
    out, _ = run_root(
        [node("n", "geometry.bounding_box", values={"geometry": kept(ops, Geometry())})],
        [link("n", "max", "out", "high"), link("n", "bounding_box", "out", "box")],
        [sock("high", "vector3"), sock("box", "geometry")], tmp_path, ops=ops,
    )  # fmt: skip
    assert out["high"] == [0.0, 0.0, 0.0] and out["box"]["points"] == 0


def test_set_position_leaves_points_where_they_are_unless_given(ops, tmp_path):
    cube = kept(ops, primitives.cube(np.ones(3), 2, 2, 2))
    _, moved = ran(ops, tmp_path, [node("n", "geometry.set_position", values={
        "geometry": cube, "offset": [0, 0, 1],
    })], [])  # fmt: skip
    assert moved.mesh is not None and np.allclose(moved.mesh.positions[:, 2].min(), 0.5)
    _, gathered = ran(ops, tmp_path, [node("n", "geometry.set_position", values={
        "geometry": cube, "position": [1, 2, 3],
    })], [])  # fmt: skip
    assert gathered.mesh is not None and (gathered.mesh.positions == [1, 2, 3]).all()
    moved_instances = transform.set_position(placed(Geometry(), [[5, 5, 5]]), None, np.ones(3))
    assert moved_instances.instances is not None
    assert moved_instances.instances.transforms[0][:3, 3].tolist() == [6, 6, 6]


def test_translate_rotate_and_scale_instances_as_blender():
    g = placed(Geometry(mesh=Mesh()), [[1, 0, 0]])
    assert g.instances is not None
    # At X 1, turned a quarter about Z: its own X is the world's Y.
    g.instances.transforms[0][:3, :3] = transform.euler(np.array([0, 0, 90.0]))
    moved = transform.translate_instances(g, np.array([1.0, 0, 0]), local=True).instances
    assert moved is not None and np.allclose(moved.transforms[0][:3, 3], [1, 1, 0])
    moved = transform.translate_instances(g, np.array([1.0, 0, 0]), local=False).instances
    assert moved is not None and np.allclose(moved.transforms[0][:3, 3], [2, 0, 0])
    # About the world's origin, the instance at X 1 goes to Y 1.
    spun = transform.rotate_instances(g, np.array([0, 0, 90.0]), np.zeros(3), False).instances
    assert spun is not None and np.allclose(spun.transforms[0][:3, 3], [0, 1, 0])
    # About its own X (the world's Y) and its own origin: it stays put.
    own = transform.rotate_instances(g, np.array([90.0, 0, 0]), np.zeros(3), True).instances
    assert own is not None and np.allclose(own.transforms[0][:3, 3], [1, 0, 0])
    assert np.allclose(own.transforms[0][:3, :3] @ [0, 0, 1], [1, 0, 0], atol=1e-6)
    grown = transform.scale_instances(g, np.array([2.0, 1, 1]), np.zeros(3), True).instances
    assert grown is not None and np.allclose(grown.transforms[0][:3, :3] @ [1, 0, 0], [0, 2, 0])
    pushed = transform.scale_instances(g, np.array([2.0, 1, 1]), np.zeros(3), False).instances
    assert pushed is not None and np.allclose(pushed.transforms[0][:3, 3], [2, 0, 0])


def test_an_instance_node_moves_the_instances(ops, tmp_path):
    sphere = round.ico_sphere(1.0, 1)
    _, made = ran(ops, tmp_path, [node("n", "geometry.translate_instances", values={
        "instances": kept(ops, placed(sphere, [[0, 0, 0], [0, 0, 1]])), "translation": [1, 0, 0],
    })], [], output="instances")  # fmt: skip
    assert made.instances is not None and made.instances.transforms[:, 0, 3].tolist() == [1, 1]


def test_a_node_that_changes_nothing_gives_what_it_was_given(ops, tmp_path, monkeypatch):
    given = kept(ops, placed(round.ico_sphere(1.0, 1), [[0, 0, 0]]))
    writes = []
    keep = ops.keep_geometry
    monkeypatch.setattr(ops, "keep_geometry", lambda g: writes.append(g) or keep(g))
    for kind, values in (
        ("translate_instances", {"translation": [0, 0, 0]}),
        ("rotate_instances", {"rotation": [0, 0, 0], "pivot_point": [1, 2, 3]}),
        ("scale_instances", {"scale": [1, 1, 1], "centre": [1, 2, 3]}),
    ):
        value, _ = ran(ops, tmp_path, [node("n", f"geometry.{kind}", values={
            "instances": given, **values,
        })], [], output="instances")  # fmt: skip
        assert value == given and not writes, kind
    # Smooth once, a sphere made smooth again is as it was.
    smooth = kept(ops, Geometry(round.ico_sphere(1.0, 1).mesh))
    writes.clear()
    value, _ = ran(ops, tmp_path, [node("n", "geometry.set_shade_smooth", values={
        "geometry": smooth,
    })], [])  # fmt: skip
    assert value != smooth and len(writes) == 1  # Its primitive's faces were flat.
    again = kept(ops, _)
    writes.clear()
    value, _ = ran(ops, tmp_path, [node("n", "geometry.set_shade_smooth", values={
        "geometry": again,
    })], [])  # fmt: skip
    assert value == again and not writes


def test_booleans_move_between_domains_by_all_and_any():
    # Blender's rules: made of others, all of them; touching others, any.
    cube = primitives.cube(np.ones(3), 2, 2, 2).mesh
    assert cube is not None
    top = np.zeros(6, bool)
    top[0] = True
    edges = domains.adapted(cube, top, "face", "edge")
    assert edges.sum() == 4 and domains.adapted(cube, top, "face", "point").sum() == 4
    assert domains.adapted(cube, edges, "edge", "face").tolist() == top.tolist()
    assert domains.adapted(cube, edges, "edge", "corner").sum() == 4
    corners = domains.adapted(cube, top, "face", "corner")
    # Each of the face's points and edges has corners of faces that aren't on.
    assert not domains.adapted(cube, corners, "corner", "point").any()
    assert not domains.adapted(cube, corners, "corner", "edge").any()
    points = domains.adapted(cube, top, "face", "point")
    assert domains.adapted(cube, points, "point", "face").tolist() == top.tolist()
    assert domains.adapted(cube, points, "point", "edge").tolist() == edges.tolist()


def test_attributes_move_between_domains():
    quad = primitives.grid(1, 1, 2, 2).mesh
    assert quad is not None
    on_points = np.array([0.0, 1, 2, 3])
    corners = domains.adapted(quad, on_points, "point", "corner")
    assert corners.tolist() == on_points[quad.corner_verts].tolist()
    assert domains.adapted(quad, corners, "corner", "point").tolist() == on_points.tolist()
    assert domains.adapted(quad, on_points, "point", "face").tolist() == [1.5]
    assert domains.adapted(quad, np.array([True]), "face", "point").tolist() == [True] * 4
    # A Float made a Colour is grey, its alpha 1.
    assert domains.converted(np.array([0.5]), np.dtype(np.float32), 4).tolist() == [
        [0.5, 0.5, 0.5, 1]
    ]
    assert domains.converted(np.array([[255, 0, 0, 255]], np.uint8), np.dtype(np.float32), 4)[
        0
    ].tolist() == [1, 0, 0, 1]
