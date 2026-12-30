"""The engine's messages as the editor translates them
(docs/architecture/i18n/engine.md#the-engines-messages). An error raised with its English as a
message id and its values named, ``Invalid("No workflow {name}", name=key)``, keeps that English as
its text, for the log, a model and anything that reads ``str(e)``, and carries the id and values for
the editor, which looks the id up in the catalogue as it does a node's name.

What else the engine says of itself, a trigger in words or why a build was chosen, is a
``Message`` the same way, and a word in a table is written ``msg("…")`` where it's chosen.

The braces are as the editor's for the engine's text: only a value given fills its ``{name}``,
and any other brace is as it reads, so an id needs no escaping."""

from __future__ import annotations

import re
from collections.abc import Iterable
from datetime import datetime
from typing import Any

# A value's place: braces around anything but braces, as the editor's `fill()` finds them.
_PLACE = re.compile(r"\{([^{}]*)\}")


def fill(text: str, values: dict[str, str]) -> str:
    """``text`` with each value given in its place; other braces as they are."""
    if not values:
        return text
    return _PLACE.sub(lambda m: values.get(m.group(1), m.group(0)), text)


def quoted(value: Any) -> str:
    """A name or value inside a message, in the quotes JIG's words use everywhere: “Image”, not
    Python's 'Image'. Text in curly quotes; anything else as Python writes it (a number, a list)."""
    return f"“{value}”" if isinstance(value, str) else repr(value)


def shown(value: Any) -> str:
    """A value as the English shows it."""
    return value if isinstance(value, str) else str(value)


def _kept(value: Any) -> Value:
    """A value as a message keeps it: words of their own as they are, an error that's a message
    as its message, anything else as text."""
    if isinstance(value, Said) and value.values:
        return Message(value.key, **value.values)
    if isinstance(value, Said):
        return Message(value.key) if str(value) == value.key else shown(value)
    return (
        value if isinstance(value, Message | Listed | Numbered | Dated | Clocked) else shown(value)
    )


def sent(value: Value) -> Any:
    """A value as the API sends it: text, a message's id and values, or a list's items."""
    if isinstance(value, Message):
        return value.said()
    if isinstance(value, Listed):
        return {"list": [sent(v) for v in value.items], "or": value.either}
    if isinstance(value, Numbered):
        return {"number": value.value}
    if isinstance(value, Dated):
        return {"date": value.at.strftime("%Y-%m-%dT%H:%M")}
    if isinstance(value, Clocked):
        return {"time": value.at}
    return value


def msg(text: str) -> str:
    """A message id chosen before it's raised, in a table or given to the code that raises it:
    as it is, written out where the template finds it, as it finds one raised."""
    return text


def plural(one: str, many: str) -> tuple[str, str]:
    """A message id with plural forms, the English pair, chosen before it's said, as ``msg``:
    written out where the template finds it. ``counted`` says it."""
    return (one, many)


def counted(one: str, many: str, /, n: int, **values: object) -> Message:
    """A message with plural forms, the English pair: ``counted("{n} hour", "{n} hours", n=2)``.
    The singular is its id, as the editor's plural keys have it, and ``n`` picks the form by the
    language's rules where it's shown, however many forms it has; the English is ``one`` for 1
    and ``many`` otherwise (docs/architecture/i18n/engine.md#plurals)."""
    said = Message(one, n=n, **values)
    said.plural = many
    return said


def contextual(text: str, context: str, /, **values: object) -> Message:
    """A message whose English means something else elsewhere, given a context word of its own:
    ``contextual("Open", "task")`` is looked up as ``engine-task``, beside the filter's "Open"
    (docs/architecture/i18n/engine.md#the-engines-messages)."""
    said = Message(text, **values)
    said.context = context
    return said


class Message:
    """What the engine says that isn't an error, as a message id and values: a trigger in words,
    a change in a task's history, why a build was chosen. Its text is the English filled in;
    ``said()`` is what the editor translates. A value may be words of their own, a message or a
    list of them (``Listed``), each translated in its place, so a sentence chosen in parts is
    still whole sentences."""

    __slots__ = ("context", "key", "plural", "values")

    def __init__(self, text: str, /, **values: object):
        self.key = text
        # Where its English means two things: the key is `engine-<context>` (`contextual`).
        self.context: str | None = None
        # A message with plural forms (`counted`): the English plural, `n` picking it.
        self.plural: str | None = None
        self.values: dict[str, Value] = {k: _kept(v) for k, v in values.items()}

    def __str__(self) -> str:
        text = self.plural if self.plural is not None and self.values.get("n") != "1" else self.key
        return fill(text, {k: shown(v) for k, v in self.values.items()})

    def __repr__(self) -> str:
        return f"Message({str(self)!r})"

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Message) and (
            self.key,
            self.context,
            self.plural,
            self.values,
        ) == (
            other.key,
            other.context,
            other.plural,
            other.values,
        )

    def __hash__(self) -> int:
        return hash(self.key)

    def said(self) -> dict[str, Any]:
        """The id and values, as the API sends them beside the English, and a plural's English
        plural form."""
        values = {k: sent(v) for k, v in self.values.items()}
        out: dict[str, Any] = {"id": self.key, "values": values}
        if self.plural is not None:
            out["plural"] = self.plural
        if self.context is not None:
            out["context"] = self.context
        return out

    @classmethod
    def taken(cls, english: str, said: Any) -> Message | str:
        """What was sent as ``said()`` taken back (a run's error kept in a task's history), or
        the English when it came without one."""
        if not isinstance(said, dict) or not isinstance(said.get("id"), str):
            return english
        values = said.get("values") or {}
        taken = cls(said["id"], **{k: _taken(v) for k, v in values.items()})
        if isinstance(said.get("plural"), str):
            taken.plural = said["plural"]
        if isinstance(said.get("context"), str):
            taken.context = said["context"]
        return taken


