"""Meshes cut by one another, as Blender's Mesh Boolean cuts them with its Manifold solver
(docs/nodes/geometry/attributes-and-shading.md#booleans), by `manifold3d`, the library Blender's
solver is: each operand a closed mesh, the geometry's own and each mesh its instances place,
realized where it's placed. The operands are joined first, so their attributes and materials are one
set (`join.py`); a point's and a corner's attributes go through the cut as Manifold's properties, in
doubles so an Integer's every value is kept whole, interpolated where it makes new points, and a
face's by the face each triangle came from. Manifold gives triangles: those of one face are made
that face again where they still make one polygon, as Blender makes them."""

from __future__ import annotations

from typing import Any

import manifold3d
import numpy as np

from .. import stopping
from ..messages import Said
from .domains import _corner_edges
from .join import Part, _images, join_meshes, realize
from .model import Attribute, Geometry, Instances, Mesh, edges_of, following, preceding, triangles

OPERATIONS = ("intersect", "union", "difference")
_SOURCE = " source"  # each face's joined face, while the mesh is made
_PLACING = " placing"  # each point's placing, while a reference's are realized at once
_OP = {"intersect": manifold3d.OpType.Intersect, "union": manifold3d.OpType.Add}


class NotSolid(Said, ValueError):
    """An operand Manifold can't cut, and why."""


def operands(g: Geometry) -> list[Mesh]:
    """The meshes a geometry gives a boolean: its own, then each instance's realized where it's
    placed, each one apart, as Blender's solver takes them. Those without faces give none. Each
    reference's placings are realized at once, then split by placing."""
    found = [g.mesh] if g.mesh is not None and g.mesh.size("face") else []
    n = g.instances
    if n is None or not len(n):
        return found
    made: list[Mesh | None] = [None] * len(n)
    for r, ref in enumerate(n.references):
        stopping.check()  # a stopped run's work goes no further (docs/graph/execution/README.md)
        chosen = np.flatnonzero(n.reference_index == r)
        if not len(chosen):
            continue
        attrs = {k: Attribute(a.domain, a.data[chosen]) for k, a in n.attributes.items()}
        attrs[_PLACING] = Attribute("instance", np.arange(len(chosen)))
        names = [n.names[j] for j in chosen]
        one = Instances([ref], np.zeros(len(chosen), np.int32), n.transforms[chosen], names, attrs)
        realized = realize(Geometry(instances=one)).mesh
        if realized is not None:
            for j, m in zip(chosen, _split(realized, len(chosen)), strict=True):
                made[j] = m
    return found + [m for m in made if m is not None and m.size("face")]


def _split(m: Mesh, k: int) -> list[Mesh]:
    """A mesh of `k` placings, told apart by each point's `_PLACING`, as a mesh each: its
    points, edges, faces and corners in the order they had."""
    attrs = dict(m.attributes)
    placing = attrs.pop(_PLACING).data.astype(np.int64)
    cv, fo = m.corner_verts.astype(np.int64), m.face_offsets.astype(np.int64)
    of = {
        "point": placing,
        "edge": placing[m.edges[:, 0]],
        "face": placing[cv[fo[:-1]]],
        "corner": placing[cv],
    }
    order = {d: np.argsort(p, kind="stable") for d, p in of.items()}
    starts = {
        d: np.concatenate([[0], np.cumsum(np.bincount(p, minlength=k))]) for d, p in of.items()
    }
    local = np.empty(len(placing), np.int64)
    local[order["point"]] = np.arange(len(placing)) - starts["point"][placing[order["point"]]]
    edges = local[m.edges[order["edge"]]].astype(np.int32)
    corners = local[cv[order["corner"]]].astype(np.int32)
    offsets = np.concatenate([[0], np.cumsum(np.diff(fo)[order["face"]])])
    data = {name: (a.domain, a.data[order[a.domain]]) for name, a in attrs.items()}
    out = []
    for i in range(k):
        cut = {d: slice(s[i], s[i + 1]) for d, s in starts.items()}
        f = cut["face"]
        out.append(
            Mesh(
                edges[cut["edge"]],
                (offsets[f.start : f.stop + 1] - offsets[f.start]).astype(np.int32),
                corners[cut["corner"]],
                {name: Attribute(d, v[cut[d]]) for name, (d, v) in data.items()},
                list(m.materials),
            )
        )
    return out


