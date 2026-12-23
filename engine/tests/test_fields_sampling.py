"""Sampling (docs/graph/fields.md#sampling): fields read at other elements of the same geometry
(Evaluate at Index, Accumulate Field) or on another, named by reference (Sample Index, Sample
Nearest, Geometry Proximity, Raycast, Sample Nearest Surface, Sample UV Surface), and the searches
they're made with."""

from __future__ import annotations

import numpy as np
import pytest
from helpers import link, node
from test_fields_selection import INDEX, mesh_of, selection_ops  # noqa: F401
from test_geometry_operations import kept, ran

from jig.fields import Context, evaluated, made, sources
from jig.fields.sources import Unsampled
from jig.geometry import nearest, primitives, raycast
from jig.geometry.model import Geometry, triangles
from jig.geometry.nearest import Nearest
from jig.geometry.raycast import Rays, hits
from jig.geometry.round import uv_sphere
from jig.geometry.uv_lookup import UVs

REF = "geometry:" + "a" * 16
POSITION = made("ND_position_vector3")
X = made("ND_separate3_vector3", output="outx", in_=POSITION)


def grid() -> Geometry:
    """Two quads side by side, x from -1 to 1, y from -0.5 to 0.5, at z 0."""
    return primitives.grid(2.0, 1.0, 3, 2)


def sampled(value, g: Geometry, domain: str, mx_type: str, target: Geometry | None = None):
    with sources.reading(lambda ref: {REF: target or g}[ref]):
        return evaluated(value, Context(g, domain), mx_type)


def at(points) -> Geometry:
    p = np.asarray(points, np.float64)
    return primitives.points(len(p), p, 0.1)


def test_the_nearest_element_is_the_nearest():
    rng = np.random.default_rng(3)
    m = mesh_of(uv_sphere(16, 8, 1.0))
    p = np.vstack([m.positions, [[-5, -5, -2], [5, -5, -2], [0, 5, -2]]])
    n = len(m.positions)
    tris = np.vstack([m.corner_verts[triangles(m)[1]], [[n, n + 1, n + 2]]])
    q = np.vstack([rng.normal(size=(800, 3)) * 2, rng.normal(size=(200, 3)) * 0.2])
    for elements in (tris, m.edges, np.arange(n)[:, None]):
        found = Nearest(p, elements)
        which, _, far = found.find(q)
        each = np.array([found.closest(q, np.full(len(q), e))[1] for e in range(len(elements))])
        assert np.allclose(far, each.min(axis=0))
        assert (which == each.argmin(axis=0)).all()  # the lower index of two as near


def test_the_nearest_is_found_a_piece_at_a_time(monkeypatch):
    # Places far off and inside a closed mesh, where every triangle is about as near, worked
    # through in small pieces: never more pairs of place and box at once, the same answers.
    monkeypatch.setattr(nearest, "_BATCH", 64)
    monkeypatch.setattr(nearest, "_PAIRS", 50)
    sizes = []
    gap = nearest._gap
    monkeypatch.setattr(nearest, "_gap", lambda p, box: sizes.append(len(p)) or gap(p, box))
    rng = np.random.default_rng(6)
    m = mesh_of(uv_sphere(24, 12, 1.0))
    tris = m.corner_verts[triangles(m)[1]]
    u = rng.normal(size=(300, 3))
    u /= np.linalg.norm(u, axis=1, keepdims=True)
    q = u * np.concatenate([rng.uniform(0, 0.3, 100), rng.uniform(0.9, 1.1, 100),
                            rng.uniform(5, 20, 100)])[:, None]  # fmt: skip
    found = Nearest(m.positions, tris)
    which, _, far = found.find(q)
    each = np.array([found.closest(q, np.full(len(q), e))[1] for e in range(len(tris))])
    assert np.allclose(far, each.min(axis=0))
    assert (which == each.argmin(axis=0)).all()
    assert max(sizes) <= 2 * 50


def test_rays_hit_what_every_triangle_tried_finds():
    rng = np.random.default_rng(4)
    m = mesh_of(uv_sphere(16, 8, 1.0))
    c = m.positions.astype(np.float64)[m.corner_verts[triangles(m)[1]]]
    o = rng.normal(size=(2000, 3)) * 3
    d = rng.normal(size=(2000, 3))
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    tri, far, _ = Rays(c).cast(o, d, np.full(2000, 100.0))
    every = np.array([hits(o, d, *(np.repeat(c[e : e + 1, i], 2000, 0) for i in range(3)))[0]
                      for e in range(len(c))])  # fmt: skip
    assert np.array_equal(np.isfinite(far), np.isfinite(every.min(axis=0)))
    assert np.allclose(far[tri >= 0], every.min(axis=0)[tri >= 0])
    short = Rays(c).cast(o, d, np.full(2000, 0.5))[0]
    assert (short >= 0).sum() < (tri >= 0).sum()


