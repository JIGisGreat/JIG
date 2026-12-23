"""Values to strings and back."""

import re

from ...node import Input, Node, Output, Property, TypeFrom, node


@node("text.value_to_string", label="Value to String", category="Convert")
class ValueToString(Node):
    """A number as a string, with the given number of decimal places."""

    value = Input(float, description="The number")
    decimals = Input(
        int, default=0, min=0, soft_max=10, description="How many digits after the decimal point"
    )
    string = Output(str)

    def run(self, value: float, decimals: int) -> dict:
        return {"string": f"{value:.{max(decimals, 0)}f}"}


@node("text.string_to_value", label="String to Value", category="Convert")
class StringToValue(Node):
    """Parse a number from the start of a string. Length is how many
    characters were used; 0 means no number was found."""

    data_type = Property(options=[("float", "Float"), ("int", "Integer")], name="Type")
    string = Input(str, description="The string to read a number from")
    value = Output(TypeFrom("data_type"))
    length = Output(int)

    def run(self, data_type: str, string: str) -> dict:
        pattern = _INT if data_type == "int" else _FLOAT
        m = pattern.match(string)
        if not m:
            return {"value": 0 if data_type == "int" else 0.0, "length": 0}
        number = m.group(1)
        return {"value": int(number) if data_type == "int" else float(number), "length": m.end()}


_INT = re.compile(r"\s*([+-]?\d+)")
_FLOAT = re.compile(r"\s*([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)")
