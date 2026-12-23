"""Marching cubes (docs/ai/models/sound-and-3d.md#generating-geometry): a surface where a grid of
values crosses a level, as triangles whose vertices sit on the cells' edges, shared between the
cells that meet there, so the mesh is joined. Its table is made here rather than copied: each of a
cube's 256 cases is drawn on its six faces, a face's crossings joined so that each corner above the
level is cut off on its own (which a face's other cube does too, as it sees the same corners, so no
holes open between cubes), and each loop the faces' pieces make is a fan of triangles. They face
away from the values above the level, out of a shape whose inside is above it."""

from __future__ import annotations

import functools
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import torch

# A cube's corners, bit 0 its x, bit 1 its y, bit 2 its z; its edges, each from a corner along an
# axis, by the axis and then the corner.
AXES = ((1, 0, 0), (0, 1, 0), (0, 0, 1))
EDGES = [(c, a) for a in range(3) for c in range(8) if not c >> a & 1]


def _edge(c: int, d: int) -> int:
    lo, hi = min(c, d), max(c, d)
    return EDGES.index((lo, (hi ^ lo).bit_length() - 1))


def _faces() -> list[list[int]]:
    """Each face's corners in turn, anticlockwise as seen from outside the cube."""
    out = []
    for a in range(3):
        u, v = (a + 1) % 3, (a + 2) % 3
        for side in (0, 1):
            ring = [side << a | x << u | y << v for x, y in ((0, 0), (1, 0), (1, 1), (0, 1))]
            out.append(ring if side else ring[::-1])
    return out


def _case(case: int) -> list[tuple[int, int, int]]:
    """The triangles of the case whose corners above the level are `case`'s bits, as edges."""
    above = [bool(case >> c & 1) for c in range(8)]
    after: dict[int, int] = {}
    for ring in _faces():
        crossed = []
        for i in range(4):
            c, d = ring[i], ring[(i + 1) % 4]
            if above[c] != above[d]:
                crossed.append((_edge(c, d), above[d]))  # (its edge, whether it goes in)
        # Each crossing into what's above joins the next out of it, cutting off each corner.
        for i, (edge, enters) in enumerate(crossed):
            if enters:
                after[edge] = next(e for e, inn in crossed[i + 1 :] + crossed[:i] if not inn)
    triangles = []
    while after:
        first = next(iter(after))
        loop = [first]
        while (nxt := after.pop(loop[-1])) != first:
            loop.append(nxt)
        triangles += [(loop[0], loop[i], loop[i + 1]) for i in range(1, len(loop) - 1)]
    return triangles


@functools.cache
def table() -> torch.Tensor:
    """Every case's triangles as edges (256 × most × 3), -1 past its last; torch is imported
    here and in `surface`, so the table's cases are tried without it."""
    import torch

    cases = [_case(c) for c in range(256)]
    most = max(len(t) for t in cases)
    out = torch.full((256, most, 3), -1, dtype=torch.long)
    for c, triangles in enumerate(cases):
        if triangles:
            out[c, : len(triangles)] = torch.tensor(triangles)
    return out


def surface(grid: torch.Tensor, level: float = 0.0) -> tuple[torch.Tensor, torch.Tensor]:
    """The surface where `grid` (a value at each point of a lattice) crosses `level`: its vertices,
    in the grid's points (0 to its size less one, on each axis), and its triangles."""
    import torch

    dev = grid.device
    above = grid > level
    nx, ny, nz = (s - 1 for s in grid.shape)
    case = torch.zeros((nx, ny, nz), dtype=torch.uint8, device=dev)
    for c in range(8):
        x, y, z = c & 1, c >> 1 & 1, c >> 2 & 1
        case |= above[x : x + nx, y : y + ny, z : z + nz].to(torch.uint8) << c
    del above
    cells = torch.nonzero((case != 0) & (case != 255))
    if not len(cells):
        return torch.zeros((0, 3), device=dev), torch.zeros((0, 3), dtype=torch.long, device=dev)
    found = table().to(dev)[case[cells[:, 0], cells[:, 1], cells[:, 2]].long()]
    del case
    kept = found[:, :, 0] >= 0
    edges = found[kept]  # (triangles, 3)
    cell = cells[:, None].expand(-1, found.shape[1], -1)[kept]  # each triangle's cell
    corner = torch.tensor([c for c, _ in EDGES], device=dev)[edges]
    axis = torch.tensor([a for _, a in EDGES], device=dev)[edges]
    bits = torch.stack([corner & 1, corner >> 1 & 1, corner >> 2 & 1], dim=-1)
    start = cell[:, None] + bits  # (triangles, 3, 3): each vertex's edge's first point
    size = torch.tensor(grid.shape, device=dev)
    points = (start[..., 0] * size[1] + start[..., 1]) * size[2] + start[..., 2]
    keys, faces = torch.unique(axis * grid.numel() + points, return_inverse=True)
    axis, points = keys // grid.numel(), keys % grid.numel()
    at = torch.stack([points // (size[1] * size[2]), points // size[2] % size[1], points % size[2]])
    step = torch.tensor(AXES, device=dev)[axis].T
    v0 = grid[at[0], at[1], at[2]].float()
    v1 = grid[at[0] + step[0], at[1] + step[1], at[2] + step[2]].float()
    t = ((level - v0) / (v1 - v0)).clamp(0, 1)
    vertices = at.T.float() + t[:, None] * step.T.float()
    return vertices, faces
