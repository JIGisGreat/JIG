"""Rays cast by Intel's Embree (docs/graph/fields.md#sampling), through `embreex` where it's
installed (BSD-3-Clause, Embree's own Apache-2.0; it has no wheel for Linux on arm64, where
`raycast.Rays` casts them all). Embree works in single precision, so each hit it finds is worked
out again in double for its triangle, as `Rays` works one out, and a ray whose hit isn't clearly
inside its triangle and in front of it is cast again by `Rays`: near an edge, where two meet and
the lower index wins, or near its start. Rays start a hair behind their place, so a triangle at
it isn't missed by rounding. What `Rays` would hit is what's hit, but where triangles overlap
within single precision's rounding."""

from __future__ import annotations

import importlib
import threading
from typing import Any

import numpy as np

from .. import stopping
from .raycast import Rays, hits


def _module(name: str) -> Any:
    """`embreex`'s module, or None on a platform without its wheel."""
    try:
        return importlib.import_module(f"embreex.{name}")
    except ImportError:
        return None


rtcore, rtcore_scene, mesh_construction = (
    _module(n) for n in ("rtcore", "rtcore_scene", "mesh_construction")
)
EMBREE = None not in (rtcore, rtcore_scene, mesh_construction)
# Rays cast at once, each batch on a thread of its own.
_BATCH = 1 << 16
# How far behind its place a ray starts, of the scene's size and its place's, and how far inside
# its triangle a hit is to be taken as Embree finds it: each corner's weight at least this.
_BEHIND = 1e-5
_INSIDE = 1e-5
# How much larger each triangle is in the scene: a corner's weight 1e-4 more at its edges.
_LARGER = 3e-4
_device: Any = None
_lock = threading.Lock()


def _scene(corners: np.ndarray) -> Any:
    """An Embree scene of the triangles, each a little larger about its middle, so a ray `Rays`
    would take as hitting an edge (within its `_EDGE`) hits it too, whatever the rounding."""
    global _device
    with _lock:
        if _device is None:
            _device = rtcore.EmbreeDevice()
    scene = rtcore_scene.EmbreeScene(_device)
    middle = corners.mean(axis=1, keepdims=True)
    larger = middle + (corners - middle) * (1 + _LARGER)
    mesh_construction.TriangleMesh(scene, np.ascontiguousarray(larger, np.float32))
    return scene


def rays(corners: np.ndarray) -> Rays | EmbreeRays:
    """What casts rays at triangles `corners`: Embree where it's installed, else `Rays`."""
    return EmbreeRays(corners) if EMBREE and len(corners) else Rays(corners)


class EmbreeRays:
    """A mesh's triangles, `corners` their points' places, in an Embree scene, with `Rays` made
    of them only when a ray needs it."""

    def __init__(self, corners: np.ndarray) -> None:
        self.corners = corners.astype(np.float64)
        self.scene = _scene(self.corners)
        low, high = self.corners.min(axis=(0, 1)), self.corners.max(axis=(0, 1))
        self.size = float(np.abs(np.stack([low, high])).max() + (high - low).max())
        self._grid: Rays | None = None

    def grid(self) -> Rays:
        with _lock:
            if self._grid is None:
                self._grid = Rays(self.corners)
            return self._grid

    def cast(self, o: np.ndarray, d: np.ndarray, length: np.ndarray):
        """Each ray's first hit within `length` along `d` (of length 1) from `o`: its triangle
        (-1 for none), its distance, and the weights of the triangle's corners there."""
        m = len(o)
        tri, far, weights = np.full(m, -1), np.full(m, np.inf), np.zeros((m, 3))
        again = np.zeros(m, bool)
        parts = [slice(a, a + _BATCH) for a in range(0, m, _BATCH)]
        each = lambda s: self._cast(o[s], d[s], length[s], tri[s], far[s], weights[s], again[s])  # noqa: E731
        # a stopped run's rays go no further (docs/graph/execution/README.md)
        stopping.spread(each, parts)
        r = np.flatnonzero(again)
        if len(r):
            tri[r], far[r], weights[r] = self.grid().cast(o[r], d[r], length[r])
        return tri, far, weights

    def _cast(self, o, d, length, tri, far, weights, again) -> None:
        """`cast` for some rays, written into `tri`, `far` and `weights` in place, those to cast
        again marked in `again`."""
        live = np.flatnonzero(
            np.isfinite(o).all(axis=1) & np.isfinite(d).all(axis=1) & (np.abs(d).sum(axis=1) > 0)
            & (length >= 0)
        )  # fmt: skip
        if not len(live):
            return
        back = _BEHIND * (self.size + np.abs(o[live]).max(axis=1))
        start = o[live] - d[live] * back[:, None]
        reach = np.minimum((length[live] + back) * (1 + 1e-5) + back, 3e38)
        found = self.scene.run(start.astype(np.float32), d[live].astype(np.float32),
                               dists=reach.astype(np.float32))  # fmt: skip
        got = np.flatnonzero(found >= 0)
        r, which = live[got], found[got].astype(np.int64)
        c = self.corners[which]
        t, w = hits(o[r], d[r], c[:, 0], c[:, 1], c[:, 2])
        inside = np.isfinite(t) & (w.min(axis=1) >= _INSIDE)
        again[r[~inside]] = True
        keep = inside & (t <= length[r] * (1 + 1e-12))
        r, which, t, w = r[keep], which[keep], t[keep], w[keep]
        tri[r], far[r], weights[r] = which, t, w
