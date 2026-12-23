"""Blender's attribute nodes (docs/nodes/geometry/attributes-and-shading.md#attributes), in 3D ›
Attribute: Store Named Attribute, Remove Named Attribute, Attribute Statistic and Domain Size,
made by `geometry/named.py`. A stored Value, Selection and Attribute Statistic's Attribute may be
fields, worked out on each element of Domain (`fields/applied.py`)."""

from typing import Any

import numpy as np

from ... import fields
from ...fields import Context, applied, evaluated, sources
from ...geometry import named
from ...geometry.model import Geometry, walk
from ...geometry.points import each
from ...node import Input, Node, Output, Property, TypeFrom, node
from ...operations.errors import Invalid
from ...types import colour_channels
from .common import geometry_in, kept, one_of, selection
from .read import GEOMETRY

STORABLE = [
    ("float", "Float"),
    ("int", "Integer"),
    ("vector3", "Vector"),
    ("vector2", "2D Vector"),
    ("colour", "Colour"),
    ("bool", "Boolean"),
]
DOMAINS = [
    ("point", "Point"),
    ("edge", "Edge"),
    ("face", "Face"),
    ("corner", "Face Corner"),
    ("instance", "Instance"),
]
DOMAIN = "Which elements: the mesh's points, edges, faces or face corners, or its instances"
PATTERNS = [("exact", "Exact"), ("wildcard", "Wildcard")]
SUMMED = [("float", "Float"), ("vector3", "Vector")]
COMPONENTS = [("mesh", "Mesh"), ("instances", "Instances")]
MESH_COUNTS = ("component", "mesh")


def _row(data_type: str, value: Any) -> np.ndarray:
    """A socket's value as one element's attribute value, of Blender's type for it."""
    if data_type == "colour":
        channels = colour_channels(value) or (0, 0, 0, 255)
        return np.array(channels, np.float32) / 255
    if data_type in ("vector2", "vector3"):
        n = 2 if data_type == "vector2" else 3
        v = list(value) if isinstance(value, list | tuple) else []
        return np.array((v + [0.0] * n)[:n], np.float32)
    kind = {"float": np.float32, "int": np.int32, "bool": np.bool_}[data_type]
    return np.array(value or 0, kind)


def _builtin(name: str, data_type: str, domain: str) -> None:
    """Refuse to store a built-in attribute in another domain or as another type."""
    fixed = named.BUILTIN.get(name)
    if fixed is not None and fixed != (domain, data_type):
        raise Invalid(
            "{name} is stored only as {type} on the {domain} domain",
            name=name,
            type=dict(STORABLE)[fixed[1]],
            domain=dict(DOMAINS)[fixed[0]],
        )


@node(
    "geometry.store_named_attribute",
    label="Store Named Attribute",
    category="Geometry",
    icon="lucide:tag",
    search=("set attribute", "write attribute", "save attribute", "data", "3d"),
)
class StoreNamedAttribute(Node):
    """Value stored by Name on every element of Domain that
    Selection picks, the rest keeping what they had or 0, replacing an attribute of that name,
    on the mesh and every mesh its instances place, or on the geometry's own instances. A
    field gives each element its own value, worked out on Domain. Empty Name changes
    nothing."""

    data_type = Property(options=STORABLE, default="float", name="Data Type")
    geometry = Input("geometry", description=GEOMETRY)
    selection = selection("elements")
    name = Input(str, description="The attribute's name, such as `Colour` or `UVMap`")
    value = Input(
        TypeFrom("data_type"),
        field=True,
        description="What each element is given: a field, or one value for every element",
    )
    domain = Input("enum", options=DOMAINS, default="point", description=DOMAIN)
    out = Output("geometry", id="geometry", name="Geometry")

    async def run(
        self, data_type: str, geometry: Any, selection: Any, name: str, value: Any, domain: str
    ) -> dict:
        one_of("Data Type", data_type, STORABLE)
        one_of("Domain", domain, DOMAINS)
        name = name.strip()
        if not name:
            return {"geometry": geometry}
        _builtin(name, data_type, domain)
        made = await geometry_in(self, geometry)
        if fields.is_field(value) or not applied.whole(selection):
            given = value if fields.is_field(value) else _row(data_type, value)
            args = (name, domain, data_type, given, selection)
            if domain == "instance":
                return {"geometry": await kept(self, applied.stored, made, *args)}
            change = lambda g: applied.stored(g, *args)  # noqa: E731
            return {"geometry": await kept(self, each, made, change)}
        row = _row(data_type, value)
        if domain == "instance":
            return {"geometry": await kept(self, named.stored_on_instances, made, name, row)}
        change = lambda g: named.stored(g, name, domain, row)  # noqa: E731
        return {"geometry": await kept(self, each, made, change)}


