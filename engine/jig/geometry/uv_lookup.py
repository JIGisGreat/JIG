"""The triangle of a mesh's UV map a UV place is in (docs/graph/fields.md#sampling), as Blender's
reverse UV sampler finds it: the triangles sorted into a grid of cells over their UVs, each place
tried against those in its cell. A place inside two triangles that overlap is in neither, as
Blender's; one just outside every triangle, within a hair, is in the nearest."""

from __future__ import annotations

import numpy as np

# How far inside or outside a triangle counts as on its edge, Blender's.
_HAIR = 1e-5
_SIDE = 1024


def _weights(q: np.ndarray, a: np.ndarray, b: np.ndarray, c: np.ndarray) -> np.ndarray:
    """Each place's weights of its triangle's corners, in two dimensions; NaN for a triangle
    with no area."""
    v0, v1, v2 = b - a, c - a, q - a
    d00 = (v0 * v0).sum(1)
    d01 = (v0 * v1).sum(1)
    d11 = (v1 * v1).sum(1)
    d20 = (v2 * v0).sum(1)
    d21 = (v2 * v1).sum(1)
    whole = d00 * d11 - d01 * d01
    with np.errstate(all="ignore"):
        v = np.where(whole != 0, (d11 * d20 - d01 * d21) / whole, np.nan)
        w = np.where(whole != 0, (d00 * d21 - d01 * d20) / whole, np.nan)
    return np.stack([1 - v - w, v, w], axis=1)


class UVs:
    """A mesh's triangles by their corners' UVs, (n, 3, 2), ready to find places in."""

    def __init__(self, uv: np.ndarray) -> None:
        self.uv = uv.astype(np.float64)
        n = len(uv)
        if not n:
            self.low, self.size, self.cells = np.zeros(2), np.ones(2), np.ones(2, np.int64)
            self.starts, self.members = np.zeros(2, np.int64), np.zeros(0, np.int64)
            return
        low, high = self.uv.min(axis=(0, 1)) - _HAIR, self.uv.max(axis=(0, 1)) + _HAIR
        side = int(np.clip(np.ceil(np.sqrt(n)), 1, _SIDE))
        self.low, self.cells = low, np.array([side, side])
        self.size = (high - low) / side
        lo = self._cell(self.uv.min(axis=1) - _HAIR)
        hi = self._cell(self.uv.max(axis=1) + _HAIR)
        extent = hi - lo + 1
        count = extent[:, 0] * extent[:, 1]
        tri = np.repeat(np.arange(n), count)
        k = np.arange(len(tri)) - np.repeat(np.cumsum(count) - count, count)
        at = lo[tri] + np.stack([k % extent[tri, 0], k // extent[tri, 0]], axis=1)
        cell = at[:, 0] + side * at[:, 1]
        order = np.argsort(cell, kind="stable")
        self.members = tri[order]
        self.starts = np.searchsorted(cell[order], np.arange(side * side + 1))

    def _cell(self, q: np.ndarray) -> np.ndarray:
        return np.clip(np.floor((q - self.low) / self.size), 0, self.cells - 1).astype(np.int64)

    def find(self, q: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Each place's triangle and the weights of its corners there, and whether it's in
        exactly one."""
        q = np.asarray(q, np.float64).reshape(-1, 2)
        m = len(q)
        tri, weights, ok = np.zeros(m, np.int64), np.zeros((m, 3)), np.zeros(m, bool)
        if not len(self.uv) or not m:
            return tri, weights, ok
        inside = ((q >= self.low) & (q <= self.low + self.size * self.cells)).all(axis=1)
        cell = self._cell(q)
        ids = cell[:, 0] + self.cells[0] * cell[:, 1]
        count = np.where(inside, self.starts[ids + 1] - self.starts[ids], 0)
        rows = np.repeat(np.arange(m), count)
        offset = np.arange(len(rows)) - np.repeat(np.cumsum(count) - count, count)
        members = self.members[self.starts[ids][rows] + offset]
        c = self.uv[members]
        w = _weights(q[rows], c[:, 0], c[:, 1], c[:, 2])
        far = np.nan_to_num(np.maximum(-w, w - 1).max(axis=1), nan=np.inf)
        order = np.lexsort((members, far, rows))
        first = np.diff(rows[order], prepend=-1) != 0
        best = order[first]
        # A second triangle well inside too: the place is in two.
        twice = np.zeros(m, bool)
        heads = np.flatnonzero(first)
        has_next = np.append(heads[1:], len(order)) - heads > 1
        second = order[heads[has_next] + 1]
        twice[rows[second]] = far[second] < -_HAIR
        tri[rows[best]], weights[rows[best]] = members[best], w[best]
        ok[rows[best]] = far[best] < _HAIR
        return tri, weights, ok & ~twice
