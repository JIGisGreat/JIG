"""Switch, Index Switch and Menu Switch: one of two values by a boolean, or one of any number by
its place or its name. First Non-Empty: the first of any number that has something in it."""

from copy import deepcopy
from typing import Any

from ... import fields
from ...fields import scalar_ops
from ...node import Input, Items, Node, Output, Property, TypeFrom, node
from ...operations.errors import Invalid
from ...types import BUILTIN_TYPES

# What a switch is of: every type a value can have, models and the image parts too (E102),
# the first ones as Blender lists its own. Not Any, as a switch's sockets are of one type, nor
# Menu, whose options come from what it's linked to.
FIRST = ["float", "int", "bool", "vector2", "vector3", "vector4", "string", "colour", "image"]
SWITCHABLE = [
    (t.id, t.label)
    for t in sorted(
        (t for t in BUILTIN_TYPES if t.id not in ("any", "enum")),
        key=lambda t: FIRST.index(t.id) if t.id in FIRST else len(FIRST),
    )
]


@node("logic.switch", label="Switch", category="Logic", search=("if", "else", "branch"))
class Switch(Node):
    """Pick one of two values by Switch: True's when it's on, False's when it's off. Only the
    route it picks runs (if / else). Type is the kind of value, which the sockets take. Given a
    field, it gives one: each element True's or False's, by Switch's value there, both routes
    run."""

    data_type = Property(options=SWITCHABLE, default="float", name="Type")
    switch = Input(bool, description="Which value: True's when on, False's when off", field=True)
    false = Input(
        TypeFrom("data_type"), lazy=True, description="The value when Switch is off", field=True
    )
    true = Input(
        TypeFrom("data_type"), lazy=True, description="The value when Switch is on", field=True
    )
    output = Output(TypeFrom("data_type"), field="dependent")

    def needs(self, data_type: str, switch: bool, false, true) -> list:
        if fields.is_field(switch):
            return ["false", "true"]
        return ["true" if switch else "false"]

    def run(self, data_type: str, switch: bool, false, true) -> dict:
        if not fields.is_field(switch):
            return {"output": true if switch else false}
        if data_type != "bool" and data_type not in scalar_ops.SWITCHED:
            raise Invalid("A field can switch between numbers, vectors, colours and Booleans")
        return {"output": scalar_ops.switch_field(data_type, switch, false, true)}


# What Index Switch gives for an index it has no item for: its type's default, as Blender's.
DEFAULTS = {t.id: t.default for t in BUILTIN_TYPES}


@node("logic.index_switch", label="Index Switch", category="Logic")
class IndexSwitch(Node):
    """Pick one of any number of values by its place: Index 0 gives
    the first item's, and only its route runs. An index with no item gives the type's default
    (0, empty text…)."""

    data_type = Property(options=SWITCHABLE, default="float", name="Type")
    index = Input(int, description="Which item's value, from 0 for the first")
    items = Items(
        types=TypeFrom("data_type"),
        numbered=True,
        start=2,
        lazy=True,
        description="The values to pick from, numbered from 0",
    )
    output = Output(TypeFrom("data_type"))

    def needs(self, data_type: str, index: int, items: dict[str, Any]) -> list:
        names = list(items)
        return [("items", names[index])] if 0 <= index < len(names) else []

    def run(self, data_type: str, index: int, items: dict[str, Any]) -> dict:
        values = list(items.values())
        if 0 <= index < len(values):
            return {"output": values[index]}
        return {"output": deepcopy(DEFAULTS[data_type])}


@node("logic.menu_switch", label="Menu Switch", category="Logic")
class MenuSwitch(Node):
    """Pick one of any number of values from a menu: each item is an
    option of Menu, named by hand, and only the chosen one's route runs. Link a Group Input to
    Menu and the group has the menu too."""

    data_type = Property(options=SWITCHABLE, default="float", name="Type")
    menu = Input("enum", description="Which item's value")
    items = Items(
        types=TypeFrom("data_type"),
        menu="menu",
        start=("A", "B"),
        lazy=True,
        description="The values to pick from, each an option of Menu",
    )
    output = Output(TypeFrom("data_type"))

    def needs(self, data_type: str, menu: str, items: dict[str, Any]) -> list:
        return [("items", menu)] if menu in items else []

    def run(self, data_type: str, menu: str, items: dict[str, Any]) -> dict:
        if menu in items:
            return {"output": items[menu]}
        return {"output": deepcopy(DEFAULTS[data_type])}


# The types a value can be empty in, of Switch's.
FILLABLE = [t for t in SWITCHABLE if t[0] in ("string", "json", "messages", "tools", "skills")]


def empty(value: Any) -> bool:
    """Nothing in it: no value, text of only spaces, or an empty list or object."""
    if isinstance(value, str):
        return not value.strip()
    return value is None or (isinstance(value, (list, dict)) and not value)


@node(
    "logic.first_non_empty",
    label="First Non-Empty",
    category="Logic",
    search=("fallback", "coalesce", "default"),
)
class FirstNonEmpty(Node):
    """The first item with something in it, in order: text that isn't only spaces, or a list or
    JSON that isn't empty. Each item's route runs only if every item before it gave nothing, so a
    fallback runs only when it's needed. Index says which item gave it, -1 when none did."""

    data_type = Property(options=FILLABLE, default="string", name="Type")
    items = Items(
        types=TypeFrom("data_type"),
        numbered=True,
        start=2,
        lazy=True,
        description="The values to try, in order, from 0",
    )
    output = Output(TypeFrom("data_type"))
    index = Output(int, description="Which item gave it, from 0; -1 when every one was empty")
    needs_again = True

    def needs(self, data_type: str, items: dict[str, Any]) -> list:
        for name, value in items.items():  # one at a time, until one has something in it
            if ("items", name) not in self.pulled:
                return [("items", name)]
            if not empty(value):
                break
        return []

    def run(self, data_type: str, items: dict[str, Any]) -> dict:
        for i, value in enumerate(items.values()):
            if not empty(value):
                return {"output": value, "index": i}
        return {"output": deepcopy(DEFAULTS[data_type]), "index": -1}
