"""The point and instance nodes' inputs worked out as fields, each element its own
(docs/graph/fields.md#where-its-worked-out): Realize Instances' Selection, Realize All and Depth
on the geometry's own instances; Translate, Rotate and Scale Instances' on its instances; Instance
on Points', Mesh to Points' and Points' on the points or elements they're made of; Distribute
Points on Faces' Density and Density Factor on the face corners, as Blender's. A value that's no
field stays one value, so the geometry's own code does it once for all."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import numpy as np

from ..geometry import primitives, scatter, transform
from ..geometry.model import Geometry, triangles
from ..geometry.points import ELEMENTS, distribute, instance_on_points, mesh_to_points
from .applied import chosen
from .context import Context
from .evaluate import evaluated
from .value import is_field


def _of(value: Any, c: Context, mx_type: str) -> Any:
    """A field worked out on the context; a constant as it is, as the geometry's code takes
    one value for all."""
    if not is_field(value):
        return value if value is None else np.asarray(value)
    return evaluated(value, c, mx_type)


def realize_limits(g: Geometry, selection: Any, realize_all: Any, depth: Any) -> np.ndarray:
    """How deep each of the geometry's own instances is realized: 0 where Selection leaves it
    out, -1 every level with Realize All, else Depth levels under it and its own."""
    c = Context(g, "instance")
    picked = chosen(selection, c)
    every = np.broadcast_to(evaluated(realize_all, c, "boolean"), (c.size,))
    deep = np.maximum(np.broadcast_to(evaluated(depth, c, "integer"), (c.size,)), 0) + 1
    limits = np.where(every, -1, deep)
    return limits if picked is None else np.where(picked, limits, 0)


def moved_instances(how: str, g: Geometry, selection: Any, *values: Any) -> Geometry:
    """Translate (Translation, Local), Rotate (Rotation, Pivot Point, Local) or Scale (Scale,
    Centre, Local) Instances on one geometry's own instances, each its own."""
    if g.instances is None or not len(g.instances):
        return g
    c = Context(g, "instance")
    *vectors, local = values
    given = [_of(v, c, "vector3") for v in vectors] + [_of(local, c, "boolean")]
    change = {
        "translate": transform.translate_instances,
        "rotate": transform.rotate_instances,
        "scale": transform.scale_instances,
    }[how]
    return change(g, *given, chosen(selection, c))


def on_points(
    g: Geometry,
    instance: Geometry,
    pick: bool,
    selection: Any,
    index: Any,
    rotation: Any,
    scale: Any,
) -> Geometry:
    """Instance on Points of one geometry, its point inputs each point's own."""
    c = Context(g, "point")
    args = (_of(index, c, "integer"), _of(rotation, c, "vector3"), _of(scale, c, "vector3"))
    return instance_on_points(g, instance, pick, *args, chosen(selection, c))


def to_points(g: Geometry, mode: str, selection: Any, position: Any, radius: Any) -> Geometry:
    """Mesh to Points of one geometry, Selection, Position and Radius worked out on the
    elements Mode names."""
    if g.mesh is None:
        return g
    c = Context(g, ELEMENTS[mode])
    at, r = _of(position, c, "vector3"), _of(radius, c, "float")
    return mesh_to_points(g, mode, at, r, chosen(selection, c))


def points(count: int, position: Any, radius: Any) -> Geometry:
    """Points: Position and Radius worked out on each of Count points, its Index."""
    made = primitives.points(count, np.zeros(3), 0.0)
    c = Context(made, "point")
    return primitives.points(count, _of(position, c, "vector3"), _of(radius, c, "float"))


def spread(
    g: Geometry,
    most: Callable[[int], None],
    selection: Any,
    density: Any,
    seed: int,
    *poisson: Any,
    named: dict[str, str] | None = None,
) -> Geometry:
    """Distribute Points on Faces of one geometry: Random's Density, or Poisson Disk's
    (Distance Min, Density Factor) with `density` its Density Max, each corner's own where a
    field, 0 where Selection leaves it out, as Blender works them out on the face corners.
    `most` is told how many points that could be, before they're made; `named` names the
    Normal and Rotation kept."""
    m = g.mesh
    if m is None:
        return g
    c = Context(g, "corner")
    picked = chosen(selection, c)
    given = _of(poisson[1] if poisson else density, c, "float")
    if picked is not None:
        given = np.where(picked, np.broadcast_to(given, (c.size,)), 0.0)
    corners = triangles(m)[1]
    wanted = density if poisson else given
    most(int((scatter.areas(m, corners) * scatter.per_triangle(wanted, corners)).sum()))
    if poisson:
        return distribute(g, density, seed, poisson[0], given, named)
    return distribute(g, given, seed, named=named)
