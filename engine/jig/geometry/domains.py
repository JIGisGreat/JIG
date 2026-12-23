"""Attributes moved between a mesh's domains and types, as Blender's are
(docs/nodes/geometry/README.md# joining): a point's value given to its corners, a face's to its
corners, and the rest the mean of the elements each touches, as Blender's interpolation takes them
(an edge's to a corner the mean of the corner's two edges, not through the points); a Boolean by
Blender's rules of all and any. Joining, realizing, Mesh to Points and fields use it."""

from __future__ import annotations

import numpy as np

from .model import Mesh, _keys, following, preceding

# Blender's weights for a colour's brightness, as it makes a Colour a Float.
LUMINANCE = np.array([0.2126, 0.7152, 0.0722])
# Blender's priority when one name is in more than one domain: the highest wins.
PRIORITY = {"instance": 0, "face": 1, "edge": 2, "point": 3, "corner": 4}


def highest(domains: set[str]) -> str:
    return max(domains, key=PRIORITY.__getitem__)


def common_type(arrays: list[np.ndarray]) -> tuple[np.dtype, int]:
    """The type every one of `arrays` fits in, and its width, as Blender takes the most complex
    of two types: Boolean, then Integer, then Float, the widest vector, a colour's four."""
    widths = [1 if a.ndim == 1 else a.shape[1] for a in arrays]
    kinds = {a.dtype.kind for a in arrays}
    width = max(widths)
    if len({a.dtype.str for a in arrays}) == 1:
        return arrays[0].dtype, width
    if kinds & {"f", "u"}:
        return np.dtype(np.float32), width
    if "i" in kinds:
        return np.dtype(np.int32), width
    return np.dtype(np.bool_), width


def converted(data: np.ndarray, dtype: np.dtype, width: int) -> np.ndarray:
    """`data` as `dtype`, `width` wide, as Blender converts: one number made every component,
    as it makes a Float a Vector; a vector made wider with zeros, or narrower by its first
    components; a vector made one number by its mean, a colour by its brightness; a colour's
    alpha 1 where it's made one; a Byte Colour's 0 to 255 made 0 to 1."""
    if data.dtype == np.uint8 and dtype.kind == "f":
        data = data / 255.0
    have = 1 if data.ndim == 1 else data.shape[1]
    if have > 1 and width == 1:
        v = data.astype(np.float64)
        data = v[:, :3] @ LUMINANCE if have == 4 else v.mean(axis=1)
        return data.astype(dtype)
    data = data.astype(dtype, copy=False)
    if have == width:
        return data
    if have == 1:
        out = np.repeat(data.reshape(-1)[:, None], width, axis=1)
    else:
        out = np.zeros((len(data), width), dtype)
        out[:, : min(have, width)] = data[:, :width]
    if width == 4 and have < 4:
        out[:, 3] = 1
    return out


def _mean(sums: np.ndarray, counts: np.ndarray) -> np.ndarray:
    shape = (-1,) + (1,) * (sums.ndim - 1)
    return sums / np.maximum(counts, 1).reshape(shape)


def _gathered(values: np.ndarray, index: np.ndarray, size: int) -> np.ndarray:
    """The mean of `values` that each of `size` elements is given by `index`."""
    flat = values.reshape(len(values), -1)
    sums = np.zeros((size, flat.shape[1]))
    np.add.at(sums, index, flat)
    found = _mean(sums, np.bincount(index, minlength=size))
    return found.reshape((size, *values.shape[1:]))


def _faces(mesh: Mesh, per_corner: np.ndarray) -> np.ndarray:
    return _gathered(per_corner, mesh.face_of_corner(), mesh.size("face"))


def _to_point(mesh: Mesh, data: np.ndarray, domain: str) -> np.ndarray:
    n = mesh.size("point")
    if domain == "point":
        return data
    if domain == "corner":
        return _gathered(data, mesh.corner_verts, n)
    if domain == "edge":
        return _gathered(np.concatenate([data, data]), mesh.edges.T.ravel(), n)
    return _gathered(data[mesh.face_of_corner()], mesh.corner_verts, n)


