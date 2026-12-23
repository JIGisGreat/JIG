"""A model's tool-call arguments made the types its tool's inputs take
(docs/ai/tools/nodes-as-tools.md).

Models often write a number as text ("3" for an integer) or a whole number as a float, which a
node would otherwise be given as it is and fail on deep inside ("'<=' not supported between
instances of 'int' and 'str'"). A value whose reading is unambiguous is converted; any other of
the wrong type fails the call, naming the argument and the type it takes."""

from __future__ import annotations

import math
from typing import Any

from ..messages import Message, msg
from ..types import DIMENSIONS
from .params import Param
from .tools import Tool

# A socket type's name in the sentence that says an argument isn't one.
_TYPE_WORDS = {
    "int": msg("a whole number"),
    "float": msg("a number"),
    "bool": msg("true or false"),
    "string": msg("text"),
    "enum": msg("text"),
    "colour": msg("text"),
}

_WRONG = object()  # a value that can't be read as its input's type


def _number(value: Any) -> float | None:
    """A number given as one or as text, finite; None for anything else (a bool isn't one)."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        return float(value) if math.isfinite(value) else None
    if isinstance(value, str):
        try:
            n = float(value.strip())
        except ValueError:
            return None
        return n if math.isfinite(n) else None
    return None


def _typed(type_id: str, value: Any) -> Any:
    """`value` as a `type_id` input takes it, or `_WRONG`. Types not checked here are passed on."""
    if type_id == "int":
        if isinstance(value, int) and not isinstance(value, bool):
            return value
        n = _number(value)
        return int(n) if n is not None and n.is_integer() else _WRONG
    if type_id == "float":
        if isinstance(value, int | float) and not isinstance(value, bool):
            return value
        n = _number(value)
        return n if n is not None else _WRONG
    if type_id == "bool":
        if isinstance(value, bool):
            return value
        if isinstance(value, str) and value.strip().lower() in ("true", "false"):
            return value.strip().lower() == "true"
        return _WRONG
    if type_id in ("string", "enum", "colour"):
        if isinstance(value, str):
            return value
        if isinstance(value, int | float) and not isinstance(value, bool):
            return str(value)
        return _WRONG
    if type_id in DIMENSIONS:
        if not isinstance(value, list) or len(value) != DIMENSIONS[type_id]:
            return _WRONG
        numbers = [_number(v) for v in value]
        if any(n is None for n in numbers):
            return _WRONG
        return [v if isinstance(v, int | float) else n for v, n in zip(value, numbers, strict=True)]
    return value


def typed_arguments(tool: Tool, args: dict[str, Any]) -> tuple[dict[str, Any], Message | None]:
    """The arguments with each converted to its input's type where that's unambiguous ("3" for
    an integer, 3.0 for one, "true" for a boolean, 5 for text), and why the call can't be made
    when one can't be: the arguments of the wrong type, each named with what it takes. A null
    leaves an input out, as it does for the tool's own."""
    out = dict(args)
    wrong: list[Message] = []
    for p in tool.params:
        value = args.get(p.name)
        if value is None or p.object:
            continue
        typed = _typed(p.type, value)
        if typed is _WRONG:
            wrong.append(_wrong(p, value))
        else:
            out[p.name] = typed
    if not wrong:
        return out, None
    said = Message("{sentence} Nothing was done.", sentence=wrong[-1])
    for one in reversed(wrong[:-1]):
        said = Message("{sentence} {more}", sentence=one, more=said)
    return args, said


def _wrong(p: Param, value: Any) -> Message:
    if p.type in DIMENSIONS:
        kind = Message("a list of {n} numbers", n=DIMENSIONS[p.type])
    else:
        kind = Message(_TYPE_WORDS[p.type]) if p.type in _TYPE_WORDS else p.type
    return Message(
        "{name} takes {kind}, not {value}.", name=repr(p.name), kind=kind, value=repr(value)[:80]
    )
