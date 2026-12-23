"""Blender's sampling nodes in 3D › Geometry › Sample (docs/graph/fields.md#sampling): Sample
Index, Sample Nearest, Geometry Proximity and Raycast. Each gives a field that names its Geometry
by reference and is worked out on another geometry's elements, by whatever node it reaches
(`fields/elsewhere.py`): Value read there, found by index, nearness or a ray."""

from typing import Any

from ... import fields
from ...fields import sources
from ...fields.once import worked_once
from ...geometry import reference_of
from ...node import Input, Node, Output, Property, TypeFrom, node
from .attributes import DOMAINS, STORABLE
from .common import geometry_in, kept, one_of
from .field_inputs import READ

SAMPLED = "The geometry it reads, its mesh or its own instances"
TARGET = "The geometry it reads, its mesh only: realize its instances first"
SAMPLE_POSITION = "Where each looks from: a field, or each element's own place unlinked"
MESH_DOMAINS = DOMAINS[:4]
ELEMENTS = [("point", "Points"), ("edge", "Edges"), ("face", "Faces")]
INTERPOLATIONS = [("interpolated", "Interpolated"), ("nearest", "Nearest")]
GROUP_ID = "Which group each element of the geometry is in: only the same group's are found"
SAMPLE_GROUP_ID = "Which group each looks in, a field or one for all"


async def reference(node: Node, value: Any) -> str:
    """A geometry input's reference, `geometry:<id>`: a 3D file's kept in the cache first."""
    found = reference_of(value)
    if found is None:
        made = await geometry_in(node, value)
        found = reference_of(await kept(node, lambda: made))
    return found or ""


def position(given: Any) -> Any:
    """Sample Position: each element's own place where nothing's linked, as Blender's."""
    return fields.made("ND_position_vector3") if given is None else given


def valued(value: Any, data_type: str) -> Any:
    """A Value input as a field's: a field, or its one value of the field's type (0 unlinked)."""
    return value if fields.is_field(value) else fields.constant(value, data_type)


async def once(node: Node, value: Any, data_type: str) -> Any:
    """A field that reads nothing of the elements it's worked out on, worked out once."""
    return await sources.worked(node.ctx.ops, worked_once, value, data_type, cause=node.ctx.cause)


@node(
    "geometry.sample_index",
    label="Sample Index",
    category="Geometry",
    icon="lucide:list-ordered",
    search=("read", "element", "lookup", "transfer", "index", "field", "3d"),
)
class SampleIndex(Node):
    """Value worked out on Domain of the geometry, read at Index, 0
    where there's no such element (or the nearest end, with Clamp). With one Index, one value;
    with a field of them, each element its own."""

    data_type = Property(options=STORABLE, default="float", name="Data Type")
    geometry = Input("geometry", description=SAMPLED)
    value = Input(TypeFrom("data_type"), field_on="geometry", description="What's read: a field")
    index = Input(int, default=0, field=True, description="Which element's, from 0")
    domain = Input("enum", options=DOMAINS, default="point", description="Which elements")
    clamp = Input(bool, default=False, description="An Index past either end reads that end")
    out = Output(
        TypeFrom("data_type"),
        id="value",
        name="Value",
        field="dependent",
        description="Value at Index",
    )

    async def run(
        self, data_type: str, geometry: Any, value: Any, index: Any, domain: str, clamp: bool
    ) -> dict:
        one_of("Data Type", data_type, STORABLE)
        one_of("Domain", domain, DOMAINS)
        kind = READ[data_type]
        ref = await reference(self, geometry)
        made = fields.made(
            f"JIG_sample_index_{kind}",
            geometry=ref,
            in_=valued(value, data_type),
            index=index,
            domain=domain,
            clamp=bool(clamp),
        )
        if fields.is_field(index):
            return {"value": made}
        return {"value": await once(self, made, data_type)}


@node(
    "geometry.sample_nearest",
    label="Sample Nearest",
    category="Geometry",
    icon="lucide:locate",
    search=("closest", "nearest", "index", "find", "kdtree", "field", "3d"),
)
class SampleNearest(Node):
    """The index of the geometry's point, edge, face or face corner
    nearest each Sample Position, a field; a corner the one of the nearest face whose point is
    nearest. 0 when it has none. Faces and edges are slow to search for many places far from or
    inside a big mesh: a million can take half a minute or more."""

    geometry = Input("geometry", description=TARGET)
    domain = Input("enum", options=MESH_DOMAINS, default="point", description="Which elements")
    sample_position = Input(
        "vector3", default=None, hide_value=True, field=True, description=SAMPLE_POSITION
    )
    index = Output(int, field="source", description="The nearest element's index")

    async def run(self, geometry: Any, domain: str, sample_position: Any) -> dict:
        one_of("Domain", domain, MESH_DOMAINS)
        ref = await reference(self, geometry)
        at = position(sample_position)
        return {
            "index": fields.made(
                "JIG_sample_nearest_integer", geometry=ref, position=at, domain=domain
            )
        }