def _layout(m: Mesh) -> list[tuple[str, str, np.dtype, int, int]]:
    """Each point's and corner's attribute as Manifold's properties, after the position: its
    name, domain, type, width and first column. An edge's has no place in a cut and is let go."""
    out, at = [], 3
    for name, a in m.attributes.items():
        if name != "position" and a.domain in ("point", "corner"):
            width = 1 if a.data.ndim == 1 else a.data.shape[1]
            out.append((name, a.domain, a.data.dtype, width, at))
            at += width
    return out


def _properties(m: Mesh, layout: list) -> np.ndarray:
    """A row a corner: its point's position, then each attribute's values there, as doubles,
    which hold every Integer exactly as a float wouldn't past 2^24."""
    cv = m.corner_verts
    columns = [m.positions[cv].astype(np.float64)]
    for name, domain, _, width, _ in layout:
        data = m.attributes[name].data
        data = data[cv] if domain == "point" else data
        columns.append(data.astype(np.float64).reshape(len(cv), width))
    return np.ascontiguousarray(np.concatenate(columns, axis=1))


def _solids(m: Mesh, ranges: list[tuple[int, int, int, int]], props: np.ndarray, names: list[str]):
    """Each operand as a Manifold, its corners the property rows and its points their merges;
    each triangle's `face_id` the joined mesh's face it's part of."""
    cv = m.corner_verts.astype(np.int64)
    first = np.zeros(m.size("point"), np.int64)
    backwards = np.arange(len(cv))[::-1]
    first[cv[backwards]] = backwards
    face, corners = triangles(m)
    solids = []
    for (f0, f1, c0, c1), name in zip(ranges, names, strict=True):
        mine = (face >= f0) & (face < f1)
        own = np.arange(c0, c1)
        merged = own[first[cv[own]] != own]
        mesh = manifold3d.Mesh64(
            props[c0:c1],
            np.ascontiguousarray(corners[mine] - c0, dtype=np.uint64),
            merge_from_vert=(merged - c0).astype(np.uint64),
            merge_to_vert=(first[cv[merged]] - c0).astype(np.uint64),
            face_id=face[mine].astype(np.uint64),
        )
        solid = manifold3d.Manifold(mesh)
        status = solid.status()
        if status == manifold3d.Error.NotManifold:
            raise NotSolid(
                "{input} isn't solid: Mesh Boolean cuts closed meshes, each edge between two faces",
                input=name,
            )
        if status != manifold3d.Error.NoError:
            raise NotSolid("{input} can't be cut: {error}", input=name, error=status.name)
        solids.append(solid)
    return solids


def _concave(xyz: np.ndarray, loop: np.ndarray, size: np.ndarray, offsets: np.ndarray):
    """The loops that turn back on themselves anywhere, by each corner's turn against the
    loop's normal (Newell's): a fan from its first corner wouldn't fill them."""
    owner = np.repeat(np.arange(len(size)), size)
    after, before = following(offsets), preceding(offsets)
    p = xyz[loop].astype(np.float64)
    normal = np.zeros((len(size), 3))
    np.add.at(normal, owner, np.cross(p, p[after]))
    into, out = p - p[before], p[after] - p
    turn = np.einsum("ij,ij->i", np.cross(into, out), normal[owner])
    scale = np.linalg.norm(into, axis=1) * np.linalg.norm(out, axis=1)
    scale *= np.linalg.norm(normal[owner], axis=1)
    found = np.zeros(len(size), bool)
    found[owner[turn < -1e-6 * scale]] = True
    return found


