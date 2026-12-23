"""Blender's mesh primitives (docs/nodes/geometry/making-geometry.md#primitives), made as its
geometry nodes make them: Mesh Line, Mesh Circle, Grid, Cube and Points here, and the round ones in
`round.py`. Each is centred on the origin, Z up; a face's corners run anticlockwise seen from
outside, and its `UVMap`, a corner attribute, is laid out as Blender lays it out. Its faces are
flat, their `sharp_face` on, as Blender's are. Nothing here checks its values: the nodes do
(`nodes/geometry/primitives.py`)."""

from __future__ import annotations

from dataclasses import replace

import numpy as np

from .model import Attribute, Geometry, Mesh, edges_of

UV = "UVMap"


def mesh(
    positions: np.ndarray,
    face_sizes: np.ndarray | None = None,
    corner_verts: np.ndarray | None = None,
    uvs: np.ndarray | None = None,
    edges: np.ndarray | None = None,
) -> Geometry:
    """A geometry of one mesh: its points, its faces (each's size, and its corners' points in
    order) and the corners' UVs; its edges found from its faces, or given when they're known
    (with a line's, which no face has)."""
    sizes = np.zeros(0, np.int32) if face_sizes is None else face_sizes
    offsets = np.zeros(len(sizes) + 1, np.int32)
    np.cumsum(sizes, out=offsets[1:])
    corners = np.zeros(0, np.int32) if corner_verts is None else corner_verts.astype(np.int32)
    if edges is None:
        edges = edges_of(offsets, corners)
    attrs = {"position": Attribute("point", positions.astype(np.float32))}
    if uvs is not None:
        attrs[UV] = Attribute("corner", uvs.astype(np.float32))
    if len(sizes):  # flat, as Blender's primitives are until Set Shade Smooth
        attrs["sharp_face"] = Attribute("face", np.ones(len(sizes), bool))
    return Geometry(mesh=Mesh(edges, offsets, corners, attrs))


def chain(n: int, closed: bool = False) -> np.ndarray:
    """The edges joining n points in order, the last to the first too if `closed`."""
    a = np.arange(n, dtype=np.int32)
    pairs = np.stack([a, np.roll(a, -1)], axis=1)
    return pairs if closed and n > 2 else pairs[:-1]


def line(start: np.ndarray, step: np.ndarray, count: int) -> Geometry:
    """Mesh Line: `count` points from `start`, each `step` from the last, joined by edges."""
    positions = start + np.arange(count)[:, None] * step
    return mesh(positions, edges=chain(count))


def circle_points(vertices: int, radius: float) -> np.ndarray:
    """A circle's points, anticlockwise from +X seen from above."""
    theta = np.arange(vertices) * (2 * np.pi / vertices)
    return np.stack([np.cos(theta), np.sin(theta), np.zeros(vertices)], axis=1) * radius


def circle(vertices: int, radius: float, fill: str) -> Geometry:
    """Mesh Circle: a ring of edges, filled by one n-gon or a fan of triangles about a point at
    its centre (the last point), or not at all."""
    ring = circle_points(vertices, radius)
    if fill == "ngon":
        return mesh(ring, np.array([vertices]), np.arange(vertices))
    if fill == "triangle_fan":
        s = np.arange(vertices)
        fan = np.stack([np.full(vertices, vertices), s, (s + 1) % vertices], axis=1)
        return mesh(np.vstack([ring, [0, 0, 0]]), np.full(vertices, 3), fan.ravel())
    return mesh(ring, edges=chain(vertices, closed=True))


def _grid(size_x: float, size_y: float, verts_x: int, verts_y: int):
    """A grid's points (x-major, as Blender's), quads, their UVs and its edges, on Z = 0."""
    ex, ey = verts_x - 1, verts_y - 1
    dx = size_x / ex if ex else 0.0
    dy = size_y / ey if ey else 0.0
    x, y = np.meshgrid(np.arange(verts_x), np.arange(verts_y), indexing="ij")
    positions = np.stack(
        [(x - ex / 2) * dx, (y - ey / 2) * dy, np.zeros_like(x, float)], axis=-1
    ).reshape(-1, 3)
    index = np.arange(verts_x * verts_y, dtype=np.int32).reshape(verts_x, verts_y)
    quads = np.stack(
        [index[:-1, :-1], index[1:, :-1], index[1:, 1:], index[:-1, 1:]], axis=-1
    ).reshape(-1, 4)
    fx, fy = (x / ex if ex else x * 0.0), (y / ey if ey else y * 0.0)
    uv_points = np.stack([fx, fy], axis=-1).reshape(-1, 2)
    edges = np.concatenate(
        [
            np.stack([index[:-1, :].ravel(), index[1:, :].ravel()], axis=1),
            np.stack([index[:, :-1].ravel(), index[:, 1:].ravel()], axis=1),
        ]
    )
    return positions, quads, uv_points[quads.ravel()], edges


def grid(size_x: float, size_y: float, verts_x: int, verts_y: int) -> Geometry:
    """Grid: a plane of quads facing +Z, its UVs the unit square."""
    positions, quads, uvs, edges = _grid(size_x, size_y, verts_x, verts_y)
    return mesh(positions, np.full(len(quads), 4), quads.ravel(), uvs, edges=edges)