@node(
    "geometry.geometry_proximity",
    label="Geometry Proximity",
    category="Geometry",
    icon="lucide:radar",
    search=("closest", "distance", "nearest", "surface", "snap", "shrinkwrap", "field", "3d"),
)
class GeometryProximity(Node):
    """The closest place on the geometry's points, edges or faces to
    each Sample Position, and how far it is, fields. With Group IDs, only the elements whose group
    is the one Sample Group ID names; Is Valid is off where there's none. Its faces and edges are
    slow to search for many places far from or inside a big mesh: a million can take half a minute
    or more."""

    geometry = Input("geometry", id="target", name="Geometry", description=TARGET)
    group_id = Input(int, default=0, hide_value=True, field_on="target", description=GROUP_ID)
    sample_position = Input(
        "vector3", default=None, hide_value=True, field=True, description=SAMPLE_POSITION
    )
    sample_group_id = Input(int, default=0, field=True, description=SAMPLE_GROUP_ID)
    target_element = Input(
        "enum", options=ELEMENTS, default="face", description="What's found: points, edges or faces"
    )
    position = Output("vector3", field="source", description="The closest place on it")
    distance = Output(float, field="source", description="How far that is")
    is_valid = Output(bool, field="source", description="Whether there was anything to find")

    async def run(
        self,
        target: Any,
        group_id: Any,
        sample_position: Any,
        sample_group_id: Any,
        target_element: str,
    ) -> dict:
        one_of("Target Element", target_element, ELEMENTS)
        ref = await reference(self, target)
        made = {
            "geometry": ref,
            "group_id": group_id,
            "position": position(sample_position),
            "sample_group_id": sample_group_id,
            "domain": target_element,
        }
        out = {"position": "out", "distance": "distance", "is_valid": "is_valid"}
        return {k: fields.made("JIG_proximity_vector3", v, **made) for k, v in out.items()}


RAYCAST = ("is_hit", "hit_position", "hit_normal", "hit_distance")


@node(
    "geometry.raycast",
    label="Raycast",
    category="Geometry",
    icon="lucide:crosshair",
    search=("ray", "cast", "hit", "trace", "intersect", "shoot", "project", "field", "3d"),
)
class Raycast(Node):
    """A ray from each Source Position along Ray Direction, as far as Ray
    Length, and where it first hits the geometry's faces from either side, fields: whether it
    did, where, the hit face's normal and how far; and Attribute there, mixed from its
    triangle's corners or its nearest corner's. A ray that misses gives 0, its Hit Distance
    Ray Length."""

    data_type = Property(options=STORABLE, default="float", name="Data Type")
    geometry = Input("geometry", id="target_geometry", name="Target Geometry", description=TARGET)
    attribute = Input(
        TypeFrom("data_type"),
        field_on="target_geometry",
        description="What's read where a ray hits: a field",
    )
    interpolation = Input(
        "enum",
        options=INTERPOLATIONS,
        default="interpolated",
        description="Attribute mixed from the hit triangle's corners, or its nearest corner's",
    )
    source_position = Input(
        "vector3", default=None, hide_value=True, field=True, description=SAMPLE_POSITION
    )
    ray_direction = Input(
        "vector3", default=[0.0, 0.0, -1.0], field=True, description="Which way each ray goes"
    )
    ray_length = Input(float, default=100.0, field=True, description="How far each ray goes")
    is_hit = Output(bool, field="source", description="Whether the ray hit")
    hit_position = Output("vector3", field="source", description="Where it hit")
    hit_normal = Output("vector3", field="source", description="The hit face's normal")
    hit_distance = Output(float, field="source", description="How far along the ray it hit")
    attribute_out = Output(
        TypeFrom("data_type"),
        id="attribute",
        name="Attribute",
        field="source",
        description="Attribute where it hit",
    )

    async def run(
        self,
        data_type: str,
        target_geometry: Any,
        attribute: Any,
        interpolation: str,
        source_position: Any,
        ray_direction: Any,
        ray_length: Any,
    ) -> dict:
        one_of("Data Type", data_type, STORABLE)
        one_of("Interpolation", interpolation, INTERPOLATIONS)
        ref = await reference(self, target_geometry)
        nodedef = f"JIG_raycast_{READ[data_type]}"
        made = {
            "geometry": ref,
            "in_": valued(attribute, data_type),
            "interpolation": interpolation,
            "position": position(source_position),
            "direction": ray_direction,
            "length": ray_length,
        }
        out = {k: fields.made(nodedef, k, **made) for k in RAYCAST}
        return {**out, "attribute": fields.made(nodedef, **made)}
