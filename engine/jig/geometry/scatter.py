"""Points spread over a mesh's faces, as Blender's Distribute Points on Faces spreads them
(docs/nodes/geometry/making-geometry.md#points-and-instancing): each face cut into triangles as a
fan from its first corner, each triangle given its area times Density points at random, and Poisson
Disk then taking away those nearer than Distance Min to one kept. Every random number is a hash of
the seed, its triangle and its place there, so a triangle's points stay where they were when
another face changes, as Blender's do; the points' attributes are the mesh's, interpolated."""

from __future__ import annotations

import itertools

import numpy as np

from . import transform
from .model import Attribute, Mesh, triangles

RADIUS = 0.05  # Blender's radius for a point it spreads
_GOLDEN = np.uint64(0x9E3779B97F4A7C15)


def _mix(x: np.ndarray) -> np.ndarray:
    """SplitMix64's finalizer: a uint64 made a well-spread one."""
    x = x + _GOLDEN
    x = (x ^ (x >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)
    x = (x ^ (x >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
    return x ^ (x >> np.uint64(31))


def hashed(seed: int, *keys: np.ndarray | int) -> np.ndarray:
    """A uint64 for each element of `keys` (broadcast together), as random as the seed is."""
    h = _mix(np.array([seed & 0xFFFFFFFFFFFFFFFF], np.uint64))
    for k in keys:
        h = _mix(h ^ np.asarray(k).astype(np.uint64))
    return h


def uniform(seed: int, *keys: np.ndarray | int) -> np.ndarray:
    """A float in [0, 1) for each element of `keys`."""
    return (hashed(seed, *keys) >> np.uint64(11)).astype(np.float64) * 2.0**-53


def areas(mesh: Mesh, corners: np.ndarray) -> np.ndarray:
    p = mesh.positions.astype(np.float64)[mesh.corner_verts[corners]]
    return np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1) / 2


def area(mesh: Mesh) -> float:
    """The mesh's faces' area, as their triangles have it."""
    return float(areas(mesh, triangles(mesh)[1]).sum())


def _close_pairs(p: np.ndarray, d: float) -> tuple[np.ndarray, np.ndarray]:
    """Every pair of points nearer than `d`, each pair once, in either order: found in a grid
    of cells `d` wide, a cell hashed to one number, the hash's rare clashes only more to test
    (and a pair perhaps twice, which `spaced` doesn't mind)."""
    cell = np.floor(p / d).astype(np.int64)
    key = hashed(0, cell[:, 0], cell[:, 1], cell[:, 2])
    # In the cells' order, so the points compared are near each other in memory too.
    order = np.argsort(key, kind="stable")
    ordered, cell = key[order], cell[order]
    xyz = [np.ascontiguousarray(p[order, i]) for i in range(3)]
    every = np.arange(len(p))
    found_a, found_b = [], []
    # Half the neighbouring cells, each pair of cells looked at once, and a cell with itself.
    for offset in itertools.product((-1, 0, 1), repeat=3):
        if offset < (0, 0, 0):
            continue
        near = cell + np.array(offset)
        k = hashed(0, near[:, 0], near[:, 1], near[:, 2])
        lo = np.searchsorted(ordered, k, "left")
        n = np.searchsorted(ordered, k, "right") - lo
        a = np.repeat(every, n)
        b = np.repeat(lo - (np.cumsum(n) - n), n) + np.arange(len(a))
        gap = sum((c[a] - c[b]) ** 2 for c in xyz)
        close = (gap < d * d) & ((a < b) if offset == (0, 0, 0) else (a != b))
        found_a.append(order[a[close]])
        found_b.append(order[b[close]])
    return np.concatenate(found_a), np.concatenate(found_b)


def spaced(p: np.ndarray, d: float, priority: np.ndarray) -> np.ndarray:
    """Which points to keep so none is nearer than `d` to another: the first by `priority`
    kept and those near it taken away, as Blender's elimination keeps the first; made in
    rounds, every point with no nearer undecided one before it kept at once."""
    kept = np.zeros(len(p), bool)
    if d <= 0 or len(p) < 2:
        return np.ones(len(p), bool)
    a, b = _close_pairs(p, d)
    swap = priority[a] > priority[b]
    a, b = np.where(swap, b, a), np.where(swap, a, b)
    open_ = np.ones(len(p), bool)
    while open_.any():
        live = open_[a] & open_[b]
        a, b = a[live], b[live]
        blocked = np.zeros(len(p), bool)
        blocked[b] = True
        chosen = open_ & ~blocked
        kept |= chosen
        open_ &= ~chosen
        open_[b[chosen[a]]] = False
    return kept


def _interpolated(mesh: Mesh, a: Attribute, corners: np.ndarray, bary: np.ndarray) -> np.ndarray:
    data = a.data
    if a.domain == "face":
        return data[mesh.face_of_corner()[corners[:, 0]]]
    at = mesh.corner_verts[corners] if a.domain == "point" else corners
    values = data[at].astype(np.float64)
    weights = bary.reshape(bary.shape + (1,) * (values.ndim - 2))
    mixed = (values * weights).sum(axis=1)
    if data.dtype == np.bool_:
        return mixed >= 0.5
    if data.dtype.kind in "iu":
        return np.rint(mixed).astype(data.dtype)
    return mixed.astype(data.dtype)


def per_triangle(density: float | np.ndarray, corners: np.ndarray) -> np.ndarray | float:
    """A density for each triangle: one for all, or the mean of its corners' own, as
    Blender's field of a density is worked out on the face corners."""
    if np.ndim(density) == 0:
        return max(float(density), 0.0)
    return np.maximum(np.asarray(density, np.float64)[corners].mean(axis=1), 0.0)


def distribute(
    mesh: Mesh,
    density: float | np.ndarray,
    seed: int,
    distance: float = 0.0,
    factor: float | np.ndarray = 1.0,
    named: dict[str, str] | None = None,
) -> Mesh:
    """Distribute Points on Faces: Random's points, `density` to a unit of area, or Poisson
    Disk's when `distance` (Density Max then) or `factor` thins them; the points' `id`s
    Blender's stable ones, their `radius` its 0.05, and the mesh's point, corner and face
    attributes given them, interpolated where they lie (its edges', as Blender's, not).
    Density and Density Factor may be each face corner's own, 0 where it isn't selected.
    `named` names the anonymous attributes of its Normal and Rotation outputs (`_facing`)."""
    face, corners = triangles(mesh)
    tri = np.arange(len(face), dtype=np.int64)
    wanted = areas(mesh, corners) * per_triangle(density, corners)
    whole = np.floor(wanted)
    count = (whole + (uniform(seed, tri, 0) < wanted - whole)).astype(np.int64)
    which = np.repeat(tri, count)
    place = np.arange(len(which)) - np.repeat(np.cumsum(count) - count, count)
    r1, r2 = uniform(seed, which, place, 1), uniform(seed, which, place, 2)
    flip = r1 + r2 > 1
    r1, r2 = np.where(flip, 1 - r1, r1), np.where(flip, 1 - r2, r2)
    bary = np.stack([1 - r1 - r2, r1, r2], axis=1)
    at = corners[which]
    p = (mesh.positions.astype(np.float64)[mesh.corner_verts[at]] * bary[..., None]).sum(axis=1)
    ids = hashed(seed, which, place, 3)
    keep = spaced(p, distance, ids)
    if np.ndim(factor):
        f = (np.asarray(factor, np.float64)[at] * bary).sum(axis=1)
        keep &= uniform(seed, which, place, 4) <= f
    elif factor < 1:
        keep &= uniform(seed, which, place, 4) <= factor
    at, bary = at[keep], bary[keep]
    attrs = {"position": Attribute("point", p[keep].astype(np.float32))}
    for name, a in mesh.attributes.items():
        if name not in ("position", "id", "radius") and a.domain != "edge":
            attrs[name] = Attribute("point", _interpolated(mesh, a, at, bary))
    attrs["id"] = Attribute("point", (ids[keep] & np.uint64(0x7FFFFFFF)).astype(np.int32))
    attrs["radius"] = Attribute("point", np.full(len(at), RADIUS, np.float32))
    return Mesh(attributes={**attrs, **_facing(mesh, at, named or {})})


def _facing(mesh: Mesh, at: np.ndarray, named: dict[str, str]) -> dict[str, Attribute]:
    """Each point's Normal, its triangle's, and Rotation, Z turned to it as Blender turns it,
    by the names `named` gives them."""
    if not named:
        return {}
    p = mesh.positions.astype(np.float64)[mesh.corner_verts[at]]
    normal = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    length = np.linalg.norm(normal, axis=1, keepdims=True)
    normal = np.divide(normal, length, out=np.zeros_like(normal), where=length > 0)
    found = {"normal": lambda: normal, "rotation": lambda: transform.toward(normal)}
    return {name: Attribute("point", found[k]().astype(np.float32)) for k, name in named.items()}
