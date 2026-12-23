"""Named attributes stored, removed and summed up, as Blender's Store Named Attribute, Remove
Named Attribute and Attribute Statistic (docs/nodes/geometry/attributes-and-shading.md#attributes).
A stored value here is one for every element of its domain (a field's are `fields/applied.py`'s); a
mesh's domains are stored on every geometry an input reaches (`points.each`), the instance domain on
the geometry's own instances, and a statistic is of rows worked out on the geometry's own mesh or
instances, its instances' not realized, as Blender's are."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

import numpy as np

from .model import Attribute, Geometry, anonymous

# Attributes that have to be in one domain, of one type, and the one that can't be removed.
BUILTIN = {"position": ("point", "vector3"), "material_index": ("face", "int")}
KEPT = "position"


def stored(g: Geometry, name: str, domain: str, row: np.ndarray) -> Geometry:
    """One geometry with `row` stored as `name` on every element of its mesh's `domain`,
    replacing what had the name, in whatever domain."""
    m = g.mesh
    if m is None:
        return g
    data = np.broadcast_to(row, (m.size(domain), *row.shape)).copy()
    attrs = {**m.attributes, name: Attribute(domain, data)}
    return Geometry(replace(m, attributes=attrs), g.instances, g.name, g.images)


def stored_on_instances(g: Geometry, name: str, row: np.ndarray) -> Geometry:
    """The geometry with `row` stored as `name` on each of its own instances."""
    n = g.instances
    if n is None or not len(n):
        return g
    data = np.broadcast_to(row, (len(n), *row.shape)).copy()
    attrs = {**n.attributes, name: Attribute("instance", data)}
    return Geometry(g.mesh, replace(n, attributes=attrs), g.name, g.images)


def matching(pattern: str, wildcard: bool) -> Callable[[str], bool]:
    """Whether a name is `pattern`, or with `wildcard` fits it, its one `*` any text, as
    Blender's Remove Named Attribute matches; a pattern never fits an anonymous attribute,
    which has no name in Blender."""
    if not wildcard or "*" not in pattern:
        return lambda name: name == pattern
    head, tail = pattern.split("*", 1)
    least = len(head) + len(tail)
    return lambda name: (
        len(name) >= least and name.startswith(head) and name.endswith(tail) and not anonymous(name)
    )


def removed(g: Geometry, match: Callable[[str], bool]) -> Geometry:
    """One geometry without the attributes `match` picks, its mesh's and its instances', but
    `position`, which a mesh always has."""

    def kept(attrs: dict[str, Attribute]) -> dict[str, Attribute]:
        return {k: a for k, a in attrs.items() if k == KEPT or not match(k)}

    mesh = None if g.mesh is None else replace(g.mesh, attributes=kept(g.mesh.attributes))
    n = g.instances
    n = None if n is None else replace(n, attributes=kept(n.attributes))
    return Geometry(mesh, n, g.name, g.images)


def names(g: Geometry) -> set[str]:
    """The names of a geometry's own attributes, its mesh's and its instances', but anonymous
    ones."""
    owners = (g.mesh, g.instances)
    found = {k for owner in owners if owner is not None for k in owner.attributes}
    return {k for k in found if not anonymous(k)}


STATISTICS = ("mean", "median", "sum", "min", "max", "range", "standard_deviation", "variance")


def statistic(v: np.ndarray) -> dict[str, np.ndarray]:
    """Blender's Attribute Statistic of rows of values, each column apart: the variance the
    population's; all zero for no rows."""
    if not len(v):
        zero = np.zeros(v.shape[1])
        return dict.fromkeys(STATISTICS, zero)
    mean = v.mean(axis=0)
    variance = ((v - mean) ** 2).mean(axis=0)
    low, high = v.min(axis=0), v.max(axis=0)
    return {
        "mean": mean,
        "median": np.median(v, axis=0),
        "sum": v.sum(axis=0),
        "min": low,
        "max": high,
        "range": high - low,
        "standard_deviation": np.sqrt(variance),
        "variance": variance,
    }
