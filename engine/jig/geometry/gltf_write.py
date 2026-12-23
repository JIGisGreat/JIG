"""A geometry as glTF 2.0 (docs/nodes/geometry/files.md#gltf): `.glb`, or `.gltf` with its data
inside it, as Blender's exporter makes them. Each mesh is a glTF mesh, a primitive for each material
slot its faces use, made triangles (a fan of each face, as its corners go) and points: one for each
corner that differs from the others at its point (a seam's UVs), so a glTF point holds every
attribute. A mesh without normals of its own is given Blender's (`normals.py`). Loose edges are a
lines primitive and loose points a points one. Each material is glTF's model of its MaterialX
document (`materials/to_gltf.py`); for the 3D Viewer's Material Preview, the document itself,
what it reads of the mesh's space turned Z up and its node graphs in it
(`materials/viewer_document.py`), and its pictures too, in the material's `extras`
(`materialx`). Each instance is a node with its transform, the nested ones its children, and a
mesh used twice is written once; with `instancing`, for the 3D Viewer, a mesh's many placings are
one node (`gltf_instancing.py`). Space and V are turned back into glTF's (`axes.py`)."""

from __future__ import annotations

import base64
import functools
import heapq
import json
import struct
from typing import Any

import numpy as np

from ..images import PREFIX
from ..materials import document, to_gltf, viewer_document
from . import axes, gltf_instancing
from .model import (
    Attribute,
    Geometry,
    Image,
    Mesh,
    Unwritable,
    anonymous,
    loose_edges,
    triangles,
    walk,
)
from .normals import SHARP_EDGE, SHARP_FACE, with_normals
from .textures import Textures

ARRAY, ELEMENTS = 34962, 34963
FLOAT, U8, U16, U32 = 5126, 5121, 5123, 5125
TYPES = {1: "SCALAR", 2: "VEC2", 3: "VEC3", 4: "VEC4"}


def semantic(name: str, a: Attribute) -> str | None:
    """An attribute's glTF name; None for what isn't written (`material_index`, and the
    sharpness the normals are made of, and anonymous attributes)."""
    if name in ("material_index", SHARP_FACE, SHARP_EDGE) or anonymous(name):
        return None
    width = 1 if a.data.ndim == 1 else a.data.shape[1]
    if width > 4:
        return None
    fixed = {"position": ("POSITION", 3), "custom_normal": ("NORMAL", 3), "tangent": ("TANGENT", 4)}
    if name in fixed:
        return fixed[name][0] if width == fixed[name][1] else None
    for base, prefix, wide in (("UVMap", "TEXCOORD_", (2,)), ("Colour", "COLOR_", (3, 4))):
        if name == base and width in wide:
            return prefix + "0"
        tail = name[len(base) + 1 :]
        if name.startswith(base + ".") and tail.isdigit() and width in wide:
            return prefix + str(int(tail))
    return "_" + name


def _written(name: str, data: np.ndarray) -> np.ndarray:
    """An attribute's values as glTF has them."""
    if name in ("POSITION", "NORMAL", "TANGENT"):
        out = axes.vectors(data, axes.TO_Y)
        if name == "NORMAL":
            length = np.linalg.norm(out, axis=1, keepdims=True)
            out = np.divide(out, length, out=np.zeros_like(out), where=length > 0)
        return out
    if name.startswith("TEXCOORD_"):
        return axes.flip_v(data)
    if name.startswith("COLOR_") and data.dtype == np.uint8:
        return data
    return data.astype(np.float32)


