"""Meshes made points and points made instances, as Blender's Mesh to Points, Distribute Points
on Faces and Instance on Points make them
(docs/nodes/geometry/making-geometry.md#points-and-instancing). Each changes every geometry its
input reaches, the input's own and each its instances place, as Blender's nodes change every
geometry in a set (`each`); a point keeps its mesh's attributes, moved to its domain, and an
instance its point's."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

import numpy as np

from .. import stopping
from . import domains, scatter, transform
from .join import Part, join_instances
from .model import Attribute, Geometry, Instances, Mesh, walk

MODES = ("vertices", "edges", "faces", "corners")
ELEMENTS = {"vertices": "point", "edges": "edge", "faces": "face", "corners": "corner"}
_NOT_GIVEN = ("position", "radius")


def each(root: Geometry, change: Callable[[Geometry], Geometry]) -> Geometry:
    """`change` made of the root and of every geometry its instances place, each once, those
    placed first so a geometry is changed with its instances placing their changed ones."""
    made: dict[int, Geometry] = {}
    for g in reversed(walk(root)):
        stopping.check()  # a stopped run's work goes no further (docs/graph/execution/README.md)
        n = g.instances
        if n is not None and n.references:
            n = replace(n, references=[made[id(r)] for r in n.references])
        out = change(Geometry(g.mesh, n, g.name))
        out.images = {**g.images, **out.images}
        made[id(g)] = out
    return made[id(root)]


def _points(attrs: dict[str, Attribute], kept: Instances | None, name: str) -> Geometry:
    has = len(attrs["position"].data) > 0
    return Geometry(Mesh(attributes=attrs) if has else None, kept, name)


def mesh_to_points(
    g: Geometry,
    mode: str,
    position: np.ndarray | None,
    radius: float | np.ndarray,
    selection: np.ndarray | None = None,
) -> Geometry:
    """Mesh to Points: a point at each of the mesh's vertices, edges' middles, faces' centres
    or corners that `selection` picks (all, for None), with Radius and the mesh's attributes;
    Position and Radius one for all or each element's own. Its instances kept."""
    m = g.mesh
    if m is None:
        return g
    domain = ELEMENTS[mode]
    size = m.size(domain)
    pick = slice(None) if selection is None else selection
    attrs = {}
    for name, a in m.attributes.items():
        if name != "radius":
            data = domains.adapted(m, a.data, a.domain, domain)
            attrs[name] = Attribute("point", data[pick])
    if position is not None:
        at = np.broadcast_to(position, (size, 3))[pick]
        attrs["position"] = Attribute("point", at.astype(np.float32))
    r = np.broadcast_to(radius, (size,))[pick]
    attrs["radius"] = Attribute("point", r.astype(np.float32))
    return _points(attrs, g.instances, g.name)


def distribute(
    g: Geometry,
    density: float | np.ndarray,
    seed: int,
    distance: float = 0.0,
    factor: float | np.ndarray = 1.0,
    named: dict[str, str] | None = None,
) -> Geometry:
    """Distribute Points on Faces of one geometry: its mesh made the points on its faces, with
    the Normal and Rotation `named` names."""
    if g.mesh is None:
        return g
    made = scatter.distribute(g.mesh, density, seed, distance, factor, named)
    return _points(made.attributes, g.instances, g.name)


def _choices(instance: Geometry, pick: bool) -> tuple[list[Geometry], np.ndarray, list[str]]:
    """What a point may place: Instance's own instances, each placed as it is, when picking
    and it has them; Instance whole otherwise."""
    n = instance.instances
    if pick and n is not None and len(n):
        picked = [n.references[i] for i in n.reference_index]
        return picked, n.transforms.astype(np.float64), list(n.names)
    return [instance], np.eye(4)[None], [instance.name]


def instance_on_points(
    g: Geometry,
    instance: Geometry,
    pick: bool,
    index: int | np.ndarray | None,
    rotation: np.ndarray,
    scale: np.ndarray,
    selection: np.ndarray | None = None,
) -> Geometry:
    """Instance on Points of one geometry: an instance of Instance at each of its mesh's
    points that `selection` picks (all, for None), turned by Rotation and scaled by Scale,
    each one for all or each point's own, with the point's attributes; its mesh gone and its
    own instances kept before them. Picking, each point places Instance's instance at
    Instance Index (its `id`, or its index, when that's None), wrapped round."""
    m = g.mesh
    if m is None or not m.size("point"):
        return Geometry(None, g.instances, g.name)
    n = m.size("point")
    which = np.arange(n) if selection is None else np.flatnonzero(selection)
    p = m.positions.astype(np.float64)[which]
    refs, placed, names = _choices(instance, pick)
    own = m.attributes.get("id")
    if index is not None:
        chosen = np.broadcast_to(np.asarray(index, np.int64), (n,))
    elif own is not None and own.domain == "point" and own.data.ndim == 1:
        chosen = own.data.astype(np.int64)
    else:
        chosen = np.arange(n)
    chosen = np.mod(chosen[which], len(refs))
    if np.ndim(rotation) == 1 and np.ndim(scale) == 1:
        base = np.broadcast_to(transform.matrix(np.zeros(3), rotation, scale), (len(which), 4, 4))
    else:
        rot = np.broadcast_to(rotation, (n, 3))[which]
        base = transform.matrices(rot, np.broadcast_to(scale, (n, 3))[which])
    transforms = np.einsum("nij,njk->nik", base, placed[chosen])
    transforms[:, :3, 3] += p
    given = {}
    for name, a in m.attributes.items():
        if name not in _NOT_GIVEN:
            data = domains.adapted(m, a.data, a.domain, "point")
            given[name] = Attribute("instance", data[which])
    slots: dict[int, int] = {}
    kept: list[Geometry] = []
    for r in refs:
        if id(r) not in slots:
            slots[id(r)] = len(kept)
            kept.append(r)
    index_of = np.array([slots[id(r)] for r in refs], np.int32)
    named = [names[i] for i in chosen]
    made = Instances(kept, index_of[chosen], transforms, named, given)
    if g.instances is not None and len(g.instances):
        made = join_instances([Part(g.instances), Part(made)])
    return Geometry(None, made, g.name)
