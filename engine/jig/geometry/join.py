"""Geometries joined and instances realized, as Blender's Join Geometry and Realize Instances make
them (docs/nodes/geometry/making-geometry.md#joining): meshes into one mesh, each part's attributes
kept (one name in different domains or types made one, `domains.py`; missing from a part, zeros, but
normals Blender's), its materials one list; instances into one list, each placed geometry kept
once. Realizing copies each placed mesh once per placing at once, so a mesh placed 100,000 times
is one copy of NumPy's work, and walks nested instances with a queue, never recursion."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field, replace

import numpy as np

from .. import stopping
from . import domains
from .model import Attribute, Geometry, Image, Instances, Mesh, walk
from .normals import with_normals
from .transform import moved

MATERIAL, NORMAL = "material_index", "custom_normal"


@dataclass
class Part:
    """A mesh or instances to join, placed by each of `placed` (k, 4, 4) once, or as it is when
    None; `given` are values for each placing (k, …), an instance's attributes, which the
    part's own attributes of the same name come before."""

    of: Mesh | Instances
    placed: np.ndarray | None = None
    given: dict[str, np.ndarray] = field(default_factory=dict)

    @property
    def copies(self) -> int:
        return 1 if self.placed is None else len(self.placed)


def _tiled(data: np.ndarray, k: int) -> np.ndarray:
    return data if k == 1 else np.tile(data, (k,) + (1,) * (data.ndim - 1))


def _plan(parts: list[Part], domain_of) -> dict[str, tuple[str, np.dtype, int]]:
    """Each attribute's domain, type and width in what's joined."""
    seen: dict[str, tuple[set[str], list[np.ndarray]]] = {}
    for p in parts:
        for name, a in p.of.attributes.items():
            entry = seen.setdefault(name, (set(), []))
            entry[0].add(a.domain)
            entry[1].append(a.data[:0])
        for name, v in p.given.items():
            entry = seen.setdefault(name, (set(), []))
            entry[0].add(domain_of(name))
            entry[1].append(v[:0])
    planned = {}
    for name, (where, arrays) in seen.items():
        dtype, width = domains.common_type(arrays)
        planned[name] = (domains.highest(where), dtype, width)
    return planned


def _column(p: Part, name: str, size: int, plan: tuple[str, np.dtype, int]) -> np.ndarray:
    """One part's values of an attribute, for every copy of it: its own, given ones, or zeros."""
    domain, dtype, width = plan
    k = p.copies
    shape = (size * k,) if width == 1 else (size * k, width)
    own = p.of.attributes.get(name)
    if own is not None:
        data = own.data
        if isinstance(p.of, Mesh) and own.domain != domain:
            data = domains.adapted(p.of, data, own.domain, domain)
        return _tiled(domains.converted(data, dtype, width), k)
    if name in p.given:
        return np.repeat(domains.converted(p.given[name], dtype, width), size, axis=0)
    return np.zeros(shape, dtype)


def _materials(parts: list[Part]) -> tuple[list[str], list[np.ndarray]]:
    """The joined material list, each slot once, and each part's faces' slots in it: a part
    with none given an empty slot, as Blender joins a mesh with no materials."""
    meshes = [p.of for p in parts if isinstance(p.of, Mesh)]
    if not any(m.materials for m in meshes):
        return [], []
    slots: list[str] = []
    index: dict[str, int] = {}

    def slot(material: str) -> int:
        if material not in index:
            index[material] = len(slots)
            slots.append(material)
        return index[material]

    found = []
    for p in parts:
        m = p.of
        assert isinstance(m, Mesh)
        mapping = np.array([slot(x) for x in (m.materials or [""])], np.int32)
        own = m.attributes.get(MATERIAL)
        local = np.zeros(m.size("face"), np.int64) if own is None else own.data.astype(np.int64)
        found.append(_tiled(mapping[np.clip(local, 0, len(mapping) - 1)], p.copies))
    return slots, found


