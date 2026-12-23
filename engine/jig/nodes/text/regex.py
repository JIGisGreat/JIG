"""Regular expressions (docs/nodes/data.md#regular-expressions)."""

import json
import re
from typing import Any

from ...node import Input, Node, Output, Property, TypeFrom, node
from ...operations.errors import Invalid, WrongType

REGEX = "A regular expression (Python's syntax). It matches anywhere unless it uses ^ and $"


def compile_pattern(pattern: str, ignore_case: bool, socket: str = "Pattern") -> re.Pattern:
    try:
        return re.compile(pattern, re.IGNORECASE if ignore_case else 0)
    except re.error as e:
        raise Invalid(
            "{socket} isn't a valid regular expression: {error}", socket=socket, error=e
        ) from e


def _text(v: Any) -> str:
    if isinstance(v, str):
        return v
    return json.dumps(v, ensure_ascii=False)


def _groups(m: re.Match) -> Any:
    """A match's groups: by name when the pattern names them, else in order."""
    return m.groupdict() if m.re.groupindex else list(m.groups())


@node("text.match_regex", label="Match Regex", category="Text")
class MatchRegex(Node):
    """Find a regular expression in a string: the first match and its groups, and every
    match. With Multiline, ^ and $ match at each line."""

    string = Input(str, multiline=True, description="The string to search")
    pattern = Input(str, description=REGEX)
    ignore_case = Input(bool, description="Match upper and lower case alike")
    multiline = Input(bool, description="^ and $ match at the start and end of each line")
    found = Output(bool)
    match = Output(str, description="The first match. Empty if there's none")
    groups = Output(
        "json",
        description="The first match's groups: a list, or by name when the pattern names them "
        "with (?P<name>…)",
    )
    matches = Output("json", description="Every match, in order")
    count = Output(int)

    def run(self, string: str, pattern: str, ignore_case: bool, multiline: bool) -> dict:
        if not pattern:
            return {"found": False, "match": "", "groups": [], "matches": [], "count": 0}
        flags = f"(?m){pattern}" if multiline else pattern
        rx = compile_pattern(flags, ignore_case)
        found = list(rx.finditer(string))
        first = found[0] if found else None
        return {
            "found": first is not None,
            "match": first.group(0) if first else "",
            "groups": _groups(first) if first else [],
            "matches": [m.group(0) for m in found],
            "count": len(found),
        }


FILTER_TYPES = [("string", "String"), ("json", "List")]


@node("text.filter_regex", label="Filter by Regex", category="Text")
class FilterRegex(Node):
    """Keep what matches a regular expression: the lines of a string, or the items of a list
    (such as Load Folder's Contents). Invert keeps what doesn't match."""

    data_type = Property(options=FILTER_TYPES, name="Type")
    value = Input(
        TypeFrom("data_type"),
        multiline=True,
        name="Input",
        description="The lines (as a string) or the list to filter",
    )
    pattern = Input(str, description=REGEX)
    ignore_case = Input(bool, description="Match upper and lower case alike")
    invert = Input(bool, description="Keep what doesn't match instead")
    result = Output(TypeFrom("data_type"), id="value", name="Result")
    count = Output(int, description="How many lines or items were kept")

    def run(
        self, data_type: str, value: Any, pattern: str, ignore_case: bool, invert: bool
    ) -> dict:
        rx = compile_pattern(pattern, ignore_case)
        if data_type == "string":
            lines = (value or "").splitlines()
            kept = [line for line in lines if bool(rx.search(line)) != invert]
            return {"value": "\n".join(kept), "count": len(kept)}
        if value is None:
            value = []
        if not isinstance(value, list):
            raise WrongType("Input is {type}, not a list", type=type(value).__name__)
        kept = [v for v in value if bool(rx.search(_text(v))) != invert]
        return {"value": kept, "count": len(kept)}
