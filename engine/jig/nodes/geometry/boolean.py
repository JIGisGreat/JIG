"""Blender's Mesh Boolean (docs/nodes/geometry/attributes-and-shading.md#booleans), in 3D › Mesh ›
Operations, made by `geometry/boolean.py` on `manifold3d`, Blender's Manifold solver."""

import asyncio
from typing import Any

from ...fields import captured
from ...geometry import boolean
from ...node import Input, Node, Output, Property, node
from .common import field_output, geometry_in, kept, one_of

OPERATIONS = [("intersect", "Intersect"), ("union", "Union"), ("difference", "Difference")]


@node(
    "geometry.mesh_boolean",
    label="Mesh Boolean",
    category="Geometry",
    icon="lucide:squares-subtract",
    search=("csg", "subtract", "cut", "carve", "union", "intersect", "difference", "3d"),
)
class MeshBoolean(Node):
    """Cut closed meshes by one another with a Manifold solver: Intersect keeps what's inside every
    mesh in Mesh 2, Union what's inside any, and Difference Mesh 1 less what's inside any in
    Mesh 2, nothing when Mesh 1 is empty. Each geometry's own mesh and each mesh its
    instances place is one operand, and each must be closed, every edge between two faces.
    Only a mesh comes out, its attributes and materials those of the meshes it came from;
    Intersecting Edges is a field of the edges where they cut."""

    operation = Property(options=OPERATIONS, default="difference")
    mesh_1 = Input(
        "geometry",
        name="Mesh 1",
        usage_by_menu=("operation", "difference"),
        description="The mesh cut, for Difference",
    )
    mesh_2 = Input(
        "geometry",
        name="Mesh 2",
        multi=True,
        description="The meshes to cut with, or for Intersect and Union, to cut together",
    )
    mesh = Output("geometry", description="What's left, as one mesh")
    intersecting_edges = field_output(
        bool, "The edges where the meshes cut one another, between faces of two, a field"
    )

    async def run(self, operation: str, mesh_1: Any, mesh_2: list) -> dict:
        one_of("Operation", operation, OPERATIONS)
        first = None
        if operation == "difference" and mesh_1 not in (None, "", {}):
            first = await geometry_in(self, mesh_1)
        others = await asyncio.gather(*(geometry_in(self, g) for g in mesh_2))
        name, out = None, {}
        if self.ctx.output_required("intersecting_edges"):
            name = captured.name_for(self.ctx.node, "intersecting_edges")
            out = {"intersecting_edges": captured.reading(name, "boolean")}
        made = await kept(self, boolean.boolean, operation, first, list(others), name)
        return {"mesh": made, **out}
