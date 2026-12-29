"""Building, changing and measuring strings."""

import re
from typing import Any

from ... import files
from ...node import Input, Items, Node, Output, node
from ...operations.errors import Invalid
from ...prompts import format_text, placeholders
from .regex import compile_pattern


@node("text.format", label="Format String", category="Text")
class FormatString(Node):
    """Text with values filled in: each `{name}` in Format is an
    input of that name, made as it's typed, and is replaced by its value. A name is letters,
    digits and _, not starting with a digit (`{first_name}`); no spaces or other characters.
    After a colon, Python's format spec (`{price:.2f}` for two decimals, `{n:03}` for three
    digits; a width or precision 1000 at most); square brackets read into a JSON input
    (`{user[name]}`, `{rows[0]}`), and a list, object, true, false or null is written as JSON.
    Write `{{` and `}}` for a brace itself. With Format linked, add the inputs by hand in the N
    panel."""

    format = Input(
        str,
        multiline=True,
        default="Hello {name}!",
        description="The text, with {name} where each input goes: letters, digits and _ in a name; "
        "{{ and }} for a brace",
    )
    items = Items(
        types=["string", "float", "int", "bool", "json", "any"],
        name="Inputs",
        item_name="Value",
        follows="format",
    )
    string = Output(str)

    def run(self, format: str, items: dict[str, Any]) -> dict:
        # Read as prompts are, so {} or {0} says what's wrong rather than failing inside Python.
        for key in placeholders(format):
            if key not in items:
                raise Invalid(
                    "no input named {key}. Add it in the N panel's Node tab", key=repr(key)
                )
        return {"string": format_text(format, items)}


@node("text.join", label="Join Strings", category="Text", version=2)
class JoinStrings(Node):
    """Join any number of strings, in their links' order, with the delimiter between them. A
    list linked in gives its items in its place."""

    strings = Input(
        str,
        multi=True,
        description="The strings to join, in their links' order. A list gives each of its items",
    )
    delimiter = Input(
        str, description="What goes between each string and the next. Empty joins them as they are"
    )
    string = Output(str)

    def run(self, strings: list[str], delimiter: str) -> dict:
        return {"string": delimiter.join(strings)}


# Characters that are hard to type in a field, by option value.
SPECIAL_CHARACTERS = {
    "newline": "\n",
    "tab": "\t",
    "space": " ",
    "crlf": "\r\n",
    "comma": ", ",
    "pipe": " | ",
    "none": "",
}


@node(
    "text.special_character",
    label="Special Character",
    category="Text",
    icon="lucide:pilcrow",
)
class SpecialCharacter(Node):
    """A character that's hard to type in a field: a new line, a tab, a space…, repeated Count
    times. Link it into Join Strings' Delimiter to put each string on its own line."""

    character = Input(
        "enum",
        default="newline",
        options=[
            ("newline", "New Line"),
            ("tab", "Tab"),
            ("space", "Space"),
            ("crlf", "Windows New Line (CR LF)"),
            ("comma", "Comma and Space"),
            ("pipe", "Pipe ( | )"),
            ("none", "Nothing"),
        ],
        description="Which character",
    )
    count = Input(int, default=1, min=0, soft_max=10, description="How many times to repeat it")
    string = Output(str)

    def run(self, character: str, count: int) -> dict:
        return {"string": SPECIAL_CHARACTERS[character] * max(0, count)}


@node("text.replace", label="Replace String", category="Text")
class ReplaceString(Node):
    """Replace every occurrence of Find. With Regex, Find is a regular expression and Replace
    can refer to its groups: \\1, \\g<name>."""

    string = Input(str, multiline=True, description="The string to change")
    find = Input(str, description="What to replace. Empty changes nothing")
    replace = Input(str, description="What to put in its place. Empty removes it")
    regex = Input(bool, description="Find is a regular expression")
    ignore_case = Input(bool, description="Match upper and lower case alike")
    out = Output(str, id="string", name="String")

    def run(self, string: str, find: str, replace: str, regex: bool, ignore_case: bool) -> dict:
        if not find:
            return {"string": string}
        if not regex and not ignore_case:
            return {"string": string.replace(find, replace)}
        pattern = compile_pattern(find if regex else re.escape(find), ignore_case, "Find")
        try:
            return {"string": pattern.sub(replace if regex else lambda _: replace, string)}
        except re.error as e:
            raise Invalid("Replace: {error}", error=e) from e


