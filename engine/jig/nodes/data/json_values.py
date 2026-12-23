"""JSON nodes: for structured data, such as a model's JSON output, and for building and reading
objects (docs/nodes/data.md#objects)."""

import json
from typing import Any

from ...node import Input, Items, Node, Output, Property, TypeFrom, node
from ...operations.errors import Invalid, WrongType

PATH = "Keys and list positions separated by dots: items.0.name"

# The types Set JSON Value sets, as Blender's Store Named Attribute has a Data Type.
SETTABLE = [
    ("string", "String"),
    ("float", "Float"),
    ("int", "Integer"),
    ("bool", "Boolean"),
    ("json", "JSON"),
]


def parse_json(string: str) -> Any:
    """JSON text as a value, unwrapped first from a Markdown code fence, as models often reply."""
    text = string.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
        text = text.rsplit("```", 1)[0]
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        raise Invalid(
            "not valid JSON: {msg} at line {lineno} column {colno}",
            msg=e.msg,
            lineno=e.lineno,
            colno=e.colno,
        ) from e


def path_parts(path: str) -> list[str]:
    """A path's keys and list positions, empty parts left out."""
    return [p for p in path.split(".") if p]


def _position(items: list, part: str) -> int | None:
    """A path part as a position in a list, back from the end when negative, or None when it isn't
    one or there's no item there."""
    if not part.lstrip("-").isdigit():
        return None
    i = int(part)
    return i % len(items) if -len(items) <= i < len(items) else None


def _step(current: Any, part: str) -> tuple[bool, Any]:
    """The value under one path part, and whether there is one."""
    if isinstance(current, dict) and part in current:
        return True, current[part]
    if isinstance(current, list) and (i := _position(current, part)) is not None:
        return True, current[i]
    return False, None


def _copy(container: Any) -> Any:
    """A shallow copy of an object or list, so a change leaves the value it came from as it was."""
    return dict(container) if isinstance(container, dict) else list(container)


def set_path(value: Any, path: list[str], new: Any) -> Any:
    """A copy of value with new at path. A missing key is added, objects made for the parts after
    it; a list takes a position it has, or the one past its last to add an item. Only the objects
    and lists along the path are copied."""
    if not path:
        return new
    root = _copy(value) if isinstance(value, (dict, list)) else {}
    current = root
    for n, part in enumerate(path):
        last = n == len(path) - 1
        if isinstance(current, dict):
            key: Any = part
            child = current.get(part)
        elif part.lstrip("-").isdigit() and int(part) == len(current):
            current.append(None)
            key, child = len(current) - 1, None
        elif (i := _position(current, part)) is not None:
            key, child = i, current[i]
        else:
            where = ".".join(path[:n]) or "the value"
            raise Invalid(
                "{where} is a list of {n}, with no position {part}",
                where=where,
                n=len(current),
                part=part,
            )
        if last:
            current[key] = new
        else:
            current[key] = _copy(child) if isinstance(child, (dict, list)) else {}
            current = current[key]
    return root


def remove_path(value: Any, path: list[str]) -> tuple[Any, bool]:
    """A copy of value without what's at path, and whether there was something there."""
    if not path:
        return None, value is not None
    parents = [value]
    for part in path[:-1]:
        found, child = _step(parents[-1], part)
        if not found:
            return value, False
        parents.append(child)
    current = parents[-1]
    found, _ = _step(current, path[-1])
    if not found:
        return value, False
    current = _copy(current)
    if isinstance(current, dict):
        del current[path[-1]]
    else:
        del current[_position(current, path[-1])]
    for parent, part in zip(reversed(parents[:-1]), reversed(path[:-1]), strict=True):
        parent = _copy(parent)
        parent[part if isinstance(parent, dict) else _position(parent, part)] = current
        current = parent
    return current, True


def merge(base: dict, other: dict, deep: bool) -> dict:
    """other's fields over base's; with deep, an object over an object is merged too."""
    result = dict(base)
    for key, value in other.items():
        if deep and isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = merge(result[key], value, deep)
        else:
            result[key] = value
    return result


@node("data.parse_json", label="Parse JSON", category="JSON")
class ParseJSON(Node):
    """Parse JSON text. Text wrapped in a Markdown code fence (as models often reply) is
    unwrapped first."""

    string = Input(str, multiline=True, default="{}", description="JSON text")
    value = Output("json")

    def run(self, string: str) -> dict:
        return {"value": parse_json(string)}


