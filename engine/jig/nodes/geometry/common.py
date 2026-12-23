"""What more than one of the geometry pack's modules needs: checks of a node's values as
Blender's nodes make them, its geometry in and kept, and the inputs and outputs many nodes share.
It holds no nodes, so it isn't in the pack's `MODULES`."""

from collections.abc import Callable
from typing import Any

import numpy as np

from ... import stopping
from ...fields import sources
from ...geometry.model import Geometry
from ...node import Input, Node, Output
from ...operations.errors import Invalid

# Most points a node makes: past this, a value linked in is surely a mistake.
MOST_POINTS = 16_777_216
ROTATION = "Its turn about X, then Y, then Z, in degrees (Euler XYZ)"


def at_least(least: float, **values: float) -> None:
    """Refuse a value under `least`, by its socket's name, as Blender's node refuses one."""
    for name, value in values.items():
        if value < least:
            raise Invalid("{socket} is at least {least}", socket=name, least=least)


def at_most(points: int) -> None:
    if points > MOST_POINTS:
        raise Invalid(
            "That's {points} points, more than {most}: make it smaller",
            points=points,
            most=MOST_POINTS,
        )


def one_of(name: str, value: str, options: list[tuple[str, str]]) -> None:
    """Refuse a menu's value that isn't one of its options."""
    if value not in dict(options):
        raise Invalid(
            "{socket} is one of {list}, not {value}",
            socket=name,
            list=", ".join(dict(options)),
            value=repr(value),
        )


def vector(value: Any) -> np.ndarray:
    """A vector socket's value as three floats."""
    return np.array(value, float).reshape(3)


def field_output(type_: Any, description: str) -> Output:
    """A field output that reads what the node keeps on the geometry, kept only when used."""
    return Output(type_, field="source", on_demand=True, description=description)


def selection(what: str) -> Input:
    """Blender's Selection: a field of which elements a node changes, every one unlinked."""
    return Input(
        bool,
        default=True,
        hide_value=True,
        field=True,
        description=f"Which {what} it changes: a field, or every one when nothing's linked",
    )


async def geometry_in(node: Node, value: Any) -> Geometry:
    """The geometry an input was given."""
    return await node.ctx.ops.geometry_of(value, node.ctx.cause)


async def kept(node: Node, make: Callable[..., Geometry], *args: Any) -> dict[str, Any]:
    """The geometry `make` makes, kept in the cache by its thread unless stopped: its value."""

    def made_and_kept() -> dict[str, Any]:
        return node.ctx.ops.keep_geometry(stopping.checked(make(*args)))

    return await sources.worked(node.ctx.ops, made_and_kept, cause=node.ctx.cause)


async def changed(node: Node, value: Any, change, *args: Any) -> dict[str, Any]:
    """The geometry `change` makes of an input's, kept in the cache: its value."""
    made = await geometry_in(node, value)
    return await kept(node, change, made, *args)
