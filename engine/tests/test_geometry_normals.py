"""Shading (docs/nodes/geometry/attributes-and-shading.md#shading): Blender's normals for a mesh
without its own, from its sharp faces and edges, written to the files the 3D Viewer draws; Set Shade
Smooth, and the flat faces primitives and files without normals have."""

from __future__ import annotations

import numpy as np
from helpers import node
from test_geometry_operations import kept, operations_ops, placed, ran  # noqa: F401

from jig.geometry import Attribute, Geometry, Mesh, gltf_read, gltf_write, obj, primitives
from jig.geometry.join import join
from jig.geometry.normals import face_normals, normals, shaded, with_normals
from jig.geometry.round import cone, ico_sphere, uv_sphere


def mesh(g: Geometry) -> Mesh:
    assert g.mesh is not None
    return g.mesh


def smooth(g: Geometry) -> Mesh:
    return mesh(shaded(g, "face", True))


def test_flat_faces_give_their_own_and_smooth_ones_their_points():
    sphere = uv_sphere(32, 16, 1.0)
    assert mesh(sphere).attributes["sharp_face"].data.all()
    flat = normals(mesh(sphere))
    assert flat is not None and flat.domain == "face"
    assert np.allclose(flat.data, face_normals(mesh(sphere)), atol=1e-6)
    round_ = normals(smooth(sphere))
    assert round_ is not None and round_.domain == "point"
    # A point's normal is the sphere's there, out from the centre.
    p = mesh(sphere).positions
    assert np.abs(round_.data - p / np.linalg.norm(p, axis=1, keepdims=True)).max() < 0.02
    # A mesh of triangles, or of quads, found at once: still out from the centre.
    ico = mesh(ico_sphere(1.0, 3))
    centre = ico.positions[ico.corner_verts].reshape(-1, 3, 3).mean(axis=1)
    assert (np.einsum("ij,ij->i", face_normals(ico), centre) > 0).all()
    # Each face's angle at the point weighs it: a cube's corner is the diagonal.
    corner = normals(smooth(primitives.cube(np.ones(3), 2, 2, 2)))
    assert corner is not None and np.allclose(np.abs(corner.data), 1 / np.sqrt(3), atol=1e-6)


def test_sharp_faces_and_edges_split_the_fans_about_a_point():
    # A cylinder with smooth sides and flat ends: the rim's corners are each fan's.
    m = mesh(cone(16, 1, 1, 1.0, 1.0, 2.0, "ngon"))
    ends = np.abs(face_normals(m)[:, 2]) > 0.99
    m.attributes["sharp_face"] = Attribute("face", ends)
    made = normals(m)
    assert made is not None and made.domain == "corner"
    face = m.face_of_corner()
    on_end = ends[face]
    assert np.allclose(made.data[on_end], face_normals(m)[face[on_end]], atol=1e-6)
    side = made.data[~on_end]
    p = m.positions[m.corner_verts[~on_end]]
    assert np.abs(side[:, 2]).max() < 1e-6
    assert np.allclose(side[:, :2], p[:, :2] / np.linalg.norm(p[:, :2], axis=1)[:, None], atol=0.01)
    # Every edge sharp: each face's own again, though no face is.
    cube = smooth(primitives.cube(np.ones(3), 2, 2, 2))
    cube.attributes["sharp_edge"] = Attribute("edge", np.ones(len(cube.edges), bool))
    creased = normals(cube)
    assert creased is not None and creased.domain == "corner"
    assert np.allclose(creased.data, face_normals(cube)[cube.face_of_corner()], atol=1e-6)


def test_files_without_normals_are_flat_and_written_with_blenders():
    sphere = uv_sphere(16, 8, 1.0)
    doc, _ = gltf_read._split(gltf_write.write(sphere), "a.glb")
    assert "NORMAL" in doc["meshes"][0]["primitives"][0]["attributes"]
    assert all(not k.startswith("_sharp") for k in doc["meshes"][0]["primitives"][0]["attributes"])
    # Read back, its normals are its own: none is sharp, drawn as written.
    again = gltf_read.read(gltf_write.write(sphere), "a.glb", lambda _: b"")
    m = mesh(again.instances.references[0]) if again.instances else mesh(again)
    assert "custom_normal" in m.attributes and "sharp_face" not in m.attributes
    text = b"v 0 0 0\nv 1 0 0\nv 0 1 0\nv 0 0 1\nf 1 2 3\ns 1\nf 1 2 4\ns off\nf 1 3 4\n"
    part = obj.read(text, "a.obj", lambda _: None).instances
    assert part is not None
    assert mesh(part.references[0]).attributes["sharp_face"].data.tolist() == [True, False, True]


def test_a_part_joined_without_normals_is_given_blenders():
    own = Geometry(with_normals(smooth(uv_sphere(8, 4, 1.0))))
    cube = primitives.cube(np.ones(3), 2, 2, 2)
    joined = mesh(join([own, cube]))
    made = joined.attributes["custom_normal"]
    assert np.allclose(np.linalg.norm(made.data, axis=1), 1, atol=1e-5)
    # The cube's are its faces' own, its faces flat, not zeros that draw black.
    at = slice(-mesh(cube).size("corner"), None)
    expected = face_normals(mesh(cube))[mesh(cube).face_of_corner()]
    assert made.domain == "corner" and np.allclose(made.data[at], expected, atol=1e-6)


def test_set_shade_smooth_node(ops, tmp_path):
    def shade(g: Geometry, **values) -> Geometry:
        values = {"geometry": kept(ops, g), **values}
        return ran(ops, tmp_path, [node("n", "geometry.set_shade_smooth", values=values)], [])[1]

    # Instances' meshes are reached, and smooth is no attribute at all.
    made = shade(placed(uv_sphere(16, 8, 1.0), [[0, 0, 0]]))
    assert made.instances is not None
    assert "sharp_face" not in mesh(made.instances.references[0]).attributes
    made = shade(Geometry(smooth(uv_sphere(8, 4, 1))), shade_smooth=False, domain="edge")
    assert mesh(made).attributes["sharp_edge"].data.all()
