"""Stop reaches the sampling searches (docs/graph/execution/caching-and-live-runs.md#live-runs):
Nearest's, Raycast's and Embree's, each worked on a pool's threads, end within a part once the run
is stopped, rather than holding the run's slot to the end of the search."""

from __future__ import annotations

import contextvars
import threading

import numpy as np
import pytest
from test_fields_selection import mesh_of

from jig import stopping
from jig.geometry import embree_rays, nearest, raycast
from jig.geometry.model import triangles
from jig.geometry.nearest import Nearest
from jig.geometry.raycast import Rays
from jig.geometry.round import uv_sphere


def stopped_after_one(monkeypatch, cls, name: str):
    """`cls.name`, a part's work, made to stop the run as the first part starts; the parts
    begun, and the context that run's stop is in."""
    stop, begun = threading.Event(), []
    real = getattr(cls, name)

    def first_stops(self, *args):
        begun.append(1)
        stop.set()
        return real(self, *args)

    monkeypatch.setattr(cls, name, first_stops)
    context = contextvars.copy_context()
    context.run(stopping._STOP.set, stop)
    return begun, context


def sphere():
    m = mesh_of(uv_sphere(24, 12, 1.0))
    return m.positions.astype(np.float64), m.corner_verts[triangles(m)[1]]


def rays_at(count: int):
    rng = np.random.default_rng(5)
    o, d = rng.normal(size=(count, 3)) * 3, rng.normal(size=(count, 3))
    return o, d / np.linalg.norm(d, axis=1, keepdims=True), np.full(count, 100.0)


def test_a_stopped_nearest_search_ends_within_a_part(monkeypatch):
    monkeypatch.setattr(nearest, "_BATCH", 4)
    positions, tris = sphere()
    found = Nearest(positions, tris)
    places = np.random.default_rng(4).normal(size=(4000, 3))
    begun, context = stopped_after_one(monkeypatch, Nearest, "_find")
    with pytest.raises(stopping.Stopped):
        context.run(found.find, places)
    assert 1 <= len(begun) < 1000 // 4  # of 1000 parts, only those already going
    assert len(found.find(places)[0]) == 4000  # without a stop, it goes on as before


def test_a_stopped_raycast_ends_within_a_part(monkeypatch):
    monkeypatch.setattr(raycast, "_BATCH", 8)
    positions, tris = sphere()
    cast = Rays(positions[tris])
    begun, context = stopped_after_one(monkeypatch, Rays, "_walk")
    with pytest.raises(stopping.Stopped):
        context.run(cast.cast, *rays_at(2000))
    assert 1 <= len(begun) < 250 // 4


@pytest.mark.skipif(not embree_rays.EMBREE, reason="embreex isn't installed")
def test_a_stopped_embree_raycast_ends_within_a_part(monkeypatch):
    monkeypatch.setattr(embree_rays, "_BATCH", 8)
    positions, tris = sphere()
    cast = embree_rays.EmbreeRays(positions[tris])
    begun, context = stopped_after_one(monkeypatch, embree_rays.EmbreeRays, "_cast")
    with pytest.raises(stopping.Stopped):
        context.run(cast.cast, *rays_at(2000))
    assert 1 <= len(begun) < 250 // 4
