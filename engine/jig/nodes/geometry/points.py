"""Blender's points and instancing (docs/nodes/geometry/making-geometry.md#points-and-instancing):
Distribute Points on Faces in 3D › Point, Mesh to Points in Mesh › Operations and Instance on Points
in Instances, made by `geometry/points.py` and `scatter.py`, their Selection and
per-element inputs fields worked out by `fields/placed.py`. Each changes every geometry its
input reaches, as Blender's do."""

from typing import Any

from ... import fields
from ...fields import applied, captured, placed
from ...geometry import counts, scatter
from ...geometry.model import walk
from ...geometry.points import distribute, each, instance_on_points, mesh_to_points
from ...node import Input, Node, Output, node
from .common import ROTATION, at_most, field_output, geometry_in, kept, one_of, selection, vector
from .instances import INSTANCES

METHODS = [("random", "Random"), ("poisson", "Poisson Disk")]
MODES = [("vertices", "Vertices"), ("edges", "Edges"), ("faces", "Faces"), ("corners", "Corners")]
POISSON = ("distribute_method", ["poisson"])
POINTS = "The points, a mesh of loose points, each with its `radius`"
MESH = "The mesh, and those its instances place"


@node(
    "geometry.distribute_points_on_faces",
    label="Distribute Points on Faces",
    category="Geometry",
    icon="lucide:sparkles",
    search=("scatter", "spread", "sprinkle", "random", "poisson", "points", "3d"),
)
class DistributePointsOnFaces(Node):
    """Points spread at random over the mesh's faces,
    Density to a unit of area; Poisson Disk spreads Density Max of them and takes away those
    nearer than Distance Min to one kept, then all but Density Factor of the rest. Density and
    Density Factor may be fields, worked out on the face corners as Selection is. Each has a
    stable `id`, a `radius` of 0.05 and the mesh's attributes where it lies; Normal and Rotation
    are fields of which way its face faces."""

    mesh = Input("geometry", description=MESH)
    selection = selection("faces' corners")
    distance_min = Input(
        float,
        default=0.0,
        min=0.0,
        description="How near two points may be",
        usage_by_menu=POISSON,
    )
    density_max = Input(
        float,
        default=10.0,
        min=0.0,
        description="Points to a unit of area before they're thinned",
        usage_by_menu=POISSON,
    )
    density = Input(
        float,
        default=10.0,
        min=0.0,
        field=True,
        description="Points to a unit of area: a field, each face corner's, or one for all",
        usage_by_menu=("distribute_method", ["random"]),
    )
    density_factor = Input(
        float,
        default=1.0,
        min=0.0,
        max=1.0,
        field=True,
        description="How many of the points kept are left, from 0 to 1: a field, or one for all",
        usage_by_menu=POISSON,
    )
    seed = Input(int, default=0, description="Another seed spreads them differently")
    distribute_method = Input(
        "enum",
        options=METHODS,
        default="random",
        description="Random, or Poisson Disk: none nearer than Distance Min to another",
    )
    points = Output("geometry", description=POINTS)
    normal = field_output("vector3", "Which way each point's face faces, a field")
    rotation = field_output(
        "vector3", "Each point's turn from Z to its Normal, in degrees (Euler XYZ), a field"
    )

    async def run(
        self,
        mesh: Any,
        selection: Any,
        distance_min: float,
        density_max: float,
        density: Any,
        density_factor: Any,
        seed: int,
        distribute_method: str,
    ) -> dict:
        one_of("Distribute Method", distribute_method, METHODS)
        made = await geometry_in(self, mesh)
        if distribute_method == "random":
            args: tuple = (density, seed)
        else:
            args = (density_max, seed, distance_min, density_factor)
        named = {
            o: captured.name_for(self.ctx.node, o)
            for o in ("normal", "rotation")
            if self.ctx.output_required(o)
        }
        out = {o: captured.reading(n, "vector3") for o, n in named.items()}
        if fields.any_field(density, density_factor) or not applied.whole(selection):
            change = lambda g: placed.spread(g, at_most, selection, *args, named=named)  # noqa: E731
            return {"points": await kept(self, each, made, change), **out}
        most = max(args[0], 0.0)
        area = sum(scatter.area(g.mesh) for g in walk(made) if g.mesh is not None)
        at_most(int(area * most))
        change = lambda g: distribute(g, *args, named=named)  # noqa: E731
        return {"points": await kept(self, each, made, change), **out}


