"""Blender's round mesh primitives (docs/nodes/geometry/making-geometry.md#primitives): UV Sphere,
Ico Sphere, and Cylinder and Cone, which are one shape (a cylinder's radii are the same). As in
`primitives.py`, each is centred on the origin, Z up, its faces anticlockwise seen from
outside, with Blender's `UVMap`; a cone's Top, Side and Bottom marked as Blender's are."""

from __future__ import annotations

from dataclasses import replace

import numpy as np

from .model import Attribute, Geometry, _keys
from .primitives import line, mesh


class _Row:
    """A ring of a cone's points, or its tip: the same point at every segment."""

    def __init__(self, points: np.ndarray, tip: bool, place: float):
        self.points, self.tip, self.place = points, tip, place


def _uv(where: str, row: _Row, seg: np.ndarray, segments: int) -> np.ndarray:
    """Corners' UVs at segments `seg` of a row: the side along the bottom half, its top at 0.5
    (a tip's between its segment's ends); the top end in a circle on the left above it and the
    bottom in one on the right, each a row's `place` out from the centre."""
    if where == "side":
        u = (seg + 0.5) / segments if row.tip else seg / segments
        return np.stack([u, np.full(len(seg), row.place)], 1)
    angle = seg * (2 * np.pi / segments)
    across = np.cos(angle) * row.place * 0.25
    up = 0.75 + np.sin(angle) * row.place * 0.25
    return np.stack([0.25 + across if where == "top" else 0.75 - across, up], 1)


def _strips(rows: list[_Row], where: str, segments: int):
    """The faces between each row and the next: quads, or triangles beside a tip, anticlockwise
    seen from outside when the rows run from the top's centre out, down the side, and in to the
    bottom's."""
    s = np.arange(segments)
    after = (s + 1) % segments
    for a, b in zip(rows, rows[1:], strict=False):
        corners = [(a, s, s), (b, s, s), (b, after, s + 1), (a, after, s + 1)]
        if a.tip:
            del corners[3]
        elif b.tip:
            del corners[2]
        points = np.stack([row.points[at] for row, at, _ in corners], 1)
        uvs = np.stack([_uv(where, row, seg, segments) for row, _, seg in corners], 1)
        yield points, uvs


def _made(positions: np.ndarray, faces: list[tuple[np.ndarray, np.ndarray]]) -> Geometry:
    """A mesh of blocks of faces of one size each: their corners' points and UVs."""
    return mesh(
        positions,
        np.concatenate([np.full(len(p), p.shape[1]) for p, _ in faces]),
        np.concatenate([p.ravel() for p, _ in faces]),
        np.concatenate([u.reshape(-1, 2) for _, u in faces]),
    )


def uv_sphere(segments: int, rings: int, radius: float) -> Geometry:
    """UV Sphere: a point at each pole and `rings` less one rings of `segments` points between,
    triangles about the poles and quads between; unwrapped as a map of the world, the north
    pole along the top."""
    S, R = segments, rings
    phi = np.arange(1, R) * (np.pi / R)
    theta = np.arange(S) * (2 * np.pi / S)
    around = np.stack(
        [
            np.outer(np.sin(phi), np.cos(theta)),
            np.outer(np.sin(phi), np.sin(theta)),
            np.repeat(np.cos(phi)[:, None], S, axis=1),
        ],
        axis=-1,
    ).reshape(-1, 3)
    positions = np.vstack([[0, 0, 1], around, [0, 0, -1]]) * radius
    index = 1 + np.arange((R - 1) * S).reshape(R - 1, S)
    rows = [
        _Row(np.zeros(S, np.int64), True, 1.0),
        *(_Row(index[r], False, 1 - (r + 1) / R) for r in range(R - 1)),
        _Row(np.full(S, len(positions) - 1), True, 0.0),
    ]
    return _made(positions, list(_strips(rows, "side", S)))