@node(
    "geometry.remove_named_attribute",
    label="Remove Named Attribute",
    category="Geometry",
    icon="lucide:eraser",
    search=("delete attribute", "clear attribute", "data", "3d"),
)
class RemoveNamedAttribute(Node):
    """The attribute called Name taken away, from the mesh,
    the instances and everything they place; Wildcard takes away every one that fits Name,
    whose one `*` stands for any text. `position` can't be removed."""

    geometry = Input("geometry", description=GEOMETRY)
    pattern_mode = Input(
        "enum",
        options=PATTERNS,
        default="exact",
        description="Exact: the attribute called Name. Wildcard: each one Name's `*` fits",
    )
    name = Input(str, description="The attribute's name, or with Wildcard a pattern (`UV*`)")
    out = Output("geometry", id="geometry", name="Geometry")

    async def run(self, geometry: Any, pattern_mode: str, name: str) -> dict:
        one_of("Pattern Mode", pattern_mode, PATTERNS)
        wildcard = pattern_mode == "wildcard"
        if wildcard and name.count("*") > 1:
            raise Invalid("A pattern has one * at most, not {count}", count=name.count("*"))
        if name == named.KEPT and "*" not in name:
            raise Invalid("{name} can't be removed: a mesh always has it", name=name)
        match = named.matching(name, wildcard)
        made = await geometry_in(self, geometry)
        if not any(match(k) for g in walk(made) for k in named.names(g) if k != named.KEPT):
            return {"geometry": geometry}
        change = lambda g: named.removed(g, match)  # noqa: E731
        return {"geometry": await kept(self, each, made, change)}


def _statistics(
    made: Geometry, attribute: Any, picked: Any, domain: str, data_type: str
) -> dict[str, Any]:
    c = Context(made, domain)
    width = 3 if data_type == "vector3" else 1
    v = evaluated(attribute, c, data_type).reshape(c.size, width)
    chosen = applied.chosen(picked, c)
    found = named.statistic(v if chosen is None else v[chosen])
    if width == 1:
        return {k: float(x[0]) for k, x in found.items()}
    return {k: [float(x) for x in x3] for k, x3 in found.items()}


@node(
    "geometry.attribute_statistic",
    label="Attribute Statistic",
    category="Geometry",
    icon="lucide:sigma",
    search=("average", "mean", "sum", "minimum", "maximum", "statistics", "data", "3d"),
    version=2,
)
class AttributeStatistic(Node):
    """The mean, median, sum, lowest, highest, range, standard
    deviation and variance of Attribute, a field such as Named Attribute's, over the elements
    of Domain that Selection picks, of the geometry's own mesh or instances, its instances'
    not realized. No elements give 0. A Vector's are each axis's."""

    data_type = Property(options=SUMMED, default="float", name="Data Type")
    geometry = Input("geometry", description=GEOMETRY)
    selection = selection("elements")
    attribute = Input(
        TypeFrom("data_type"),
        field=True,
        hide_value=True,
        description="What's summed up on each element: a field, such as Named Attribute's",
    )
    domain = Input("enum", options=DOMAINS, default="point", description=DOMAIN)
    mean = Output(TypeFrom("data_type"), description="The values' average")
    median = Output(TypeFrom("data_type"), description="The middle value, in order")
    sum = Output(TypeFrom("data_type"), description="The values added up")
    min = Output(TypeFrom("data_type"), description="The lowest value")
    max = Output(TypeFrom("data_type"), description="The highest value")
    range = Output(TypeFrom("data_type"), description="Max less Min")
    standard_deviation = Output(TypeFrom("data_type"), description="How far they spread")
    variance = Output(TypeFrom("data_type"), description="Standard Deviation squared")

    async def run(
        self, data_type: str, geometry: Any, selection: Any, attribute: Any, domain: str
    ) -> dict:
        one_of("Data Type", data_type, SUMMED)
        one_of("Domain", domain, DOMAINS)
        made = await geometry_in(self, geometry)
        zero = [0.0] * 3 if data_type == "vector3" else 0.0
        given = zero if attribute is None else attribute
        mx = fields.TYPES[data_type]
        return await sources.worked(
            self.ctx.ops, _statistics, made, given, selection, domain, mx, cause=self.ctx.cause
        )


@node(
    "geometry.domain_size",
    label="Domain Size",
    category="Geometry",
    icon="lucide:hash",
    search=("count", "how many", "points", "faces", "vertices", "instances", "3d"),
)
class DomainSize(Node):
    """How many points, edges, faces and face corners the geometry's
    own mesh has, or how many instances it has itself, those its instances place not counted.
    Geometry Info counts them all, as realized."""

    component = Property(options=COMPONENTS, default="mesh")
    geometry = Input("geometry", description=GEOMETRY)
    point_count = Output(int, usage_by_menu=MESH_COUNTS)
    edge_count = Output(int, usage_by_menu=MESH_COUNTS)
    face_count = Output(int, usage_by_menu=MESH_COUNTS)
    face_corner_count = Output(int, usage_by_menu=MESH_COUNTS)
    instance_count = Output(int, usage_by_menu=("component", "instances"))

    async def run(self, component: str, geometry: Any) -> dict:
        made = await geometry_in(self, geometry)
        m, n = made.mesh, made.instances
        sizes = [m.size(d) if m is not None else 0 for d in ("point", "edge", "face", "corner")]
        out = dict(zip(("point", "edge", "face", "face_corner"), sizes, strict=True))
        counts = {f"{k}_count": v for k, v in out.items()}
        return {**counts, "instance_count": len(n) if n is not None else 0}
