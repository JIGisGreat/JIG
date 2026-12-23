"""Geometry (docs/nodes/geometry/README.md): the value, kept in the cache by its content, and JIG's
own glTF, GLB and OBJ reading and writing, through Load Geometry, Geometry Info and Save
Geometry."""

from __future__ import annotations

import base64
import json
import struct

import numpy as np
import pytest
from helpers import link, make_ops, node, sock
from test_files import SETTINGS, run_root

from jig import geometry, references
from jig.executor import NodeError
from jig.geometry import Attribute, Geometry, Instances, Mesh, store
from jig.materials import document, to_gltf

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)
CUBE = """mtllib cube.mtl
o Cube
v -1 -1 -1
v 1 -1 -1
v 1 1 -1
v -1 1 -1
v -1 -1 1
v 1 -1 1
v 1 1 1
v -1 1 1
vt 0 0
vt 1 0
vt 1 1
vt 0 1
usemtl Red
f 1/1 4/4 3/3 2/2
f 5/1 6/2 7/3 8/4
usemtl Painted
f 1/1 2/2 6/3 5/4
f 2/1 3/2 7/3 6/4
f 3/1 4/2 8/3 7/4
f 4/1 1/2 5/3 8/4
o Wire
v 0 0 5
v 0 1 5
l 9 10
"""
MTL = "newmtl Red\nKd 1 0 0\nNs 1000\nnewmtl Painted\nKd 1 1 1\nmap_Kd -s 1 1 1 paint.png\n"
INFO = {
    "points": "int",
    "edges": "int",
    "faces": "int",
    "corners": "int",
    "instances": "int",
    "min": "vector3",
    "max": "vector3",
    "attributes": "json",
    "parts": "json",
}
SAVED = {"geometry": "geometry", "path": "string", "folder": "string", "file_name": "string"}


@pytest.fixture(name="ops")
def geometry_ops(tmp_path):
    ops = make_ops(tmp_path, SETTINGS)
    ops.paths.files.mkdir(parents=True, exist_ok=True)
    return ops


def cube(ops) -> None:
    files = ops.paths.files
    (files / "cube.obj").write_text(CUBE)
    (files / "cube.mtl").write_text(MTL)
    (files / "paint.png").write_bytes(PNG)


def kept(ops, value) -> Geometry:
    """The geometry a value names, read from the cache."""
    found = ops.geometries.find(geometry.geometry_id(value["geometry"]))
    assert found is not None
    return geometry.from_bytes(found.read_bytes())


def first_mesh(made: Geometry) -> Mesh:
    assert made.instances is not None
    mesh = made.instances.references[0].mesh
    assert mesh is not None
    return mesh


def load(ops, tmp_path, path):
    out, _ = run_root(
        [node("l", "geometry.load", values={"path": path})],
        [link("l", "geometry", "out", "geometry")],
        [sock("geometry", "geometry")],
        tmp_path,
        ops=ops,
    )
    return out["geometry"]


def info(ops, tmp_path, given):
    out, _ = run_root(
        [node("i", "geometry.info", values={"geometry": given})],
        [link("i", o, "out", o) for o in INFO],
        [sock(o, t) for o, t in INFO.items()],
        tmp_path,
        ops=ops,
    )
    return out


def gltf_of(text: str) -> dict:
    """A slot's MaterialX document as glTF's material."""
    return to_gltf.material(document.parsed(text.encode()))


def save(ops, tmp_path, given, **values):
    out, _ = run_root(
        [node("s", "geometry.save", values={"geometry": given, **values})],
        [link("s", o, "out", o) for o in SAVED],
        [sock(o, t) for o, t in SAVED.items()],
        tmp_path,
        ops=ops,
    )
    return out


