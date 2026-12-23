"""The field nodes that look elsewhere than the element they're worked out on
(docs/graph/fields.md#sampling): Evaluate on Domain and Evaluate at Index, another element of the
same geometry; Accumulate Field, the elements before it; and the sampling nodes, another
geometry's, read from the cache (`sources.py`). Each input is worked out where `value.ELSEWHERE`
says (`where_of`); what they give is worked out once for all their outputs (`memo`)."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import numpy as np

from ..geometry import domains
from ..geometry.embree_rays import rays as cast_at
from ..geometry.model import Mesh, triangles
from ..geometry.nearest import Nearest
from ..geometry.normals import unit
from ..geometry.uv_lookup import UVs
from ..materials.value_graph import is_link
from . import sources
from .context import Context
from .value import ELSEWHERE, EVALUATE, OWN, output_type

A = np.ndarray
# Where a field is worked out: the geometry a sampling node names (None, the one it's given)
# and the domain.
Where = tuple[str | None, str]
Within = Callable[[Where], Context]
# Each kind of element Sample Nearest and Geometry Proximity find, by domain.
_ELEMENTS = {"point": "points", "edge": "edges", "face": "triangles", "corner": "triangles"}


def category(nodedef: str) -> str | None:
    """The node one of JIG's own definitions is, without its type: None for MaterialX's."""
    return nodedef.rsplit("_", 1)[0] if nodedef in OWN else None


def looks_elsewhere(nodedef: str) -> bool:
    return category(nodedef) in ELSEWHERE


def where_of(node: dict[str, Any], name: str, where: Where) -> Where:
    """Where a node's input is worked out: elsewhere for these nodes' own, else where it is."""
    found = ELSEWHERE.get(category(str(node["nodedef"])) or "", {}).get(name)
    if found is None:
        return where
    inputs = node.get("inputs") or {}
    whose, domain = found
    source = where[0] if whose == "same" else str(inputs.get("geometry") or "")
    return (source, str(inputs.get("domain") or where[1]) if domain == "=" else domain)


def _full(a: A, n: int) -> A:
    return np.broadcast_to(a, (n, a.shape[1]))


def _flat(a: A, n: int) -> A:
    return _full(a, n)[:, 0]


def _moved(data: A, inner: Context, outer: Context) -> A:
    """Values on `inner`'s elements moved to `outer`'s as an attribute is; 0 between a mesh's
    domains and instances, as Blender gives its default."""
    if inner.domain == outer.domain and inner.geometry is outer.geometry:
        return data
    if outer.mesh is None or inner.mesh is None:
        return np.zeros((outer.size, data.shape[1]), data.dtype)
    flat = data[:, 0] if data.shape[1] == 1 else data
    moved = domains.adapted(outer.mesh, np.ascontiguousarray(flat), inner.domain, outer.domain)
    return moved.reshape(outer.size, -1)


def _picked(values: A, index: A, n: int, rows: int) -> A:
    """Each row's value at `index`, 0 where that's outside the n there are."""
    out = np.zeros((rows, values.shape[1]), values.dtype)
    ok = (index >= 0) & (index < n)
    if n:
        out[ok] = _full(values, n)[index[ok]]
    return out


def _mixed(values: A, weights: A, kind: str) -> A:
    """Values at a triangle's corners (m, 3, w) mixed by weights (m, 3), as Blender mixes them:
    an integer rounded, a Boolean true from a half."""
    mixed = np.einsum("mk,mkw->mw", weights, values.astype(np.float64))
    if kind == "boolean":
        return mixed >= 0.5
    return np.rint(mixed) if kind == "integer" else mixed


def _accumulated(value: A, group: A) -> dict[str, A]:
    """Accumulate Field: each element's running total in its group, in order, with it
    (Leading) and without (Trailing), and its group's whole (Total)."""
    n = len(value)
    order = np.argsort(group, kind="stable")
    v = value[order]
    running = np.cumsum(v, axis=0)
    starts = np.diff(group[order], prepend=group[order][0] - 1 if n else 0) != 0
    which = np.cumsum(starts) - 1
    before = (running - v)[starts][which]
    ends = np.append(np.flatnonzero(starts)[1:], n) - 1
    leading, total = np.empty_like(v), np.empty_like(v)
    leading[order], total[order] = running - before, running[ends][which] - before
    return {"leading": leading, "trailing": leading - value, "total": total}


