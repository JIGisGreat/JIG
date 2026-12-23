"""Names as Blender makes them unique: "Name", "Name.001", "Name.002"…, one copy for skills,
prompts, catalogues, terminals, imports and numbered saves (docs/PHILOSOPHY.md#modularity). Saves
can number with another delimiter ("notes_001")."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Collection
from typing import Any

# The most characters a name the user gives takes (docs/PHILOSOPHY.md#modularity: one rule for
# every kind of name).
NAME_LIMIT = 256

# What a name loses: control characters, C0 and C1, tab and newline among them; line and paragraph
# separators; bidi embeddings, overrides and isolates (which show `invoice‮gpj.exe` as
# `invoiceexe.jpg`); zero-width spaces and the word joiner, invisible and of no use in a name;
# and lone surrogates, which can't be written. ZWJ and ZWNJ, LRM, RLM and ALM, emoji tags,
# combining marks, variation selectors, soft hyphens and Arabic's number signs stay.
_STRIPPED = re.compile(
    "[\x00-\x1f\x7f-\x9f\u2028\u2029\u202a-\u202e\u2066-\u2069\u200b\u2060\ufeff\ud800-\udfff]"
)
ZWJ = "\u200d"


def _extends(c: str) -> bool:
    """Whether `c` belongs to the character before it, as a grapheme's extension: a combining
    mark or variation selector, a joiner, an emoji tag or skin tone."""
    return (
        unicodedata.category(c) in ("Mn", "Me", "Mc")
        or c in ("\u200c", ZWJ)
        or "\U000e0020" <= c <= "\U000e007f"
        or "\U0001f3fb" <= c <= "\U0001f3ff"
    )


def _regional(c: str) -> bool:
    return "\U0001f1e6" <= c <= "\U0001f1ff"


def cut(text: str, limit: int) -> str:
    """`text` cut to at most `limit` characters, between graphemes as far as Python can tell
    without a package: never inside a combining sequence, an emoji's ZWJ sequence or tags, or a
    flag's pair of regional indicators."""
    if len(text) <= limit:
        return text
    i = limit
    while i > 0 and (_extends(text[i]) or text[i - 1] == ZWJ):
        i -= 1
    if i > 0 and _regional(text[i]) and _regional(text[i - 1]):
        run = i
        while run > 0 and _regional(text[run - 1]):
            run -= 1
        i -= (i - run) % 2
    return text[:i] if i > 0 else text[:limit].rstrip(ZWJ)


def clean_name(name: str, fallback: str = "", limit: int = NAME_LIMIT) -> str:
    """A name a person or an agent sets, as JIG keeps it: what can't be seen or hides what's
    written taken out (`_STRIPPED`), the ends trimmed, and cut to `limit` characters, between
    graphemes. `fallback` when nothing's left. Operations clean a name as it's created, renamed
    or updated, never as it's read: a saved or synced one stays as it is
    (docs/graph/model.md#names). They cover workflows (their own name, their
    groups', sockets' and panels', and node and frame labels, `workflow_names.py`),
    agents, automations, dashboards, layouts, themes, sites, prompts, saved workspaces, tasks
    and task lists, chats and chat folders, catalogues, asset libraries and projects. A name
    that's a key (an item's: Make Object's keys, a table's headers, a menu's options) isn't
    cleaned."""
    name = cut(_STRIPPED.sub("", name).strip(), limit).rstrip()
    return name or fallback


def set_name(name: Any, was: str | None = None, fallback: str = "") -> str:
    """`name` as an operation keeps it: cleaned, unless it's `was`, the name already there, which
    stays as it was."""
    name = name if isinstance(name, str) else str(name or "")
    return name if was is not None and name == was else clean_name(name, fallback)


def named(data: dict[str, Any], was: str | None = None, key: str = "name") -> dict[str, Any]:
    """`data`, a document or changes an operation was given, with its name (`key`) as
    `set_name` keeps it, if it has one."""
    if key in data and data[key] is not None:
        data[key] = set_name(data[key], was)
    return data


def unique_name(
    name: str,
    taken: Collection[str] | Callable[[str], bool],
    padding: int = 3,
    delimiter: str = ".",
    exact: bool = False,
) -> str:
    """`name` if it's free, else the next free number after the name without its own (a taken
    "Name.001" gives "Name.002", not "Name.001.001"). `taken` is the names in use, or says
    whether one is. With `exact`, a number at the end is the name's own only when it has
    `padding` digits, so a date stays: a taken "report_2026" gives "report_2026_001"."""
    used = taken if callable(taken) else taken.__contains__
    stem = name.strip() or "Untitled"
    if not used(stem):
        return stem
    return numbered_name(stem, used, padding, delimiter, exact)[0]


def numbered_name(
    name: str,
    taken: Callable[[str], bool],
    padding: int = 3,
    delimiter: str = ".",
    exact: bool = False,
    start: int = 1,
) -> tuple[str, int]:
    """The first free numbered name from `start`, and its number: `unique_name`'s numbering,
    for a name that's taken or a list's file, each numbered (Save Image's). A list starts each
    file after the last's number, so a long one doesn't count from 1 each time."""
    stem = name.strip() or "Untitled"
    width = max(1, padding)
    digits = rf"\d{{{width}}}" if exact else r"\d+"
    if m := re.fullmatch(rf"(.+){re.escape(delimiter)}{digits}", stem):
        stem = m.group(1)
    n = max(1, start)
    while True:
        suffix = f"{delimiter}{n:0{width}d}"
        found = f"{cut(stem, NAME_LIMIT - len(suffix))}{suffix}"
        if not taken(found):
            return found, n
        n += 1
