"""Blender's mesh primitives (docs/nodes/geometry/making-geometry.md#primitives), in 3D › Mesh ›
Primitives: Cube, Grid, the spheres, Cylinder and Cone here, Mesh Line and Mesh Circle with
Points in `lines.py`. Each makes its geometry (`geometry/primitives.py`, `round.py`) and keeps it
in the cache, as any geometry a node makes."""

from collections.abc import Callable
from typing import Any

from ...fields import captured
from ...geometry import primitives, round
from ...geometry.model import Geometry
from ...node import Input, Node, Output, node
from .common import at_least, at_most, field_output, kept, one_of, vector

FILLS = [("none", "None"), ("ngon", "N-Gon"), ("triangles", "Triangles")]
MESH = "The mesh, with its UVs as the UVMap corner attribute"
UV_MAP = "Each face corner's place on the unwrapped surface, a field"
# Each primitive's field outputs, what each reads by MaterialX's type.
FIELDS = {"uv_map": "vector3", "top": "boolean", "side": "boolean", "bottom": "boolean"}
PARTS = ("top", "side", "bottom")
VERTICES = "How many points go around it"
SIDE_SEGMENTS = "How many rows of faces go down its side"
FILL_SEGMENTS = "How many rings of faces fill each end, from its edge in"
FILL_TYPE = "How its ends are filled: an n-gon, triangles about a point at the centre, or not"
DEPTH = "Its height, along Z"
TOP = "Its top's faces, a field; its points where it has none (a tip, an open end)"
BOTTOM = "Its bottom's faces, a field; its points where it has none (a tip, an open end)"


async def made(node: Node, make: Callable[..., Geometry], *args: Any, parts: bool = False) -> dict:
    """A primitive's mesh, kept, with its field outputs: UV Map, and with `parts` a cone's Top,
    Side and Bottom, each kept on the mesh only when something uses it."""
    outputs = ("uv_map", *PARTS) if parts else ("uv_map",)
    named = {o: captured.name_for(node.ctx.node, o) for o in outputs if node.ctx.output_required(o)}

    def build() -> Geometry:
        found = {k: v for k, v in named.items() if k != "uv_map"}
        return primitives.with_uv(make(*args, found) if parts else make(*args), named)

    fields = {o: captured.reading(n, FIELDS[o]) for o, n in named.items()}
    return {"mesh": await kept(node, build), **fields}


@node(
    "geometry.cube",
    label="Cube",
    category="Geometry",
    icon="lucide:box",
    search=("box", "cuboid", "mesh", "primitive", "3d"),
)
class Cube(Node):
    """A box of quads centred on the origin, each side a grid of its axes'
    vertices, unwrapped as a cross. One vertex on an axis makes a grid of the other two; on two,
    a line; on all three, a point."""

    size = Input("vector3", default=[1.0, 1.0, 1.0], description="Its size on X, Y and Z")
    vertices_x = Input(int, default=2, min=2, max=1000, description="Its points along X")
    vertices_y = Input(int, default=2, min=2, max=1000, description="Its points along Y")
    vertices_z = Input(int, default=2, min=2, max=1000, description="Its points along Z")
    mesh = Output("geometry", description=MESH)
    uv_map = field_output("vector3", UV_MAP)

    async def run(self, size: list, vertices_x: int, vertices_y: int, vertices_z: int) -> dict:
        at_least(
            1, **{"Vertices X": vertices_x, "Vertices Y": vertices_y, "Vertices Z": vertices_z}
        )
        x, y, z = vertices_x, vertices_y, vertices_z
        at_most(x * y * z - max(x - 2, 0) * max(y - 2, 0) * max(z - 2, 0))
        return await made(self, primitives.cube, vector(size), x, y, z)


@node(
    "geometry.grid",
    label="Grid",
    category="Geometry",
    icon="lucide:grid-3x3",
    search=("plane", "mesh", "primitive", "3d"),
)
class Grid(Node):
    """A plane of quads facing up (+Z), centred on the origin, its UVs the unit
    square. One vertex on an axis makes a line of points."""

    size_x = Input(float, default=1.0, min=0.0, description="Its width, along X")
    size_y = Input(float, default=1.0, min=0.0, description="Its length, along Y")
    vertices_x = Input(int, default=3, min=2, max=1000, description="Its points along X")
    vertices_y = Input(int, default=3, min=2, max=1000, description="Its points along Y")
    mesh = Output("geometry", description=MESH)
    uv_map = field_output("vector3", UV_MAP)

    async def run(self, size_x: float, size_y: float, vertices_x: int, vertices_y: int) -> dict:
        at_least(1, **{"Vertices X": vertices_x, "Vertices Y": vertices_y})
        at_most(vertices_x * vertices_y)
        return await made(self, primitives.grid, size_x, size_y, vertices_x, vertices_y)


@node(
    "geometry.uv_sphere",
    label="UV Sphere",
    category="Geometry",
    icon="lucide:globe",
    search=("ball", "globe", "mesh", "primitive", "3d"),
)
class UVSphere(Node):
    """Rings of quads between a point at each pole, triangles about the
    poles, centred on the origin; unwrapped as a map of the world, the north pole along the
    top."""

    segments = Input(int, default=32, min=3, max=1024, description="How many points go around")
    rings = Input(int, default=16, min=2, max=1024, description="How many rows of faces go down")
    radius = Input(float, default=1.0, min=0.0, description="Its radius")
    mesh = Output("geometry", description=MESH)
    uv_map = field_output("vector3", UV_MAP)

    async def run(self, segments: int, rings: int, radius: float) -> dict:
        at_least(3, Segments=segments)
        at_least(2, Rings=rings)
        at_most(segments * (rings - 1) + 2)
        return await made(self, round.uv_sphere, segments, rings, radius)