@node("text.slice", label="Slice String", category="Text")
class SliceString(Node):
    """Part of a string: Length characters from Position (0 is the first character)."""

    string = Input(str, description="The string to take part of")
    position = Input(
        int, default=0, min=0, description="Where the part starts: 0 is the first character"
    )
    length = Input(int, default=10, min=0, description="How many characters to take")
    out = Output(str, id="string", name="String")

    def run(self, string: str, position: int, length: int) -> dict:
        start = max(position, 0)
        return {"string": string[start : start + max(length, 0)]}


@node("text.trim", label="Trim String", category="Text")
class TrimString(Node):
    """Remove whitespace (or the given characters) from both ends."""

    string = Input(str, description="The string to trim")
    characters = Input(str, description="Characters to remove. Empty means whitespace")
    out = Output(str, id="string", name="String")

    def run(self, string: str, characters: str) -> dict:
        return {"string": string.strip(characters or None)}


CASES = [("upper", "Upper"), ("lower", "Lower"), ("title", "Title"), ("sentence", "Sentence")]


@node("text.case", label="Change Case", category="Text")
class ChangeCase(Node):
    """A string in upper case, lower case, title case (each word capitalized) or sentence case (only
    its first letter)."""

    case = Input("enum", options=CASES, description="Which case")
    string = Input(str, description="The string to change")
    out = Output(str, id="string", name="String")

    def run(self, case: str, string: str) -> dict:
        if case == "sentence":
            return {"string": string[:1].upper() + string[1:].lower()}
        return {"string": getattr(string, case)()}


@node("text.hash", label="Hash Text", category="Text", icon="lucide:fingerprint")
class HashText(Node):
    """The text's hash (its UTF-8 bytes), in hex: a fingerprint that changes if a single
    character does."""

    algorithm = Input("enum", options=files.HASHES, description="Which hash")
    string = Input(str, multiline=True, description="The text to hash")
    hash = Output(str)

    def run(self, algorithm: str, string: str) -> dict:
        return {"hash": files.hash_bytes(string.encode("utf-8"), algorithm)}


@node("text.find", label="Find in String", category="Text")
class FindInString(Node):
    """Where a string first appears in another (-1 if it doesn't), how many times, and whether it
    does. Case matters."""

    string = Input(str, multiline=True, description="The string to look in")
    search = Input(str, description="What to look for. Case matters")
    first = Output(int, description="Position of the first match, or -1")
    count = Output(int)
    found = Output(bool)

    def run(self, string: str, search: str) -> dict:
        if not search:
            return {"first": -1, "count": 0, "found": False}
        first = string.find(search)
        return {"first": first, "count": string.count(search), "found": first >= 0}


@node("text.split", label="Split String", category="Text")
class SplitString(Node):
    """Split into a JSON list of strings. An empty delimiter splits on whitespace."""

    string = Input(str, multiline=True, description="The string to split")
    delimiter = Input(
        str, default=",", description="Split at each of these. Empty splits on whitespace"
    )
    list = Output("json")

    def run(self, string: str, delimiter: str) -> dict:
        return {"list": string.split(delimiter) if delimiter else string.split()}


@node("text.length", label="String Length", category="Text")
class StringLength(Node):
    """How many characters a string has."""

    string = Input(str, description="The string to measure")
    length = Output(int)

    def run(self, string: str) -> dict:
        return {"length": len(string)}


@node("text.repeat", label="Repeat String", category="Text")
class RepeatString(Node):
    """A string repeated Count times, one after another."""

    string = Input(str, description="The string to repeat")
    count = Input(int, default=2, min=0, soft_max=100, description="How many times")
    out = Output(str, id="string", name="String")

    def run(self, string: str, count: int) -> dict:
        return {"string": string * max(count, 0)}
