"""Blender's instance nodes (docs/nodes/geometry/making-geometry.md#transforms), in 3D › Instances:
Realize Instances, and Translate, Rotate and Scale Instances, which move only a geometry's own
instances, its mesh left as it is. Each takes Selection and its values as fields, worked out on
the instances (`fields/placed.py`); one that moves none gives the value it was given."""

from typing import Any

from ... import fields
from ...fields import applied, placed
from ...geometry import counts, reference_of, transform
from ...geometry import join as joining
from ...geometry.model import Geometry
from ...node import Input, Node, Output, node
from .common import ROTATION, at_least, at_most, changed, geometry_in, kept, selection, vector
from .read import GEOMETRY

INSTANCES = "Geometry with instances, as Instance on Points or Load Geometry gives it"
LOCAL = "Along each instance's own axes, as it's turned and scaled, rather than the world's"


async def moved(node: Node, value: Any, how: str, picked: Any, *values: Any) -> dict:
    """Translate, Rotate or Scale Instances with a field among its inputs: each its own."""
    made = await geometry_in(node, value)
    return await kept(node, lambda: placed.moved_instances(how, made, picked, *values))


def _fielded(picked: Any, *values: Any) -> bool:
    return fields.any_field(*values) or not applied.whole(picked)


def _realized(made: Geometry, picked: Any, realize_all: Any, depth: Any) -> Geometry:
    if not fields.any_field(realize_all, depth) and applied.whole(picked):
        return joining.realize(made, None if realize_all else int(depth) + 1)
    return joining.realize(made, limits=placed.realize_limits(made, picked, realize_all, depth))


@node(
    "geometry.realize_instances",
    label="Realize Instances",
    category="Geometry",
    icon="lucide:boxes",
    search=("make real", "apply", "flatten", "instances", "3d"),
)
class RealizeInstances(Node):
    """Every instance made real, each mesh it places copied where
    it places it into the geometry's one mesh, its instances' attributes given to its points.
    Without Realize All, only Depth levels of nested instances are made real (0 the top
    level's), and those under them stay instances. Selection, Realize All and Depth are each
    of the geometry's own instances where they're fields."""

    geometry = Input("geometry", description=GEOMETRY)
    selection = selection("instances")
    realize_all = Input(
        bool,
        default=True,
        field=True,
        description="Realize every level of instances: a field, or one for all",
    )
    depth = Input(
        int,
        default=0,
        min=0,
        field=True,
        description="Without Realize All: how many levels under the top one to realize too",
    )
    out = Output("geometry", id="geometry", name="Geometry")

    async def run(self, geometry: Any, selection: Any, realize_all: Any, depth: Any) -> dict:
        if not fields.is_field(depth):
            at_least(0, Depth=depth)
        made = await geometry_in(self, geometry)
        if not made.instances and reference_of(geometry):
            return {"geometry": geometry}
        at_most(counts(made)["points"])
        return {"geometry": await kept(self, _realized, made, selection, realize_all, depth)}


@node(
    "geometry.translate_instances",
    label="Translate Instances",
    category="Geometry",
    icon="lucide:move",
    search=("move", "offset", "instances", "3d"),
)
class TranslateInstances(Node):
    """Each instance Selection picks moved by Translation,
    each its own where it's a field."""

    instances = Input("geometry", description=INSTANCES)
    selection = selection("instances")
    translation = Input(
        "vector3", default=[0.0, 0.0, 0.0], field=True, description="How far each moves"
    )
    local = Input(bool, default=False, field=True, description=LOCAL)
    out = Output("geometry", id="instances", name="Instances")

    async def run(self, instances: Any, selection: Any, translation: Any, local: Any) -> dict:
        if _fielded(selection, translation, local):
            values = (selection, translation, local)
            return {"instances": await moved(self, instances, "translate", *values)}
        args = (vector(translation), local)
        if not args[0].any() and reference_of(instances):
            return {"instances": instances}
        return {"instances": await changed(self, instances, transform.translate_instances, *args)}


@node(
    "geometry.rotate_instances",
    label="Rotate Instances",
    category="Geometry",
    icon="lucide:rotate-3d",
    search=("turn", "spin", "orient", "instances", "3d"),
)
class RotateInstances(Node):
    """Each instance Selection picks turned by Rotation about Pivot
    Point, which is in its own space, about its own axes, when Local; each its own where
    they're fields."""

    instances = Input("geometry", description=INSTANCES)
    selection = selection("instances")
    rotation = Input("vector3", default=[0.0, 0.0, 0.0], field=True, description=ROTATION)
    pivot_point = Input(
        "vector3", default=[0.0, 0.0, 0.0], field=True, description="The point each turns about"
    )
    local = Input(bool, default=True, field=True, description=LOCAL)
    out = Output("geometry", id="instances", name="Instances")

    async def run(
        self, instances: Any, selection: Any, rotation: Any, pivot_point: Any, local: Any
    ) -> dict:
        if _fielded(selection, rotation, pivot_point, local):
            values = (selection, rotation, pivot_point, local)
            return {"instances": await moved(self, instances, "rotate", *values)}
        args = (vector(rotation), vector(pivot_point), local)
        if not args[0].any() and reference_of(instances):
            return {"instances": instances}
        return {"instances": await changed(self, instances, transform.rotate_instances, *args)}


@node(
    "geometry.scale_instances",
    label="Scale Instances",
    category="Geometry",
    icon="lucide:scaling",
    search=("resize", "size", "grow", "shrink", "instances", "3d"),
)
class ScaleInstances(Node):
    """Each instance Selection picks scaled by Scale about Centre,
    which is in its own space, along its own axes, when Local; each its own where they're
    fields."""

    instances = Input("geometry", description=INSTANCES)
    selection = selection("instances")
    scale = Input(
        "vector3", default=[1.0, 1.0, 1.0], field=True, description="Its scale on X, Y and Z"
    )
    centre = Input(
        "vector3", default=[0.0, 0.0, 0.0], field=True, description="The point each scales about"
    )
    local = Input(bool, default=True, field=True, description=LOCAL)
    out = Output("geometry", id="instances", name="Instances")

    async def run(
        self, instances: Any, selection: Any, scale: Any, centre: Any, local: Any
    ) -> dict:
        if _fielded(selection, scale, centre, local):
            values = (selection, scale, centre, local)
            return {"instances": await moved(self, instances, "scale", *values)}
        args = (vector(scale), vector(centre), local)
        if (args[0] == 1).all() and reference_of(instances):
            return {"instances": instances}
        return {"instances": await changed(self, instances, transform.scale_instances, *args)}
