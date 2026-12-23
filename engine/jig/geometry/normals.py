"""A mesh's normals as Blender finds them where it has none of its own
(docs/nodes/geometry/attributes-and-shading.md#shading), for the 3D Viewer and the files Save
Geometry writes: a face is smooth unless its `sharp_face` is on, and an edge unless its `sharp_edge`
is. With no sharp face or edge they're the points': each the faces' about it, weighted by the
corner's angle. With every face sharp, each face's own. Otherwise each corner's, the faces' about
its point that it reaches across smooth edges (its fan), as an edge is sharp beside a sharp face,
between faces that turn opposite ways, or with other than two faces."""

from __future__ import annotations

from dataclasses import replace

import numpy as np

from .model import Attribute, Geometry, Mesh, _keys, following, preceding, walk

SHARP_FACE, SHARP_EDGE = "sharp_face", "sharp_edge"


def unit(v: np.ndarray) -> np.ndarray:
    """Each vector (along the last axis) made as long as 1; 0 where it has no length."""
    length = np.sqrt(np.einsum("...i,...i->...", v, v))[..., None]
    out = np.zeros(v.shape, np.result_type(v, 1.0))
    return np.divide(v, length, out=out, where=length > 0)


def face_normals(m: Mesh) -> np.ndarray:
    """Each face's normal, by Newell's method about its first corner, as long as 1 (0 where it
    has no area): a triangle's or a quad's at once, as a mesh of one size of face often is."""
    fo = m.face_offsets
    sizes = np.diff(fo)
    p = m.positions.astype(np.float32)[m.corner_verts]
    if len(sizes) and (sizes == sizes[0]).all() and sizes[0] in (3, 4):
        q = p.reshape(len(sizes), sizes[0], 3)
        if sizes[0] == 3:
            return unit(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]))
        return unit(np.cross(q[:, 2] - q[:, 0], q[:, 3] - q[:, 1]))  # a quad's diagonals
    p -= np.repeat(p[fo[:-1][sizes > 0]], sizes[sizes > 0], axis=0)
    cross = np.cross(p, p[following(fo)])
    sums = np.zeros((len(sizes), 3), np.float32)
    sums[sizes > 0] = np.add.reduceat(cross, fo[:-1][sizes > 0], axis=0) if len(p) else 0
    return unit(sums)


def _weighted(m: Mesh, face: np.ndarray, normals: np.ndarray, after: np.ndarray):
    """Each corner's face normal times the corner's angle."""
    p = m.positions.astype(np.float32)
    cv = m.corner_verts
    at = p[cv]
    into, out = unit(p[cv[preceding(m.face_offsets)]] - at), unit(p[cv[after]] - at)
    angle = np.arccos(np.clip(np.einsum("ij,ij->i", into, out), -1, 1))
    return normals[face] * angle[:, None]


def _summed(index: np.ndarray, values: np.ndarray, n: int) -> np.ndarray:
    return unit(np.stack([np.bincount(index, values[:, k], n) for k in range(3)], axis=1))


def _flag(m: Mesh, name: str, domain: str) -> np.ndarray:
    a = m.attributes.get(name)
    if a is None or a.domain != domain or a.data.ndim != 1:
        return np.zeros(m.size(domain), bool)
    return a.data.astype(bool)


def _fans(m: Mesh, face: np.ndarray, after: np.ndarray, sharp: np.ndarray) -> np.ndarray:
    """Each corner's fan, as the least corner in it."""
    cv = m.corner_verts.astype(np.int64)
    keys = _keys(np.stack([cv, cv[after]], axis=1))
    order = np.argsort(keys, kind="stable")
    k = keys[order]
    starts = np.flatnonzero(np.concatenate([[True], k[1:] != k[:-1]]))
    count = np.diff(np.concatenate([starts, [len(k)]]))
    two = starts[count == 2]
    a, b = order[two], order[two + 1]
    smooth = (cv[a] != cv[b]) & ~sharp[face[a]] & ~sharp[face[b]]
    edges = _flag(m, SHARP_EDGE, "edge")
    if edges.any():
        sharp_keys = np.sort(_keys(m.edges[edges]))
        at = np.minimum(np.searchsorted(sharp_keys, keys[a]), len(sharp_keys) - 1)
        smooth &= sharp_keys[at] != keys[a]
    a, b = a[smooth], b[smooth]
    # a runs p→q and b q→p: a's corner and the one after b's are at p, and the other two at q.
    u = np.concatenate([a, after[a]])
    v = np.concatenate([after[b], b])
    label = np.arange(len(cv))
    while True:
        low = np.minimum(label[u], label[v])
        before = label.copy()
        np.minimum.at(label, u, low)
        np.minimum.at(label, v, low)
        label = label[label]
        if (label == before).all():
            return label


def normals(m: Mesh) -> Attribute | None:
    """The mesh's normals where it has faces: on its points, faces or corners, as Blender's
    are."""
    if not m.size("face"):
        return None
    sharp = _flag(m, SHARP_FACE, "face")
    fn = face_normals(m)
    if sharp.all():
        return Attribute("face", fn)
    after = following(m.face_offsets)
    face = m.face_of_corner().astype(np.int64)
    weighted = _weighted(m, face, fn, after)
    if not sharp.any() and not _flag(m, SHARP_EDGE, "edge").any():
        made = _summed(m.corner_verts.astype(np.int64), weighted, m.size("point"))
        return Attribute("point", made.astype(np.float32))
    fan = _fans(m, face, after, sharp)
    return Attribute("corner", _summed(fan, weighted, len(fan))[fan].astype(np.float32))


def with_normals(m: Mesh) -> Mesh:
    """The mesh with its normals as `custom_normal`, Blender's where it has none of its own."""
    if "custom_normal" in m.attributes or (made := normals(m)) is None:
        return m
    return replace(m, attributes={**m.attributes, "custom_normal": made})


def shaded(g: Geometry, domain: str, smooth: bool) -> Geometry:
    """Set Shade Smooth on one geometry's mesh: every face, or every edge, smooth or sharp; smooth
    removes the attribute, as Blender's leaves none where all are."""
    m = g.mesh
    if m is None:
        return g
    name = SHARP_FACE if domain == "face" else SHARP_EDGE
    attrs = {k: a for k, a in m.attributes.items() if k != name}
    if not smooth:
        attrs[name] = Attribute(domain, np.ones(m.size(domain), bool))
    return replace(g, mesh=replace(m, attributes=attrs))


def shading_changes(root: Geometry, domain: str, smooth: bool) -> bool:
    """Whether Set Shade Smooth would change any mesh the root has or places."""
    name = SHARP_FACE if domain == "face" else SHARP_EDGE
    for g in walk(root):
        if g.mesh is None or not g.mesh.size(domain):
            continue
        a = g.mesh.attributes.get(name)
        if smooth and a is not None:
            return True
        if not smooth and (a is None or a.domain != domain or not a.data.all()):
            return True
    return False
