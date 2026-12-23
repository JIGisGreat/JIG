"""The 3D Viewer's endpoints (docs/editors/3d-viewer.md#what-it-shows): a geometry as binary glTF
to draw, a reference's kept by the browser and a file's read each time, and what it is, as
Geometry Info says."""

from __future__ import annotations

import json

import numpy as np
from fastapi.testclient import TestClient
from helpers import state
from test_geometry import CUBE, MTL, PNG

from jig import geometry
from jig.app import create_app
from jig.geometry import Attribute, gltf_read, gltf_write, primitives
from jig.geometry.join import realize
from jig.geometry.model import Geometry, Instances, triangles
from jig.geometry.normals import with_normals
from jig.geometry.round import uv_sphere
from jig.operations import geometry as geometry_ops
from jig.paths import Paths


def test_a_geometry_is_sent_as_glb_and_described(tmp_path, monkeypatch):
    paths = Paths.under(tmp_path)
    app = create_app(static_dir=tmp_path / "none", paths=paths, log_stderr=False)
    with TestClient(app) as c:
        paths.files.mkdir(parents=True, exist_ok=True)
        (paths.files / "cube.obj").write_text(CUBE)
        (paths.files / "cube.mtl").write_text(MTL)
        (paths.files / "paint.png").write_bytes(PNG)
        r = c.get("/api/geometry", params={"value": "cube.obj"})
        assert r.status_code == 200 and r.content[:4] == b"glTF"
        assert r.headers["content-type"] == "model/gltf-binary"
        assert r.headers["cache-control"] == "no-store"
        # Its parts are the scene's nodes, in order, as the viewer lists them.
        size = int.from_bytes(r.content[12:16], "little")
        doc = json.loads(r.content[20 : 20 + size])
        assert [doc["nodes"][n]["name"] for n in doc["scenes"][0]["nodes"]] == ["Cube", "Wire"]
        info = c.get("/api/geometry/info", params={"value": "cube.obj"}).json()
        assert info["faces"] == 6 and info["parts"] == ["Cube", "Wire"]
        # The file read for both is kept while it's unchanged, and read again once it changes.
        (paths.files / "cube.obj").write_text(CUBE.split("o Wire")[0])
        info = c.get("/api/geometry/info", params={"value": "cube.obj"}).json()
        assert info["parts"] == ["Cube"]
        # A reference is named by its content, so the browser keeps it for good.
        made = geometry.read_file(CUBE.encode(), "cube.obj", lambda _: None)
        kept = geometry.Geometries(paths.geometry).put(made)
        ref = geometry.reference_of(geometry.value(kept, made))
        r = c.get("/api/geometry", params={"value": ref})
        assert r.status_code == 200 and "immutable" in r.headers["cache-control"]
        gone = c.get("/api/geometry", params={"value": "geometry:" + "0" * 16})
        assert gone.status_code == 404 and "is gone" in gone.text
        assert c.get("/api/geometry", params={"value": "nothing.obj"}).status_code == 404
        # A damaged file is said to be, not a server error.
        (paths.files / "bad.gltf").write_text(
            json.dumps(
                {
                    "asset": {"version": "2.0"},
                    "nodes": [{"mesh": 0, "matrix": [1, 0]}],
                    "meshes": [{"primitives": []}],
                }
            )
        )
        bad = c.get("/api/geometry", params={"value": "bad.gltf"})
        assert bad.status_code == 400 and "bad.gltf is damaged" in bad.text
        # What it read is let go a while after, not kept until other files are viewed.
        monkeypatch.setattr(geometry_ops, "VIEWED_FOR", 0.0)
        state(c).ops._viewed.clear()
        assert c.get("/api/geometry/info", params={"value": "cube.obj"}).status_code == 200
        c.get("/api/geometry", params={"value": "nothing.obj"})
        assert not state(c).ops._viewed


def test_a_glb_point_for_each_corner_alike_and_the_loose_parts_as_lines_and_points():
    sphere = uv_sphere(32, 16, 1.0)
    cube = primitives.cube(np.ones(3), 2, 2, 2)
    m = cube.mesh
    assert m is not None
    m.attributes["side"] = Attribute("face", np.arange(6, dtype=np.float32))
    # Three more points and an edge than the faces have: a loose edge and a loose point.
    m.attributes = {k: Attribute(a.domain, np.concatenate([a.data, a.data[:3]]))
                    if a.domain == "point" else a for k, a in m.attributes.items()}  # fmt: skip
    m.edges = np.vstack([m.edges, [[8, 9]]]).astype(np.int32)
    for g in (sphere, cube):
        assert g.mesh is not None
        # The normals written are Blender's, a face's own for these flat faces.
        mesh = with_normals(g.mesh)
        face = mesh.face_of_corner()
        normal = mesh.attributes["custom_normal"]
        assert normal.domain == "face"
        alike = {
            (int(p), *mesh.attributes["UVMap"].data[c].tolist(), *normal.data[face[c]].tolist(),
             *(mesh.attributes["side"].data[face[c]:face[c] + 1].tolist()
               if "side" in mesh.attributes else []))
            for c, p in enumerate(mesh.corner_verts)
        }  # fmt: skip
        doc, _ = gltf_read._split(gltf_write.write(g), "a.glb")
        shapes = doc["meshes"][0]["primitives"]
        faces = [p for p in shapes if p.get("mode", 4) == 4]
        points = doc["accessors"][faces[0]["attributes"]["POSITION"]]["count"]
        assert points == len(alike)
        # Each corner's values are its own again, read back.
        again = realize(gltf_read.read(gltf_write.write(g), "a.glb", lambda _: b"")).mesh
        assert again is not None
        assert corners(again, "UVMap") == corners(mesh, "UVMap")
    modes = [p.get("mode", 4) for p in shapes]
    assert modes == [4, 1, 0]
    assert [doc["accessors"][p["attributes"]["POSITION"]]["count"] for p in shapes[1:]] == [2, 1]


