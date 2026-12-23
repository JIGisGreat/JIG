"""Blender's mesh sampling nodes in 3D › Mesh › Sample
(docs/graph/fields.md#sampling): Sample Nearest Surface and Sample UV Surface. Each gives a field
that names its Mesh by reference: Value worked out on the mesh's face corners and mixed at a place
on one of its triangles, found by nearness or by UV (`fields/elsewhere.py`)."""

from typing import Any

from ... import fields
from ...node import Input, Node, Output, Property, TypeFrom, node
from .attributes import STORABLE
from .common import one_of
from .field_inputs import READ
from .sample import GROUP_ID, SAMPLE_GROUP_ID, SAMPLE_POSITION, position, reference, valued

MESH = "The mesh it reads: realize its instances first"
VALUE = "What's read, mixed from the corners of the triangle there: a field"
VALID = "Whether there was a place to read"


@node(
    "geometry.sample_nearest_surface",
    label="Sample Nearest Surface",
    category="Geometry",
    icon="lucide:magnet",
    search=("closest", "transfer", "surface", "project", "nearest", "field", "3d"),
)
class SampleNearestSurface(Node):
    """Value at the closest place on the mesh's faces to each
    Sample Position, a field, mixed from the corners of the triangle it's on. With Group IDs, only
    the faces whose group is the one Sample Group ID names; Is Valid is off, and Value 0, where
    there's none. Slow to search for many places far from or inside a big mesh: a million can take
    half a minute or more."""

    data_type = Property(options=STORABLE, default="float", name="Data Type")
    mesh = Input("geometry", description=MESH)
    value = Input(TypeFrom("data_type"), field_on="mesh", description=VALUE)
    group_id = Input(int, default=0, hide_value=True, field_on="mesh", description=GROUP_ID)
    sample_position = Input(
        "vector3", default=None, hide_value=True, field=True, description=SAMPLE_POSITION
    )
    sample_group_id = Input(int, default=0, field=True, description=SAMPLE_GROUP_ID)
    out = Output(
        TypeFrom("data_type"), id="value", name="Value", field="source", description="Value there"
    )
    is_valid = Output(bool, field="source", description=VALID)

    async def run(
        self,
        data_type: str,
        mesh: Any,
        value: Any,
        group_id: Any,
        sample_position: Any,
        sample_group_id: Any,
    ) -> dict:
        one_of("Data Type", data_type, STORABLE)
        nodedef = f"JIG_sample_nearest_surface_{READ[data_type]}"
        made = {
            "geometry": await reference(self, mesh),
            "in_": valued(value, data_type),
            "group_id": group_id,
            "position": position(sample_position),
            "sample_group_id": sample_group_id,
        }
        return {
            "value": fields.made(nodedef, **made),
            "is_valid": fields.made(nodedef, "is_valid", **made),
        }


@node(
    "geometry.sample_uv_surface",
    label="Sample UV Surface",
    category="Geometry",
    icon="lucide:scan",
    search=("uv", "texture", "transfer", "unwrap", "surface", "field", "3d"),
)
class SampleUVSurface(Node):
    """Value at the place on the mesh whose Source UV Map is each
    Sample UV, a field, mixed from the corners of the triangle it's in. Where no triangle has
    it, or two that overlap do, Is Valid is off and Value 0."""

    data_type = Property(options=STORABLE, default="float", name="Data Type")
    mesh = Input("geometry", description=MESH)
    value = Input(TypeFrom("data_type"), field_on="mesh", description=VALUE)
    source_uv_map = Input(
        "vector3",
        default=None,
        hide_value=True,
        field_on="mesh",
        description="Each face corner's UV on the mesh, a field: a primitive's UV Map, or a "
        "Named Attribute's",
    )
    sample_uv = Input(
        "vector3", default=None, hide_value=True, field=True, description="The UV each reads at"
    )
    out = Output(
        TypeFrom("data_type"), id="value", name="Value", field="source", description="Value there"
    )
    is_valid = Output(bool, field="source", description=VALID)

    async def run(
        self, data_type: str, mesh: Any, value: Any, source_uv_map: Any, sample_uv: Any
    ) -> dict:
        one_of("Data Type", data_type, STORABLE)
        nodedef = f"JIG_sample_uv_surface_{READ[data_type]}"
        zero = [0.0, 0.0, 0.0]
        made = {
            "geometry": await reference(self, mesh),
            "in_": valued(value, data_type),
            "uv_map": zero if source_uv_map is None else source_uv_map,
            "uv": zero if sample_uv is None else sample_uv,
        }
        return {
            "value": fields.made(nodedef, **made),
            "is_valid": fields.made(nodedef, "is_valid", **made),
        }