def test_an_obj_is_its_parts_with_their_materials(ops, tmp_path):
    cube(ops)
    got = load(ops, tmp_path, "cube.obj")
    assert got["geometry"].startswith("geometry:")
    # Its counts as realized: the cube's 8 points, 12 edges, 6 quads, and the wire's 2 and 1.
    assert {k: got[k] for k in ("points", "edges", "faces", "corners", "instances")} == {
        "points": 10,
        "edges": 13,
        "faces": 6,
        "corners": 24,
        "instances": 2,
    }
    shown = info(ops, tmp_path, got)
    assert shown["parts"] == ["Cube", "Wire"]
    # OBJ's Y up made Z up, as Blender's importer turns it: the wire's z of 5 is y of -5.
    assert shown["min"] == pytest.approx([-1, -5, -1])
    assert shown["max"] == pytest.approx([1, 1, 1])
    attrs = {(a["name"], a["domain"]): a["type"] for a in shown["attributes"]}
    assert attrs[("UVMap", "corner")] == "vector_2d"
    assert attrs[("material_index", "face")] == "integer"
    made = kept(ops, got)
    mesh = first_mesh(made)
    red, painted = (gltf_of(m) for m in mesh.materials)
    assert red["pbrMetallicRoughness"]["baseColorFactor"] == [1, 0, 0, 1]
    assert red["pbrMetallicRoughness"]["roughnessFactor"] == pytest.approx(0)
    texture = painted["pbrMetallicRoughness"]["baseColorTexture"]
    assert made.images[texture["image"]].data == PNG
    assert list(mesh.attributes["material_index"].data) == [0, 0, 1, 1, 1, 1]


def test_saved_as_glb_and_gltf_it_reads_back(ops, tmp_path):
    cube(ops)
    got = load(ops, tmp_path, "cube.obj")
    out = save(ops, tmp_path, got, file="cube.obj")
    assert out["file_name"] == "cube.glb"
    assert out["geometry"] == got
    glb = ops.paths.files / "cube.glb"
    assert glb.read_bytes()[:4] == b"glTF"
    again = load(ops, tmp_path, "cube.glb")
    # Quads made triangles; a point for each corner with UVs of its own.
    assert again["faces"] == 12
    assert again["instances"] == 2
    assert info(ops, tmp_path, again)["parts"] == ["Cube", "Wire"]
    made = kept(ops, again)
    names = [gltf_of(m).get("name") for m in first_mesh(made).materials]
    assert names == ["Red", "Painted"]
    assert [i.data for i in made.images.values()] == [PNG]
    out = save(ops, tmp_path, again, file="cube", format="gltf")
    text = json.loads((ops.paths.files / "cube.gltf").read_text())
    assert text["buffers"][0]["uri"].startswith("data:application/octet-stream;base64,")
    assert info(ops, tmp_path, "cube.gltf")["faces"] == 12


def _gltf(doc, *arrays):
    """A glTF's JSON with its arrays in one buffer, each a buffer view."""
    data = b""
    views = []
    for a in arrays:
        views.append({"buffer": 0, "byteOffset": len(data), "byteLength": a.nbytes})
        data += a.tobytes() + b"\0" * (-a.nbytes % 4)
    return {"asset": {"version": "2.0"}, "bufferViews": views, **doc}, data