def worked_out(
    node: dict[str, Any],
    output: str,
    given: dict[str, Any],
    where: Where,
    within: Within,
    memo: dict,
) -> A:
    """What a node's `output` that looks elsewhere gives on `where`'s elements, its inputs worked
    out; each node's outputs worked out once, by its inputs, links naming their nodes by id."""
    nodedef = str(node["nodedef"])
    kind = output_type(nodedef, output)
    here = within(where)
    inner = within(where_of(node, "in", where))
    if nodedef.startswith(EVALUATE):
        if not is_link((node.get("inputs") or {}).get("in")):
            return given["in"]
        return _moved(_full(given["in"], inner.size), inner, here)
    if nodedef.startswith("JIG_evaluate_at_index"):
        index = _flat(given["index"], here.size).astype(np.int64)
        apart = (inner.domain == "instance") != (here.domain == "instance")
        return _picked(given["in"], index, 0 if apart else inner.size, here.size)
    key = (category(nodedef), where, json.dumps(node.get("inputs"), sort_keys=True, default=str))
    if key not in memo:
        memo[key] = _all(node, given, here, inner, kind)
    return memo[key][output]


def _all(node: dict[str, Any], given: dict[str, Any], here: Context, inner: Context, kind: str):
    """Every output of a node that gives more than one, or looks at another geometry."""
    name = category(str(node["nodedef"]))
    inputs = node.get("inputs") or {}
    if name == "JIG_accumulate":
        group = _flat(given["group_id"], inner.size).astype(np.int64)
        made = _accumulated(np.array(_full(given["in"], inner.size)), group)
        return {k: _moved(v, inner, here) for k, v in made.items()}
    if name == "JIG_sample_index":
        index = _flat(given["index"], here.size).astype(np.int64)
        if bool(given["clamp"].reshape(-1)[0]) and inner.size:
            index = np.clip(index, 0, inner.size - 1)
        return {"out": _picked(given["in"], index, inner.size, here.size)}
    ref = str(inputs.get("geometry") or "")
    target = _Target(ref, sources.current())
    at = np.zeros((here.size, 3))
    if "position" in given:
        at = _full(given["position"], here.size).astype(np.float64)
    if name == "JIG_sample_nearest":
        return {"out": target.nearest_index(str(inputs.get("domain")), at)[:, None]}
    if name == "JIG_raycast":
        return target.raycast(given, at, here.size, kind)
    if name == "JIG_sample_uv_surface":
        return target.uv_sample(given, here.size, kind)
    groups = (_flat(given["sample_group_id"], here.size).astype(np.int64), given["group_id"])
    if name == "JIG_proximity":
        return target.proximity(str(inputs.get("domain")), at, groups, inputs.get("group_id"))
    return target.surface(given, at, groups, inputs.get("group_id"), kind)