def _normals(parts: list[Part]) -> list[Part]:
    """Each part with normals, Blender's where it has none of its own, not zeros, which draw
    black; on its corners where the parts' are in different domains, as a point's or a face's
    are copied there whole, where averaging would make them shorter than 1 and round flat
    faces."""
    made = []
    for p in parts:
        assert isinstance(p.of, Mesh)
        made.append(p.of if NORMAL in p.of.attributes else with_normals(p.of))
    found = {m.attributes[NORMAL].domain for m in made if NORMAL in m.attributes}
    out = []
    for p, m in zip(parts, made, strict=True):
        a = m.attributes.get(NORMAL)
        if len(found) > 1 and a is not None and a.domain != "corner":
            data = domains.adapted(m, a.data, a.domain, "corner")
            m = replace(m, attributes={**m.attributes, NORMAL: Attribute("corner", data)})
        out.append(replace(p, of=m))
    return out


def join_meshes(parts: list[Part]) -> Mesh:
    """Meshes as one: each part's points, edges, faces and corners after the last's."""
    if len(parts) == 1 and parts[0].placed is None and not parts[0].given:
        assert isinstance(parts[0].of, Mesh)
        return parts[0].of
    if any(NORMAL in p.of.attributes for p in parts):
        parts = _normals(parts)
    edges, sizes, corners, offset = [], [], [], 0
    for p in parts:
        m = p.of
        assert isinstance(m, Mesh)
        n, k = m.size("point"), p.copies
        shift = (offset + np.arange(k, dtype=np.int64) * n)[:, None]
        edges.append((m.edges.astype(np.int64).ravel()[None] + shift).reshape(-1, 2))
        corners.append((m.corner_verts.astype(np.int64)[None] + shift).ravel())
        sizes.append(_tiled(np.diff(m.face_offsets), k))
        offset += n * k
    slots, material = _materials(parts)
    plan = _plan(parts, lambda _: "point")
    attrs = {}
    placed = [{} if p.placed is None else moved(p.of.attributes, p.placed) for p in parts]
    for name, (domain, dtype, width) in plan.items():
        if name == MATERIAL and slots:
            continue
        columns = []
        for p, mv in zip(parts, placed, strict=True):
            assert isinstance(p.of, Mesh)
            own = p.of.attributes.get(name)
            if name in mv and own is not None and own.domain == domain:
                columns.append(domains.converted(mv[name], dtype, width))
            else:
                columns.append(_column(p, name, p.of.size(domain), (domain, dtype, width)))
        attrs[name] = Attribute(domain, np.concatenate(columns))
    if slots:
        attrs[MATERIAL] = Attribute("face", np.concatenate(material))
    face_offsets = np.zeros(sum(len(s) for s in sizes) + 1, np.int64)
    np.cumsum(np.concatenate(sizes), out=face_offsets[1:])
    return Mesh(
        np.concatenate(edges).astype(np.int32),
        face_offsets.astype(np.int32),
        np.concatenate(corners).astype(np.int32),
        attrs,
        slots,
    )


def join_instances(parts: list[Part]) -> Instances:
    """Instances as one list, each placed geometry kept once."""
    if len(parts) == 1 and parts[0].placed is None and not parts[0].given:
        assert isinstance(parts[0].of, Instances)
        return parts[0].of
    references: list[Geometry] = []
    known: dict[int, int] = {}
    index, transforms, names = [], [], []
    for p in parts:
        n = p.of
        assert isinstance(n, Instances)
        mapping = []
        for ref in n.references:
            if id(ref) not in known:
                known[id(ref)] = len(references)
                references.append(ref)
            mapping.append(known[id(ref)])
        k = p.copies
        index.append(_tiled(np.array(mapping, np.int32)[n.reference_index], k))
        t = n.transforms.astype(np.float64)
        transforms.append(
            t if p.placed is None else (p.placed[:, None] @ t[None]).reshape(-1, 4, 4)
        )
        names += list(n.names) * k
    plan = _plan(parts, lambda _: "instance")
    sized = [(p, p.of) for p in parts if isinstance(p.of, Instances)]
    attrs = {
        name: Attribute(
            "instance", np.concatenate([_column(p, name, len(n), kept) for p, n in sized])
        )
        for name, kept in plan.items()
    }
    return Instances(references, np.concatenate(index), np.concatenate(transforms), names, attrs)