def _walked(fid: np.ndarray, a: np.ndarray, b: np.ndarray, corner: np.ndarray, xyz: np.ndarray):
    """Each face's triangles made one polygon where their outer edges are one loop that's
    convex, as JIG's other code fills a face with a fan: the loops' corners in order, each
    face's size and its source face; the rest left triangles."""
    groups, group, counts = np.unique(fid, return_inverse=True, return_counts=True)
    lo, hi = np.minimum(a, b), np.maximum(a, b)
    order = np.lexsort((hi, lo, group))
    same = np.flatnonzero(
        (group[order][1:] == group[order][:-1])
        & (lo[order][1:] == lo[order][:-1])
        & (hi[order][1:] == hi[order][:-1])
    )
    inner = np.zeros(len(a), bool)
    inner[order[same]] = inner[order[same + 1]] = True
    edge = np.flatnonzero(~inner)
    n = int(max(a.max(initial=0), b.max(initial=0))) + 1
    key = group[edge] * n + a[edge]
    sorting = np.argsort(key, kind="stable")
    keys = key[sorting]
    bad = np.zeros(len(groups), bool)
    bad[group[edge][sorting][1:][keys[1:] == keys[:-1]]] = True  # a point twice: pinched
    want = group[edge] * n + b[edge]
    at = np.minimum(np.searchsorted(keys, want), len(keys) - 1)
    found = keys[at] == want
    bad[group[edge][~found]] = True
    following = np.where(found, sorting[at], 0)
    size = np.bincount(group[edge], minlength=len(groups))
    start = np.full(len(groups), -1)
    start[group[edge][::-1]] = np.arange(len(edge))[::-1]
    offsets = np.concatenate([[0], np.cumsum(size)])
    loop = np.zeros(len(edge), np.int64)
    by_size = np.argsort(-size, kind="stable")
    live, cur = by_size[size[by_size] > 0], start[by_size[size[by_size] > 0]]
    step = 0
    while len(live):
        loop[offsets[live] + step] = corner[edge[cur]]
        cur, step = following[cur], step + 1
        done = size[live] <= step
        bad[live[~done & (cur == start[live])]] = True  # back at the start early: two loops
        bad[live[done & (cur != start[live])]] = True
        live, cur = live[~done], cur[~done]
    good = ~bad & ~_concave(xyz, loop, size, offsets)
    tri = np.flatnonzero(~good[group[::3]])
    polygons = loop[np.repeat(good, size)]
    sizes = np.concatenate([size[good], np.full(len(tri), 3)])
    source = np.concatenate([groups[good], fid[::3][tri]])
    rows = np.concatenate([polygons, corner.reshape(-1, 3)[tri].ravel()])
    return rows, sizes, source


def _ordered(rows: np.ndarray, sizes: np.ndarray, source: np.ndarray):
    """Faces in the order of the faces they came from."""
    order = np.argsort(source, kind="stable")
    starts = np.concatenate([[0], np.cumsum(sizes)[:-1]])
    new = np.concatenate([[0], np.cumsum(sizes[order])[:-1]])
    pick = np.repeat(starts[order] - new, sizes[order]) + np.arange(int(sizes.sum()))
    return rows[pick], sizes[order], source[order]


def _typed(values: np.ndarray, dtype: np.dtype, width: int) -> np.ndarray:
    values = values.reshape(-1) if width == 1 else values
    if dtype == np.bool_:
        return values >= 0.5
    if dtype.kind in "iu":
        info = np.iinfo(dtype)
        return np.clip(np.rint(values), info.min, info.max).astype(dtype)
    return values.astype(dtype)


def _intersecting(m: Mesh, operand: np.ndarray) -> np.ndarray:
    """Blender's Intersecting Edges: each edge between faces of two operands, where they cut."""
    edge, n = _corner_edges(m), m.size("edge")
    of = operand[m.face_of_corner()]
    low, high = np.full(n, np.iinfo(np.int64).max), np.full(n, -1)
    np.minimum.at(low, edge, of)
    np.maximum.at(high, edge, of)
    return (high >= 0) & (low != high)