def _icosahedron() -> tuple[np.ndarray, np.ndarray]:
    """Blender's icosahedron on the unit sphere: a point at each pole, five above the equator
    from +X and five below between them."""
    z, r = 1 / np.sqrt(5), 2 / np.sqrt(5)
    k = np.arange(5)
    upper = np.stack([r * np.cos(k * 0.4 * np.pi), r * np.sin(k * 0.4 * np.pi), np.full(5, z)], 1)
    lower_angle = (k + 0.5) * 0.4 * np.pi
    lower = np.stack([r * np.cos(lower_angle), r * np.sin(lower_angle), np.full(5, -z)], 1)
    positions = np.vstack([[0, 0, 1], upper, lower, [0, 0, -1]])
    u, lo, n = 1 + k, 6 + k, 1 + (k + 1) % 5
    faces = np.concatenate(
        [
            np.stack([np.zeros(5, int), u, n], 1),
            np.stack([u, lo, n], 1),
            np.stack([lo, 5 + n, n], 1),
            np.stack([np.full(5, 11), 5 + n, lo], 1),
        ]
    )
    return positions, faces


def _subdivide(positions: np.ndarray, faces: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Each triangle made four, its edges' middles pushed out onto the sphere."""
    a, b, c = faces[:, 0], faces[:, 1], faces[:, 2]
    pairs = np.stack([np.stack([a, b], 1), np.stack([b, c], 1), np.stack([c, a], 1)], 1)
    keys, first, inverse = np.unique(
        _keys(pairs.reshape(-1, 2)), return_index=True, return_inverse=True
    )
    ends = pairs.reshape(-1, 2)[first]
    middles = positions[ends[:, 0]] + positions[ends[:, 1]]
    middles /= np.linalg.norm(middles, axis=1, keepdims=True)
    mid = (len(positions) + inverse).reshape(-1, 3)
    ab, bc, ca = mid[:, 0], mid[:, 1], mid[:, 2]
    made = np.concatenate(
        [np.stack(f, 1) for f in ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca))]
    )
    return np.vstack([positions, middles]), made


def _sphere_uvs(corners: np.ndarray) -> np.ndarray:
    """Each triangle's corners mapped onto the sphere as Blender's ico sphere unwraps it: across
    by longitude (from -Y), up by latitude; a triangle across the seam kept whole, past 1, and
    a pole's corner set between its others."""
    x, y, z = corners[..., 0], corners[..., 1], corners[..., 2]
    pole = (np.abs(x) < 1e-6) & (np.abs(y) < 1e-6)
    u = (1 - np.arctan2(x, y) / np.pi) / 2
    v = 1 - np.arccos(np.clip(z, -1, 1)) / np.pi
    shown = np.where(pole, np.nan, u)
    across = np.nanmax(shown, axis=1) - np.nanmin(shown, axis=1) > 0.5
    u = np.where(across[:, None] & (u < 0.5) & ~pole, u + 1, u)
    others = np.where(pole, 0.0, u).sum(axis=1) / np.maximum((~pole).sum(axis=1), 1)
    u = np.where(pole, others[:, None], u)
    return np.stack([u, v], axis=-1)


def ico_sphere(radius: float, subdivisions: int) -> Geometry:
    """Ico Sphere: an icosahedron with each triangle made four, `subdivisions` less one times,
    on the sphere."""
    positions, faces = _icosahedron()
    for _ in range(subdivisions - 1):
        positions, faces = _subdivide(positions, faces)
    uvs = _sphere_uvs(positions[faces]).reshape(-1, 2)
    return mesh(positions * radius, np.full(len(faces), 3), faces.ravel(), uvs)