# A cube's sides: the axis each faces, which way, and the two axes across it, the first turning
# into the second anticlockwise seen from outside.
_SIDES = (
    (0, 1, 1, 2),  # +X: Y, Z
    (0, 0, 2, 1),  # -X
    (1, 1, 2, 0),  # +Y: Z, X
    (1, 0, 0, 2),  # -Y
    (2, 1, 0, 1),  # +Z: X, Y
    (2, 0, 1, 0),  # -Z
)


def _cube_uv(axis: int, positive: int, f: np.ndarray) -> np.ndarray:
    """Blender's cube unwrap, a cross: each side a quarter wide, the four around in a row with
    the top above the front and the bottom below it. `f` is each corner's place in the box,
    0 to 1 on each axis."""
    fx, fy, fz = f[:, 0] * 0.25, f[:, 1] * 0.25, f[:, 2] * 0.25
    u, v = {
        (0, 1): (0.5 + fy, 0.375 + fz),
        (0, 0): (0.25 - fy, 0.375 + fz),
        (1, 1): (1.0 - fx, 0.375 + fz),
        (1, 0): (0.25 + fx, 0.375 + fz),
        (2, 1): (0.25 + fx, 0.625 + fy),
        (2, 0): (0.25 + fx, 0.375 - fy),
    }[(axis, positive)]
    return np.stack([u, v], axis=1)


def _plane(size: np.ndarray, counts: tuple[int, int, int], flat: int) -> Geometry:
    """A cube with one axis of one point: a grid across the other two, facing along the first
    that follows `flat` (+X for X's, -Y for Y's, +Z for Z's), as Blender's is."""
    across = [a for a in range(3) if a != flat]
    positions, quads, uvs, edges = _grid(
        size[across[0]], size[across[1]], counts[across[0]], counts[across[1]]
    )
    placed = np.zeros_like(positions)
    placed[:, across[0]], placed[:, across[1]] = positions[:, 0], positions[:, 1]
    return mesh(placed, np.full(len(quads), 4), quads.ravel(), uvs, edges=edges)


def cube(size: np.ndarray, verts_x: int, verts_y: int, verts_z: int) -> Geometry:
    """Cube: a box of quads, each side a grid of its two axes' vertices, unwrapped as a cross.
    One vertex on an axis makes it a grid; on two, a line; on all three, a point."""
    counts = (verts_x, verts_y, verts_z)
    flat = [a for a in range(3) if counts[a] == 1]
    if len(flat) == 3:
        return mesh(np.zeros((1, 3)))
    if len(flat) == 2:
        (along,) = {0, 1, 2} - set(flat)
        step, start = np.zeros(3), np.zeros(3)
        step[along] = size[along] / (counts[along] - 1)
        start[along] = -size[along] / 2
        return line(start, step, counts[along])
    if flat:
        return _plane(size, counts, flat[0])
    n = np.array(counts)
    keys, uvs = [], []
    for axis, positive, u, v in _SIDES:
        a, b = np.meshgrid(np.arange(n[u] - 1), np.arange(n[v] - 1), indexing="ij")
        a, b = a.ravel(), b.ravel()
        corners = np.zeros((len(a), 4, 3), np.int64)
        corners[:, :, axis] = n[axis] - 1 if positive else 0
        for k, (da, db) in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
            corners[:, k, u], corners[:, k, v] = a + da, b + db
        corners = corners.reshape(-1, 3)
        keys.append((corners[:, 0] * n[1] + corners[:, 1]) * n[2] + corners[:, 2])
        uvs.append(_cube_uv(axis, positive, corners / (n - 1)))
    found, corner_verts = np.unique(np.concatenate(keys), return_inverse=True)
    lattice = np.stack([found // (n[1] * n[2]), found // n[2] % n[1], found % n[2]], axis=1)
    positions = (lattice / (n - 1) - 0.5) * size
    faces = len(corner_verts) // 4
    return mesh(positions, np.full(faces, 4), corner_verts, np.concatenate(uvs))


def points(count: int, position: np.ndarray, radius: float | np.ndarray) -> Geometry:
    """Points: `count` points, each at `position` with `radius`, and nothing joining them;
    each value one for all or each point's own."""
    made = mesh(np.array(np.broadcast_to(position, (count, 3))))
    assert made.mesh is not None
    r = np.array(np.broadcast_to(radius, (count,)), np.float32)
    made.mesh.attributes["radius"] = Attribute("point", r)
    return made


def with_uv(g: Geometry, named: dict[str, str]) -> Geometry:
    """A primitive with its UVMap kept again as the anonymous attribute `named` gives its UV
    Map output (docs/graph/fields.md#field-outputs), where it names one."""
    m, name = g.mesh, named.get("uv_map")
    if name is None or m is None or "UVMap" not in m.attributes:
        return g
    attrs = {**m.attributes, name: m.attributes["UVMap"]}
    return Geometry(replace(m, attributes=attrs), g.instances, g.name, g.images)
