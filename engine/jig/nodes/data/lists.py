"""List nodes (docs/nodes/data.md#lists): an item by its index, and how many there are, of a JSON
list or of a list written as text, JSON, a line per item or Markdown; and lists made from values,
other lists or text."""

import re
from typing import Any

from ...node import Input, Node, Output, node
from ...operations.errors import Invalid, WrongType
from .json_values import parse_json

FORMATS = [("list", "List"), ("json", "JSON"), ("lines", "Lines"), ("markdown", "Markdown")]
TEXT_FORMATS = ["json", "lines", "markdown"]
TEXT_FORMAT_NAMES = [(k, n) for k, n in FORMATS if k in TEXT_FORMATS]

# A Markdown list item's marker: -, * or +, or a number and . or ), then a space or the line's end.
_MARKER = re.compile(r"( *)([-*+]|\d{1,9}[.)])(?:[ \t]+|$)")
_CHECKBOX = re.compile(r"\[[ xX]\][ \t]+")


def markdown_items(text: str) -> list[str]:
    """The items of the Markdown lists in a text, in order. An item's lines indented under it, a
    nested list among them, are part of it, unindented; other lines are left out. A task's
    checkbox is left out too."""
    items: list[list[str]] = []
    top: int | None = None  # the indent of the list's own markers
    col = 0  # where the current item's text starts
    for line in text.expandtabs(4).splitlines():
        m = _MARKER.match(line)
        indent = len(line) - len(line.lstrip(" "))
        if m and (top is None or len(m.group(1)) <= top):
            top = len(m.group(1))
            col = m.end()
            items.append([_CHECKBOX.sub("", line[col:], count=1)])
        elif items and not line.strip():
            items[-1].append("")
        elif items and indent > (top or 0):
            items[-1].append(line[min(indent, col) :])
        else:
            top = None
            if items and items[-1][-1] != "":
                items[-1].append("")
    return ["\n".join(lines).strip("\n") for lines in items]


def as_list(format: str, value: Any, text: str) -> list:
    """A list node's list: List's JSON value, or Text read as Format says."""
    if format == "list":
        if value is None:
            return []
        if not isinstance(value, list):
            raise WrongType("List is {type}, not a list", type=type(value).__name__)
        return value
    if format == "lines":
        return [line for line in text.splitlines() if line.strip()]
    if format == "markdown":
        return markdown_items(text)
    if not text.strip():
        return []
    parsed = parse_json(text)
    if not isinstance(parsed, list):
        raise Invalid("Text is a JSON {type}, not a list", type=type(parsed).__name__)
    return parsed


def _format() -> Input:
    return Input(
        "enum",
        options=FORMATS,
        default="list",
        description="List takes a JSON list. JSON, Lines and Markdown read Text: a JSON list, a "
        "line per item (empty lines left out), or a Markdown list's items",
    )


def _list() -> Input:
    return Input(
        "json",
        id="list",
        default=[],
        hide_value=True,
        description="The list. Unlinked, it has no items",
        usage_by_menu=("format", "list"),
    )


def _text() -> Input:
    return Input(
        str,
        multiline=True,
        description="The list as text, written as Format says",
        usage_by_menu=("format", TEXT_FORMATS),
    )


@node("data.get_list_item", label="Get List Item", category="List", version=2)
class GetListItem(Node):
    """The item at Index in a list: 0 is the first, and -1 the last. Index out is where the item
    is, counted from the start, and Found is off when there's no item there."""

    format = _format()
    value = _list()
    text = _text()
    index = Input(int, default=0, description="0 is the first item, and -1 the last")
    item = Output("any", id="value", name="Value", description="Empty when there's no item")
    position = Output(
        int,
        id="index",
        name="Index",
        description="Where the item is, counted from the start (-1 gives the last's). Index as "
        "given when there's no item",
    )
    found = Output(bool)

    def run(self, format: str, list: Any, text: str, index: int) -> dict:
        items = as_list(format, list, text)
        if not -len(items) <= index < len(items):
            return {"value": None if format == "list" else "", "index": index, "found": False}
        return {"value": items[index], "index": index % len(items), "found": True}


@node("data.list_length", label="List Length", category="List", version=2)
class ListLength(Node):
    """How many items a list has."""

    format = _format()
    value = _list()
    text = _text()
    length = Output(int)

    def run(self, format: str, list: Any, text: str) -> dict:
        return {"length": len(as_list(format, list, text))}


@node("data.make_list", label="Make List", category="List")
class MakeList(Node):
    """A JSON list of the values linked into it, in their links' order."""

    values = Input("any", multi=True, description="The list's items, in their links' order")
    result = Output("json", id="list", name="List")

    def run(self, values: list[Any]) -> dict:
        return {"list": list(values)}


@node("data.join_lists", label="Join Lists", category="List")
class JoinLists(Node):
    """JSON lists joined into one, in their links' order."""

    lists = Input("json", multi=True, description="The lists to join, in their links' order")
    result = Output("json", id="list", name="List")

    def run(self, lists: list[Any]) -> dict:
        joined: list = []
        for n, items in enumerate(lists):
            if items is None:
                continue
            if not isinstance(items, list):
                raise WrongType(
                    "List {n} is {type}, not a list", n=n + 1, type=type(items).__name__
                )
            joined.extend(items)
        return {"list": joined}


@node("data.parse_list", label="Parse List", category="List", version=2)
class ParseList(Node):
    """A list written as text, as a JSON list for the nodes that take one."""

    format = Input(
        "enum",
        options=TEXT_FORMAT_NAMES,
        default="lines",
        description="How Text is written: a JSON list, a line per item (empty lines left out), "
        "or a Markdown list",
    )
    text = Input(str, multiline=True, description="The list as text, written as Format says")
    result = Output("json", id="list", name="List")

    def run(self, format: str, text: str) -> dict:
        return {"list": as_list(format, None, text)}
