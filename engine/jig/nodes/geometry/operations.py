"""Blender's geometry operations (docs/nodes/geometry/making-geometry.md#transforms), in 3D ›
Geometry's Operations and Write: Transform Geometry, Join Geometry, Bounding Box and Set Position,
made by `geometry/transform.py` and `join.py`, Set Shade Smooth in Mesh › Write
(docs/nodes/geometry/attributes-and-shading.md#shading), by `normals.py`, and Set Material in
Material (docs/nodes/materials.md#materials-on-geometry). A node that changes nothing gives the
value it was given, kept once."""

import asyncio
from typing import Any

import numpy as np

from ... import fields
from ...fields import applied
from ...geometry import Geometry, bounds, primitives, reference_of, transform
from ...geometry import join as joining
from ...geometry.normals import shaded, shading_changes
from ...geometry.points import each
from ...node import Input, Node, Output, node
from .common import ROTATION, changed, geometry_in, kept, one_of, selection, vector
from .read import GEOMETRY


@node(
    "geometry.transform",
    label="Transform Geometry",
    category="Geometry",
    icon="lucide:move-3d",
    search=("move", "rotate", "scale", "translate", "turn", "resize", "3d"),
)
class TransformGeometry(Node):
    """The geometry scaled, then turned, then moved, about the
    origin. The mesh's points move (its normals turn with them); each instance is placed anew,
    what it places left as it is."""

    geometry = Input("geometry", description=GEOMETRY)
    translation = Input("vector3", default=[0.0, 0.0, 0.0], description="How far it moves")
    rotation = Input("vector3", default=[0.0, 0.0, 0.0], description=ROTATION)
    scale = Input("vector3", default=[1.0, 1.0, 1.0], description="Its scale on X, Y and Z")
    out = Output("geometry", id="geometry", name="Geometry")

    async def run(self, geometry: Any, translation: list, rotation: list, scale: list) -> dict:
        m = transform.matrix(vector(translation), vector(rotation), vector(scale))
        if np.allclose(m, np.eye(4), rtol=0, atol=0) and reference_of(geometry):
            return {"geometry": geometry}
        return {"geometry": await changed(self, geometry, transform.transformed, m)}


@node(
    "geometry.join",
    label="Join Geometry",
    category="Geometry",
    icon="lucide:combine",
    search=("merge", "combine", "union", "add", "3d"),
)
class JoinGeometry(Node):
    """Every geometry linked in, in its links' order, as one: their
    meshes one mesh and their instances one list, each keeping its attributes and materials.
    An attribute one has and another hasn't is zero in the other's part."""

    geometry = Input(
        "geometry", multi=True, description="The geometries to join, in their links' order"
    )
    out = Output("geometry", id="geometry", name="Geometry")

    async def run(self, geometry: list) -> dict:
        if len(geometry) == 1 and reference_of(geometry[0]):
            return {"geometry": geometry[0]}
        made = await asyncio.gather(*(geometry_in(self, g) for g in geometry))
        return {"geometry": await kept(self, joining.join, list(made))}


def _box(made: Geometry, use_radius: bool) -> tuple[Geometry, list[float], list[float]]:
    found = bounds(made, use_radius)
    if found is None:
        return Geometry(), [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]
    low, high = np.array(found[0]), np.array(found[1])
    box = primitives.cube(high - low, 2, 2, 2)
    assert box.mesh is not None
    del box.mesh.attributes[primitives.UV]
    return transform.transformed(
        box, transform.matrix((low + high) / 2, np.zeros(3), np.ones(3))
    ), *found


@node(
    "geometry.bounding_box",
    label="Bounding Box",
    category="Geometry",
    icon="lucide:box-select",
    search=("bounds", "extent", "size", "aabb", "box", "3d"),
)
class BoundingBox(Node):
    """The box around the geometry, along its axes, as a mesh of eight
    points and six quads, and its lowest and highest corners. Instances are counted where they
    place what they place. An empty geometry has no box, and Min and Max are 0."""

    geometry = Input("geometry", description=GEOMETRY)
    use_radius = Input(
        bool, default=True, description="Count each point's radius, for points that have one"
    )
    bounding_box = Output("geometry", description="The box, as a mesh")
    min = Output("vector3", description="The box's lowest corner")
    max = Output("vector3", description="The box's highest corner")

    async def run(self, geometry: Any, use_radius: bool) -> dict:
        made = await geometry_in(self, geometry)
        box, low, high = await asyncio.to_thread(_box, made, use_radius)
        value = await asyncio.to_thread(self.ctx.ops.keep_geometry, box)
        return {"bounding_box": value, "min": low, "max": high}


