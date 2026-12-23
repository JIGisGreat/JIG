"""Blender's Mesh Boolean (docs/nodes/geometry/attributes-and-shading.md#booleans), with its
Manifold solver: meshes cut by one another, their attributes and materials carried through the
cut."""

from __future__ import annotations

import numpy as np
import pytest
from helpers import link, node
from test_geometry_operations import kept, operations_ops, placed, ran  # noqa: F401

from jig.executor import NodeError
from jig.geometry import Attribute, Geometry, Instances, Mesh, primitives
from jig.geometry.boolean import NotSolid, boolean, operands
from jig.geometry.join import realize
from jig.geometry.model import triangles
from jig.geometry.round import uv_sphere
from jig.geometry.transform import matrix, transformed


def cube(at=(0.0, 0.0, 0.0), size=1.0) -> Geometry:
    made = primitives.cube(np.full(3, size), 2, 2, 2)
    return transformed(made, matrix(np.array(at), np.zeros(3), np.ones(3)))


def mesh(g: Geometry) -> Mesh:
    assert g.mesh is not None
    return g.mesh


def volume(m: Mesh) -> float:
    _, corners = triangles(m)
    p = m.positions.astype(np.float64)[m.corner_verts[corners]]
    return float(np.einsum("ij,ij->i", p[:, 0], np.cross(p[:, 1], p[:, 2])).sum() / 6)


def closed(m: Mesh) -> bool:
    """Every edge between two faces, each going one way in one and back in the other."""
    cv, fo = m.corner_verts, m.face_offsets
    following = np.arange(1, len(cv) + 1)
    following[fo[1:] - 1] = fo[:-1]
    halves = set(zip(cv.tolist(), cv[following].tolist(), strict=True))
    return len(halves) == len(cv) and all((b, a) in halves for a, b in halves)


def sizes(m: Mesh) -> list[int]:
    return np.diff(m.face_offsets).tolist()


def test_each_operation_keeps_what_it_should():
    a, b = cube(), cube((0.5, 0.5, 0.5))
    union = mesh(boolean("union", None, [a, b]))
    assert volume(union) == pytest.approx(2 - 0.125) and closed(union)
    both = mesh(boolean("intersect", None, [a, b]))
    assert volume(both) == pytest.approx(0.125) and sizes(both) == [4] * 6
    cut = mesh(boolean("difference", a, [b]))
    assert volume(cut) == pytest.approx(1 - 0.125) and closed(cut)
    # Mesh 1 is Difference's alone; Mesh 2's every link is cut together.
    assert volume(mesh(boolean("union", a, [b]))) == pytest.approx(1)


def test_a_face_left_whole_is_one_face_again_and_a_concave_one_triangles():
    apart = mesh(boolean("union", None, [cube(), cube((3, 0, 0))]))
    assert sizes(apart) == [4] * 12 and apart.size("point") == 16
    # A cube with a corner taken: three faces whole, three L-shapes, which a fan can't fill.
    cut = mesh(boolean("difference", cube(), [cube((0.5, 0.5, 0.5))]))
    assert sorted(sizes(cut)) == [3] * 12 + [4] * 6 and closed(cut)
    spheres = [uv_sphere(64, 32, 1.0), transformed(uv_sphere(64, 32, 1.0),
               matrix(np.array([0.7, 0.2, 0.1]), np.zeros(3), np.ones(3)))]  # fmt: skip
    one = volume(mesh(spheres[0]))
    union = mesh(boolean("union", None, spheres))
    both = mesh(boolean("intersect", None, spheres))
    assert closed(union) and closed(both)
    assert volume(union) == pytest.approx(2 * one - volume(both), rel=1e-4)


def test_attributes_and_materials_go_through_the_cut():
    a, b = cube(), cube((0.5, 0, 0))
    mesh(a).attributes["heat"] = Attribute("point", mesh(a).positions[:, 0].copy())
    mesh(a).attributes["n"] = Attribute("point", np.full(8, 7, np.int32))
    mesh(a).attributes["seam"] = Attribute("edge", np.ones(12, bool))
    mesh(a).materials = ["red"]
    mesh(a).attributes["material_index"] = Attribute("face", np.zeros(6, np.int32))
    mesh(b).materials = ["blue"]
    m = mesh(boolean("difference", a, [b]))
    # What's left is a's, x from -0.5 to 0: heat is x, interpolated where the cut is.
    assert np.allclose(m.attributes["heat"].data, m.positions[:, 0], atol=1e-5)
    assert m.attributes["n"].data.dtype == np.int32 and (m.attributes["n"].data == 7).all()
    assert "seam" not in m.attributes and m.attributes["UVMap"].domain == "corner"
    # The cut's face is b's, with b's material.
    slots = [m.materials[i] for i in m.attributes["material_index"].data]
    x = m.positions[m.corner_verts, 0]
    at_cut = np.add.reduceat(x, m.face_offsets[:-1]) / np.diff(m.face_offsets) > -0.01
    assert {s for s, c in zip(slots, at_cut, strict=True) if c} == {"blue"}
    assert "red" in slots