def cone(
    vertices: int,
    side_segments: int,
    fill_segments: int,
    radius_top: float,
    radius_bottom: float,
    depth: float,
    fill: str,
    named: dict[str, str] | None = None,
) -> Geometry:
    """Cone, and Cylinder with its radii the same: rings of `vertices` points from the top to
    the bottom, a radius of 0 a point; its ends filled by an n-gon or a fan of triangles, in
    `fill_segments` rings, or left open. Both radii 0 is a line. `named` names the anonymous
    attributes of its Top, Side and Bottom (`_marked`)."""
    S = vertices
    if radius_top == 0 and radius_bottom == 0:
        step = np.array([0, 0, -depth / side_segments])
        made = line(np.array([0, 0, depth / 2]), step, side_segments + 1)
        ends = (np.array([0]), np.array([side_segments]))
        return _marked(made, named or {}, np.array([], str), *ends)
    theta = np.arange(S) * (2 * np.pi / S)
    unit = np.stack([np.cos(theta), np.sin(theta)], axis=1)
    positions: list[np.ndarray] = []
    count = 0

    def row(radius: float, z: float, place: float) -> _Row:
        nonlocal count
        n = 1 if radius == 0 else S
        positions.append(np.c_[unit[:n] * radius, np.full(n, z)])
        count += n
        return _Row(np.arange(count - n, count) if n == S else np.full(S, count - 1), n == 1, place)

    F, top, bottom = fill_segments, depth / 2, -depth / 2
    # Each end's rings in from its edge: to a point at its centre for a fan, to the n-gon's.
    inner = range(1 if fill == "ngon" else 0, F)
    capped = fill != "none"
    tops = [row(radius_top * k / F, top, k / F) for k in inner] if capped and radius_top else []
    sides = [
        row(radius_top + (radius_bottom - radius_top) * i / side_segments,
            top - depth * i / side_segments, 0.5 * (1 - i / side_segments))
        for i in range(side_segments + 1)
    ]  # fmt: skip
    bottoms = (
        [row(radius_bottom * k / F, bottom, k / F) for k in reversed(inner)]
        if capped and radius_bottom
        else []
    )
    parts = [(sides, "side")]
    if capped and radius_top:  # from its centre out, the side's edge last
        parts.insert(0, ([*tops, _Row(sides[0].points, False, 1.0)], "top"))
    if capped and radius_bottom:  # in from the side's edge
        parts.append(([_Row(sides[-1].points, False, 1.0), *bottoms], "bottom"))
    faces = []
    where: list[np.ndarray] = []
    s = np.arange(S)
    for rows, part in parts:
        block = list(_strips(rows, part, S))
        if fill == "ngon" and part != "side":
            ring, seg = (rows[0], s) if part == "top" else (rows[-1], s[::-1])
            block.append((ring.points[seg][None], _uv(part, ring, seg, S)[None]))
        faces += block
        where += [np.full(len(p), part) for p, _ in block]
    # An end that's no face is its points: a tip, or the side's edge left open.
    ends = [
        None if capped and radius else np.unique(r.points)
        for radius, r in ((radius_top, sides[0]), (radius_bottom, sides[-1]))
    ]
    return _marked(_made(np.vstack(positions), faces), named or {}, np.concatenate(where), *ends)


def _marked(
    g: Geometry,
    named: dict[str, str],
    where: np.ndarray,
    top: np.ndarray | None,
    bottom: np.ndarray | None,
) -> Geometry:
    """A cone with its Top, Side and Bottom, as Blender's: each end's faces, or its points
    where it has none (a tip, an open end); the side's faces. Each a Boolean attribute by the
    name `named` gives it, for those it names."""
    m = g.mesh
    if not named or m is None:
        return g
    attrs = dict(m.attributes)
    for part, name in named.items():
        points = {"top": top, "bottom": bottom}.get(part)
        if points is None:
            attrs[name] = Attribute("face", where == part)
        else:
            mask = np.zeros(m.size("point"), bool)
            mask[points] = True
            attrs[name] = Attribute("point", mask)
    return Geometry(replace(m, attributes=attrs), g.instances, g.name, g.images)
