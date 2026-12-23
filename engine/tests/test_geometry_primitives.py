"""Blender's mesh primitives and Points (docs/nodes/geometry/making-geometry.md#primitives): their
counts as Blender's are, faces turned outward, closed shapes closed, Blender's UV layouts, and
values refused as Blender's node refuses them."""

from __future__ import annotations

import numpy as np
import pytest
from helpers import link, make_ops, node, sock
from test_files import SETTINGS, run_root

from jig import geometry
from jig.executor import NodeError
from jig.geometry import Geometry, Mesh, primitives, round


@pytest.fixture(name="ops")
def geometry_ops(tmp_path):
    return make_ops(tmp_path, SETTINGS)


def made(ops, tmp_path, kind: str, output: str = "mesh", **values) -> tuple[dict, Mesh]:
    out, _ = run_root(
        [node("p", f"geometry.{kind}", values=values)],
        [link("p", output, "out", "geometry")],
        [sock("geometry", "geometry")],
        tmp_path,
        ops=ops,
    )
    value = out["geometry"]
    found = ops.geometries.find(geometry.geometry_id(value["geometry"]))
    assert found is not None
    mesh = geometry.from_bytes(found.read_bytes()).mesh
    assert mesh is not None
    return value, mesh


# Each node's defaults, counted as Blender's spreadsheet counts them: points, edges, faces.
DEFAULTS = [
    ("cube", 8, 12, 6),
    ("grid", 9, 12, 4),
    ("uv_sphere", 482, 992, 512),
    ("ico_sphere", 12, 30, 20),
    ("cylinder", 64, 96, 34),
    ("cone", 33, 64, 33),
    ("mesh_line", 10, 9, 0),
    ("mesh_circle", 32, 32, 0),
]


@pytest.mark.parametrize(("kind", "points", "edges", "faces"), DEFAULTS)
def test_each_primitive_is_as_big_as_blenders(ops, tmp_path, kind, points, edges, faces):
    value, mesh = made(ops, tmp_path, kind)
    assert (value["points"], value["edges"], value["faces"]) == (points, edges, faces)
    assert mesh.size("corner") == value["corners"]


def outward(mesh: Mesh) -> bool:
    """Whether every face turns away from the origin, its corners anticlockwise from outside."""
    p = mesh.positions.astype(float)
    for f in range(mesh.size("face")):
        corners = p[mesh.corner_verts[mesh.face_offsets[f] : mesh.face_offsets[f + 1]]]
        normal = np.cross(corners, np.roll(corners, -1, axis=0)).sum(axis=0)
        if normal @ corners.mean(axis=0) <= 0:
            return False
    return True


def closed(mesh: Mesh) -> bool:
    """Whether every edge has a face on each side, once each way."""
    following = np.arange(1, mesh.size("corner") + 1)
    following[mesh.face_offsets[1:] - 1] = mesh.face_offsets[:-1]
    a, b = mesh.corner_verts, mesh.corner_verts[following]
    forward = set(zip(a.tolist(), b.tolist(), strict=True))
    return len(forward) == len(a) and all((y, x) in forward for x, y in forward)


SOLIDS: list[tuple[str, Geometry]] = [
    ("cube", primitives.cube(np.array([2.0, 1.0, 3.0]), 3, 4, 5)),
    ("uv sphere", round.uv_sphere(12, 7, 1.5)),
    ("ico sphere", round.ico_sphere(1.0, 3)),
    ("cylinder", round.cone(9, 3, 2, 1.0, 1.0, 2.0, "ngon")),
    ("cylinder of fans", round.cone(9, 2, 3, 1.0, 1.0, 2.0, "triangle_fan")),
    ("cone", round.cone(8, 2, 2, 0.0, 1.0, 2.0, "ngon")),
    ("cone upside down", round.cone(8, 2, 2, 1.0, 0.0, 2.0, "triangle_fan")),
    ("frustum", round.cone(8, 1, 1, 0.5, 1.0, 1.0, "triangle_fan")),
]


@pytest.mark.parametrize(("name", "shape"), SOLIDS, ids=[n for n, _ in SOLIDS])
def test_solids_are_closed_and_face_outward(name, shape):
    mesh = shape.mesh
    assert mesh is not None
    assert outward(mesh) and closed(mesh)
    # Every point is used, and every edge is a face's.
    assert len(np.unique(mesh.corner_verts)) == mesh.size("point")
    assert len(geometry.model.loose_edges(mesh)) == 0


def uv_box(mesh: Mesh) -> tuple[list[float], list[float]]:
    uv = mesh.attributes[primitives.UV]
    assert uv.domain == "corner" and len(uv.data) == mesh.size("corner")
    return uv.data.min(axis=0).round(4).tolist(), uv.data.max(axis=0).round(4).tolist()


