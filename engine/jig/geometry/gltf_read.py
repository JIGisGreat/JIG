"""glTF 2.0 read (docs/nodes/geometry/files.md#gltf), `.gltf` with its buffers and pictures beside
it or inside it, and `.glb`: each mesh a geometry of its primitives' points and faces, a slot for
each primitive's material, and each node that has one an instance of it, placed where the scene's
transforms put it and named by the node, as Blender's importer makes an object of each.
`EXT_mesh_gpu_instancing`'s instances are instances too.

Its attributes are named as Blender names them (`position`, `custom_normal`, `UVMap`, `Colour`),
an application's own (`_temperature`) without its underscore; skins, morph targets, animations,
cameras and lights aren't read. A file compressed by Draco or meshopt is refused, as is one that
needs an extension JIG doesn't know. Each material is a MaterialX document of glTF PBR, its
textures' pictures kept with the geometry (`materials/from_gltf.py`)."""

from __future__ import annotations

import base64
import json
import struct
from collections.abc import Callable
from typing import Any
from urllib.parse import unquote

import numpy as np

from ..materials import from_gltf
from ..references import content_id
from . import axes, gltf_meshes
from .model import Geometry, Image, Instances, Unreadable
from .textures import MIMES, guess_mime, material_of

# A relative URI's bytes, from the file's folder.
Resolve = Callable[[str], bytes]

COMPONENTS = {5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}
WIDTHS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT2": 4, "MAT3": 9, "MAT4": 16}
NORMALIZED = {5120: 127.0, 5121: 255.0, 5122: 32767.0, 5123: 65535.0}
COMPRESSED = {
    "KHR_draco_mesh_compression": "Draco",
    "EXT_meshopt_compression": "meshopt",
    "KHR_meshopt_compression": "meshopt",
}
# Extensions a file may need that JIG reads, or keeps as they are: the materials' too.
KNOWN = {
    "KHR_mesh_quantization",
    "KHR_texture_transform",
    "KHR_texture_basisu",
    "EXT_texture_webp",
    "EXT_texture_avif",
    "EXT_mesh_gpu_instancing",
}
GLB_JSON, GLB_BIN = 0x4E4F534A, 0x004E4942


def read(data: bytes, name: str, resolve: Resolve) -> Geometry:
    """A glTF file's bytes, `.gltf` or `.glb`, as a geometry."""
    doc, binary = _split(data, name)
    _check(doc, name)
    return _Reader(doc, binary, resolve, name).geometry()


def _split(data: bytes, name: str) -> tuple[dict[str, Any], bytes | None]:
    """The JSON and a GLB's binary chunk."""
    if data[:4] != b"glTF":
        try:
            doc = json.loads(data)
        except (UnicodeDecodeError, ValueError) as e:
            raise Unreadable("{name} isn't a glTF file", name=name) from e
        if not isinstance(doc, dict):
            raise Unreadable("{name} isn't a glTF file", name=name)
        return doc, None
    if len(data) < 20:
        raise Unreadable("{name} is cut short", name=name)
    _, version, length = struct.unpack_from("<III", data)
    if version != 2:
        raise Unreadable("{name} is GLB {version}; JIG reads glTF 2.0", name=name, version=version)
    at, doc, binary = 12, None, None
    while at + 8 <= min(length, len(data)):
        size, kind = struct.unpack_from("<II", data, at)
        chunk = data[at + 8 : at + 8 + size]
        if kind == GLB_JSON and doc is None:
            doc = json.loads(chunk)
        elif kind == GLB_BIN and binary is None:
            binary = bytes(chunk)
        at += 8 + size + (-size % 4)
    if not isinstance(doc, dict):
        raise Unreadable("{name} isn't a glTF file", name=name)
    return doc, binary