def corners(mesh, uv):
    """Each triangle corner's position and UVs, the faces made a fan as glTF has them."""
    at = triangles(mesh)[1].ravel()
    data = mesh.attributes[uv]
    uvs = data.data[at if data.domain == "corner" else mesh.corner_verts[at]]
    rows = np.hstack([mesh.positions[mesh.corner_verts[at]], uvs]).round(5)
    return sorted(map(tuple, rows.tolist()))


def test_a_meshs_many_placings_are_one_instanced_node_for_the_viewer(tmp_path):
    """H102: the 3D Viewer's glTF writes a mesh's placings as one node with
    `EXT_mesh_gpu_instancing`; what the extension can't hold stays a node of its own."""
    cube = primitives.cube(np.ones(3), 2, 2, 2)
    wire = primitives.line(np.zeros(3), np.ones(3), 3)  # loose edges: three.js won't instance
    inner = Geometry(instances=Instances([cube], np.zeros(1, np.int32), np.eye(4)[None]))
    rng = np.random.default_rng(3)
    n = 1000
    t = np.tile(np.eye(4, dtype=np.float32), (n, 1, 1))
    t[:, :3, 3] = rng.random((n, 3)) * 10
    angle = rng.random(n) * 6
    t[:, 0, 0], t[:, 0, 1], t[:, 1, 0], t[:, 1, 1] = (
        np.cos(angle),
        -np.sin(angle),
        np.sin(angle),
        np.cos(angle),
    )
    t[:, 2, 2] = rng.uniform(0.5, 2, n)
    t[5, 0, 1] += 0.7  # sheared
    refs = np.zeros(n, np.int32)
    refs[7], refs[8], refs[9] = 1, 1, 2
    names = ["Box"] * n
    names[11] = "Odd"
    made = Geometry(instances=Instances([cube, wire, inner], refs, t, names))
    data = gltf_write.write(made, instancing=True)
    doc, _ = gltf_read._split(data, "a.glb")
    roots = [doc["nodes"][i] for i in doc["scenes"][0]["nodes"]]
    together = [r for r in roots if "extensions" in r]
    assert len(together) == 1 and doc["extensionsUsed"] == ["EXT_mesh_gpu_instancing"]
    found = together[0]["extensions"]["EXT_mesh_gpu_instancing"]["attributes"]
    assert set(found) == {"TRANSLATION", "ROTATION", "SCALE"}
    assert doc["accessors"][found["TRANSLATION"]]["count"] == n - 5
    # The sheared one, the odd name, the wire's two and the nested one are their own, in order,
    # the group's node at its first's place.
    assert len(roots) == 6 and roots[0] is together[0]
    assert [r.get("name") for r in roots[1:]] == ["Box", "Box", "Box", "Box", "Odd"]
    assert "children" in roots[4]
    # Read back, each placing is where it was.
    again = gltf_read.read(data, "a.glb", lambda _: b"").instances
    assert again is not None and len(again) == n
    want = np.sort(np.round(t.reshape(n, -1), 4), axis=0)
    got = np.sort(np.round(again.transforms.reshape(n, -1), 4), axis=0)
    assert np.allclose(want, got, atol=1e-3)
    # Saved files keep a node each, as every reader takes them.
    plain, _ = gltf_read._split(gltf_write.write(made), "a.glb")
    assert len(plain["scenes"][0]["nodes"]) == n and "extensionsUsed" not in plain
    # And the viewer's endpoint asks for it.
    paths = Paths.under(tmp_path)
    app = create_app(static_dir=tmp_path / "none", paths=paths, log_stderr=False)
    with TestClient(app) as c:
        ref = geometry.reference_of(
            geometry.value(geometry.Geometries(paths.geometry).put(made), made)
        )
        r = c.get("/api/geometry", params={"value": ref})
        size = int.from_bytes(r.content[12:16], "little")
        assert len(json.loads(r.content[20 : 20 + size])["scenes"][0]["nodes"]) == 6
