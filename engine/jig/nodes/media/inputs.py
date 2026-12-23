"""What the Media nodes share."""

from typing import Any

from ... import media
from ...node import Input
from ...operations.errors import Invalid
from ..common import RELATIVE

MEDIA = (
    "The Media the step before gave (Load Media's, Speed's…), passed on as it came: its "
    "media:<id> reference, or its source and steps; a file's path instead starts over from the "
    "file, without those steps. "
    f'{RELATIVE}. A list, such as ["a.mp4", "a.mp4"], is joined end to end'
)


def media_input() -> Input:
    return Input("media", name="Media", description=MEDIA)


def recipe(node: Any, value: Any) -> dict:
    """A Media input's value as a recipe, an error in words when it can't be one."""
    try:
        return media.recipe(value, node.ctx.path(""))
    except media.Invalid as e:
        raise Invalid(str(e)) from e


def step(node: Any, value: Any, change: dict) -> dict:
    """A Media input's recipe with a step added, checked."""
    try:
        return media.with_step(recipe(node, value), change)
    except media.Invalid as e:
        raise Invalid(str(e)) from e