def test_uvs_are_laid_out_as_blenders():
    cube = primitives.cube(np.ones(3), 2, 2, 2).mesh
    assert cube is not None
    # A cross: the four sides around in a row across the middle, the top and bottom above and
    # below the front.
    assert uv_box(cube) == ([0.0, 0.125], [1.0, 0.875])
    uv = cube.attributes[primitives.UV].data
    top = [
        f for f in range(6) if (cube.positions[cube.corner_verts[f * 4 : f * 4 + 4], 2] > 0).all()
    ]
    assert uv[top[0] * 4 : top[0] * 4 + 4].min(axis=0).tolist() == [0.25, 0.625]
    sphere = round.uv_sphere(8, 4, 1.0).mesh
    assert sphere is not None and uv_box(sphere) == ([0.0, 0.0], [1.0, 1.0])
    # The north pole along the top.
    pole = sphere.corner_verts == 0
    assert np.allclose(sphere.attributes[primitives.UV].data[pole, 1], 1.0)
    grid = primitives.grid(2.0, 1.0, 3, 3).mesh
    assert grid is not None and uv_box(grid) == ([0.0, 0.0], [1.0, 1.0])
    cylinder = round.cone(8, 1, 1, 1.0, 1.0, 2.0, "ngon").mesh
    assert cylinder is not None and uv_box(cylinder) == ([0.0, 0.0], [1.0, 1.0])
    ico = round.ico_sphere(1.0, 2).mesh
    assert ico is not None
    # A triangle across the seam is kept whole, its UVs one piece.
    corners = ico.attributes[primitives.UV].data.reshape(-1, 3, 2)
    assert (np.ptp(corners[..., 0], axis=1) < 0.5).all()


def test_flat_shapes_line_circle_and_points(ops, tmp_path):
    plane = primitives.cube(np.array([1.0, 2.0, 3.0]), 3, 1, 2).mesh
    assert plane is not None and plane.size("face") == 2
    assert np.allclose(plane.positions[:, 1], 0) and np.ptp(plane.positions[:, 2]) == 3
    line = primitives.cube(np.array([1.0, 2.0, 3.0]), 1, 4, 1).mesh
    assert line is not None and (line.size("point"), line.size("edge")) == (4, 3)

    _, fan = made(ops, tmp_path, "mesh_circle", vertices=6, fill_type="triangle_fan")
    assert (fan.size("point"), fan.size("face")) == (7, 6)
    assert fan.positions[-1].tolist() == [0, 0, 0]
    _, ngon = made(ops, tmp_path, "mesh_circle", vertices=6, fill_type="ngon")
    assert ngon.size("face") == 1 and ngon.size("corner") == 6

    _, offsets = made(ops, tmp_path, "mesh_line", count=3, offset=[1.0, 0.0, 0.0])
    assert offsets.positions[:, 0].tolist() == [0, 1, 2]
    _, ends = made(ops, tmp_path, "mesh_line", mode="end_points", count=5, offset=[0, 0, 2])
    assert ends.positions[:, 2].tolist() == [0, 0.5, 1, 1.5, 2]
    _, stepped = made(
        ops,
        tmp_path,
        "mesh_line",
        mode="end_points",
        count_mode="resolution",
        resolution=0.75,
        offset=[0, 0, 2],
    )
    assert stepped.positions[:, 2].tolist() == [0, 0.75, 1.5]

    value, points = made(ops, tmp_path, "points", "points", count=4, position=[1, 2, 3], radius=0.5)
    assert value["points"] == 4 and value["edges"] == 0
    assert (points.positions == [1, 2, 3]).all()
    assert points.attributes["radius"].data.tolist() == [0.5] * 4


@pytest.mark.parametrize(
    ("kind", "values", "says"),
    [
        ("cube", {"vertices_x": 0}, "Vertices X is at least 1"),
        ("uv_sphere", {"rings": 1}, "Rings is at least 2"),
        ("cylinder", {"vertices": 2}, "Vertices is at least 3"),
        ("grid", {"vertices_x": 100_000, "vertices_y": 100_000}, "points, more than"),
        ("ico_sphere", {"subdivisions": 1000}, "points, more than"),
    ],
)
def test_values_blender_refuses_are_refused(ops, tmp_path, kind, values, says):
    with pytest.raises(NodeError) as e:
        made(ops, tmp_path, kind, **values)
    assert says in str(e.value)


def test_a_primitive_saves_as_gltf_with_its_uvs():
    shape = round.uv_sphere(8, 4, 1.0)
    read = geometry.read_file(geometry.write_file(shape, "glb"), "s.glb", lambda _: None)
    assert read.instances is not None
    mesh = read.instances.references[0].mesh
    assert mesh is not None and primitives.UV in mesh.attributes