def test_a_gltf_with_a_buffer_beside_it_nodes_strips_and_sparse(ops, tmp_path):
    positions = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [1, 1, 0]], np.float32)
    strip = np.array([0, 1, 2, 3], np.uint16)
    uv = np.array([[0, 0], [255, 0], [0, 255], [255, 255]], np.uint8)
    moved = np.array([3], np.uint8), np.array([[2, 2, 0]], np.float32)
    doc, data = _gltf(
        {
            "accessors": [
                {
                    "componentType": 5126,
                    "count": 4,
                    "type": "VEC3",
                    "bufferView": 0,
                    "sparse": {
                        "count": 1,
                        "indices": {"bufferView": 3, "componentType": 5121},
                        "values": {"bufferView": 4},
                    },
                },
                {"bufferView": 1, "componentType": 5123, "count": 4, "type": "SCALAR"},
                {
                    "bufferView": 2,
                    "componentType": 5121,
                    "normalized": True,
                    "count": 4,
                    "type": "VEC2",
                },
            ],
            "meshes": [
                {
                    "name": "Quad",
                    "primitives": [
                        {"attributes": {"POSITION": 0, "TEXCOORD_0": 2}, "indices": 1, "mode": 5}
                    ],
                }
            ],
            "nodes": [
                {"name": "Parent", "translation": [10, 0, 0], "children": [1]},
                {"name": "Child", "mesh": 0, "translation": [0, 0, 3]},
            ],
            "scenes": [{"nodes": [0]}],
            "buffers": [{"uri": "quad%20data.bin"}],
        },
        positions,
        strip,
        uv,
        *moved,
    )
    doc["buffers"][0]["byteLength"] = len(data)
    (ops.paths.files / "quad data.bin").write_bytes(data)
    (ops.paths.files / "quad.gltf").write_text(json.dumps(doc))
    shown = info(ops, tmp_path, "quad.gltf")
    assert (shown["points"], shown["faces"], shown["edges"]) == (4, 2, 5)
    assert shown["parts"] == ["Child"]
    # The parent's x of 10 and the child's z of 3 (glTF's, -y in Z up); the sparse point at 2.
    assert shown["min"] == pytest.approx([10, -3, 0])
    assert shown["max"] == pytest.approx([12, -3, 2])
    got = load(ops, tmp_path, "quad.gltf")
    made = kept(ops, got)
    # A normalized UV's V turned over, as Blender's UVs run up.
    uvs = first_mesh(made).attributes["UVMap"].data
    assert uvs[3] == pytest.approx([1, 0])


def test_compressed_and_unknown_files_are_refused(ops, tmp_path):
    base = {"asset": {"version": "2.0"}}
    files = ops.paths.files
    (files / "draco.gltf").write_text(
        json.dumps({**base, "extensionsRequired": ["KHR_draco_mesh_compression"]})
    )
    (files / "new.gltf").write_text(json.dumps({**base, "extensionsRequired": ["EXT_new"]}))
    (files / "old.gltf").write_text(json.dumps({"asset": {"version": "1.0"}}))
    (files / "cube.stl").write_text("solid")
    text = b"{not json}  "
    (files / "torn.glb").write_bytes(
        struct.pack("<III", 0x46546C67, 2, 20 + len(text))
        + struct.pack("<II", len(text), 0x4E4F534A)
        + text
    )
    for name, said in (
        ("draco.gltf", "compressed by Draco"),
        ("new.gltf", "needs EXT_new"),
        ("old.gltf", "glTF 1.0"),
        ("cube.stl", "isn't a 3D file JIG reads"),
        ("torn.glb", "torn.glb is damaged: "),
    ):
        with pytest.raises(NodeError, match=said):
            load(ops, tmp_path, name)
    doc, _ = _gltf(
        {
            "accessors": [{"bufferView": 0, "componentType": 5126, "count": 1, "type": "VEC3"}],
            "meshes": [{"primitives": [{"attributes": {"POSITION": 0}}]}],
            "buffers": [{"uri": "/etc/hostname", "byteLength": 12}],
        },
        np.zeros(3, np.float32),
    )
    (files / "far.gltf").write_text(json.dumps(doc))
    with pytest.raises(NodeError, match="isn't beside it"):
        load(ops, tmp_path, "far.gltf")


