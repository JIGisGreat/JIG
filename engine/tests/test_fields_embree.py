"""Raycast's rays cast by Embree (docs/graph/fields.md#sampling), where `embreex` is installed:
the same hits as `raycast.Rays`, which casts them where it isn't."""

from __future__ import annotations

import numpy as np
import pytest
from test_fields_selection import mesh_of

from jig.geometry import embree_rays, primitives
from jig.geometry.embree_rays import EmbreeRays, rays
from jig.geometry.model import triangles
from jig.geometry.raycast import Rays
from jig.geometry.round import uv_sphere

needs_embree = pytest.mark.skipif(not embree_rays.EMBREE, reason="embreex isn't installed")


def corners(g) -> np.ndarray:
    m = mesh_of(g)
    return m.positions.astype(np.float64)[m.corner_verts[triangles(m)[1]]]


def same(c, o, d, length) -> EmbreeRays:
    """Embree's hits checked against `Rays`': the same triangles, distances and weights."""
    fast = EmbreeRays(c)
    tri, far, w = fast.cast(o, d, length)
    want = Rays(c).cast(o, d, length)
    assert np.array_equal(tri, want[0])
    assert np.array_equal(far, want[1])
    assert np.array_equal(w, want[2])
    return fast


def unit(v):
    return v / np.linalg.norm(v, axis=1, keepdims=True)


@needs_embree
def test_embree_hits_what_rays_hit(monkeypatch):
    # A sphere inside stacked planes, rays from all about, some too short, a few with no way
    # or no length, cast in small batches.
    monkeypatch.setattr(embree_rays, "_BATCH", 300)
    rng = np.random.default_rng(7)
    z = rng.uniform(-3, 3, 40)
    planes = np.stack([np.stack([np.full(40, x), np.full(40, y), z], 1)
                       for x, y in ((-3, -3), (3, -3), (0, 3))], 1)  # fmt: skip
    c = np.vstack([corners(uv_sphere(16, 8, 1.0)), planes])
    o = rng.normal(size=(2000, 3)) * 2
    d = unit(rng.normal(size=(2000, 3)))
    d[:3] = [[0, 0, 0], [np.nan, 0, 0], [0, 0, 0]]
    length = rng.uniform(0, 6, 2000)
    length[3] = -1
    same(c, o, d, length)


@needs_embree
def test_a_ray_at_an_edge_hits_the_lower_triangle():
    # Straight down at a grid's points and edges, where two or more triangles meet: Rays'
    # answer, the lower index, by casting those again.
    c = corners(primitives.grid(2.0, 2.0, 5, 5))
    x, y = np.meshgrid(np.linspace(-1, 1, 9), np.linspace(-1, 1, 9))
    o = np.stack([x.ravel(), y.ravel(), np.full(x.size, 1.0)], 1)
    d = np.tile([0.0, 0.0, -1.0], (len(o), 1))
    fast = same(c, o, d, np.full(len(o), 5.0))
    assert fast._grid is not None
    # Inside the triangles, Embree's hits are taken as they are, Rays never made.
    inside = EmbreeRays(c)
    inside.cast(o[:, :] * [0.93, 0.87, 1] + [0.011, 0.017, 0], d, np.full(len(o), 5.0))
    assert inside._grid is None


@needs_embree
def test_a_ray_from_the_surface_and_one_just_long_enough():
    # Rays leaving a sphere from places on it hit where they start, as Rays' do; a ray as
    # long as the way to a triangle hits it, a hair shorter misses.
    c = corners(uv_sphere(24, 12, 1.0))
    rng = np.random.default_rng(8)
    w = rng.dirichlet([1, 1, 1], len(c))
    o = np.einsum("nk,nkd->nd", w, c)
    d = unit(o + rng.normal(size=o.shape) * 0.3)
    same(c, o, d, np.full(len(o), 3.0))
    same(c, o, -d, np.full(len(o), 3.0))
    a = np.tile([0.0, 0.0, 3.0], (len(c), 1))
    to = np.einsum("nk,nkd->nd", rng.dirichlet([5, 5, 5], len(c)), c) - a
    far = np.linalg.norm(to, axis=1)
    same(c, a, to / far[:, None], far * (1 + 1e-13))
    same(c, a, to / far[:, None], far * (1 - 1e-9))


def test_rays_cast_without_embree(monkeypatch):
    c = corners(uv_sphere(8, 4, 1.0))
    monkeypatch.setattr(embree_rays, "EMBREE", False)
    assert isinstance(rays(c), Rays)
    monkeypatch.setattr(embree_rays, "EMBREE", True)
    assert isinstance(rays(np.zeros((0, 3, 3))), Rays)