def _check(doc: dict[str, Any], name: str) -> None:
    version = str((doc.get("asset") or {}).get("version", ""))
    if not version.startswith("2."):
        raise Unreadable(
            "{name} is glTF {version}; JIG reads glTF 2.0", name=name, version=version or "?"
        )
    used = {*doc.get("extensionsUsed", []), *doc.get("extensionsRequired", [])}
    for extension, by in COMPRESSED.items():
        if extension in used:
            raise Unreadable(
                "{name} is compressed by {by}, which JIG doesn't read yet: export it without "
                "compression",
                name=name,
                by=by,
            )
    for extension in doc.get("extensionsRequired", []):
        if extension not in KNOWN and not str(extension).startswith("KHR_materials_"):
            raise Unreadable(
                "{name} needs {extension}, which JIG doesn't read", name=name, extension=extension
            )


class _Reader:
    def __init__(self, doc: dict[str, Any], binary: bytes | None, resolve: Resolve, name: str):
        self.doc, self.binary, self.resolve, self.name = doc, binary, resolve, name
        self.buffers: dict[int, bytes] = {}
        self.images: dict[str, Image] = {}
        self.image_ids: dict[int, str | None] = {}

    def _list(self, key: str) -> list[Any]:
        found = self.doc.get(key) or []
        return found if isinstance(found, list) else []

    def _item(self, key: str, i: Any) -> dict[str, Any]:
        found = self._list(key)
        if not isinstance(i, int) or not 0 <= i < len(found) or not isinstance(found[i], dict):
            raise Unreadable(
                "{name} names {key} {i}, which it hasn't", name=self.name, key=key, i=i
            )
        return found[i]

    def _uri(self, uri: str) -> bytes:
        if uri.startswith("data:"):
            head, _, body = uri.partition(",")
            if not head.endswith(";base64"):
                raise Unreadable("{name} has data that isn't base64", name=self.name)
            return base64.b64decode(body)
        return self.resolve(unquote(uri))

    def buffer(self, i: int) -> bytes:
        if i not in self.buffers:
            b = self._item("buffers", i)
            if "uri" in b:
                self.buffers[i] = self._uri(str(b["uri"]))
            elif self.binary is not None:
                self.buffers[i] = self.binary
            else:
                raise Unreadable("{name} has a buffer with no data", name=self.name)
        return self.buffers[i]

    def view(self, i: int) -> tuple[bytes, int, int, int | None]:
        """A buffer view's buffer, start, end and stride."""
        v = self._item("bufferViews", i)
        data = self.buffer(v.get("buffer", 0))
        start = int(v.get("byteOffset", 0))
        end = start + int(v.get("byteLength", 0))
        if end > len(data):
            raise Unreadable("{name} has a buffer view past its buffer's end", name=self.name)
        return data, start, end, v.get("byteStride")

    def accessor(self, i: int) -> np.ndarray:
        """An accessor's values, (count, width), floats where it's normalized."""
        a = self._item("accessors", i)
        try:
            dtype = np.dtype(COMPONENTS[a["componentType"]])
            width, count = WIDTHS[a["type"]], int(a["count"])
        except KeyError as e:
            raise Unreadable("{name} has an accessor JIG doesn't read", name=self.name) from e
        if "bufferView" in a:
            out = self._strided(a["bufferView"], int(a.get("byteOffset", 0)), dtype, width, count)
        else:
            out = np.zeros((count, width), dtype)
        if sparse := a.get("sparse"):
            n = int(sparse["count"])
            at = sparse["indices"]
            idx = self._strided(
                at["bufferView"],
                int(at.get("byteOffset", 0)),
                np.dtype(COMPONENTS[at["componentType"]]),
                1,
                n,
            ).ravel()
            values = sparse["values"]
            given = self._strided(
                values["bufferView"], int(values.get("byteOffset", 0)), dtype, width, n
            )
            if len(idx) and int(idx.max()) >= count:
                raise Unreadable("{name} has a sparse accessor past its end", name=self.name)
            out[idx.astype(np.int64)] = given
        if a.get("normalized") and a["componentType"] in NORMALIZED:
            return np.maximum(out.astype(np.float32) / NORMALIZED[a["componentType"]], -1.0)
        return out

    def _strided(
        self, view: int, offset: int, dtype: np.dtype[Any], width: int, count: int
    ) -> np.ndarray:
        data, start, end, stride = self.view(view)
        element = dtype.itemsize * width
        if not count:
            return np.zeros((0, width), dtype)
        step = int(stride or element)
        first = start + offset
        if step < element or first + step * (count - 1) + element > end:
            raise Unreadable("{name} has an accessor past its buffer view", name=self.name)
        shape, strides = (count, width), (step, dtype.itemsize)
        return np.ndarray(shape, dtype, buffer=data, offset=first, strides=strides).copy()

    def image(self, i: int) -> str | None:
        """An image's content id, its picture kept; None if it has none."""
        if i not in self.image_ids:
            found = self._item("images", i)
            if "bufferView" in found:
                data, start, end, _ = self.view(found["bufferView"])
                data = data[start:end]
            elif "uri" in found:
                data = self._uri(str(found["uri"]))
            else:
                data = b""
            if data:
                mime = str(found.get("mimeType") or guess_mime(data))
                key = content_id(data)
                self.images[key] = Image(mime if mime in MIMES else guess_mime(data), data)
                self.image_ids[i] = key
            else:
                self.image_ids[i] = None
        return self.image_ids[i]

    def texture(self, i: int) -> tuple[str | None, dict[str, Any]]:
        """A texture's picture's id and its sampler."""
        t = self._item("textures", i)
        source = t.get("source")
        if source is None:
            for found in (t.get("extensions") or {}).values():
                if isinstance(found, dict) and "source" in found:
                    source = found["source"]
                    break
        sampler = dict(self._item("samplers", t["sampler"])) if "sampler" in t else {}
        return (self.image(source) if source is not None else None), sampler

    def geometry(self) -> Geometry:
        materials = [from_gltf.text(material_of(m, self.texture)) for m in self._list("materials")]
        meshes: dict[int, Geometry] = {}

        def mesh(i: int) -> Geometry:
            if i not in meshes:
                meshes[i] = gltf_meshes.mesh(self._item("meshes", i), self.accessor, materials)
            return meshes[i]

        placed = self._placed()
        if not placed and self._list("meshes"):
            placed = [(i, np.eye(4), "") for i in range(len(self._list("meshes")))]
        refs: list[Geometry] = []
        index: dict[int, int] = {}
        out = Instances()
        names, picks, matrices = [], [], []
        for i, matrix, name in placed:
            if i not in index:
                index[i] = len(refs)
                refs.append(mesh(i))
            picks.append(index[i])
            matrices.append(matrix)
            names.append(name or refs[index[i]].name or f"Part {len(names) + 1}")
        out.references = refs
        out.reference_index = np.array(picks, np.int32)
        out.transforms = axes.transforms(np.array(matrices).reshape(-1, 4, 4))
        out.names = names
        return Geometry(instances=out, images=self.images)

    def _placed(self) -> list[tuple[int, np.ndarray, str]]:
        """Each mesh a node places: the mesh, where, and the node's name; walked with a stack."""
        nodes = self._list("nodes")
        scenes = self._list("scenes")
        if scenes:
            scene = self._item("scenes", self.doc.get("scene", 0))
            roots = list(scene.get("nodes") or [])
        else:
            children = {c for n in nodes if isinstance(n, dict) for c in n.get("children") or []}
            roots = [i for i in range(len(nodes)) if i not in children]
        out: list[tuple[int, np.ndarray, str]] = []
        seen: set[int] = set()
        stack = [(i, np.eye(4)) for i in reversed(roots)]
        while stack:
            i, parent = stack.pop()
            if i in seen:
                raise Unreadable("{name} has a node inside itself", name=self.name)
            seen.add(i)
            node = self._item("nodes", i)
            world = parent @ gltf_meshes.local_matrix(node)
            if "mesh" in node:
                name = str(node.get("name") or "")
                for each in gltf_meshes.gpu_instances(node, self.accessor):
                    out.append((int(node["mesh"]), world @ each, name))
            stack += [(c, world) for c in reversed(node.get("children") or [])]
        return out