def test_gpu_instancing_makes_instances(ops, tmp_path):
    point = np.array([[0, 0, 0]], np.float32)
    moves = np.array([[0, 0, 0], [5, 0, 0], [9, 0, 0]], np.float32)
    doc, data = _gltf(
        {
            "accessors": [
                {"bufferView": 0, "componentType": 5126, "count": 1, "type": "VEC3"},
                {"bufferView": 1, "componentType": 5126, "count": 3, "type": "VEC3"},
            ],
            "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "mode": 0}]}],
            "nodes": [
                {
                    "name": "Dots",
                    "mesh": 0,
                    "extensions": {"EXT_mesh_gpu_instancing": {"attributes": {"TRANSLATION": 1}}},
                }
            ],
            "extensionsRequired": ["EXT_mesh_gpu_instancing"],
        },
        point,
        moves,
    )
    doc["buffers"] = [{"byteLength": len(data)}]
    text = json.dumps(doc).encode()
    text += b" " * (-len(text) % 4)
    chunks = struct.pack("<II", len(text), 0x4E4F534A) + text
    chunks += struct.pack("<II", len(data), 0x004E4942) + data
    glb = struct.pack("<III", 0x46546C67, 2, 12 + len(chunks)) + chunks
    (ops.paths.files / "dots.glb").write_bytes(glb)
    shown = info(ops, tmp_path, "dots.glb")
    assert (shown["points"], shown["instances"]) == (3, 3)
    assert shown["max"] == pytest.approx([9, 0, 0])
    assert shown["parts"] == ["Dots", "Dots", "Dots"]


def _square() -> Geometry:
    m = Mesh(
        face_offsets=np.array([0, 4], np.int32),
        corner_verts=np.array([0, 1, 2, 3], np.int32),
        attributes={
            "position": Attribute(
                "point", np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]], np.float32)
            )
        },
    )
    m.edges = geometry.model.edges_of(m.face_offsets, m.corner_verts)
    return Geometry(mesh=m, name="Square")


def _placed(refs, n) -> Instances:
    moves = np.tile(np.eye(4, dtype=np.float32), (n, 1, 1))
    moves[:, 0, 3] = np.arange(n)
    return Instances(refs, np.zeros(n, np.int32), moves, [f"I{i}" for i in range(n)])


def test_nested_instances_are_counted_kept_once_and_stored_the_same():
    square = _square()
    row = Geometry(instances=_placed([square], 3))
    grid = Geometry(instances=_placed([row], 4), mesh=None)
    got = geometry.counts(grid)
    assert (got["points"], got["faces"], got["edges"], got["instances"]) == (48, 12, 48, 4)
    assert geometry.bounds(grid) == ([0, 0, 0], [6, 1, 0])
    data = store.to_bytes(grid)
    back = store.from_bytes(data)
    assert store.to_bytes(back) == data
    # The square is kept once, though twelve instances reach it.
    assert data.count(b'"name":"Square"') == 1
    with pytest.raises(geometry.NotGeometry):
        store.from_bytes(data[:40])
    # Deep nesting is walked with a stack.
    deep = square
    for _ in range(3000):
        deep = Geometry(instances=_placed([deep], 1))
    assert geometry.counts(deep)["points"] == 4
    assert store.from_bytes(store.to_bytes(deep)).instances is not None
    written = geometry.read_file(geometry.write_file(grid, "glb"), "grid.glb", lambda _: None)
    # glTF's nodes nest as the instances did, so it reads back as the instances placed.
    assert geometry.counts(written)["faces"] == 24
    assert geometry.bounds(written) == pytest.approx(([0, 0, 0], [6, 1, 0]))


def test_a_reference_or_a_path_is_geometry_and_the_sweep_knows_it(ops, tmp_path):
    cube(ops)
    got = load(ops, tmp_path, "cube.obj")
    assert info(ops, tmp_path, got["geometry"])["faces"] == 6
    assert info(ops, tmp_path, "cube.obj")["faces"] == 6
    # A String links into a Geometry input, as into an Image one.
    out, _ = run_root(
        [
            node("p", "input.string", values={"string": "cube.obj"}),
            node("i", "geometry.info"),
        ],
        [link("p", "string", "i", "geometry"), link("i", "faces", "out", "faces")],
        [sock("faces", "int")],
        tmp_path,
        ops=ops,
    )
    assert out["faces"] == 6
    assert references.refs_in(json.dumps(got)) == {got["geometry"]}
    gone = "geometry:" + "0" * 16
    with pytest.raises(NodeError, match="is gone"):
        info(ops, tmp_path, gone)
    with pytest.raises(NodeError, match="No geometry"):
        info(ops, tmp_path, "")
