"""A glTF mesh as a geometry (`gltf_read.py`): its primitives' points one after another, their
triangles faces (strips and fans too), lines loose edges and points loose points, each
primitive's material a slot, and its faces flat (`sharp_face`) when it has no normals. An
attribute one primitive has and another hasn't is zero there, or white for a colour. And a
node's transform, and `EXT_mesh_gpu_instancing`'s."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import numpy as np

from . import axes
from .model import Attribute, Geometry, Mesh, Unreadable, edges_of, unique_edges

Accessor = Callable[[int], np.ndarray]


def attribute_name(semantic: str) -> str | None:
    """A glTF attribute's name as Blender names it; None for what isn't read (skins)."""
    if semantic == "POSITION":
        return "position"
    if semantic == "NORMAL":
        return "custom_normal"
    if semantic == "TANGENT":
        return "tangent"
    for prefix, name in (("TEXCOORD_", "UVMap"), ("COLOR_", "Colour")):
        if semantic.startswith(prefix) and semantic[len(prefix) :].isdigit():
            n = int(semantic[len(prefix) :])
            return name if n == 0 else f"{name}.{n:03d}"
    if semantic.startswith("_") and len(semantic) > 1:
        return semantic[1:]
    return None


def _read(name: str, semantic: str, values: np.ndarray) -> np.ndarray:
    """An attribute's values as JIG keeps them, in its space."""
    if name in ("position", "custom_normal", "tangent"):
        return axes.vectors(values.astype(np.float32))
    if name.startswith("UVMap"):
        return axes.flip_v(values[:, :2].astype(np.float32))
    if semantic.startswith("COLOR_"):
        out = np.ones((len(values), 4), np.float32)
        out[:, : values.shape[1]] = values
        return out
    if values.dtype.kind in "iu":
        values = values.astype(np.int32)
    return values[:, 0] if values.shape[1] == 1 else values