@node(
    "geometry.mesh_to_points",
    label="Mesh to Points",
    category="Geometry",
    icon="lucide:grip",
    search=("vertices", "points", "convert", "cloud", "3d"),
)
class MeshToPoints(Node):
    """A point at each of the mesh's vertices, edges' middles, faces'
    centres or corners Selection picks, as Mode says, each with Radius and the mesh's
    attributes there; Position and Radius each element's own where they're fields."""

    mesh = Input("geometry", description=MESH)
    selection = selection("elements")
    position = Input(
        "vector3",
        default=None,
        hide_value=True,
        field=True,
        description="Where each point goes, a field or one place for all. Empty puts each "
        "where its element is",
    )
    radius = Input(
        float, default=0.05, min=0.0, field=True, description="Each point's radius, or a field"
    )
    mode = Input(
        "enum",
        options=MODES,
        default="vertices",
        description="Which of the mesh's elements each point is made of",
    )
    points = Output("geometry", description=POINTS)

    async def run(self, mesh: Any, selection: Any, position: Any, radius: Any, mode: str) -> dict:
        one_of("Mode", mode, MODES)
        made = await geometry_in(self, mesh)
        if fields.any_field(position, radius) or not applied.whole(selection):
            change = lambda g: placed.to_points(g, mode, selection, position, radius)  # noqa: E731
            return {"points": await kept(self, each, made, change)}
        at = None if position is None else vector(position)
        change = lambda g: mesh_to_points(g, mode, at, radius)  # noqa: E731
        return {"points": await kept(self, each, made, change)}


@node(
    "geometry.instance_on_points",
    label="Instance on Points",
    category="Geometry",
    icon="lucide:copy",
    search=("scatter", "copy", "clone", "array", "instances", "points", "3d"),
)
class InstanceOnPoints(Node):
    """An instance of Instance at each of the points (the mesh's
    vertices) Selection picks, turned by Rotation and scaled by Scale, each its own where
    they're fields, keeping the point's attributes. Pick Instance places one of Instance's own
    instances at each, by Instance Index."""

    points = Input("geometry", description="The points, each a mesh's vertex")
    selection = selection("points")
    instance = Input("geometry", description="What each point places")
    pick_instance = Input(
        bool, default=False, description="Place one of Instance's instances at each point"
    )
    instance_index = Input(
        int,
        default=None,
        hide_value=True,
        field=True,
        description="With Pick Instance: which of Instance's instances each places, wrapped "
        "round. Empty: each point's `id`, or its index",
    )
    rotation = Input("vector3", default=[0.0, 0.0, 0.0], field=True, description=ROTATION)
    scale = Input(
        "vector3", default=[1.0, 1.0, 1.0], field=True, description="Its scale on X, Y and Z"
    )
    instances = Output("geometry", description=INSTANCES)

    async def run(
        self,
        points: Any,
        selection: Any,
        instance: Any,
        pick_instance: bool,
        instance_index: Any,
        rotation: Any,
        scale: Any,
    ) -> dict:
        made, given = await geometry_in(self, points), await geometry_in(self, instance)
        at_most(counts(made)["points"])
        if fields.any_field(instance_index, rotation, scale) or not applied.whole(selection):
            values = (selection, instance_index, rotation, scale)
            change = lambda g: placed.on_points(g, given, pick_instance, *values)  # noqa: E731
            return {"instances": await kept(self, each, made, change)}
        args = (given, pick_instance, instance_index, vector(rotation), vector(scale))
        change = lambda g: instance_on_points(g, *args)  # noqa: E731
        return {"instances": await kept(self, each, made, change)}
