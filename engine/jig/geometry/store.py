"""Geometry as a reference (docs/nodes/geometry/the-value.md): `geometry:<id>`, a file in the
cache's `geometry/` named by its content, as images are, swept once nothing names it. Between
nodes the value is an object with the reference and its counts, so a Preview shows them without
asking (`value`).

The file is JIG's own, so reading one is NumPy taking its arrays as they lie: `JIGG`, a version,
the header's length, the header (JSON: each geometry, its arrays' places, the materials' documents
each once, a mesh's slots naming them by place, and the pictures'), and
then the arrays and pictures, each on 8 bytes. A geometry's instances name earlier geometries
only, the root last, so reading one can't loop. Version 1 kept glTF's materials as JSON, read as
MaterialX documents of them, as a file's are (`materials/from_gltf.py`)."""

from __future__ import annotations

import json
import struct
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import numpy as np

from .. import references
from ..materials import from_gltf
from ..messages import Said
from .model import Attribute, Geometry, Image, Instances, Mesh, counts, walk

PREFIX = "geometry:"
SUFFIX = ".geometry"
MAGIC = b"JIGG"
VERSION = 2
READ = (1, 2)
DTYPES = ("<f4", "<i4", "|u1", "|b1")


class NotGeometry(Said, ValueError):
    """A file in the cache that isn't a geometry's, and why."""


def geometry_id(value: str) -> str | None:
    """The id of a reference, `geometry:<id>`, or None if `value` isn't one."""
    return references.ref_id(value, PREFIX)


def reference_of(value: Any) -> str | None:
    """The reference a geometry value holds: its object's or the text itself."""
    if isinstance(value, dict):
        value = value.get("geometry")
    return value.strip() if isinstance(value, str) and geometry_id(value) else None


class _Writer:
    def __init__(self) -> None:
        self.parts: list[bytes] = []
        self.size = 0

    def put(self, data: bytes) -> dict[str, int]:
        place = {"offset": self.size, "length": len(data)}
        pad = -len(data) % 8
        self.parts += [data, b"\0" * pad]
        self.size += len(data) + pad
        return place

    def array(self, a: np.ndarray) -> dict[str, Any]:
        a = np.ascontiguousarray(a)
        if a.dtype.str not in DTYPES:
            a = a.astype(np.float32 if a.dtype.kind == "f" else np.int32)
        return {"dtype": a.dtype.str, "shape": list(a.shape), **self.put(a.tobytes())}

    def attributes(self, found: dict[str, Attribute]) -> dict[str, Any]:
        return {n: {"domain": a.domain, **self.array(a.data)} for n, a in sorted(found.items())}


def to_bytes(root: Geometry) -> bytes:
    """A geometry as its file, the same bytes for the same geometry."""
    order = walk(root)[::-1]
    index = {id(g): i for i, g in enumerate(order)}
    out = _Writer()
    shapes: list[dict[str, Any]] = []
    images: dict[str, Image] = {}
    documents: dict[str, int] = {}
    for g in order:
        images.update(g.images)
        shape: dict[str, Any] = {"name": g.name}
        if (m := g.mesh) is not None:
            shape["mesh"] = {
                "edges": out.array(m.edges.astype(np.int32)),
                "face_offsets": out.array(m.face_offsets.astype(np.int32)),
                "corner_verts": out.array(m.corner_verts.astype(np.int32)),
                "attributes": out.attributes(m.attributes),
                "materials": [documents.setdefault(t, len(documents)) for t in m.materials],
            }
        if (n := g.instances) is not None:
            shape["instances"] = {
                "references": [index[id(r)] for r in n.references],
                "reference_index": out.array(n.reference_index.astype(np.int32)),
                "transforms": out.array(n.transforms.astype(np.float32)),
                "names": n.names,
                "attributes": out.attributes(n.attributes),
            }
        shapes.append(shape)
    placed = {k: {"mime": v.mime, **out.put(v.data)} for k, v in sorted(images.items())}
    header = json.dumps(
        {"geometries": shapes, "images": placed, "materials": list(documents)},
        sort_keys=True,
        separators=(",", ":"),
    ).encode()
    header += b" " * (-len(header) % 8)
    return MAGIC + struct.pack("<II", VERSION, len(header)) + header + b"".join(out.parts)


def from_bytes(data: bytes) -> Geometry:
    """A geometry from its file; NotGeometry if it isn't one."""
    if data[:4] != MAGIC or len(data) < 12:
        raise NotGeometry("That isn't a geometry file")
    version, length = struct.unpack_from("<II", data, 4)
    if version not in READ:
        raise NotGeometry("That geometry file is version {version}", version=version)
    start = 12 + length
    try:
        header = json.loads(data[12:start])
        return _read(header, memoryview(data)[start:], version)
    except (KeyError, IndexError, TypeError, ValueError) as e:
        raise NotGeometry("That geometry file is damaged: {error}", error=str(e)) from e


def _material(given: Any, version: int, documents: list[Any]) -> str:
    if version == 1:
        return from_gltf.text(given) if given else ""
    found = documents[given]
    if not isinstance(found, str):
        raise ValueError("a material isn't a document")
    return found


def _read(header: dict[str, Any], body: memoryview, version: int) -> Geometry:
    def array(place: dict[str, Any]) -> np.ndarray:
        if place["dtype"] not in DTYPES:
            raise ValueError(f"no arrays of {place['dtype']}")
        end = place["offset"] + place["length"]
        if end > len(body):
            raise ValueError("an array runs past its end")
        raw = body[place["offset"] : end]
        return np.frombuffer(raw, dtype=place["dtype"]).reshape(place["shape"])

    def attrs(found: dict[str, Any]) -> dict[str, Attribute]:
        return {n: Attribute(a["domain"], array(a)) for n, a in found.items()}

    documents = header.get("materials", [])
    made: list[Geometry] = []
    for i, shape in enumerate(header["geometries"]):
        g = Geometry(name=shape.get("name", ""))
        if (m := shape.get("mesh")) is not None:
            g.mesh = Mesh(
                array(m["edges"]),
                array(m["face_offsets"]),
                array(m["corner_verts"]),
                attrs(m["attributes"]),
                [_material(x, version, documents) for x in m["materials"]],
            )
        if (n := shape.get("instances")) is not None:
            refs = n["references"]
            if any(not 0 <= r < i for r in refs):
                raise ValueError("an instance names a later geometry")
            g.instances = Instances(
                [made[r] for r in refs],
                array(n["reference_index"]),
                array(n["transforms"]),
                list(n["names"]),
                attrs(n["attributes"]),
            )
        made.append(g)
    root = made[-1]
    for k, v in header["images"].items():
        root.images[k] = Image(v["mime"], bytes(body[v["offset"] : v["offset"] + v["length"]]))
    return root


def value(ref: str, geometry: Geometry) -> dict[str, Any]:
    """A Geometry socket's value: its reference and its counts."""
    return {"geometry": ref, **counts(geometry)}


class Geometries(references.Kept):
    """The geometries in the cache."""

    def put(self, geometry: Geometry) -> str:
        """Keep a geometry, returning its reference."""
        data = to_bytes(geometry)
        found = references.content_id(data)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.write(self.folder / f"{found}{SUFFIX}", data)
        return PREFIX + found

    def find(self, found: str, also: Iterable[Path] = ()) -> Path | None:
        if not references.ID.fullmatch(found):
            return None
        path = self.folder / f"{found}{SUFFIX}"
        return path if path.is_file() else None
