"""Comparing values, and Boolean Math, on fields too (docs/graph/fields.md#nodes-that-take-a-
field)."""

from ... import fields
from ...fields import scalar_ops
from ...node import Input, Node, Output, Property, node
from ...operations.errors import Invalid

# What Compare compares, as Blender's Data Type, and the operations each offers: text only Equal
# and Not Equal, as Blender's String does.
DATA_TYPES = [("float", "Float"), ("string", "String")]
TEXT_OPERATIONS = ["equal", "not_equal"]


@node("logic.compare", label="Compare", category="Logic")
class Compare(Node):
    """Compare two numbers, or two texts: true when A is less than, greater than, equal to… B.
    Texts are only Equal or Not Equal, letter for letter, capitals and spaces counting. Comparing
    numbers fails on text that isn't a number."""

    data_type = Property(options=DATA_TYPES, default="float", name="Data Type")
    operation = Input(
        "enum",
        options=[
            ("less", "Less Than"),
            ("less_equal", "Less Than or Equal"),
            ("greater", "Greater Than"),
            ("greater_equal", "Greater Than or Equal"),
            ("equal", "Equal"),
            ("not_equal", "Not Equal"),
        ],
        default="greater",
        options_by_menu=("data_type", {"string": TEXT_OPERATIONS}),
        description="How to compare A with B",
    )
    a = Input(
        float, description="The first number", field=True, usage_by_menu=("data_type", "float")
    )
    b = Input(
        float, description="The second number", field=True, usage_by_menu=("data_type", "float")
    )
    # Sockets of their own, as Blender's Compare has a pair for each type, so switching keeps
    # each type's values and links (`A_STR` and `B_STR` there).
    a_string = Input(
        str, name="A", description="The first text", usage_by_menu=("data_type", "string")
    )
    b_string = Input(
        str, name="B", description="The second text", usage_by_menu=("data_type", "string")
    )
    result = Output(bool, field="dependent")

    def run(
        self,
        operation: str,
        a: float = 0.0,
        b: float = 0.0,
        a_string: str = "",
        b_string: str = "",
        data_type: str = "float",
    ) -> dict:
        if data_type == "string":
            # An operation text doesn't offer is its first, Equal, as Blender sets Equal when
            # String is picked.
            same = a_string == b_string
            return {"result": not same if operation == "not_equal" else same}
        if fields.any_field(a, b):
            return {"result": scalar_ops.COMPARE[operation](a, b)}
        # Text that isn't a number reaches here as it was (`coercion.coerce`): two of it would
        # compare as text, which Float doesn't, and the wiring's twin gives nothing for.
        for name, value in (("A", a), ("B", b)):
            if isinstance(value, bool) or not isinstance(value, int | float):
                raise Invalid(
                    "Compare's {name} isn't a number: {value}", name=name, value=repr(value)
                )
        ops = {
            "less": a < b,
            "less_equal": a <= b,
            "greater": a > b,
            "greater_equal": a >= b,
            "equal": a == b,
            "not_equal": a != b,
        }
        return {"result": ops[operation]}


@node("logic.boolean_math", label="Boolean Math", category="Logic")
class BooleanMath(Node):
    """And, Or, Not or Xor of two booleans. Not uses only the first."""

    operation = Input(
        "enum",
        options=[("and", "And"), ("or", "Or"), ("not", "Not"), ("xor", "Xor")],
        description="Which operation",
    )
    a = Input(bool, name="Boolean", description="The first boolean", field=True)
    b = Input(bool, name="Boolean", description="The second boolean. Not ignores it", field=True)
    result = Output(bool, name="Boolean", field="dependent")

    def run(self, operation: str, a: bool, b: bool) -> dict:
        if fields.any_field(a, b):
            return {"result": scalar_ops.BOOLEAN[operation](a, b)}
        ops = {"and": a and b, "or": a or b, "not": not a, "xor": a != b}
        return {"result": ops[operation]}
