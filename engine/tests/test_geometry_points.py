"""Blender's points and instancing (docs/nodes/geometry/making-geometry.md#points-and-instancing):
Distribute Points on Faces, Mesh to Points and Instance on Points, as Blender's spread, convert and
place."""

from __future__ import annotations

import numpy as np
from helpers import node
from test_geometry_operations import kept, operations_ops, placed, ran  # noqa: F401

from jig.geometry import Attribute, Geometry, counts, primitives, scatter
from jig.geometry.join import join
from jig.geometry.points import each, instance_on_points, mesh_to_points

UP = np.zeros(3), np.ones(3)


def test_random_points_lie_on_the_faces_as_many_as_density_asks(ops, tmp_path):
    grid = primitives.grid(10, 10, 11, 11)
    assert grid.mesh is not None
    grid.mesh.attributes["heat"] = Attribute("point", grid.mesh.positions[:, 0].copy())
    values = {"mesh": kept(ops, grid), "density": 50.0, "seed": 3}
    _, made = ran(ops, tmp_path, [node("n", "geometry.distribute_points_on_faces",
                                       values=values)], [], output="points")  # fmt: skip
    m = made.mesh
    assert m is not None and not len(m.edges) and m.size("face") == 0
    assert abs(m.size("point") - 5000) < 250
    p = m.positions
    assert np.all(np.abs(p[:, :2]) <= 5) and np.allclose(p[:, 2], 0)
    # A point's attribute is the mesh's where it lies; it has an id and Blender's radius.
    assert np.allclose(m.attributes["heat"].data, p[:, 0], atol=1e-5)
    assert np.allclose(m.attributes["radius"].data, 0.05)
    assert len(np.unique(m.attributes["id"].data)) == m.size("point")
    # The same seed spreads them the same; another, differently.
    again = scatter.distribute(grid.mesh, 50.0, 3)
    assert np.array_equal(again.positions, p)
    assert not np.array_equal(scatter.distribute(grid.mesh, 50.0, 4).positions[:10], p[:10])


def test_a_face_changing_leaves_the_other_faces_points_where_they_were():
    grid = primitives.grid(2, 1, 3, 2).mesh
    assert grid is not None
    moved = primitives.grid(2, 1, 3, 2).mesh
    assert moved is not None
    p = moved.positions.copy()
    p[np.argmax(p[:, 0] + p[:, 1]), 2] = 1.0  # a corner of the second quad only
    moved.attributes["position"] = Attribute("point", p)
    a, b = scatter.distribute(grid, 200, 1), scatter.distribute(moved, 200, 1)
    left_a, left_b = a.positions[a.positions[:, 0] < -0.01], b.positions[b.positions[:, 0] < -0.01]
    assert len(left_a) and np.array_equal(left_a, left_b)


def test_poisson_disk_keeps_no_two_points_nearer_than_distance_min():
    grid = primitives.grid(5, 5, 2, 2).mesh
    assert grid is not None
    made = scatter.distribute(grid, 400, 0, distance=0.2)
    p = made.positions.astype(float)
    d = np.sqrt(((p[:, None] - p[None]) ** 2).sum(-1)) + np.eye(len(p)) * 9
    assert d.min() >= 0.2 - 1e-6
    # Every point taken away was near one kept: as many as fit are kept.
    full = scatter.distribute(grid, 400, 0)
    q = full.positions.astype(float)
    nearest = np.sqrt(((q[:, None] - p[None]) ** 2).sum(-1)).min(axis=1)
    assert nearest.max() < 0.2
    thinned = scatter.distribute(grid, 400, 0, distance=0.2, factor=0.5)
    assert 0.35 * len(p) < len(thinned.positions) < 0.65 * len(p)


def test_spaced_keeps_the_first_by_priority():
    p = np.array([[0, 0, 0], [0.5, 0, 0], [1, 0, 0]], float)
    assert spaced_kept(p, [0, 1, 2]) == [0, 2]
    assert spaced_kept(p, [1, 0, 2]) == [1]


def spaced_kept(p, priority) -> list[int]:
    keep = scatter.spaced(p, 0.6, np.array(priority, np.uint64))
    return np.flatnonzero(keep).tolist()