class _Target:
    """The geometry a sampling node names, and what's made to search its mesh."""

    def __init__(self, ref: str, found: sources.Sources) -> None:
        self.ref, self.sources = ref, found
        self.mesh: Mesh | None = found.geometry(ref).mesh if ref else None

    def _made(self, what: Any, make: Callable[[], Any]) -> Any:
        return self.sources.kept((self.ref, what), make)

    def triangles(self) -> tuple[A, A]:
        m = self.mesh
        assert m is not None
        return self._made("triangles", lambda: triangles(m))

    def _elements(self, kind: str) -> A:
        m = self.mesh
        assert m is not None
        if kind == "points":
            return np.arange(m.size("point"))[:, None]
        if kind == "edges":
            return m.edges
        return m.corner_verts[self.triangles()[1]]

    def _nearest(self, kind: str, at: A, groups=None, by=None) -> tuple[A, A, A, A]:
        """Each place's nearest element of a kind (its index among them), the weights of its
        points at the closest place on it, the distance, and whether there was one; with
        `groups`, only among the elements whose group is the place's."""
        m, rows = self.mesh, len(at)
        k = 1 if kind == "points" else 2 if kind == "edges" else 3
        found, weights = np.zeros(rows, np.int64), np.zeros((rows, k))
        far, ok = np.zeros(rows), np.zeros(rows, bool)
        if m is None:
            return found, weights, far, ok
        elements = self._elements(kind)
        if groups is None:
            asked, mine = np.zeros(rows, np.int64), np.zeros(len(elements), np.int64)
        else:
            asked, mine = groups
        for gid in np.unique(asked):
            members = np.flatnonzero(mine == gid)
            if not len(members):
                continue
            key = (kind, by, int(gid))
            tree = self._made(key, lambda e=elements[members]: Nearest(m.positions, e))
            r = np.flatnonzero(asked == gid)
            f, weights[r], far[r] = tree.find(at[r])
            found[r], ok[r] = members[f], True
        return found, weights, far, ok

    def nearest_index(self, domain: str, at: A) -> A:
        """Sample Nearest: each place's nearest point, edge, face, or the corner of its
        nearest face whose point is nearest, as Blender's."""
        m = self.mesh
        if m is None or not m.size("corner" if domain == "corner" else domain):
            return np.zeros(len(at), np.int64)
        found = self._nearest(_ELEMENTS[domain], at)[0]
        if domain in ("point", "edge"):
            return found
        face = self.triangles()[0][found]
        if domain == "face":
            return face
        fo = m.face_offsets
        count = (fo[face + 1] - fo[face]).astype(np.int64)
        rows = np.repeat(np.arange(len(at)), count)
        corner = (
            np.repeat(fo[face], count)
            + np.arange(len(rows))
            - np.repeat(np.cumsum(count) - count, count)
        )
        gap = ((m.positions[m.corner_verts[corner]] - at[rows]) ** 2).sum(axis=1)
        order = np.lexsort((corner, gap, rows))
        return corner[order[np.diff(rows[order], prepend=-1) != 0]]

    def proximity(self, domain: str, at: A, groups, by: Any) -> dict[str, A]:
        """Geometry Proximity: the closest place on the nearest point, edge or face of the
        same group, the distance to it, and whether there was one."""
        kind = _ELEMENTS.get(domain, "triangles")
        asked, mine = groups
        if self.mesh is not None and kind == "triangles":
            face = self.triangles()[0]
            mine = _flat(mine, self.mesh.size("face"))[face]
        elif self.mesh is not None:
            mine = _flat(mine, self.mesh.size(domain))
        key = json.dumps(by, sort_keys=True, default=str)
        found, weights, far, ok = self._nearest(kind, at, (asked, mine.astype(np.int64)), key)
        place = np.zeros((len(at), 3))
        if self.mesh is not None and ok.any():
            corners = self.mesh.positions.astype(np.float64)[self._elements(kind)[found[ok]]]
            place[ok] = np.einsum("mk,mkd->md", weights[ok], corners)
        return {"out": place, "distance": np.where(ok, far, 0.0)[:, None], "is_valid": ok[:, None]}

    def _sampled(self, values: A, tri: A, weights: A, ok: A, kind: str) -> A:
        """Corner values mixed at places on triangles, 0 where there's none."""
        out = np.zeros((len(tri), values.shape[1]))
        if ok.any() and self.mesh is not None:
            corners = self.triangles()[1][tri[ok]]
            out[ok] = _mixed(_full(values, self.mesh.size("corner"))[corners], weights[ok], kind)
        return out

    def surface(self, given: dict, at: A, groups, by: Any, kind: str) -> dict[str, A]:
        """Sample Nearest Surface: Value at the closest place on the nearest face of the same
        group, mixed from its triangle's corners."""
        asked, faces = groups
        mine = np.zeros(0, np.int64)
        if self.mesh is not None:
            mine = _flat(faces, self.mesh.size("face"))[self.triangles()[0]].astype(np.int64)
        key = json.dumps(by, sort_keys=True, default=str)
        tri, weights, _, ok = self._nearest("triangles", at, (asked, mine), key)
        return {"out": self._sampled(given["in"], tri, weights, ok, kind), "is_valid": ok[:, None]}

    def uv_sample(self, given: dict, rows: int, kind: str) -> dict[str, A]:
        """Sample UV Surface: Value at the place on the mesh whose UV Map is Sample UV, mixed
        from its triangle's corners; not valid where none is, or two overlap."""
        ok = np.zeros(rows, bool)
        if self.mesh is None or not self.mesh.size("corner"):
            return {"out": np.zeros((rows, given["in"].shape[1])), "is_valid": ok[:, None]}
        n = self.mesh.size("corner")
        uv = np.array(_full(given["uv_map"], n)[:, :2], np.float64)
        lookup = self._made(("uv", uv.tobytes()), lambda: UVs(uv[self.triangles()[1]]))
        tri, weights, ok = lookup.find(_full(given["uv"], rows)[:, :2])
        return {"out": self._sampled(given["in"], tri, weights, ok, kind), "is_valid": ok[:, None]}

    def raycast(self, given: dict, at: A, rows: int, kind: str) -> dict[str, A]:
        """Raycast: each ray's first hit on the mesh, the hit triangle's normal, and Attribute
        there, mixed from its corners or its nearest corner's."""
        direction = unit(_full(given["direction"], rows).astype(np.float64))
        length = _flat(given["length"], rows).astype(np.float64)
        tri = np.full(rows, -1)
        far, weights = np.zeros(rows), np.zeros((rows, 3))
        if self.mesh is not None and self.mesh.size("corner"):
            corners = self.mesh.positions.astype(np.float64)[self._elements("triangles")]
            rays = self._made("rays", lambda: cast_at(corners))
            tri, far, weights = rays.cast(at, direction, length)
        hit = tri >= 0
        if given["interpolation"] == "nearest":
            weights = np.eye(3)[weights.argmax(axis=1)]
        normal = np.zeros((rows, 3))
        if hit.any() and self.mesh is not None:
            c = self.mesh.positions.astype(np.float64)[self._elements("triangles")[tri[hit]]]
            normal[hit] = unit(np.cross(c[:, 1] - c[:, 0], c[:, 2] - c[:, 0]))
        return {
            "out": self._sampled(given["in"], tri, weights, hit, kind),
            "is_hit": hit[:, None],
            "hit_position": np.where(
                hit[:, None], at + direction * np.where(hit, far, 0)[:, None], 0.0
            ),
            "hit_normal": normal,
            "hit_distance": np.where(hit, far, length)[:, None],
        }
