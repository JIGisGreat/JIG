"""The geometry nodes' changes made with a field, each element its own value
(docs/graph/fields.md#where-its-worked-out): Selection, Set Position's Position and Offset on a
mesh's points and on instances, Store Named Attribute's Value on its domain, Set Shade Smooth's
Shade Smooth, and Set Material's faces. One geometry each: the node makes them of every geometry
its input reaches (`geometry/points.each`)."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import numpy as np

from ..geometry import domains
from ..geometry.model import Attribute, Geometry
from ..geometry.normals import SHARP_EDGE, SHARP_FACE
from .context import Context
from .evaluate import evaluated
from .value import TYPES, is_field

# What each type Store Named Attribute stores is kept as, as its one value is (`_row`).
STORED = {"float": np.float32, "int": np.int32, "bool": np.bool_}


def chosen(selection: Any, c: Context) -> np.ndarray | None:
    """Selection on each element of the context: None where it's every one, as an unlinked
    Selection is; else which are."""
    if not is_field(selection):
        return None if selection else np.zeros(c.size, bool)
    return evaluated(selection, c, "boolean")


def whole(selection: Any) -> bool:
    """Whether a Selection picks every element without working anything out."""
    return not is_field(selection) and bool(selection)


def _where(picked: np.ndarray | None, new: np.ndarray, old: np.ndarray) -> np.ndarray:
    if picked is None:
        return new
    return np.where(picked.reshape((-1,) + (1,) * (new.ndim - 1)), new, old)


def set_position(g: Geometry, position: Any, offset: Any, selection: Any = True) -> Geometry:
    """Each point Selection picks at its Position (where it is, for None), moved by its Offset;
    and each instance, its own."""
    mesh, instances = g.mesh, g.instances
    if mesh is not None and mesh.size("point"):
        c = Context(g, "point")
        at = c.position if position is None else evaluated(position, c, "vector3")
        moved = _where(chosen(selection, c), at + evaluated(offset, c, "vector3"), c.position)
        attrs = {**mesh.attributes, "position": Attribute("point", moved.astype(np.float32))}
        mesh = replace(mesh, attributes=attrs)
    if instances is not None and len(instances):
        c = Context(g, "instance")
        at = c.position if position is None else evaluated(position, c, "vector3")
        moved = _where(chosen(selection, c), at + evaluated(offset, c, "vector3"), c.position)
        t = np.array(instances.transforms, np.float64)
        t[:, :3, 3] = moved
        instances = replace(instances, transforms=t)
    return replace(g, mesh=mesh, instances=instances)


def stored(
    g: Geometry, name: str, domain: str, data_type: str, value: Any, selection: Any = True
) -> Geometry:
    """`value` worked out on each element of the domain Selection picks, the mesh's or the
    geometry's own instances', and stored as `name`, replacing what had the name; the rest keep
    what they had in that domain, or 0."""
    c = Context(g, domain)
    owner = g.instances if domain == "instance" else g.mesh
    if owner is None or not c.size:
        return g
    data = evaluated(value, c, TYPES[data_type]).astype(STORED.get(data_type, np.float32))
    picked = chosen(selection, c)
    if picked is not None:
        old = owner.attributes.get(name)
        before = np.zeros_like(data)
        if old is not None and old.domain == domain:
            width = 1 if data.ndim == 1 else data.shape[1]
            before = domains.converted(old.data, data.dtype, width).reshape(data.shape)
        data = _where(picked, data, before)
    attrs = {**owner.attributes, name: Attribute(domain, data)}
    if domain == "instance":
        assert g.instances is not None
        return replace(g, instances=replace(g.instances, attributes=attrs))
    assert g.mesh is not None
    return replace(g, mesh=replace(g.mesh, attributes=attrs))


def shaded(g: Geometry, domain: str, smooth: Any, selection: Any) -> Geometry:
    """Set Shade Smooth with fields: each face (or edge) Selection picks made smooth or sharp
    by its own Shade Smooth, the rest as they were; none sharp leaves no attribute, as
    Blender's leaves none where all are smooth."""
    m = g.mesh
    if m is None or not m.size(domain):
        return g
    c = Context(g, domain)
    name = SHARP_FACE if domain == "face" else SHARP_EDGE
    old = m.attributes.get(name)
    before = np.zeros(c.size, bool)
    if old is not None:
        before = domains.adapted(m, old.data.astype(bool), old.domain, domain)
    sharp = _where(chosen(selection, c), ~evaluated(smooth, c, "boolean"), before)
    attrs = {k: a for k, a in m.attributes.items() if k != name}
    if sharp.any():
        attrs[name] = Attribute(domain, sharp)
    return replace(g, mesh=replace(m, attributes=attrs))


def faces_given(g: Geometry, slot: str | None, selection: Any) -> Geometry:
    """Set Material on one geometry's mesh: the faces Selection picks given the material
    `slot` (its document; None, no material), as Blender's: every face, and it's the mesh's
    only slot; some, and it's found among the mesh's slots or added, an empty slot first where
    the mesh has none, so the others keep theirs."""
    m = g.mesh
    if m is None:
        return g
    c = Context(g, "face")
    picked = chosen(selection, c)
    if picked is None or picked.all():
        attrs = {k: a for k, a in m.attributes.items() if k != "material_index"}
        return replace(
            g, mesh=replace(m, attributes=attrs, materials=[] if slot is None else [slot])
        )
    if not picked.any():
        return g
    slots = list(m.materials) or [""]
    wanted = "" if slot is None else slot
    if wanted not in slots:
        slots.append(wanted)
    old = m.attributes.get("material_index")
    index = np.zeros(c.size, np.int32) if old is None else old.data.astype(np.int32)
    index = np.where(picked, slots.index(wanted), index).astype(np.int32)
    attrs = {**m.attributes, "material_index": Attribute("face", index)}
    return replace(g, mesh=replace(m, attributes=attrs, materials=slots))