@node(
    "geometry.set_position",
    label="Set Position",
    category="Geometry",
    icon="lucide:move",
    search=("move", "offset", "displace", "points", "vertices", "3d"),
)
class SetPosition(Node):
    """Every point of the mesh, and every instance, Selection picks put
    at Position
    (where it is, when nothing's linked) and moved by Offset, each its own where they're fields:
    a mesh's points and the geometry's own instances, and those of every geometry its instances
    place."""

    geometry = Input("geometry", description=GEOMETRY)
    selection = selection("points and instances")
    position = Input(
        "vector3",
        default=None,
        hide_value=True,
        field=True,
        description="Where each point goes, a field or one place for all. Empty leaves each "
        "where it is",
    )
    offset = Input(
        "vector3",
        default=[0.0, 0.0, 0.0],
        field=True,
        description="How far each point moves, a field or one distance for all",
    )
    out = Output("geometry", id="geometry", name="Geometry")

    async def run(self, geometry: Any, selection: Any, position: Any, offset: Any) -> dict:
        if fields.any_field(position, offset) or not applied.whole(selection):
            made = await geometry_in(self, geometry)
            change = lambda g: applied.set_position(g, position, offset, selection)  # noqa: E731
            return {"geometry": await kept(self, each, made, change)}
        at = None if position is None else vector(position)
        move = vector(offset)
        if at is None and not move.any() and reference_of(geometry):
            return {"geometry": geometry}
        return {"geometry": await changed(self, geometry, transform.set_position, at, move)}


SHADED = [("face", "Face"), ("edge", "Edge")]


@node(
    "geometry.set_shade_smooth",
    label="Set Shade Smooth",
    category="Geometry",
    icon="lucide:blend",
    search=("smooth", "flat", "sharp", "shading", "normals", "faceted", "3d"),
)
class SetShadeSmooth(Node):
    """Every face, or every edge, Selection picks of the mesh and
    of every mesh its instances place, drawn smooth or sharp, each its own with a field. A
    face is smooth unless it's sharp (`sharp_face`); a sharp edge (`sharp_edge`) creases
    smooth faces. The primitives are flat until made smooth here."""

    geometry = Input("geometry", description=GEOMETRY)
    selection = selection("faces or edges")
    shade_smooth = Input(
        bool,
        default=True,
        field=True,
        description="On, smooth; off, sharp (flat faces, creased edges): a field, or one for all",
    )
    domain = Input("enum", options=SHADED, default="face", description="Faces, or edges")
    out = Output("geometry", id="geometry", name="Geometry")

    async def run(self, geometry: Any, selection: Any, shade_smooth: Any, domain: str) -> dict:
        one_of("Domain", domain, SHADED)
        made = await geometry_in(self, geometry)
        if fields.is_field(shade_smooth) or not applied.whole(selection):
            change = lambda g: applied.shaded(g, domain, shade_smooth, selection)  # noqa: E731
            return {"geometry": await kept(self, each, made, change)}
        if not shading_changes(made, domain, bool(shade_smooth)) and reference_of(geometry):
            return {"geometry": geometry}
        change = lambda g: shaded(g, domain, bool(shade_smooth))  # noqa: E731
        return {"geometry": await kept(self, each, made, change)}


@node(
    "geometry.set_material",
    label="Set Material",
    category="Material",
    icon="lucide:paintbrush",
    search=("material", "shader", "assign", "apply", "materialx", "3d"),
)
class SetMaterial(Node):
    """Every face Selection picks of the mesh, and of every mesh its
    instances place, given the material: every face, and it's the only one they have (with
    none, they have none); some, and it's added to their slots. The material's
    MaterialX document and its images go with the geometry, to the 3D Viewer and Save
    Geometry."""

    geometry = Input("geometry", description=GEOMETRY)
    selection = selection("faces")
    material = Input(
        "material",
        description=(
            "A material, as Surface Material or Load Material gives it (its material:<id>), or "
            "a .mtlx file's path; empty, the faces have none"
        ),
    )
    out = Output("geometry", id="geometry", name="Geometry")

    async def run(self, geometry: Any, selection: Any, material: Any) -> dict:
        ops = self.ctx.ops
        made = await ops.set_material(geometry, material, selection, cause=self.ctx.cause)
        return {"geometry": made}