@node("data.json_to_string", label="JSON to String", category="JSON")
class JSONToString(Node):
    """A JSON value as JSON text, indented or on one line."""

    value = Input("json", hide_value=True, description="The value to write as JSON")
    indent = Input(int, default=2, min=0, soft_max=8, description="0 writes one line")
    string = Output(str)

    def run(self, value: Any, indent: int) -> dict:
        return {"string": json.dumps(value, indent=indent or None, ensure_ascii=False)}


@node("data.get_json_value", label="Get JSON Value", category="JSON")
class GetJSONValue(Node):
    """Read a value by path: keys and list positions separated by dots (`items.0.name`)."""

    value = Input("json", hide_value=True, description="The JSON to read from")
    path = Input(
        str,
        description=f"{PATH}. Empty gives the whole value",
    )
    result = Output("any", id="value", name="Value")
    found = Output(bool)

    def run(self, value: Any, path: str) -> dict:
        current = value
        for part in path_parts(path):
            found, current = _step(current, part)
            if not found:
                return {"value": None, "found": False}
        return {"value": current, "found": True}


@node("data.set_json_value", label="Set JSON Value", category="JSON")
class SetJSONValue(Node):
    """A copy of a JSON value with a value set by path. A missing key is added, with objects made
    for the rest of the path; a list position past the last adds an item."""

    data_type = Property(options=SETTABLE, default="string", name="Type")
    value = Input(
        "json", default={}, hide_value=True, description="The JSON to set in. Unlinked, an object"
    )
    path = Input(str, description=f"{PATH}. Empty replaces the whole value")
    new = Input(
        TypeFrom("data_type"), id="new_value", name="New Value", description="The value to set"
    )
    result = Output("json", id="value", name="Value")

    def run(self, data_type: str, value: Any, path: str, new_value: Any) -> dict:
        return {"value": set_path(value, path_parts(path), new_value)}


@node("data.remove_json_value", label="Remove JSON Value", category="JSON")
class RemoveJSONValue(Node):
    """A copy of a JSON value without the key or list item at a path. Found is off when there was
    nothing there, and the value is then as it was."""

    value = Input("json", hide_value=True, description="The JSON to remove from")
    path = Input(str, description=f"{PATH}. Empty removes the whole value")
    result = Output("json", id="value", name="Value")
    found = Output(bool)

    def run(self, value: Any, path: str) -> dict:
        result, found = remove_path(value, path_parts(path))
        return {"value": result, "found": found}


@node("data.separate_object", label="Separate Object", category="JSON")
class SeparateObject(Node):
    """An object's keys and its values, as two lists in the same order."""

    value = Input(
        "json",
        id="object",
        name="Object",
        default={},
        hide_value=True,
        description="The object. Unlinked, it has no keys",
    )
    keys = Output("json", description="Its keys, a list of text")
    values = Output("json", description="Its values, in the keys' order")

    def run(self, object: Any) -> dict:
        if object is None:
            object = {}
        if not isinstance(object, dict):
            raise WrongType("Object is {type}, not an object", type=type(object).__name__)
        return {"keys": list(object), "values": list(object.values())}


@node("data.merge_objects", label="Merge Objects", category="JSON")
class MergeObjects(Node):
    """Objects joined into one, in their links' order: a later object's fields replace an earlier
    one's of the same key."""

    objects = Input("json", multi=True, description="The objects to merge, in their links' order")
    deep = Input(
        bool,
        description="Merge objects inside objects too, rather than the later replacing the earlier",
    )
    result = Output("json", id="object", name="Object")

    def run(self, objects: list[Any], deep: bool) -> dict:
        result: dict = {}
        for n, obj in enumerate(objects):
            if obj is None:
                continue
            if not isinstance(obj, dict):
                raise WrongType(
                    "Object {n} is {type}, not an object", n=n + 1, type=type(obj).__name__
                )
            result = merge(result, obj, deep)
        return {"object": result}


@node("data.make_object", label="Make Object", category="JSON")
class MakeObject(Node):
    """A JSON object with a field for each input, named as the input: `{"text": …, "score": …}`.
    Add inputs in the N panel's Node tab, or by linking onto the empty socket."""

    items = Items(
        types=["string", "float", "int", "bool", "json", "any"],
        name="Fields",
        item_name="Field",
    )
    value = Output("json")

    def run(self, items: dict[str, Any]) -> dict:
        return {"value": dict(items)}