def test_mesh_to_points_makes_a_point_of_each_element():
    cube = primitives.cube(np.ones(3), 2, 2, 2)
    expect = {"vertices": 8, "edges": 12, "faces": 6, "corners": 24}
    for mode, n in expect.items():
        made = each(cube, lambda g, mode=mode: mesh_to_points(g, mode, None, 0.1))
        assert made.mesh is not None and made.mesh.size("point") == n
        assert not len(made.mesh.edges) and made.mesh.size("face") == 0
        assert np.allclose(made.mesh.attributes["radius"].data, 0.1)
    faces = each(cube, lambda g: mesh_to_points(g, "faces", None, 0.1)).mesh
    assert faces is not None
    assert np.allclose(np.sort(np.abs(faces.positions).sum(axis=1)), 0.5)
    # Given a Position, every point goes there.
    at = each(cube, lambda g: mesh_to_points(g, "vertices", np.array([1.0, 2, 3]), 0.1)).mesh
    assert at is not None and np.allclose(at.positions, [1, 2, 3])


def test_points_in_instances_are_made_where_they_are_placed():
    cube = primitives.cube(np.ones(3), 2, 2, 2)
    two = placed(cube, [[0, 0, 0], [5, 0, 0]])
    made = each(two, lambda g: mesh_to_points(g, "vertices", None, 0.1))
    assert made.instances is not None and len(made.instances) == 2
    ref = made.instances.references[0]
    assert ref.mesh is not None and ref.mesh.size("face") == 0
    assert counts(made)["points"] == 16


def test_instance_on_points_places_instance_at_each_point(ops, tmp_path):
    line = primitives.line(np.zeros(3), np.array([1.0, 0, 0]), 3)
    assert line.mesh is not None
    line.mesh.attributes["size"] = Attribute("point", np.array([1, 2, 3], np.int32))
    cube = kept(ops, primitives.cube(np.ones(3), 2, 2, 2))
    values = {"points": kept(ops, line), "instance": cube, "rotation": [0, 0, 90],
              "scale": [2, 1, 1]}  # fmt: skip
    _, made = ran(ops, tmp_path, [node("n", "geometry.instance_on_points", values=values)], [],
                  output="instances")  # fmt: skip
    n = made.instances
    assert made.mesh is None and n is not None and len(n) == 3 and len(n.references) == 1
    assert np.allclose(n.transforms[:, :3, 3], [[0, 0, 0], [1, 0, 0], [2, 0, 0]])
    # Scaled 2 on X, then turned a quarter: X goes to Y.
    assert np.allclose(n.transforms[0, :3, 0], [0, 2, 0], atol=1e-6)
    assert n.attributes["size"].data.tolist() == [1, 2, 3]
    assert counts(made)["points"] == 24


def test_picking_places_instances_by_index_wrapped_round():
    a, b = primitives.points(1, np.zeros(3), 0.1), primitives.cube(np.ones(3), 2, 2, 2)
    choices = Geometry(instances=placed(a, [[0, 0, 1]]).instances)
    assert choices.instances is not None
    both = Geometry(instances=placed(b, [[0, 0, 2]]).instances)
    pick = join([choices, both])
    line = primitives.line(np.zeros(3), np.array([1.0, 0, 0]), 4)
    made = instance_on_points(line, pick, True, None, *UP)
    assert made.instances is not None
    refs = [made.instances.references[i] for i in made.instances.reference_index]
    assert [r is a for r in refs] == [True, False, True, False]
    # The chosen instance's own placing comes under the point's.
    at = [[0, 0, 1], [1, 0, 2], [2, 0, 1], [3, 0, 2]]
    assert np.allclose(made.instances.transforms[:, :3, 3], at)
    one = instance_on_points(line, pick, True, 5, *UP)
    assert one.instances is not None and set(one.instances.reference_index.tolist()) == {1}


def test_no_points_place_nothing():
    empty = primitives.points(0, np.zeros(3), 0.1)
    made = instance_on_points(empty, primitives.cube(np.ones(3), 2, 2, 2), False, None, *UP)
    assert made.mesh is None and made.instances is None


def test_mesh_to_points_node_gives_each_face_a_point(ops, tmp_path):
    values = {"mesh": kept(ops, primitives.cube(np.ones(3), 2, 2, 2)), "mode": "faces"}
    _, made = ran(ops, tmp_path, [node("n", "geometry.mesh_to_points", values=values)], [],
                  output="points")  # fmt: skip
    assert made.mesh is not None and made.mesh.size("point") == 6
    assert np.allclose(made.mesh.attributes["radius"].data, 0.05)