def test_large_overlapping_triangles_keep_the_grid_small(monkeypatch):
    # A sphere inside 400 stacked planes, each across the whole grid: listed in every cell they
    # touch, they'd make about planes x cells entries, so the grid is coarser instead.
    monkeypatch.setattr(raycast, "_ENTRIES_LEAST", 0)
    rng = np.random.default_rng(5)
    m = mesh_of(uv_sphere(16, 8, 1.0))
    ball = m.positions.astype(np.float64)[m.corner_verts[triangles(m)[1]]]
    z = rng.uniform(-3, 3, 400)
    planes = np.stack([np.stack([np.full(400, x), np.full(400, y), z], 1)
                       for x, y in ((-3, -3), (3, -3), (0, 3))], 1)  # fmt: skip
    c = np.vstack([ball, planes])
    rays = Rays(c)
    assert len(rays.members) <= raycast._ENTRIES_EACH * len(c)
    o = rng.normal(size=(500, 3)) * 2
    d = rng.normal(size=(500, 3))
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    tri, far, _ = rays.cast(o, d, np.full(500, 100.0))
    every = np.array([hits(o, d, *(np.repeat(c[e : e + 1, i], 500, 0) for i in range(3)))[0]
                      for e in range(len(c))])  # fmt: skip
    assert np.array_equal(tri, np.where(np.isfinite(every.min(axis=0)), every.argmin(axis=0), -1))
    assert np.allclose(far[tri >= 0], every.min(axis=0)[tri >= 0])
    # A crowded cell's triangles tried a share at a time, with the same hits.
    monkeypatch.setattr(raycast, "_TESTS", 100)
    sizes = []
    monkeypatch.setattr(raycast, "hits", lambda o, *rest: sizes.append(len(o)) or hits(o, *rest))
    again, _, _ = rays.cast(o, d, np.full(500, 100.0))
    assert np.array_equal(again, tri)
    crowded = int(np.diff(rays.starts).max())
    assert max(sizes) <= 100 + crowded < sum(sizes) / 50


def test_a_uv_is_in_one_triangle_or_none():
    m = mesh_of(grid())
    uv = m.attributes["UVMap"].data[triangles(m)[1]]
    q = np.array([[0.2, 0.3], [0.5, 0.5], [1.5, 0.5], [1.000001, 0.5]])
    tri, w, ok = UVs(uv).find(q)
    assert ok.tolist() == [True, True, False, True]  # on an edge, and a hair outside, found
    assert np.allclose((w[:, :, None] * uv[tri]).sum(axis=1)[:2], q[:2])
    # Two triangles overlapping: in neither, but for a place on the edge of both.
    assert UVs(np.concatenate([uv, uv])).find(q)[2].tolist() == [False, True, False, True]


def test_sample_index_reads_another_geometry_at_index():
    g = grid()  # its points' x: -1, -1, 0, 0, 1, 1

    def value_of(clamp: bool) -> dict:
        return made("JIG_sample_index_float", geometry=REF, in_=X, index=INDEX, domain="point",
                    clamp=clamp)  # fmt: skip

    value = value_of(False)
    line = at(np.zeros((8, 3)))
    got = sampled(value, line, "point", "float", g)
    assert got.tolist() == [-1, -1, 0, 0, 1, 1, 0, 0]  # past the end, 0
    value = value_of(True)
    assert sampled(value, line, "point", "float", g)[-2:].tolist() == [1, 1]
    with pytest.raises(Unsampled):
        evaluated(value, Context(line, "point"), "float")


def test_evaluate_at_index_and_accumulate_read_the_same_geometry():
    g = grid()
    following = made("ND_add_integer", in1=INDEX, in2=1)
    x_next = made("JIG_evaluate_at_index_float", in_=X, index=following, domain="point")
    assert sampled(x_next, g, "point", "float").tolist() == [-1, 0, 0, 1, 1, 0]
    # On the faces, a point's: face 0, index 0, reads point 1.
    assert sampled(x_next, g, "face", "float").tolist() == [-1, 0]
    group = made("ND_ifgreater_integer", value1=X, value2=0.5, in1=1, in2=0)
    sums = {k: made("JIG_accumulate_float", k, in_=1.0, group_id=group, domain="point")
            for k in ("leading", "trailing", "total")}  # fmt: skip
    got = {k: sampled(v, g, "point", "float").tolist() for k, v in sums.items()}
    assert got["leading"] == [1, 2, 3, 4, 1, 2]
    assert got["trailing"] == [0, 1, 2, 3, 0, 1]
    assert got["total"] == [4, 4, 4, 4, 2, 2]
    whole = made("JIG_accumulate_integer", "total", in_=INDEX, group_id=0, domain="face")
    assert sampled(whole, g, "point", "integer").tolist() == [1] * 6


