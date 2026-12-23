"""Blender's field inputs, in 3D › Geometry › Read (docs/graph/fields.md#reading-the-geometry):
Position, Normal, Index, ID and Named Attribute. Each gives a field, what it reads worked out for
each element by the geometry node it reaches, in the domain that node works on."""

from ... import fields
from ...fields import captured
from ...node import Input, Node, Output, Property, TypeFrom, node
from .attributes import STORABLE

# Named Attribute's types as MaterialX's, which `geompropvalue` reads.
READ = {"float": "float", "int": "integer", "vector3": "vector3", "vector2": "vector2"}
READ |= {"colour": "color4", "bool": "boolean"}
FIELD = "source"


@node("geometry.position", label="Position", category="Geometry", icon="lucide:locate-fixed")
class Position(Node):
    """Where each element is, a field. A point's place, the middle of an
    edge's or a face's points, an instance's origin."""

    position = Output("vector3", field=FIELD, description="Each element's place")

    def run(self) -> dict:
        return {"position": fields.made("ND_position_vector3", space="object")}


@node("geometry.normal", label="Normal", category="Geometry", icon="lucide:arrow-up-from-dot")
class Normal(Node):
    """Which way each element faces, a field of vectors of length 1. A face's
    own, a point's or a corner's from its faces', smooth or sharp as the mesh is drawn, an edge's
    the mean of its points'; an instance's its Z axis as it's placed."""

    normal = Output("vector3", field=FIELD, description="Which way each element faces")

    def run(self) -> dict:
        return {"normal": fields.made("ND_normal_vector3", space="object")}


@node("geometry.index", label="Index", category="Geometry", icon="lucide:list-ordered")
class Index(Node):
    """Each element's place in its domain, from 0, a field."""

    index = Output(int, field=FIELD, description="Each element's place, from 0")

    def run(self) -> dict:
        return {"index": fields.made("JIG_index_integer")}


@node("geometry.id", label="ID", category="Geometry", icon="lucide:fingerprint")
class ID(Node):
    """Each element's `id`, which stays with it as elements are added and taken
    away (Distribute Points on Faces gives one), or its index where there's none, a field.
    Random Value gives each element its own value by it."""

    id = Output(int, name="ID", field=FIELD, description="Each element's ID, or its index")

    def run(self) -> dict:
        return {"id": fields.made("JIG_id_integer")}


@node(
    "geometry.named_attribute",
    label="Named Attribute",
    category="Geometry",
    icon="lucide:tag",
    search=("get attribute", "read attribute", "attribute", "data", "3d"),
)
class NamedAttribute(Node):
    """The attribute called Name on each element, a field, moved to
    the domain it's read in from the one it's in and made the Data Type; 0 where there's none,
    which Exists says."""

    data_type = Property(options=STORABLE, default="float", name="Data Type")
    name = Input(str, description="The attribute's name, such as `UVMap` or `Colour`")
    attribute = Output(TypeFrom("data_type"), field=FIELD, description="Its value")
    exists = Output(bool, field=FIELD, description="Whether the geometry has it")

    def run(self, data_type: str, name: str) -> dict:
        kind = READ.get(data_type, "float")
        name = name.strip()
        value = captured.reading(name, kind)
        return {"attribute": value, "exists": fields.made("JIG_exists_boolean", name=name)}
