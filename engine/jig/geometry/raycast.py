"""Rays cast at a mesh's triangles (docs/graph/fields.md#sampling), as Blender's Raycast casts
them: each ray's first hit, from either side, within its length. The triangles are sorted into a
grid of cells over their bounds, and every ray walks the cells it passes through together, nearest
first (Amanatides and Woo's), testing only the triangles in the cell it's in (Möller and
Trumbore's), so a ray stops at the first cell it hits something in. Where large triangles overlap
(stacked planes, a shell around a dense mesh), each would be listed in many cells, so the grid is
made coarser until its entries are few enough: a ray's first hit is the same whatever the grid."""

from __future__ import annotations

import numpy as np
from scipy.ndimage import distance_transform_cdt

from .. import stopping

# About this many cells for each triangle, and at most this many along a side.
_CELLS_EACH = 2
_SIDE = 256
# At most about this many entries in the grid for each triangle, or this many in all if more.
_ENTRIES_EACH = 8
_ENTRIES_LEAST = 1 << 20
# How far outside a triangle's edges a ray still hits it, as Blender's FLT_EPSILON.
_EDGE = 1.2e-7
# Rays cast at once, each batch on a thread of its own, and at most about this many of their
# triangles tried at once by each.
_BATCH = 1 << 16
_TESTS = 1 << 16


