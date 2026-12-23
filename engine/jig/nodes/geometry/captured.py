"""Blender's Capture Attribute, in 3D › Attribute, and Evaluate on Domain,
Evaluate at Index and Accumulate Field, in Logic › Field
(docs/graph/fields.md#capture-attribute-and-evaluate-on-domain, #sampling): a field worked out
once, on one domain, and kept on the geometry as an anonymous attribute that its output reads
(`fields/captured.py`); and fields worked out on other elements than the one they're read on,
as a field's description (`fields/elsewhere.py`)."""

from typing import Any

from ... import fields
from ...fields import applied, captured
from ...geometry.points import each
from ...node import Input, Node, Output, Property, TypeFrom, node
from .attributes import DOMAIN, DOMAINS, STORABLE, _row
from .common import geometry_in, kept, one_of
from .field_inputs import READ
from .read import GEOMETRY
from .sample import valued


@node(
    "geometry.capture_attribute",
    label="Capture Attribute",
    category="Geometry",
    icon="lucide:camera",
    search=("store", "remember", "keep", "freeze", "field", "attribute", "3d"),
)
class CaptureAttribute(Node):
    """Value worked out on each element of Domain of the geometry
    as it is here, and kept with it, so Attribute gives what it was after the geometry has
    changed (moved, made points, instanced) as a field. It's kept on the mesh and every mesh
    its instances place, or on the geometry's own instances; nothing is kept when Attribute
    isn't linked."""

    data_type = Property(options=STORABLE, default="float", name="Data Type")
    geometry = Input("geometry", description=GEOMETRY)
    value = Input(
        TypeFrom("data_type"),
        field=True,
        description="What each element keeps: a field, such as Position, or one value",
    )
    domain = Input("enum", options=DOMAINS, default="point", description=DOMAIN)
    out = Output("geometry", id="geometry", name="Geometry")
    attribute = Output(
        TypeFrom("data_type"),
        field="source",
        on_demand=True,
        description="What each element kept, a field read on the geometry it's given",
    )

    async def run(self, data_type: str, geometry: Any, value: Any, domain: str) -> dict:
        one_of("Data Type", data_type, STORABLE)
        one_of("Domain", domain, DOMAINS)
        if not self.ctx.output_required("attribute"):
            return {"geometry": geometry}
        name = captured.name_for(self.ctx.node, "attribute")
        made = await geometry_in(self, geometry)
        given = value if fields.is_field(value) else _row(data_type, value)
        args = (name, domain, data_type, given)
        if domain == "instance":
            out = await kept(self, applied.stored, made, *args)
        else:
            out = await kept(self, each, made, lambda g: applied.stored(g, *args))
        return {"geometry": out, "attribute": captured.reading(name, READ[data_type])}


@node(
    "geometry.evaluate_on_domain",
    label="Evaluate on Domain",
    category="Geometry",
    icon="lucide:shuffle",
    search=("domain", "interpolate", "adapt", "field", "face", "point", "3d"),
)
class EvaluateOnDomain(Node):
    """Value worked out on each element of Domain, then moved to
    the elements of the domain the node it reaches works on, as an attribute is: a face's
    area read on its points, say, each point the mean of its faces'. Between a mesh's domains
    and instances it's 0. One value stays one value."""

    data_type = Property(options=STORABLE, default="float", name="Data Type")
    value = Input(
        TypeFrom("data_type"),
        field=True,
        description="What's worked out on Domain: a field, such as Position",
    )
    domain = Input(
        "enum", options=DOMAINS, default="point", description="Which elements it's worked out on"
    )
    out = Output(
        TypeFrom("data_type"),
        id="value",
        name="Value",
        field="dependent",
        description="It, moved to the elements it's read on",
    )

    def run(self, data_type: str, value: Any, domain: str) -> dict:
        one_of("Data Type", data_type, STORABLE)
        one_of("Domain", domain, DOMAINS)
        if not fields.is_field(value):
            return {"value": value}
        kind = READ[data_type]
        return {"value": fields.made(f"JIG_evaluate_on_domain_{kind}", in_=value, domain=domain)}


@node(
    "geometry.evaluate_at_index",
    label="Evaluate at Index",
    category="Geometry",
    icon="lucide:list-ordered",
    search=("index", "neighbour", "lookup", "offset", "another", "field", "3d"),
)
class EvaluateAtIndex(Node):
    """Value worked out on each element of Domain, and each
    element the node it reaches works on given the one at its Index, a field: Index plus 1
    reads the next element's. 0 where there's no such element."""

    data_type = Property(options=STORABLE, default="float", name="Data Type")
    value = Input(
        TypeFrom("data_type"), field=True, description="What's read: a field, such as Position"
    )
    index = Input(int, default=0, field=True, description="Which element's, a field or one")
    domain = Input("enum", options=DOMAINS, default="point", description="Which elements")
    out = Output(
        TypeFrom("data_type"),
        id="value",
        name="Value",
        field="source",
        description="Value at Index",
    )

    def run(self, data_type: str, value: Any, index: Any, domain: str) -> dict:
        one_of("Data Type", data_type, STORABLE)
        one_of("Domain", domain, DOMAINS)
        kind = READ[data_type]
        given = valued(value, data_type)
        made = fields.made(f"JIG_evaluate_at_index_{kind}", in_=given, index=index, domain=domain)
        return {"value": made}


ACCUMULATED = [("float", "Float"), ("int", "Integer"), ("vector3", "Vector")]


@node(
    "geometry.accumulate_field",
    label="Accumulate Field",
    category="Geometry",
    icon="lucide:sigma",
    search=("sum", "running", "total", "cumulative", "prefix", "count", "field", "3d"),
)
class AccumulateField(Node):
    """Value added up over the elements of Domain in order, fields:
    each element's running total with it (Leading) and without it (Trailing), and the whole
    (Total). With Group ID, each group's own."""

    data_type = Property(options=ACCUMULATED, default="float", name="Data Type")
    value = Input(
        TypeFrom("data_type"), default=1.0, field=True, description="What's added up: a field"
    )
    group_id = Input(
        int,
        default=0,
        hide_value=True,
        field=True,
        description="Which group each element's in, each group added up on its own",
    )
    domain = Input("enum", options=DOMAINS, default="point", description="Which elements")
    leading = Output(
        TypeFrom("data_type"), field="source", description="The total up to and with each"
    )
    trailing = Output(TypeFrom("data_type"), field="source", description="The total before each")
    total = Output(TypeFrom("data_type"), field="source", description="Its group's total")

    def run(self, data_type: str, value: Any, group_id: Any, domain: str) -> dict:
        one_of("Data Type", data_type, ACCUMULATED)
        one_of("Domain", domain, DOMAINS)
        nodedef = f"JIG_accumulate_{READ[data_type]}"
        given = valued(value, data_type)
        made = {"in_": given, "group_id": group_id, "domain": domain}
        return {k: fields.made(nodedef, k, **made) for k in ("leading", "trailing", "total")}
