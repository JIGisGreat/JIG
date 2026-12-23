"""The nearest element of a mesh to each of many places (docs/graph/fields.md#sampling): a point,
an edge or a triangle, and the closest place on it, as Blender's BVH trees find them. Points are
found with SciPy's `KDTree`. Edges and triangles are sorted along a Morton curve into leaves of a
few, paired level by level into boxes (a linear BVH), a box of triangles turned to face the way
they do. Each place starts from the element whose middle is nearest of one in 32, or of all close
by (`KDTree` again: of all, it's slow where many are about as near), then goes down the levels
keeping only the boxes that could hold something nearer, many places at once but at most
`_PAIRS` boxes, so its memory is bounded; the elements of the leaves left are tried exactly."""

from __future__ import annotations

import numpy as np
from scipy.spatial import KDTree

from .. import stopping

# Elements in a leaf; one element in this many, along the curve, for a first guess; and places
# looked for at once, each batch on a thread of its own.
_LEAF = 2
_COARSE = 32
_BATCH = 1 << 12
# Pairs of place and box worked on at once by each batch, which bounds its memory.
_PAIRS = 1 << 16
# Each test's bound a little loose, so rounding never drops an element as near as the nearest.
_SLACK = 1 + 1e-9


def _dot(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return np.einsum("ij,ij->i", a, b)


def on_segments(p: np.ndarray, a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """How far along each segment from `a` to `b` the place on it closest to `p` is, 0 to 1."""
    ab = b - a
    length = _dot(ab, ab)
    with np.errstate(all="ignore"):
        t = np.where(length > 0, _dot(p - a, ab) / length, 0.0)
    return np.clip(np.nan_to_num(t), 0.0, 1.0)


def on_triangles(p: np.ndarray, a: np.ndarray, b: np.ndarray, c: np.ndarray) -> np.ndarray:
    """The place on each triangle closest to `p`, as weights of its corners (Ericson's Real-Time
    Collision Detection, 5.1.5): a corner's, an edge's or inside."""
    ab, ac = b - a, c - a
    d1, d2 = _dot(ab, p - a), _dot(ac, p - a)
    d3, d4 = _dot(ab, p - b), _dot(ac, p - b)
    d5, d6 = _dot(ab, p - c), _dot(ac, p - c)
    va, vb, vc = d3 * d6 - d5 * d4, d5 * d2 - d1 * d6, d1 * d4 - d3 * d2
    with np.errstate(all="ignore"):
        whole = va + vb + vc
        v, w = vb / whole, vc / whole
        out = np.stack([1 - v - w, v, w], axis=1)
        # Ericson's regions, the first that holds winning: so the last written here.
        e = (d4 - d3) / ((d4 - d3) + (d5 - d6))
        out = _put(out, (va <= 0) & (d4 - d3 >= 0) & (d5 - d6 >= 0), 0, 1 - e, e)
        e = d2 / (d2 - d6)
        out = _put(out, (vb <= 0) & (d2 >= 0) & (d6 <= 0), 1 - e, 0, e)
        out = _put(out, (d6 >= 0) & (d5 <= d6), 0, 0, 1)
        e = d1 / (d1 - d3)
        out = _put(out, (vc <= 0) & (d1 >= 0) & (d3 <= 0), 1 - e, e, 0)
        out = _put(out, (d3 >= 0) & (d4 <= d3), 0, 1, 0)
        out = _put(out, (d1 <= 0) & (d2 <= 0), 1, 0, 0)
    # A triangle with no area, a line, its corners' nearest.
    bad = ~np.isfinite(out).all(axis=1)
    if bad.any():
        near = np.argmin([((p - q)[bad] ** 2).sum(axis=1) for q in (a, b, c)], axis=0)
        out[bad] = np.eye(3)[near]
    return out


def _put(out: np.ndarray, where: np.ndarray, *weights) -> np.ndarray:
    made = np.stack(np.broadcast_arrays(*weights, out[:, 0])[:3], axis=1)
    return np.where(where[:, None], made, out)


def _morton(p: np.ndarray) -> np.ndarray:
    """Each place's place along a Morton curve through the box they're in, 10 bits an axis."""
    low, span = p.min(axis=0), np.ptp(p, axis=0)
    q = (np.divide(p - low, span, out=np.zeros_like(p), where=span > 0) * 1023).astype(np.uint64)
    code = np.zeros(len(p), np.uint64)
    for bit in range(10):
        for axis in range(3):
            code |= ((q[:, axis] >> np.uint64(bit)) & np.uint64(1)) << np.uint64(3 * bit + axis)
    return code


def _gap(p: np.ndarray, box: np.ndarray) -> np.ndarray:
    """How far each place is from its box, squared, 0 inside: a box its lowest corner and its
    highest along its axes, then its axes, the rows of a rotation."""
    q = np.einsum("mij,mj->mi", box[:, 6:].reshape(-1, 3, 3), p)
    out = np.maximum(np.maximum(box[:, :3] - q, q - box[:, 3:6]), 0.0)
    return np.einsum("ij,ij->i", out, out)


def _facing(way: np.ndarray) -> np.ndarray:
    """Axes for boxes facing each way, rows of a rotation: the way itself, then two across it
    (the world's axes where there's no way)."""
    length = np.linalg.norm(way, axis=1)
    n = np.where(length[:, None] > 0, way / np.where(length > 0, length, 1)[:, None], [0, 0, 1])
    least = np.eye(3)[np.abs(n).argmin(axis=1)]
    t = np.cross(n, least)
    t /= np.linalg.norm(t, axis=1)[:, None]
    return np.stack([t, np.cross(n, t), n], axis=1)


class Nearest:
    """A mesh's points (each a row of one), edges (two) or triangles (three), `corners` their
    points' places, ready to find the nearest to many places."""

    def __init__(self, positions: np.ndarray, elements: np.ndarray) -> None:
        self.corners = positions.astype(np.float64)[elements]  # (n, k, 3)
        self.k = elements.shape[1]
        n = len(elements)
        middle = self.corners.mean(axis=1) if n else np.zeros((0, 3))
        self.middles = KDTree(middle)
        # Each element's middle and how far its furthest point is from it, a ball around it.
        self.middle = middle
        self.radius = (
            np.linalg.norm(self.corners - middle[:, None], axis=2).max(axis=1)
            if n
            else middle[:, 0]
        )
        if self.k == 1 or not n:
            return
        self.order = np.argsort(_morton(middle), kind="stable")
        self.some = self.order[::_COARSE]
        self.coarse = KDTree(middle[self.some])
        self.close = float(np.median(self.radius)) * 2 * _COARSE**0.5
        c = self.corners[self.order]
        facing = np.zeros((n, 3))
        if self.k == 3:
            # Each triangle's plane, no place on it nearer than that, and the way it faces.
            normal = np.cross(self.corners[:, 1] - self.corners[:, 0],
                              self.corners[:, 2] - self.corners[:, 0])  # fmt: skip
            length = np.linalg.norm(normal, axis=1)
            self.normal = normal / np.where(length == 0, 1.0, length)[:, None]
            self.offset = np.einsum("ij,ij->i", self.normal, self.corners[:, 0])
            facing = normal[self.order]
        # Each level's boxes, the leaves' last, a node over `size` elements in order. A box of
        # triangles is turned to face the way they do, so it's thin where they're nearly flat.
        xyz = c.reshape(-1, 3).T.copy()
        self.levels: list[np.ndarray] = []
        size = _LEAF
        while True:
            starts = np.arange(0, n, size)
            if self.k == 3:
                axes = _facing(np.add.reduceat(facing, starts))
            else:
                axes = np.tile(np.eye(3), (len(starts), 1, 1))
            box = np.zeros((len(starts), 15))
            box[:, 6:] = axes.reshape(-1, 9)
            for i in range(3):
                along = sum(np.repeat(axes[:, i, j], self.k * size)[: xyz.shape[1]] * xyz[j]
                            for j in range(3))  # fmt: skip
                box[:, i] = np.minimum.reduceat(along, starts * self.k)
                box[:, 3 + i] = np.maximum.reduceat(along, starts * self.k)
            self.levels.insert(0, box)
            if len(starts) == 1:
                break
            size *= 2

    def __len__(self) -> int:
        return len(self.corners)

    def closest(self, p: np.ndarray, which: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """The closest place to each `p` on element `which`, as weights of its points, and
        the distance."""
        c = self.corners[which]
        if self.k == 1:
            w = np.ones((len(p), 1))
        elif self.k == 2:
            t = on_segments(p, c[:, 0], c[:, 1])
            w = np.stack([1 - t, t], axis=1)
        else:
            w = on_triangles(p, c[:, 0], c[:, 1], c[:, 2])
        at = np.einsum("ek,ekd->ed", w, c)
        return w, np.nan_to_num(np.linalg.norm(at - p, axis=1), nan=np.inf)

    def find(self, p: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Each place's nearest element, the closest place on it as weights of its points, and
        the distance; of two as near, the one of lower index."""
        p = np.asarray(p, np.float64).reshape(-1, 3)
        found = np.zeros(len(p), np.int64)
        weights, far = np.zeros((len(p), self.k)), np.full(len(p), np.inf)
        if not len(self.corners) or not len(p):
            return found, weights, far
        parts = [slice(a, a + _BATCH) for a in range(0, len(p), _BATCH)]
        each = lambda s: self._find(p[s], found[s], weights[s], far[s])  # noqa: E731
        stopping.spread(each, parts)  # a stopped run's search ends (docs/graph/execution/README.md)
        return found, weights, far

    def _find(self, p: np.ndarray, found: np.ndarray, weights: np.ndarray, far: np.ndarray):
        """`find` for some places, written into `found`, `weights` and `far` in place: the
        element whose middle is nearest first, then nearer ones looked for down the levels."""
        if self.k == 1:
            found[:] = np.asarray(self.middles.query(p)[1])
            weights[:], far[:] = self.closest(p, found)
            return
        # A first guess: the element whose middle is nearest of a few, bettered by the nearest
        # of all within about the few's spacing, which stays quick where many are about as near.
        found[:] = self.some[np.asarray(self.coarse.query(p)[1])]
        weights[:], far[:] = self.closest(p, found)
        near = np.asarray(self.middles.query(p, distance_upper_bound=self.close)[1])
        ok = np.flatnonzero(near < len(self.corners))
        w, d = self.closest(p[ok], near[ok])
        better = d < far[ok]
        r = ok[better]
        found[r], weights[r], far[r] = near[r], w[better], d[better]
        # Each piece of work, a level and its pairs of place and box, at most _PAIRS of them;
        # the deepest first, so what its leaves find narrows what's left.
        stack = [(0, np.arange(len(p)), np.zeros(len(p), np.int64))]
        while stack:
            stopping.check()
            depth, rows, nodes = stack.pop()
            box = self.levels[depth]
            keep = _gap(p[rows], box[nodes]) <= (far[rows] * _SLACK) ** 2
            rows, nodes = rows[keep], nodes[keep]
            if depth + 1 == len(self.levels):
                self._leaves(p, rows, nodes, found, weights, far)
                continue
            rows, nodes = np.repeat(rows, 2), (2 * nodes[:, None] + [0, 1]).reshape(-1)
            inside = nodes < len(self.levels[depth + 1])
            rows, nodes = rows[inside], nodes[inside]
            for a in range((len(rows) - 1) // _PAIRS * _PAIRS, -1, -_PAIRS):
                stack.append((depth + 1, rows[a : a + _PAIRS], nodes[a : a + _PAIRS]))

    def _leaves(self, p, rows, nodes, found, weights, far) -> None:
        """The elements of each place's leaves tried, those nearer than its nearest kept."""
        rows = np.repeat(rows, _LEAF)
        at = (_LEAF * nodes[:, None] + np.arange(_LEAF)).reshape(-1)
        inside = at < len(self.order)
        rows, which = rows[inside], self.order[at[inside]]
        limit = far[rows] * _SLACK
        # Two cheap tests first: the ball around each element, and its plane.
        gap = np.einsum("ij,ij->i", d := p[rows] - self.middle[which], d)
        keep = gap <= (limit + self.radius[which]) ** 2
        if self.k == 3:
            rows, which, limit = rows[keep], which[keep], limit[keep]
            plane = np.abs(np.einsum("ij,ij->i", self.normal[which], p[rows]) - self.offset[which])
            keep = plane <= limit
        rows, which = rows[keep], which[keep]
        w, d = self.closest(p[rows], which)
        order = np.lexsort((which, d, rows))
        first = order[np.diff(rows[order], prepend=-1) != 0]
        r = rows[first]
        better = (d[first] < far[r]) | ((d[first] == far[r]) & (which[first] < found[r]))
        r, first = r[better], first[better]
        found[r], weights[r], far[r] = which[first], w[first], d[first]