def _images(geometries: list[Geometry]) -> dict[str, Image]:
    found: dict[str, Image] = {}
    for g in geometries:
        for each in walk(g):
            found.update(each.images)
    return found


def join(geometries: list[Geometry]) -> Geometry:
    """Join Geometry: the meshes as one mesh and the instances as one list, in order."""
    meshes = [Part(g.mesh) for g in geometries if g.mesh is not None and g.mesh.size("point")]
    instances = [Part(g.instances) for g in geometries if g.instances and len(g.instances)]
    return Geometry(
        mesh=join_meshes(meshes) if meshes else None,
        instances=join_instances(instances) if instances else None,
        images=_images(geometries),
    )


def subset(n: Instances, chosen: np.ndarray) -> Instances:
    """The instances `chosen` picks, with the geometries they place."""
    used = np.unique(n.reference_index[chosen])
    index = np.searchsorted(used, n.reference_index[chosen]).astype(np.int32)
    names = [x for x, c in zip(n.names, chosen, strict=True) if c]
    attrs = {k: Attribute(a.domain, a.data[chosen]) for k, a in n.attributes.items()}
    refs = [n.references[i] for i in used]
    return Instances(refs, index, n.transforms[chosen], names, attrs)


_Item = tuple[Geometry, np.ndarray | None, dict[str, np.ndarray], int, int | None]


def realize(
    root: Geometry, levels: int | None = None, limits: np.ndarray | None = None
) -> Geometry:
    """Realize Instances: every placed mesh made part of one mesh, `levels` deep (all, when
    None), each instance's attributes given to what it places (the nearest's first); the
    instances deeper than `levels` kept as instances, placed where they were. `limits`, one
    for each of the root's own instances, says how deep each is instead: 0 not realized, as
    one Selection leaves out, and -1 every level."""
    meshes: list[Part] = []
    kept: list[Part] = []
    queue: deque[_Item] = deque()
    queue.append((root, None, {}, 0, levels))
    while queue:
        stopping.check()  # a stopped run's work goes no further (docs/graph/execution/README.md)
        g, placed, given, level, limit = queue.popleft()
        if g.mesh is not None and g.mesh.size("point"):
            meshes.append(Part(g.mesh, placed, given))
        n = g.instances
        if n is None or not len(n):
            continue
        own = level == 0 and limits is not None
        if not own and limit is not None and level >= limit:
            kept.append(Part(n, placed, given))
            continue
        groups = np.asarray(limits) if own else np.zeros(len(n), np.int64)
        for deep in np.unique(groups):
            mask = groups == deep
            if own and deep == 0:
                kept.append(Part(subset(n, mask), placed, given))
                continue
            under_limit = (None if deep < 0 else int(deep)) if own else limit
            queue.extend(_placed(n, mask, placed, given, level, under_limit))
    return Geometry(
        mesh=join_meshes(meshes) if meshes else None,
        instances=join_instances(kept) if kept else None,
        images=_images([root]),
    )


def _placed(n: Instances, mask, placed, given, level: int, limit: int | None) -> list:
    """What `mask`'s instances place, each reference once with all its placings."""
    k = 1 if placed is None else len(placed)
    out = []
    for r, ref in enumerate(n.references):
        chosen = (n.reference_index == r) & mask
        m = int(chosen.sum())
        if not m:
            continue
        own = n.transforms[chosen].astype(np.float64)
        under = own if placed is None else (placed[:, None] @ own[None]).reshape(-1, 4, 4)
        nearer = {name: np.repeat(v, m, axis=0) for name, v in given.items()}
        for name, a in n.attributes.items():
            nearer[name] = _tiled(a.data[chosen], k)
        out.append((ref, under, nearer, level + 1, limit))
    return out