def _cross(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return np.cross(a, b)


def _dot(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return np.einsum("ij,ij->i", a, b)


def hits(o: np.ndarray, d: np.ndarray, a: np.ndarray, b: np.ndarray, c: np.ndarray):
    """Where each ray from `o` along `d` meets its triangle: the distance along it (inf where it
    doesn't) and the weights of the triangle's corners there."""
    e1, e2 = b - a, c - a
    pv = _cross(d, e2)
    det = _dot(e1, pv)
    with np.errstate(all="ignore"):
        inv = 1.0 / det
        tv = o - a
        u = _dot(tv, pv) * inv
        qv = _cross(tv, e1)
        v = _dot(d, qv) * inv
        t = _dot(e2, qv) * inv
    ok = (np.abs(det) > 1e-30) & (u >= -_EDGE) & (v >= -_EDGE) & (u + v <= 1 + _EDGE) & (t >= 0)
    return np.where(ok, t, np.inf), np.stack([1 - u - v, u, v], axis=1)


class Rays:
    """A mesh's triangles, `corners` their points' places, sorted into cells for casting at."""

    def __init__(self, corners: np.ndarray) -> None:
        self.corners = corners.astype(np.float64)  # (n, 3, 3)
        n = len(corners)
        if not n:
            self.low = self.size = np.zeros(3)
            self.cells = np.ones(3, np.int64)
            self.starts, self.members = np.zeros(2, np.int64), np.zeros(0, np.int64)
            self.room = np.zeros(1, np.int64)
            return
        low, high = self.corners.min(axis=(0, 1)), self.corners.max(axis=(0, 1))
        span = high - low
        pad = max(float(span.max()) * 1e-6, 1e-9)
        low, span = low - pad, span + 2 * pad
        flat = span <= 4 * pad
        side = (np.prod(span[~flat]) / (_CELLS_EACH * n)) ** (1 / max((~flat).sum(), 1))
        cells = np.where(flat, 1, np.clip(np.ceil(span / side), 1, _SIDE)).astype(np.int64)
        # Each triangle in each cell its bounds touch, halving the cells along each side while
        # that lists too many.
        budget = max(_ENTRIES_EACH * n, _ENTRIES_LEAST)
        while True:
            self.low, self.size, self.cells = low, span / cells, cells
            lo = self._cell(self.corners.min(axis=1))
            extent = self._cell(self.corners.max(axis=1)) - lo + 1
            count = np.prod(extent, axis=1)
            if count.sum() <= budget or (cells == 1).all():
                break
            cells = (cells + 1) // 2
        tri = np.repeat(np.arange(n), count)
        k = np.arange(len(tri)) - np.repeat(np.cumsum(count) - count, count)
        ex = extent[tri]
        at = lo[tri] + np.stack(
            [k % ex[:, 0], k // ex[:, 0] % ex[:, 1], k // (ex[:, 0] * ex[:, 1])], 1
        )
        cell = self._id(at)
        order = np.argsort(cell, kind="stable")
        self.members = tri[order]
        self.starts = np.searchsorted(cell[order], np.arange(np.prod(cells) + 1))
        # How many cells from each to the nearest with a triangle in it, along any axis or
        # diagonal (0 for one that has), so a ray in an empty one leaps the empty cells about it.
        taken = (np.diff(self.starts) > 0).reshape(cells[::-1])
        room = distance_transform_cdt(~taken, metric="chessboard")
        self.room = np.asarray(room).reshape(-1)

    def _leap(self, o, d, live, cell, nxt, step, leap, room) -> None:
        """Rays `leap` of `live` taken to where they leave the empty cells within `room` of
        theirs, `cell` and `nxt` set again there."""
        r, s = live[leap], step[leap]
        reach = cell[leap] + np.where(s > 0, room[:, None] + 1, -room[:, None])
        with np.errstate(all="ignore"):
            t = np.where(s != 0, (self.low + reach * self.size - o[r]) / d[r], np.inf).min(axis=1)
            cell[leap] = self._cell(o[r] + d[r] * t[:, None])
            edge = self.low + (cell[leap] + (s > 0)) * self.size
            nxt[leap] = np.where(s != 0, (edge - o[r]) / d[r], np.inf)

    def _try(self, o, d, length, live, first, count, leaving, a, b, done, out) -> None:
        """The triangles in the cells of rays `a` to `b` of `live` tried, each ray's first hit
        in its cell written to `out` and marked `done`."""
        tri, far, weights = out
        n = count[a:b]
        rows = np.repeat(np.arange(a, b), n)
        members = self.members[np.repeat(first[a:b], n) + np.arange(len(rows))
                               - np.repeat(np.cumsum(n) - n, n)]  # fmt: skip
        c = self.corners[members]
        r = live[rows]
        t, w = hits(o[r], d[r], c[:, 0], c[:, 1], c[:, 2])
        t = np.where(t <= np.minimum(leaving[rows], length[r]) * (1 + 1e-12), t, np.inf)
        # Each ray's nearest hit, of two as near the lower triangle's.
        some = np.flatnonzero(n)
        if not len(some):
            return
        begin = (np.cumsum(n) - n)[some]
        near = np.minimum.reduceat(t, begin)
        each = np.repeat(np.arange(len(some)), n[some])
        lowest = np.where(t == near[each], members, np.iinfo(np.int64).max)
        lowest = np.minimum.reduceat(lowest, begin)
        best = np.flatnonzero((members == lowest[each]) & (t == near[each]))
        best = best[np.isfinite(t[best])]
        done[rows[best]] = True
        got = live[rows[best]]
        tri[got], far[got], weights[got] = members[best], t[best], w[best]

    def _cell(self, p: np.ndarray) -> np.ndarray:
        return np.clip(np.floor((p - self.low) / self.size), 0, self.cells - 1).astype(np.int64)

    def _id(self, cell: np.ndarray) -> np.ndarray:
        x, y, z = self.cells
        return cell[:, 0] + x * (cell[:, 1] + y * cell[:, 2])

    def cast(self, o: np.ndarray, d: np.ndarray, length: np.ndarray):
        """Each ray's first hit within `length` along `d` (of length 1) from `o`: its triangle
        (-1 for none), its distance, and the weights of the triangle's corners there."""
        m = len(o)
        tri, far, weights = np.full(m, -1), np.full(m, np.inf), np.zeros((m, 3))
        if not len(self.corners) or not m:
            return tri, far, weights
        parts = [slice(a, a + _BATCH) for a in range(0, m, _BATCH)]
        walk = lambda s: self._walk(o[s], d[s], length[s], tri[s], far[s], weights[s])  # noqa: E731
        # a stopped run's rays go no further (docs/graph/execution/README.md)
        stopping.spread(walk, parts)
        return tri, far, weights

    def _walk(self, o, d, length, tri, far, weights) -> None:
        """`cast` for some rays, written into `tri`, `far` and `weights` in place."""
        high = self.low + self.size * self.cells
        with np.errstate(all="ignore"):
            inv = 1.0 / d
            t0, t1 = (self.low - o) * inv, (high - o) * inv
            enter = np.nan_to_num(np.minimum(t0, t1), nan=-np.inf).max(axis=1)
            leave = np.nan_to_num(np.maximum(t0, t1), nan=np.inf).min(axis=1)
        enter, leave = np.maximum(enter, 0.0), np.minimum(leave, length)
        live = np.flatnonzero(
            (enter <= leave) & np.isfinite(d).all(axis=1) & (np.abs(d).sum(1) > 0)
        )
        start = o[live] + d[live] * enter[live, None]
        cell = self._cell(start)
        dl = d[live]
        step = np.sign(dl).astype(np.int64)
        with np.errstate(all="ignore"):
            edge = self.low + (cell + (step > 0)) * self.size
            nxt = np.where(step != 0, (edge - o[live]) / dl, np.inf)
            delta = np.where(step != 0, self.size / np.abs(dl), np.inf)
        while len(live):
            stopping.check()
            ids = self._id(cell)
            leap = np.flatnonzero(self.room[ids] > 1)
            if len(leap):
                self._leap(o, d, live, cell, nxt, step, leap, self.room[ids[leap]] - 1)
                ids = self._id(cell)
            leaving = nxt.min(axis=1)
            first, count = self.starts[ids], self.starts[ids + 1] - self.starts[ids]
            done = np.zeros(len(live), bool)
            # The rays' triangles tried a share at a time, so a crowded cell can't fill memory.
            ends = np.cumsum(count)
            cut = np.searchsorted(ends, np.arange(_TESTS, ends[-1], _TESTS), side="right")
            for a, b in zip([0, *cut], [*cut, len(live)], strict=True):
                if a < b:
                    self._try(o, d, length, live, first, count, leaving, a, b, done,
                              (tri, far, weights))  # fmt: skip
            # On to the next cell, along the axis whose edge comes first.
            axis = nxt.argmin(axis=1)
            k = np.arange(len(live))
            cell[k, axis] += step[k, axis]
            out = (
                (cell[k, axis] < 0) | (cell[k, axis] >= self.cells[axis]) | (leaving > leave[live])
            )
            nxt[k, axis] += delta[k, axis]
            keep = ~(done | out)
            live, cell, nxt, delta, step = (
                live[keep],
                cell[keep],
                nxt[keep],
                delta[keep],
                step[keep],
            )