class Listed:
    """Items in a sentence, "a, b and c", or with ``either`` "a, b or c": joined as the
    language joins them where they're shown."""

    __slots__ = ("either", "items")

    def __init__(self, items: Iterable[object], either: bool = False):
        self.items: tuple[Value, ...] = tuple(_kept(v) for v in items)
        self.either = either

    def __str__(self) -> str:
        words = [shown(v) for v in self.items]
        if len(words) < 2:
            return "".join(words)
        return f"{', '.join(words[:-1])} {'or' if self.either else 'and'} {words[-1]}"

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Listed) and (self.items, self.either) == (
            other.items,
            other.either,
        )

    def __hash__(self) -> int:
        return hash(self.items)


class Numbered:
    """A number a message counts or measures, shown as the language writes one ("50 001", "9,4"),
    sent as ``{"number": 50001}``. Any other value is shown as the English has it."""

    __slots__ = ("value",)

    def __init__(self, value: float | str):
        number = float(value)
        self.value: float = int(number) if number.is_integer() else number

    def __str__(self) -> str:
        return str(self.value)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Numbered) and self.value == other.value

    def __hash__(self) -> int:
        return hash(self.value)


class Dated:
    """A day and a time on the clock, shown as the language writes them: "Mon 3 Nov 2026 at
    09:00" in English, sent as ``{"date": "2026-11-03T09:00"}``."""

    __slots__ = ("at",)

    def __init__(self, at: datetime):
        self.at = at

    def __str__(self) -> str:
        return f"{self.at:%a %-d %b %Y at %H:%M}"

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Dated) and self.at == other.at

    def __hash__(self) -> int:
        return hash(self.at)


class Clocked:
    """A time of day, "08:00", shown as the language writes one ("8:00 a.m.", "08 h 00"), sent as
    ``{"time": "08:00"}``."""

    __slots__ = ("at",)

    def __init__(self, at: str):
        self.at = at

    def __str__(self) -> str:
        return self.at

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Clocked) and self.at == other.at

    def __hash__(self) -> int:
        return hash(self.at)


def _taken(value: Any) -> Value:
    if isinstance(value, dict) and "number" in value:
        return Numbered(value["number"])
    if isinstance(value, dict) and "time" in value:
        return Clocked(str(value["time"]))
    if isinstance(value, dict) and "date" in value:
        return Dated(datetime.fromisoformat(value["date"]))
    if isinstance(value, dict) and "list" in value:
        return Listed((_taken(v) for v in value["list"]), bool(value.get("or")))
    if isinstance(value, dict):
        taken = Message.taken("", value)
        return taken if isinstance(taken, Message) else ""
    return shown(value)


type Value = str | Message | Listed | Numbered | Dated | Clocked


class Said(Exception):
    """An error whose text is a message id with values. Mixed in before the built-in error it
        is (``class Invalid(Said, ValueError)``); one raised with text made elsewhere (another
        error's) is given no values, and the editor shows it as it came if no catalogue has it.
    Raised with a ``Message``, it says that."""

    key: str
    values: dict[str, Value]
    plural: str | None = None

    def __init__(self, text: object = "", /, *args: object, **values: object):
        self.plural = None
        if isinstance(text, Message) and not values:
            self.plural = text.plural
            text, values = text.key, dict(text.values)
        self.key = shown(text)
        self.values = {k: _kept(v) for k, v in values.items()}
        english = (
            self.plural if self.plural is not None and self.values.get("n") != "1" else self.key
        )
        super().__init__(fill(english, {k: shown(v) for k, v in self.values.items()}), *args)

    def said(self) -> dict[str, Any]:
        """The id and values, as the API sends them beside the English, and a plural's English
        plural form."""
        values = {k: sent(v) for k, v in self.values.items()}
        if self.plural is not None:
            return {"id": self.key, "plural": self.plural, "values": values}
        return {"id": self.key, "values": values}


def reason(why: object) -> Value:
    """A reason kept to be shown later (why a run couldn't start, a sync's error): a message as
    it is, an error as its message if it has one, anything else as text."""
    return _kept(why)


def said_of(why: object) -> dict[str, Any] | None:
    """What's sent beside a reason's English (a target's ``missing``, a kept error): a
    message's id and values, an error's if it has them, else None, shown as it came."""
    if isinstance(why, Message):
        return why.said()
    return message_of(why) if isinstance(why, BaseException) else None


def why_missing(why: object) -> dict[str, Any]:
    """Why a target can't run, as the editor shows it: its English and what's said beside it."""
    return {"missing": str(why), "missing_said": said_of(why)}


class Wrong(Said, ValueError):
    """A value a document can't hold, raised in its validator: Pydantic keeps it, and the
    document's error says it as its message (``automations.validation_message``)."""


def message_of(e: BaseException) -> dict[str, Any] | None:
    """An error's message id and values, if it has them: its own, or, for one raised with the
    text of the error it was raised from (``raise Invalid(str(e)) from e``), that one's."""
    said = saying(e)
    return said.said() if said is not None else None


def saying(e: BaseException) -> Said | None:
    """The error that has the message `message_of` gives, its values still messages."""
    seen: set[int] = set()
    while isinstance(e, Said) and not e.values and id(e) not in seen:
        seen.add(id(e))
        cause = e.__cause__
        if cause is None or str(cause) != str(e) or not isinstance(cause, Said):
            break
        e = cause
    return e if isinstance(e, Said) else None