def test_an_integer_past_a_floats_precision_goes_through_whole():
    a, b = cube(), cube((0.5, 0, 0))
    big = np.array([2**24 + 1, 2**31 - 1] * 4, np.int32)
    mesh(a).attributes["id"] = Attribute("point", big)
    mesh(a).attributes["c"] = Attribute("corner", np.full(24, -(2**31) + 3, np.int32))
    m = mesh(boolean("union", None, [a, b]))
    # a's own points keep their ids exactly; none is a float's nearest.
    start = {tuple(np.round(p, 6)) for p in mesh(a).positions}
    own = [tuple(np.round(p, 6)) in start for p in m.positions]
    assert set(m.attributes["id"].data[own].tolist()) == {2**24 + 1, 2**31 - 1}
    c = m.attributes["c"].data
    assert c.dtype == np.int32 and set(c.tolist()) == {0, -(2**31) + 3}


def test_each_instance_is_an_operand_and_an_open_mesh_is_refused():
    two = placed(cube(), [[0, 0, 0], [0.5, 0, 0]])
    m = mesh(boolean("union", None, [two]))
    assert volume(m) == pytest.approx(1.5) and closed(m)
    with pytest.raises(NotSolid, match="solid"):
        boolean("union", None, [cube(), primitives.grid(1, 1, 2, 2)])
    # Nothing to cut, nothing comes out.
    assert boolean("difference", Geometry(), [cube()]).mesh is None
    assert boolean("intersect", None, [cube(), cube((5, 0, 0))]).mesh is None


def _one_by_one(g: Geometry) -> list[Mesh]:
    """Operands as they were made before H103: each instance realized alone."""
    found = [g.mesh] if g.mesh is not None and g.mesh.size("face") else []
    n = g.instances
    assert n is not None
    for j in range(len(n)):
        attrs = {k: Attribute(a.domain, a.data[j : j + 1]) for k, a in n.attributes.items()}
        one = Instances(
            n.references, n.reference_index[j : j + 1], n.transforms[j : j + 1],
            n.names[j : j + 1], attrs,
        )  # fmt: skip
        made = realize(Geometry(instances=one)).mesh
        if made is not None and made.size("face"):
            found.append(made)
    return found


def test_a_references_placings_realized_at_once_match_each_realized_alone():
    a = cube()
    mesh(a).materials = ["red"]
    mesh(a).attributes["material_index"] = Attribute("face", np.zeros(6, np.int32))
    mesh(a).attributes["seam"] = Attribute("edge", np.arange(12) % 2 == 0)
    b = cube(size=0.5)
    mesh(b).attributes["heat"] = Attribute("point", np.arange(8, dtype=np.float32))
    inner = placed(cube(size=0.2), [[0, 0, 0], [0.3, 0, 0]])
    assert inner.instances is not None
    inner.instances.attributes["n"] = Attribute("instance", np.array([3, 4], np.int32))
    b.instances = inner.instances  # a mesh of its own and instances in it
    rng = np.random.default_rng(1)
    count, refs = 9, [a, b, Geometry()]  # the last places nothing
    t = np.tile(np.eye(4), (count, 1, 1))
    t[:, :3, :3] = rng.normal(size=(count, 3, 3))
    t[:, :3, 3] = rng.normal(size=(count, 3))
    g = Geometry(
        cube((9, 0, 0)).mesh,
        Instances(
            refs, np.array([0, 1, 2, 1, 0, 0, 2, 1, 0], np.int32), t,
            [f"i{k}" for k in range(count)],
            {"w": Attribute("instance", rng.normal(size=count).astype(np.float32))},
        ),
    )  # fmt: skip
    old, new = _one_by_one(g), operands(g)
    assert len(new) == len(old) == 8
    for x, y in zip(old, new, strict=True):
        for field in ("edges", "face_offsets", "corner_verts"):
            assert np.array_equal(getattr(x, field), getattr(y, field))
            assert getattr(x, field).dtype == getattr(y, field).dtype
        assert list(x.attributes) == list(y.attributes) and x.materials == y.materials
        for name, at in x.attributes.items():
            got = y.attributes[name]
            assert got.domain == at.domain and got.data.dtype == at.data.dtype
            assert np.array_equal(got.data, at.data), name


def test_mesh_boolean_node_cuts_its_links(ops, tmp_path):
    nodes = [
        node("a", "geometry.cube"),
        node("b", "geometry.uv_sphere", values={"radius": 0.6}),
        node("n", "geometry.mesh_boolean", properties={"operation": "difference"}),
    ]
    links = [link("a", "mesh", "n", "mesh_1"), link("b", "mesh", "n", "mesh_2")]
    value, made = ran(ops, tmp_path, nodes, links, output="mesh")
    assert made.instances is None and value["faces"] > 6
    assert 0 < volume(mesh(made)) < 1
    nodes[1] = node("b", "geometry.grid")
    with pytest.raises(NodeError, match="Mesh 2"):
        ran(ops, tmp_path, nodes, links, output="mesh")