def _rebuilt(out: Any, joined: Mesh, layout: list) -> Mesh | None:
    props = np.asarray(out.vert_properties)
    tv = np.asarray(out.tri_verts).astype(np.int64)
    if not len(tv):
        return None
    root = np.arange(len(props))
    root[np.asarray(out.merge_from_vert, np.int64)] = np.asarray(out.merge_to_vert, np.int64)
    root = root[root]
    point_of = np.unique(root, return_inverse=True)[1]
    fid = np.repeat(np.asarray(out.face_id).astype(np.int64), 3)
    p = point_of[tv]
    following = np.roll(p, -1, axis=1).ravel()
    rows, sizes, source = _walked(fid, p.ravel(), following, tv.ravel(), props[:, :3])
    rows, sizes, source = _ordered(rows, sizes, source)
    used, corner_verts = np.unique(point_of[rows], return_inverse=True)
    # Each point's values from a corner of the first operand's it's on, as a cut's new point
    # is the first's where they meet.
    order = np.lexsort((np.repeat(source, sizes), corner_verts))
    starts = np.flatnonzero(np.r_[True, np.diff(corner_verts[order]) != 0])
    some = rows[order[starts]]
    attrs = {"position": Attribute("point", props[some, :3].astype(np.float32))}
    for name, domain, dtype, width, at in layout:
        values = props[some if domain == "point" else rows, at : at + width]
        attrs[name] = Attribute(domain, _typed(values, dtype, width))
    for name, a in joined.attributes.items():
        if a.domain == "face":
            attrs[name] = Attribute("face", a.data[source])
    attrs[_SOURCE] = Attribute("face", source)
    offsets = np.concatenate([[0], np.cumsum(sizes)]).astype(np.int32)
    corner_verts = corner_verts.astype(np.int32)
    return Mesh(edges_of(offsets, corner_verts), offsets, corner_verts, attrs, joined.materials)


def boolean(
    operation: str,
    first: Geometry | None,
    others: list[Geometry],
    intersecting: str | None = None,
) -> Geometry:
    """Mesh Boolean: Intersect keeps what's inside every operand of `others`, Union what's
    inside any; Difference `first`'s, its own operands joined, less what's inside any of
    `others`. Only a mesh comes out, with no instances; `intersecting` names the anonymous
    attribute of its Intersecting Edges."""
    difference = operation == "difference"
    head = operands(first) if difference and first is not None else []
    rest = [m for g in others for m in operands(g)]
    images = _images(([first] if difference and first is not None else []) + others)
    if (difference and not head) or not head + rest:
        return Geometry(images=images)
    stopping.check()
    joined = join_meshes([Part(m) for m in head + rest])
    ranges, f, c = [], 0, 0
    for m in head + rest:
        ranges.append((f, f + m.size("face"), c, c + m.size("corner")))
        f, c = f + m.size("face"), c + m.size("corner")
    layout = _layout(joined)
    names = ["Mesh 1"] * len(head) + ["Mesh 2"] * len(rest)
    solids = _solids(joined, ranges, _properties(joined, layout), names)
    stopping.check()
    if difference:
        cut = manifold3d.Manifold.batch_boolean(solids[: len(head)], manifold3d.OpType.Add)
        made = manifold3d.Manifold.batch_boolean(
            [cut, *solids[len(head) :]], manifold3d.OpType.Subtract
        )
    else:
        made = manifold3d.Manifold.batch_boolean(solids, _OP[operation])
    stopping.check()
    cut_mesh = _rebuilt(made.to_mesh64(), joined, layout)
    if cut_mesh is not None:
        source = cut_mesh.attributes.pop(_SOURCE).data
        if intersecting is not None:
            operand = np.searchsorted([r[0] for r in ranges], source, "right") - 1
            edges = _intersecting(cut_mesh, operand)
            cut_mesh.attributes[intersecting] = Attribute("edge", edges)
    return Geometry(cut_mesh, images=images)