def test_sample_nearest_finds_each_kind_of_element():
    g = grid()
    places = at([[-0.9, -0.4, 1], [0.9, 0.45, -1], [0.1, 0.0, 0.0]])

    def nearest(domain):
        v = made("JIG_sample_nearest_integer", geometry=REF, position=POSITION, domain=domain)
        return sampled(v, places, "point", "integer", g).tolist()

    m = mesh_of(g)
    assert nearest("point") == [0, 5, 2]  # of two as near, the lower index
    assert nearest("face") == [0, 1, 1]
    assert nearest("corner") == [0, 6, 4]
    assert m.edges[nearest("edge")[2]].tolist() == [2, 3]  # the middle edge
    lone = made("JIG_sample_nearest_integer", geometry=REF, position=POSITION, domain="face")
    assert sampled(lone, places, "point", "integer", at([[0, 0, 0]])).tolist() == [0, 0, 0]


def test_geometry_proximity_finds_the_closest_place_in_its_group():
    g = grid()
    places = at([[0.5, 0.0, 2.0], [3.0, 0.0, 0.0]])
    inputs = {"geometry": REF, "group_id": 0, "position": POSITION, "sample_group_id": 0}

    def near(domain, **given):
        out = {}
        for k, t in (("out", "vector3"), ("distance", "float"), ("is_valid", "boolean")):
            v = made("JIG_proximity_vector3", k, domain=domain, **{**inputs, **given})
            out[k] = sampled(v, places, "point", t, g)
        return out

    faces = near("face")
    assert np.allclose(faces["out"], [[0.5, 0, 0], [1, 0, 0]])
    assert np.allclose(faces["distance"], [2, 2])
    assert np.allclose(near("point")["out"][0], [0, -0.5, 0])  # four as near: the lowest
    # Only the right-hand face is in group 1; nothing is in group 2.
    right = made("ND_ifgreater_integer", value1=X, value2=0.0, in1=1, in2=0)
    grouped = near("face", group_id=right, sample_group_id=1)
    assert np.allclose(grouped["out"][0], [0.5, 0, 0])
    nothing = near("face", sample_group_id=2)
    assert not nothing["is_valid"].any() and not nothing["distance"].any()


def test_raycast_hits_the_first_face_and_reads_there():
    g = grid()
    places = at([[0.5, 0.0, 3.0], [0.5, 0.0, -3.0], [5.0, 0.0, 3.0], [-0.5, 0.25, 3.0]])
    inputs = {"geometry": REF, "in_": X, "interpolation": "interpolated", "position": POSITION,
              "direction": [0, 0, -1], "length": 100.0}  # fmt: skip

    def cast(output, t, **given):
        v = made("JIG_raycast_float", output, **{**inputs, **given})
        return sampled(v, places, "point", t, g)

    assert cast("is_hit", "boolean").tolist() == [True, False, False, True]
    assert np.allclose(cast("hit_position", "vector3"), [[0.5, 0, 0], [0, 0, 0], [0, 0, 0],
                                                         [-0.5, 0.25, 0]])  # fmt: skip
    assert np.allclose(cast("hit_distance", "float"), [3, 100, 100, 3])
    assert np.allclose(np.abs(cast("hit_normal", "vector3")[[0, 3], 2]), 1)
    assert np.allclose(cast("out", "float"), [0.5, 0, 0, -0.5])
    assert np.allclose(cast("out", "float", interpolation="nearest")[[0, 3]] % 1, 0)
    assert not cast("is_hit", "boolean", length=2.0).any()


def test_sample_nearest_surface_mixes_the_nearest_triangles_corners():
    g = grid()
    places = at([[0.25, 0.1, 1.0], [-0.75, -0.2, -1.0]])
    inputs = {"geometry": REF, "in_": X, "group_id": 0, "position": POSITION, "sample_group_id": 0}
    value = sampled(made("JIG_sample_nearest_surface_float", **inputs), places, "point", "float", g)
    assert np.allclose(value, [0.25, -0.75])
    right = made("ND_ifgreater_integer", value1=X, value2=0.0, in1=1, in2=0)
    grouped = {**inputs, "group_id": right, "sample_group_id": 1}
    nodedef = "JIG_sample_nearest_surface_float"
    value = sampled(made(nodedef, **grouped), places, "point", "float", g)
    assert np.allclose(value, [0.25, 0.0])  # the second's nearest right-hand place, x 0
    nothing = {**inputs, "sample_group_id": 3}
    valid = made("JIG_sample_nearest_surface_float", "is_valid", **nothing)
    assert not sampled(valid, places, "point", "boolean", g).any()