@node(
    "geometry.ico_sphere",
    label="Ico Sphere",
    category="Geometry",
    icon="lucide:hexagon",
    search=("icosphere", "icosahedron", "ball", "geodesic", "mesh", "primitive", "3d"),
)
class IcoSphere(Node):
    """An icosahedron centred on the origin, a point at each pole, each
    triangle made four for each subdivision past the first, every point on the sphere."""

    radius = Input(float, default=1.0, min=0.0, description="Its radius")
    subdivisions = Input(
        int,
        default=1,
        min=1,
        max=7,
        description="How finely it's made: 1 is the icosahedron's 20 triangles, and each more "
        "makes four of each",
    )
    mesh = Output("geometry", description=MESH)
    uv_map = field_output("vector3", UV_MAP)

    async def run(self, radius: float, subdivisions: int) -> dict:
        at_least(1, Subdivisions=subdivisions)
        at_most(10 * 4 ** min(subdivisions - 1, 12) + 2)
        return await made(self, round.ico_sphere, radius, subdivisions)


def _cone_inputs(vertices: int, side_segments: int, fill_segments: int, fill_type: str) -> None:
    at_least(3, Vertices=vertices)
    at_least(1, **{"Side Segments": side_segments, "Fill Segments": fill_segments})
    one_of("Fill Type", fill_type, FILLS)
    at_most(vertices * (side_segments + 2 * fill_segments + 1))


def _fill(fill_type: str) -> str:
    """Fill Type as `round.cone` takes it."""
    return "triangle_fan" if fill_type == "triangles" else fill_type


@node(
    "geometry.cylinder",
    label="Cylinder",
    category="Geometry",
    icon="lucide:cylinder",
    search=("tube", "pipe", "mesh", "primitive", "3d"),
)
class Cylinder(Node):
    """Rings of points around Z, centred on the origin, quads down its side
    and its ends filled; unwrapped with the side along the bottom half, the top in a circle on
    the left above it and the bottom on the right."""

    vertices = Input(int, default=32, min=3, max=512, description=VERTICES)
    side_segments = Input(int, default=1, min=1, max=512, description=SIDE_SEGMENTS)
    fill_segments = Input(
        int,
        default=1,
        min=1,
        max=512,
        description=FILL_SEGMENTS,
        usage_by_menu=("fill_type", ["ngon", "triangles"]),
    )
    radius = Input(float, default=1.0, min=0.0, description="Its radius")
    depth = Input(float, default=2.0, min=0.0, description=DEPTH)
    fill_type = Input("enum", options=FILLS, default="ngon", description=FILL_TYPE)
    mesh = Output("geometry", description=MESH)
    uv_map = field_output("vector3", UV_MAP)
    top = field_output(bool, TOP)
    side = field_output(bool, "Its side's faces, a field")
    bottom = field_output(bool, BOTTOM)

    async def run(
        self,
        vertices: int,
        side_segments: int,
        fill_segments: int,
        radius: float,
        depth: float,
        fill_type: str,
    ) -> dict:
        _cone_inputs(vertices, side_segments, fill_segments, fill_type)
        args = (vertices, side_segments, fill_segments, radius, radius, depth, _fill(fill_type))
        return await made(self, round.cone, *args, parts=True)


@node(
    "geometry.cone",
    label="Cone",
    category="Geometry",
    icon="lucide:cone",
    search=("pyramid", "frustum", "mesh", "primitive", "3d"),
)
class Cone(Node):
    """A cylinder with a radius at each end, a radius of 0 a point, centred on
    the origin; both 0 is a line. Unwrapped as Cylinder is."""

    vertices = Input(int, default=32, min=3, max=512, description=VERTICES)
    side_segments = Input(int, default=1, min=1, max=512, description=SIDE_SEGMENTS)
    fill_segments = Input(
        int,
        default=1,
        min=1,
        max=512,
        description=FILL_SEGMENTS,
        usage_by_menu=("fill_type", ["ngon", "triangles"]),
    )
    radius_top = Input(float, default=0.0, min=0.0, description="Its radius at the top")
    radius_bottom = Input(float, default=1.0, min=0.0, description="Its radius at the bottom")
    depth = Input(float, default=2.0, min=0.0, description=DEPTH)
    fill_type = Input("enum", options=FILLS, default="ngon", description=FILL_TYPE)
    mesh = Output("geometry", description=MESH)
    uv_map = field_output("vector3", UV_MAP)
    top = field_output(bool, TOP)
    side = field_output(bool, "Its side's faces, a field")
    bottom = field_output(bool, BOTTOM)

    async def run(
        self,
        vertices: int,
        side_segments: int,
        fill_segments: int,
        radius_top: float,
        radius_bottom: float,
        depth: float,
        fill_type: str,
    ) -> dict:
        _cone_inputs(vertices, side_segments, fill_segments, fill_type)
        args = (vertices, side_segments, fill_segments, radius_top, radius_bottom, depth)
        return await made(self, round.cone, *args, _fill(fill_type), parts=True)
