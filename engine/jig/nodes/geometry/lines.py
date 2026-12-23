"""Mesh Line and Mesh Circle, in 3D › Mesh › Primitives, and Points, in 3D › Point
(docs/nodes/geometry/making-geometry.md#primitives), made as `primitives.py`'s are."""

from typing import Any

import numpy as np

from ... import fields
from ...fields import placed
from ...geometry import primitives
from ...node import Input, Node, Output, node
from ...operations.errors import Invalid
from .common import at_least, at_most, kept, one_of, vector

MODES = [("offset", "Offset"), ("end_points", "End Points")]
COUNT_MODES = [("total", "Count"), ("resolution", "Resolution")]
CIRCLE_FILLS = [("none", "None"), ("ngon", "N-Gon"), ("triangle_fan", "Triangle Fan")]
# Most steps Resolution may make before `at_most` refuses them, kept an int's size.
MOST_STEPS = 1 << 30


@node(
    "geometry.mesh_line",
    label="Mesh Line",
    category="Geometry",
    icon="lucide:ellipsis",
    search=("line", "points", "edges", "row", "mesh", "primitive", "3d"),
)
class MeshLine(Node):
    """Points in a line, each joined to the next by an edge. Offset puts
    each Offset from the last, from Start Location; End Points spreads them from Start Location
    to End Location, Count of them, or as many as fit Resolution apart."""

    mode = Input(
        "enum",
        options=MODES,
        default="offset",
        description="Offset: each point Offset from the last. End Points: from Start Location "
        "to End Location",
    )
    count_mode = Input(
        "enum",
        options=COUNT_MODES,
        default="total",
        description="For End Points: Count points, or as many as fit Resolution apart",
        usage_by_menu=("mode", "end_points"),
    )
    count = Input(int, default=10, min=1, max=10000, description="How many points")
    resolution = Input(
        float,
        default=1.0,
        min=0.01,
        description="For End Points by Resolution: how far apart its points are",
        usage_by_menu=("count_mode", "resolution"),
    )
    start_location = Input("vector3", default=[0.0, 0.0, 0.0], description="Its first point")
    offset = Input(
        "vector3",
        default=[0.0, 0.0, 1.0],
        names_by_menu=("mode", {"end_points": "End Location"}),
        description="Offset: from each point to the next. End Points: where the line ends",
    )
    mesh = Output("geometry", description="The points and edges")

    async def run(
        self,
        mode: str,
        count_mode: str,
        count: int,
        resolution: float,
        start_location: list,
        offset: list,
    ) -> dict:
        one_of("Mode", mode, MODES)
        one_of("Count Mode", count_mode, COUNT_MODES)
        start, end = vector(start_location), vector(offset)
        if mode == "end_points" and count_mode == "resolution":
            if resolution <= 0:
                raise Invalid("Resolution is more than 0")
            length = float(np.linalg.norm(end - start))
            count = min(int(length / resolution), MOST_STEPS) + 1
            step = (end - start) / length * resolution if length else np.zeros(3)
        else:
            at_least(1, Count=count)
            step = end
            if mode == "end_points":
                step = (end - start) / (count - 1) if count > 1 else np.zeros(3)
        at_most(count)
        return {"mesh": await kept(self, primitives.line, start, step, count)}


@node(
    "geometry.mesh_circle",
    label="Mesh Circle",
    category="Geometry",
    icon="lucide:circle",
    search=("circle", "ring", "disc", "disk", "mesh", "primitive", "3d"),
)
class MeshCircle(Node):
    """A ring of points around Z on the XY plane, joined by edges, and
    filled by an n-gon, a fan of triangles about a point at its centre, or not at all. It has no
    UVs."""

    vertices = Input(int, default=32, min=3, description="How many points go around it")
    radius = Input(float, default=1.0, min=0.0, description="Its radius")
    fill_type = Input(
        "enum",
        options=CIRCLE_FILLS,
        default="none",
        description="How it's filled: an n-gon, triangles about a point at the centre, or not",
    )
    mesh = Output("geometry", description="The ring, filled or not")

    async def run(self, vertices: int, radius: float, fill_type: str) -> dict:
        at_least(3, Vertices=vertices)
        one_of("Fill Type", fill_type, CIRCLE_FILLS)
        at_most(vertices + 1)
        return {"mesh": await kept(self, primitives.circle, vertices, radius, fill_type)}


@node(
    "geometry.points",
    label="Points",
    category="Geometry",
    icon="lucide:grip",
    search=("point cloud", "particles", "vertices", "3d"),
)
class Points(Node):
    """Count points, each at Position with Radius (its radius attribute), and
    nothing joining them: a mesh's loose points, as JIG keeps a point cloud. Position and
    Radius are each point's own where they're fields, worked out on the points (their Index)."""

    count = Input(int, default=1, min=0, description="How many points")
    position = Input(
        "vector3", default=[0.0, 0.0, 0.0], field=True, description="Where each point is"
    )
    radius = Input(float, default=0.1, min=0.0, field=True, description="Each point's radius")
    points = Output("geometry", description="The points")

    async def run(self, count: int, position: Any, radius: Any) -> dict:
        at_least(0, Count=count)
        at_most(count)
        if fields.any_field(position, radius):
            return {"points": await kept(self, placed.points, count, position, radius)}
        return {"points": await kept(self, primitives.points, count, vector(position), radius)}