def test_sample_uv_surface_reads_where_the_uv_is():
    g = grid()
    uv_map = made("ND_geompropvalue_vector2", geomprop="UVMap", default=[0.0, 0.0])
    places = at([[0.25, 0.5, 0], [0.75, 0.25, 0], [2, 2, 0]])
    inputs = {"geometry": REF, "in_": POSITION, "uv_map": uv_map, "uv": POSITION}
    got = sampled(made("JIG_sample_uv_surface_vector3", **inputs), places, "point", "vector3", g)
    assert np.allclose(got[:2, :2], [[-0.5, 0.0], [0.5, -0.25]]) and not got[2].any()
    valid = made("JIG_sample_uv_surface_vector3", "is_valid", **inputs)
    assert sampled(valid, places, "point", "boolean", g).tolist() == [True, True, False]


def test_sampling_nodes_in_a_workflow(ops, tmp_path):
    sphere = kept(ops, uv_sphere(32, 16, 1.0))
    line = kept(ops, primitives.line(np.array([0, 0, 3.0]), np.array([0.5, 0.2, 0]), 5))
    # Sample Index with one Index gives one value, into Transform Geometry's Translation.
    nodes = [
        node("p", "geometry.position"),
        node("s", "geometry.sample_index", properties={"data_type": "vector3"},
             values={"geometry": line, "index": 2}),
        node("n", "geometry.transform", values={"geometry": sphere}),
    ]  # fmt: skip
    links = [link("p", "position", "s", "value"), link("s", "value", "n", "translation")]
    _, g = ran(ops, tmp_path, nodes, links)
    assert np.allclose(mesh_of(g).positions.mean(axis=0), [1.0, 0.4, 3.0], atol=1e-5)
    # Geometry Proximity snaps the line's points to the sphere; Raycast reads its distance.
    nodes = [
        node("x", "geometry.geometry_proximity", values={"target": sphere}),
        node("s", "geometry.set_position", values={"geometry": line}),
        node("r", "geometry.raycast", values={"target_geometry": sphere}),
        node("n", "geometry.store_named_attribute", values={"name": "down"}),
    ]
    links = [
        link("x", "position", "s", "position"),
        link("s", "geometry", "n", "geometry"),
        link("r", "hit_distance", "n", "value"),
    ]
    _, g = ran(ops, tmp_path, nodes, links)
    m = mesh_of(g)
    assert np.allclose(np.linalg.norm(m.positions, axis=1), 1, atol=0.02)
    # Each point now on the sphere: a ray down from it hits it at once, or further below.
    assert (m.attributes["down"].data >= 0).all()
    # The field nodes give fields wherever they go.
    nodes = [
        node("i", "geometry.index"),
        node("e", "geometry.evaluate_at_index", values={"index": 0}),
        node("c", "geometry.accumulate_field"),
        node("u", "geometry.sample_nearest_surface", values={"mesh": sphere}),
        node("v", "geometry.sample_uv_surface", values={"mesh": sphere}),
        node("q", "geometry.sample_nearest", values={"geometry": sphere}),
        node("m", "math.math", properties={"operation": "add"}),
        node("m2", "math.math", properties={"operation": "add"}),
        node("m3", "math.math", properties={"operation": "add"}),
        node("s", "geometry.store_named_attribute", values={"geometry": line, "name": "sum"}),
        node("n", "geometry.store_named_attribute", values={"name": "other"}),
    ]
    links = [
        link("i", "index", "e", "value"),
        link("e", "value", "m", "a"),
        link("c", "leading", "m", "b"),
        link("u", "value", "m2", "a"),
        link("v", "value", "m2", "b"),
        link("q", "index", "m3", "a"),
        link("m2", "result", "m3", "b"),
        link("m", "result", "s", "value"),
        link("s", "geometry", "n", "geometry"),
        link("m3", "result", "n", "value"),
    ]
    _, g = ran(ops, tmp_path, nodes, links)
    m = mesh_of(g)
    assert m.attributes["sum"].data.tolist() == [1, 2, 3, 4, 5]
    assert np.isfinite(m.attributes["other"].data).all()
