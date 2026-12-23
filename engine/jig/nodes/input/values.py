"""Constant-value nodes. Each value is itself a linkable input
(docs/PHILOSOPHY.md#graph-principles, principle 1)."""

from ...node import Input, Node, Output, Property, TypeFrom, node
from ..common import DIMENSIONS


@node("input.value", label="Value", category="Input")
class Value(Node):
    """A number, to link into any number input."""

    value = Input(float, description="The number it outputs")
    out = Output(float, id="value", name="Value")

    def run(self, value: float) -> dict:
        return {"value": value}


@node("input.integer", label="Integer", category="Input")
class Integer(Node):
    """A whole number, to link into any integer input."""

    integer = Input(int, description="The whole number it outputs")
    out = Output(int, id="integer", name="Integer")

    def run(self, integer: int) -> dict:
        return {"integer": integer}


@node("input.boolean", label="Boolean", category="Input")
class Boolean(Node):
    """True or false, to link into any boolean input."""

    boolean = Input(bool, description="The value it outputs")
    out = Output(bool, id="boolean", name="Boolean")

    def run(self, boolean: bool) -> dict:
        return {"boolean": boolean}


@node("input.string", label="String", category="Input")
class String(Node):
    """A string, to link into any text input."""

    string = Input(str, multiline=True, description="The string it outputs")
    out = Output(str, id="string", name="String")

    def run(self, string: str) -> dict:
        return {"string": string}


@node("input.colour", label="Colour", category="Input")
class Colour(Node):
    """A colour, to link into any colour input."""

    colour = Input("colour", description="The colour it outputs")
    out = Output("colour", id="colour", name="Colour")

    def run(self, colour: str) -> dict:
        return {"colour": colour}


@node("input.vector", label="Vector", category="Input")
class Vector(Node):
    """A vector of 2, 3 or 4 numbers (x, y, z, w), to link into any vector input."""

    dimensions = Property(options=DIMENSIONS, default="vector3")
    vector = Input(
        TypeFrom("dimensions"), description="The vector it outputs, its numbers in order"
    )
    out = Output(TypeFrom("dimensions"), id="vector", name="Vector")

    def run(self, dimensions: str, vector: list[float]) -> dict:
        return {"vector": vector}