def _any(index: np.ndarray, values: np.ndarray, size: int) -> np.ndarray:
    return np.bincount(index[values], minlength=size) > 0


def _all(index: np.ndarray, values: np.ndarray, size: int) -> np.ndarray:
    """True where every one of an element's values is, False where it has none."""
    return (np.bincount(index, minlength=size) > 0) & ~_any(index, ~values, size)


def _corner_edges(mesh: Mesh) -> np.ndarray:
    """Each corner's edge, to the next corner of its face."""
    cv = mesh.corner_verts
    sides = _keys(np.stack([cv, cv[following(mesh.face_offsets)]], axis=1))
    keys = _keys(mesh.edges)
    order = np.argsort(keys)
    at = np.minimum(np.searchsorted(keys[order], sides), max(len(keys) - 1, 0))
    return order[at]


def _boolean(mesh: Mesh, data: np.ndarray, source: str, target: str) -> np.ndarray:
    """A Boolean moved as Blender moves one: an element made of others is true when all of them
    are (a face when all its points, corners or edges; an edge when both its points, or each
    face's two corners on it; a point when all its corners; a corner when both its edges), and
    a point or an edge touching others when any of them is (a point by its edges or faces, an
    edge by its faces)."""
    n = mesh.size(target)
    cv = mesh.corner_verts
    face = mesh.face_of_corner()
    if target == "point":
        if source == "corner":
            return _all(cv, data, n)
        if source == "face":
            return _any(cv, data[face], n)
        return _any(mesh.edges.T.ravel(), np.concatenate([data, data]), n)
    if target == "face":
        on = {"point": lambda: data[cv], "corner": lambda: data}.get(source)
        return _all(face, on() if on else data[_corner_edges(mesh)], n)
    edge = _corner_edges(mesh)
    if target == "edge":
        if source == "point":
            return data[mesh.edges].all(axis=1)
        if source == "face":
            return _any(edge, data[face], n)
        return _all(edge, data & data[following(mesh.face_offsets)], n)
    # A corner from an edge: its own and the one before it in its face.
    return data[edge] & data[edge[preceding(mesh.face_offsets)]]


def adapted(mesh: Mesh, data: np.ndarray, source: str, target: str) -> np.ndarray:
    """An attribute of `source`'s elements given to `target`'s, of its own type."""
    if source == target:
        return data
    if source == "point" and target == "corner":
        return data[mesh.corner_verts]
    if source == "face" and target == "corner":
        return data[mesh.face_of_corner()]
    if data.dtype == np.bool_:
        return _boolean(mesh, data, source, target)
    values = data.astype(float)
    if source == "corner" and target == "face":
        moved = _faces(mesh, values)
    elif source == "edge" and target in ("face", "corner"):
        edge = _corner_edges(mesh)
        if target == "face":
            moved = _faces(mesh, values[edge])
        else:
            moved = (values[edge] + values[edge[preceding(mesh.face_offsets)]]) / 2
    elif target == "edge" and source in ("face", "corner"):
        edge, n = _corner_edges(mesh), mesh.size("edge")
        if source == "face":
            moved = _gathered(values[mesh.face_of_corner()], edge, n)
        else:
            after = values[following(mesh.face_offsets)]
            moved = _gathered(np.concatenate([values, after]), np.concatenate([edge, edge]), n)
    else:
        points = _to_point(mesh, values, source)
        if target == "point":
            moved = points
        elif target == "corner":
            moved = points[mesh.corner_verts]
        elif target == "edge":
            moved = (points[mesh.edges[:, 0]] + points[mesh.edges[:, 1]]) / 2
        else:
            moved = _faces(mesh, points[mesh.corner_verts])
    if data.dtype.kind in "iu":
        return np.rint(moved).astype(data.dtype)
    return moved.astype(data.dtype)