def _shared(m: Mesh, corner_face: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The glTF points a mesh's faces make: a corner of each, and each corner's point.
    A corner is its mesh point's glTF point where its corner and face attributes are those of a
    corner there; only the few that differ (a seam's UVs) are sorted to find the ones alike."""
    cv = m.corner_verts.astype(np.int64)
    keys = []
    for name, a in m.attributes.items():
        if a.domain in ("corner", "face") and semantic(name, a):
            rows = a.data if a.domain == "corner" else a.data[corner_face]
            keys.append(np.ascontiguousarray(rows.reshape(len(rows), -1)).view(np.uint8))
    keys.append(np.zeros((len(cv), -sum(k.shape[1] for k in keys) % 8), np.uint8))
    rows = np.hstack(keys).view(np.uint64)  # compared eight bytes at a time
    some = np.full(m.size("point"), -1, np.int64)
    some[cv] = np.arange(len(cv))
    used = np.flatnonzero(some >= 0)
    rank = np.cumsum(some >= 0) - 1
    odd = np.flatnonzero((rows != rows[some[cv]]).any(axis=1))
    inverse = rank[cv]
    if not len(odd):
        return some[used], inverse
    alike = np.hstack([cv[odd, None].view(np.uint8), rows[odd].view(np.uint8)])
    _, at, which = np.unique(
        alike.view(np.dtype((np.void, alike.shape[1]))).ravel(),
        return_index=True,
        return_inverse=True,
    )
    inverse[odd] = len(used) + which.ravel()
    return np.concatenate([some[used], odd[at]]), inverse


@functools.lru_cache(maxsize=256)
def _gltf_material(text: str) -> dict[str, Any]:
    """A document's glTF material, kept for the documents written lately, as the 3D Viewer asks
    for the same geometry's again; `Textures.material` copies it, so it isn't changed."""
    try:
        return to_gltf.material(document.parsed(text.encode()))
    except document.NotMaterial as e:
        raise Unwritable(e.key, **e.values) from e


@functools.lru_cache(maxsize=256)
def _pictures(text: str) -> tuple[str, ...]:
    """The ids of the pictures a document names, each once."""
    refs = (str(i.get("value")) for i in document.file_inputs(document.parsed(text.encode())))
    return tuple(dict.fromkeys(r.removeprefix(PREFIX) for r in refs if r.startswith(PREFIX)))


class _Writer:
    def __init__(self, root: Geometry, materialx: bool = False, instancing: bool = False) -> None:
        self.root = root
        self.materialx = materialx
        self.instancing = instancing
        self.instanced: set[int] = set()  # the meshes of faces alone, which can be instanced
        self.data = bytearray()
        self.doc: dict[str, Any] = {
            "asset": {"version": "2.0", "generator": "JIG"},
            "accessors": [],
            "bufferViews": [],
            "meshes": [],
            "nodes": [],
            "materials": [],
            "images": [],
        }
        self.images: dict[str, Image] = {}
        for g in walk(root):
            self.images.update(g.images)
        self.image_index: dict[str, int] = {}
        self.textures = Textures(self.add_image)
        self.material_index: dict[str, int] = {}

    def view(self, data: bytes, target: int | None = None) -> int:
        self.data += b"\0" * (-len(self.data) % 4)
        view: dict[str, Any] = {"buffer": 0, "byteOffset": len(self.data), "byteLength": len(data)}
        if target:
            view["target"] = target
        self.data += data
        self.doc["bufferViews"].append(view)
        return len(self.doc["bufferViews"]) - 1

    def accessor(self, values: np.ndarray, target: int, bounds: bool = False) -> int:
        values = np.ascontiguousarray(values)
        width = 1 if values.ndim == 1 else values.shape[1]
        kind = {np.dtype(np.uint8): U8, np.dtype(np.uint16): U16, np.dtype(np.uint32): U32}
        component = kind.get(values.dtype, FLOAT)
        if component == FLOAT:
            values = values.astype("<f4")
        found: dict[str, Any] = {
            "bufferView": self.view(values.tobytes(), target),
            "componentType": component,
            "count": len(values),
            "type": TYPES[width],
        }
        if component == U8 and target == ARRAY:
            found["normalized"] = True
        if bounds:
            found["min"] = [float(v) for v in values.reshape(len(values), -1).min(axis=0)]
            found["max"] = [float(v) for v in values.reshape(len(values), -1).max(axis=0)]
        self.doc["accessors"].append(found)
        return len(self.doc["accessors"]) - 1

    def add_image(self, image: str) -> int:
        if image not in self.image_index:
            found = self.images.get(image)
            if found is None:
                raise Unwritable("A material's picture {image} is missing", image=image)
            self.doc["images"].append({"bufferView": self.view(found.data), "mimeType": found.mime})
            self.image_index[image] = len(self.doc["images"]) - 1
        return self.image_index[image]

    def material(self, given: str) -> int | None:
        """A slot's document as one of the file's materials, glTF's model of it
        (`materials/to_gltf.py`), each document once; with `materialx`, the document too, and
        each of its pictures' places among the file's images, a missing one left out."""
        if not given:
            return None
        if given not in self.material_index:
            found = self.textures.material(_gltf_material(given))
            if self.materialx:
                there = [i for i in _pictures(given) if i in self.images]
                images = {i: self.add_image(i) for i in there}
                shown = viewer_document.for_viewer(given)
                found["extras"] = {"materialx": {"document": shown, "images": images}}
            self.doc["materials"].append(found)
            self.material_index[given] = len(self.doc["materials"]) - 1
        return self.material_index[given]

    def vertices(self, columns: dict[str, np.ndarray]) -> dict[str, int]:
        return {
            name: self.accessor(_written(name, values), ARRAY, bounds=name == "POSITION")
            for name, values in columns.items()
        }

    def mesh(self, m: Mesh, name: str) -> int | None:
        primitives = self._faces(m) + self._loose(m)
        if not primitives:
            return None
        self.doc["meshes"].append(
            {"name": name, "primitives": primitives} if name else {"primitives": primitives}
        )
        if all("mode" not in p for p in primitives):
            self.instanced.add(len(self.doc["meshes"]) - 1)
        return len(self.doc["meshes"]) - 1

    def _faces(self, m: Mesh) -> list[dict[str, Any]]:
        m = with_normals(m)
        tri_face, tris = triangles(m)
        if not len(tris):
            return []
        corner_face = m.face_of_corner()
        first, inverse = _shared(m, corner_face)
        columns: dict[str, np.ndarray] = {}
        for name, a in m.attributes.items():
            found = semantic(name, a)
            if found is None or a.domain not in ("point", "corner", "face"):
                continue
            pick = {
                "point": m.corner_verts[first],
                "corner": first,
                "face": corner_face[first],
            }[a.domain]
            columns[found] = a.data[pick]
        made = self.vertices(columns)
        corners = inverse.ravel()[tris]
        slots = m.attributes.get("material_index")
        slot = slots.data[tri_face] if slots is not None else np.zeros(len(tris), np.int32)
        out = []
        for s in np.unique(slot):
            picked = corners[slot == s].ravel()
            index = picked.astype(np.uint16 if len(first) < 65535 else np.uint32)
            primitive: dict[str, Any] = {
                "attributes": made,
                "indices": self.accessor(index, ELEMENTS),
            }
            material = m.materials[s] if 0 <= s < len(m.materials) else ""
            if (found := self.material(material)) is not None:
                primitive["material"] = found
            out.append(primitive)
        return out

    def _loose(self, m: Mesh) -> list[dict[str, Any]]:
        out = []
        loose = loose_edges(m)
        used = np.zeros(m.size("point"), bool)
        used[m.corner_verts] = True
        used[m.edges.ravel()] = True
        for mode, points in ((1, loose.ravel()), (0, np.flatnonzero(~used))):
            if not len(points):
                continue
            kept, index = np.unique(points, return_inverse=True)
            columns = {
                found: a.data[kept]
                for name, a in m.attributes.items()
                if a.domain == "point" and (found := semantic(name, a))
            }
            primitive: dict[str, Any] = {"attributes": self.vertices(columns), "mode": mode}
            if mode == 1:
                primitive["indices"] = self.accessor(index.astype(np.uint32), ELEMENTS)
            out.append(primitive)
        return out

    def document(self) -> dict[str, Any]:
        meshes: dict[int, int | None] = {}

        def mesh_of(g: Geometry) -> int | None:
            if id(g) not in meshes:
                meshes[id(g)] = self.mesh(g.mesh, g.name) if g.mesh is not None else None
            return meshes[id(g)]

        roots: list[int] = []
        if (own := mesh_of(self.root)) is not None:
            roots.append(self._node({"name": self.root.name or "Mesh", "mesh": own}))
        stack: list[tuple[Geometry, int | None]] = [(self.root, None)]
        while stack:
            g, parent = stack.pop()
            n = g.instances
            if not n or not len(n):
                continue
            # Every placing's matrix at once: a scattered geometry has hundreds of thousands.
            matrices = axes.transforms(n.transforms, axes.TO_Y)
            found = [mesh_of(ref) for ref in n.references]
            nested = [bool(ref.instances and len(ref.instances)) for ref in n.references]
            names = list(n.names) + [""] * (len(n) - len(n.names))
            alone, groups, placings = gltf_instancing.choose(
                n, matrices, found, nested, names, self.instanced if self.instancing else None
            )
            nodes = self.doc["nodes"]
            node_of = np.full(len(n), -1, np.int64)
            one = np.flatnonzero(alone)
            moved = ~np.isclose(matrices[one], np.eye(4)).reshape(len(one), 16).all(axis=1)
            columns = matrices[one].transpose(0, 2, 1).reshape(len(one), 16).tolist()
            refs = n.reference_index.tolist()
            firsts = {int(g[0]): g for g in groups}
            placed: list[int] = []
            j = 0  # the placing's place among those alone
            for i in heapq.merge(one.tolist(), sorted(firsts)):
                if i in firsts:
                    g = firsts.pop(i)
                    mesh = found[refs[i]]
                    assert mesh is not None
                    at = np.searchsorted(placings[0], g)
                    trs = (placings[1][at], placings[2][at], placings[3][at])
                    made = gltf_instancing.node(names[i], mesh, trs, self._instance_data)
                    nodes.append(made)
                    self.doc.setdefault("extensionsUsed", []).append(gltf_instancing.EXTENSION)
                else:
                    r = refs[i]
                    node: dict[str, Any] = {"name": names[i]} if names[i] else {}
                    if moved[j]:
                        node["matrix"] = columns[j]
                    if found[r] is not None:
                        node["mesh"] = found[r]
                    node_of[i] = len(nodes)
                    nodes.append(node)
                    j += 1
                placed.append(len(nodes) - 1)
            if parent is None:
                roots.extend(placed)
            else:
                nodes[parent].setdefault("children", []).extend(placed)
            if any(nested):
                stack.extend(
                    (n.references[refs[i]], int(node_of[i]))
                    for i in one.tolist()
                    if nested[refs[i]]
                )
        self.doc["scene"] = 0
        self.doc["scenes"] = [{"nodes": roots} if roots else {}]
        self.doc["textures"] = self.textures.textures
        self.doc["samplers"] = self.textures.samplers
        used = set(self.doc.pop("extensionsUsed", [])) | set(self.textures.used)
        if used:
            self.doc["extensionsUsed"] = sorted(used)
        if self.data:
            self.data += b"\0" * (-len(self.data) % 4)
            self.doc["buffers"] = [{"byteLength": len(self.data)}]
        return {k: v for k, v in self.doc.items() if v != [] and v is not None}

    def _instance_data(self, values: np.ndarray) -> int:
        return self.accessor(values, 0)

    def _node(self, node: dict[str, Any]) -> int:
        self.doc["nodes"].append({k: v for k, v in node.items() if v != ""})
        return len(self.doc["nodes"]) - 1


def write(
    root: Geometry, binary: bool = True, materialx: bool = False, instancing: bool = False
) -> bytes:
    """A geometry as a `.glb` file's bytes, or with `binary` false, a `.gltf`'s with its data
    inside it; with `materialx`, each material's document in its `extras`, and with
    `instancing` a mesh's placings as one node each, for the 3D Viewer."""
    w = _Writer(root, materialx, instancing)
    doc = w.document()
    if not binary:
        if "buffers" in doc:
            uri = "data:application/octet-stream;base64," + base64.b64encode(w.data).decode()
            doc["buffers"][0]["uri"] = uri
        return json.dumps(doc, indent=1).encode()
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    chunks = struct.pack("<II", len(text), 0x4E4F534A) + text
    if w.data:
        chunks += struct.pack("<II", len(w.data), 0x004E4942) + bytes(w.data)
    return struct.pack("<III", 0x46546C67, 2, 12 + len(chunks)) + chunks