def _primitive_shapes(mode: int, idx: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """A primitive's triangles and lines by its mode."""
    none2, none3 = np.zeros((0, 2), np.int64), np.zeros((0, 3), np.int64)
    n = len(idx)
    if mode == 4:
        return idx[: n // 3 * 3].reshape(-1, 3), none2
    if mode == 5 and n >= 3:
        i = np.arange(n - 2)
        odd = i % 2
        return np.stack([idx[i], idx[i + 1 + odd], idx[i + 2 - odd]], axis=1), none2
    if mode == 6 and n >= 3:
        i = np.arange(n - 2)
        return np.stack([idx[i + 1], idx[i + 2], np.full(n - 2, idx[0])], axis=1), none2
    if mode == 1:
        return none3, idx[: n // 2 * 2].reshape(-1, 2)
    if mode in (2, 3) and n >= 2:
        lines = np.stack([idx[:-1], idx[1:]], axis=1)
        if mode == 2:
            lines = np.vstack([lines, [[idx[-1], idx[0]]]])
        return none3, lines
    return none3, none2


def mesh(given: dict[str, Any], accessor: Accessor, materials: list[str]) -> Geometry:
    """A glTF mesh as a geometry of one mesh."""
    columns: dict[str, list[tuple[int, np.ndarray]]] = {}
    tris: list[np.ndarray] = []
    lines: list[np.ndarray] = []
    slots: list[int | None] = []
    face_slot: list[np.ndarray] = []
    flat: list[np.ndarray] = []
    total = 0
    shared: dict[str, int] = {}
    for primitive in given.get("primitives") or []:
        found = primitive.get("attributes") or {}
        if "POSITION" not in found:
            continue
        count = len(accessor(found["POSITION"]))
        # Primitives that share their attributes share their points, as an exporter writes
        # a mesh's materials.
        key = json.dumps(found, sort_keys=True)
        base = shared.get(key)
        if base is None:
            base = shared[key] = total
            for semantic, at in found.items():
                name = attribute_name(semantic)
                if name is not None:
                    got = _read(name, semantic, accessor(at))
                    columns.setdefault(name, []).append((total, got))
            total += count
        if "indices" in primitive:
            idx = accessor(primitive["indices"]).ravel().astype(np.int64)
        else:
            idx = np.arange(count, dtype=np.int64)
        if len(idx) and (idx.min() < 0 or idx.max() >= count):
            raise Unreadable("A primitive's indices are past its points")
        t, e = _primitive_shapes(int(primitive.get("mode", 4)), idx)
        slot = primitive.get("material")
        if slot not in slots:
            slots.append(slot)
        tris.append(t + base)
        lines.append(e + base)
        face_slot.append(np.full(len(t), slots.index(slot), np.int32))
        flat.append(np.full(len(t), "NORMAL" not in found))
    m = Mesh()
    for name, parts in columns.items():
        m.attributes[name] = Attribute("point", _joined(name, parts, total))
    faces = np.vstack(tris).astype(np.int32) if tris else np.zeros((0, 3), np.int32)
    m.face_offsets = np.arange(0, 3 * len(faces) + 1, 3, dtype=np.int32)
    m.corner_verts = faces.ravel()
    loose = np.vstack(lines).astype(np.int32) if lines else np.zeros((0, 2), np.int32)
    m.edges = unique_edges(np.vstack([edges_of(m.face_offsets, m.corner_verts), loose]))
    if flat and np.concatenate(flat).any():  # no normals: flat, as glTF draws them
        m.attributes["sharp_face"] = Attribute("face", np.concatenate(flat))
    if any(s is not None for s in slots):
        m.materials = [materials[s] if s is not None and s < len(materials) else "" for s in slots]
        m.attributes["material_index"] = Attribute("face", np.concatenate(face_slot))
    return Geometry(mesh=m, name=str(given.get("name") or ""))


def _joined(name: str, parts: list[tuple[int, np.ndarray]], total: int) -> np.ndarray:
    """An attribute's primitives' values in their places, the gaps zero (a colour's white)."""
    first = parts[0][1]
    shape = (total, *first.shape[1:])
    out = np.ones(shape, first.dtype) if name.startswith("Colour") else np.zeros(shape, first.dtype)
    for at, values in parts:
        if values.shape[1:] == first.shape[1:]:
            out[at : at + len(values)] = values
    return out


def _quaternion(q: Any) -> np.ndarray:
    x, y, z, w = (float(v) for v in q)
    return np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ]
    )


def trs(t: Any = (0, 0, 0), r: Any = (0, 0, 0, 1), s: Any = (1, 1, 1)) -> np.ndarray:
    out = np.eye(4)
    out[:3, :3] = _quaternion(r) * np.asarray(s, float)
    out[:3, 3] = np.asarray(t, float)
    return out


def local_matrix(node: dict[str, Any]) -> np.ndarray:
    """A node's transform: its matrix (by columns), or its translation, rotation and scale."""
    if "matrix" in node:
        return np.asarray(node["matrix"], float).reshape(4, 4).T
    return trs(
        node.get("translation", (0, 0, 0)),
        node.get("rotation", (0, 0, 0, 1)),
        node.get("scale", (1, 1, 1)),
    )


def gpu_instances(node: dict[str, Any], accessor: Accessor) -> list[np.ndarray]:
    """`EXT_mesh_gpu_instancing`'s transforms, each within the node's; the node's own alone
    without it."""
    found = ((node.get("extensions") or {}).get("EXT_mesh_gpu_instancing") or {}).get(
        "attributes"
    ) or {}
    if not found:
        return [np.eye(4)]
    got = {k: accessor(v) for k, v in found.items() if k in ("TRANSLATION", "ROTATION", "SCALE")}
    n = max((len(v) for v in got.values()), default=0)
    t = got.get("TRANSLATION", np.zeros((n, 3)))
    r = got.get("ROTATION", np.tile([0.0, 0.0, 0.0, 1.0], (n, 1)))
    s = got.get("SCALE", np.ones((n, 3)))
    return [trs(t[i], r[i], s[i]) for i in range(n)]
