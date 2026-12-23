"""Screenplays in Fountain (docs/editors/text-editor/fountain.md), parsed for Reading's pages
and Make PDF's (F32b, F32f): `parse` gives a `Script`, its title page, its elements in order,
and each source line's element (`kinds`), which the editor's own reading of a line,
`src/lib/editors/text/fountain.ts`, is held to by the cases both test suites read
(`fountain-cases.json` beside it).

Fountain's rules (https://fountain.io/syntax), with what the spec leaves open settled here:
the boneyard (`/* */`) and notes (`[[ ]]`) are taken out first, a line left with nothing else
on it dropped so its neighbours meet; then each line is read with the line before and after it.
A scene heading needs a blank line before it, not after (a synopsis or the action often follows
at once). Emphasis is read a line at a time (`fountain_emphasis`)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .fountain_emphasis import Line, spans

# The kinds of element, which are also each line's kinds, with "title_page", "blank" (a line that
# parts elements), "boneyard" and "note" (a line with nothing left once they're taken out).
KINDS = (
    "scene_heading",
    "action",
    "character",
    "dialogue",
    "parenthetical",
    "lyrics",
    "transition",
    "centred",
    "section",
    "synopsis",
    "page_break",
)


@dataclass
class Element:
    """One element: its text a line at a time, the source lines it came from (0-based, both
    ends in), and whether its mark forced it (`.`, `!`, `@`, `>`, and `~`, always)."""

    kind: str
    lines: list[Line]
    first: int
    last: int
    forced: bool = False
    number: str = ""  # a scene heading's, between `#`s
    extension: str = ""  # a character's: (V.O.), (CONT'D)
    dual: str = ""  # a character's: "left" or "right" for dual dialogue (`^`)
    depth: int = 0  # a section's: how many `#`s
    at: list[int] = field(default_factory=list)  # each of `lines`' source line


@dataclass
class TitleEntry:
    """A title page's key as written (Title, Credit, Author, Draft date, Contact…) and its
    value a line at a time."""

    key: str
    lines: list[Line]


@dataclass
class Script:
    title: list[TitleEntry] = field(default_factory=list)
    elements: list[Element] = field(default_factory=list)
    kinds: list[str] = field(default_factory=list)

    def title_value(self, key: str) -> list[Line] | None:
        """The value of a title page's key, whatever its case."""
        for entry in self.title:
            if entry.key.casefold() == key.casefold():
                return entry.lines
        return None


# What's hidden, masked a character at a time.
HIDDEN_BONEYARD, HIDDEN_NOTE = "\x00", "\x01"

TITLE_KEY = re.compile(r"^([^\s:][^:]*):[ \t]*(.*)$")
TITLE_MORE = re.compile(r"^(?: {3,}|\t)")
# Keys taken even in capitals; any other key is taken in capitals only with a value, so a
# script that opens on FADE IN: has no title page.
KNOWN_KEYS = {
    "title",
    "credit",
    "author",
    "authors",
    "source",
    "draft date",
    "date",
    "contact",
    "contact info",
    "copyright",
    "notes",
    "revision",
    "watermark",
    "font",
}

SCENE = re.compile(r"^(?:int\.?/ext|i/e|int|ext|est)[. ]", re.I)
SCENE_NUMBER = re.compile(r"\s*#([A-Za-z0-9.\-]+)#$")
PAGE_BREAK = re.compile(r"^={3,}$")
LETTER = re.compile(r"[^\W\d_]")


def parse(text: str) -> Script:
    source = text.replace("\r\n", "\n").replace("\r", "\n")
    source = source.replace(HIDDEN_BONEYARD, "").replace(HIDDEN_NOTE, "")  # never in a script
    lines = _hide(source).split("\n")
    script = Script(kinds=["blank"] * len(lines))
    # Each line read, by its index, with what's hidden taken out; one left with nothing isn't.
    rows: list[tuple[int, str]] = []
    for i, line in enumerate(lines):
        seen = line.replace(HIDDEN_BONEYARD, "").replace(HIDDEN_NOTE, "")
        if seen.strip() == "" and seen != line:
            script.kinds[i] = "boneyard" if HIDDEN_BONEYARD in line else "note"
        else:
            rows.append((i, seen))
    start = _title_page(rows, script)
    _body(rows[start:], script)
    return script


def _hide(text: str) -> str:
    """The boneyard and notes masked, their line breaks kept."""
    return _notes(_boneyard(text))


def _boneyard(text: str) -> str:
    out: list[str] = []
    at = 0
    while (start := text.find("/*", at)) >= 0:
        end = text.find("*/", start + 2)
        if end < 0:  # nor will any after it
            break
        out += [text[at:start], _mask(text[start : end + 2], HIDDEN_BONEYARD)]
        at = end + 2
    return "".join(out) + text[at:]


def _notes(text: str) -> str:
    """Each `[[` with a `]]` after it before an empty line (one of two spaces keeps a note
    going); where the next of each is, found again only once it's passed, so a text of `[[`s
    never closed is read once."""
    out: list[str] = []
    at = 0
    close = para = -1
    start = text.find("[[")
    while start >= 0:
        if close < start + 2:
            close = text.find("]]", start + 2)
            if close < 0:
                break
        if para < start + 2:
            para = text.find("\n\n", start + 2)
            if para < 0:
                para = len(text)
        if close < para:
            out += [text[at:start], _mask(text[start : close + 2], HIDDEN_NOTE)]
            at = close + 2
            start = text.find("[[", at)
        else:
            start = text.find("[[", start + 1)
    return "".join(out) + text[at:]


def _mask(hidden: str, mark: str) -> str:
    """Every line of it masked, an empty one too, so it's known to be hidden."""
    return "\n".join(mark * max(1, len(line)) for line in hidden.split("\n"))


def _blank(line: str) -> bool:
    """A line that parts elements: empty, or only spaces but for the two that keep dialogue
    going."""
    return line.strip() == "" and line != "  "


def _title_page(rows: list[tuple[int, str]], script: Script) -> int:
    """Read the title page, if the script opens on one: how many rows it took."""
    if not rows or rows[0][0] != 0:
        return 0
    first = TITLE_KEY.match(rows[0][1])
    if first is None:
        return 0
    key, value = first.group(1).strip(), first.group(2).strip()
    if key.casefold() not in KNOWN_KEYS and key == key.upper() and not value:
        return 0
    n = 0
    for i, line in rows:
        if _blank(line):
            break
        n += 1
        script.kinds[i] = "title_page"
        m = None if TITLE_MORE.match(line) else TITLE_KEY.match(line)
        if m is not None:
            entry = TitleEntry(m.group(1).strip(), [])
            script.title.append(entry)
            if m.group(2).strip():
                entry.lines.append(spans(m.group(2).strip()))
        elif script.title:
            script.title[-1].lines.append(spans(line.strip()))
    return n


def _character(s: str) -> tuple[str, str] | None:
    """A line as a character's name and extension, if it's in capitals with a letter."""
    name, _, rest = s.partition("(")
    name = name.strip()
    if not name or name != name.upper() or LETTER.search(name) is None:
        return None
    return name, f"({rest}".strip() if rest else ""


def _body(rows: list[tuple[int, str]], script: Script) -> None:
    els = script.elements
    talking = False  # after a character, until a blank line
    for j, (i, raw) in enumerate(rows):
        if _blank(raw):
            talking = False
            continue
        s = raw.strip()
        before = j == 0 or _blank(rows[j - 1][1])
        after = j == len(rows) - 1 or _blank(rows[j + 1][1])
        last = els[-1] if j > 0 and els and els[-1].last == rows[j - 1][0] else None
        e: Element | None = None
        if s.startswith("~"):
            e = Element("lyrics", [spans(s[1:].strip())], i, i, forced=True)
        elif talking:
            if s.startswith("(") and s.endswith(")"):
                e = Element("parenthetical", [spans(s)], i, i)
            else:
                e = Element("dialogue", [spans(s)], i, i)
        elif PAGE_BREAK.match(s):
            e = Element("page_break", [], i, i)
        elif s.startswith("#"):
            depth = len(s) - len(s.lstrip("#"))
            e = Element("section", [spans(s[depth:].strip())], i, i, depth=depth)
        elif s.startswith("="):
            e = Element("synopsis", [spans(s[1:].strip())], i, i)
        elif s.startswith(">") and s.endswith("<") and len(s) > 1:
            e = Element("centred", [spans(s[1:-1].strip())], i, i)
        elif s.startswith(">"):
            e = Element("transition", [spans(s[1:].strip())], i, i, forced=True)
        elif s.startswith("!"):
            e = Element("action", [spans(_action(raw.replace("!", "", 1)))], i, i, forced=True)
        elif s.startswith(".") and not s.startswith(".."):
            e = _scene(s[1:], i, forced=True)
        elif before and SCENE.match(s):
            e = _scene(s, i, forced=False)
        elif before and after and s == s.upper() and raw.endswith("TO:"):
            e = Element("transition", [spans(s)], i, i)
        else:
            e = _speaker(s, i, before, after)
            if e is None:
                e = Element("action", [spans(_action(raw))], i, i)
        e.at = [i] * len(e.lines)
        if e.kind == "character":
            talking = True
            if e.dual == "right":
                _left_of(els)
        # Lines of action, dialogue, lyrics or centred text in a row are one element.
        if last is not None and last.kind == e.kind and e.kind in JOINED:
            last.lines.extend(e.lines)
            last.at.extend(e.at)
            last.last = i
        else:
            els.append(e)
        script.kinds[i] = e.kind


JOINED = {"action", "dialogue", "lyrics", "centred"}


def scene_numbers(written: list[str]) -> list[str]:
    """Each scene's number when scenes are numbered
    (docs/editors/text-editor/fountain.md#scene-numbers), from the numbers `written` on their
    headings ("" for none): one written is kept, and one that isn't is the next after the last,
    counting on from a written one's leading digits (after 1A comes 2), so the editor's outline
    agrees (`fountain.ts`' `sceneNumbers`)."""
    out: list[str] = []
    count = 0
    for number in written:
        if number:
            digits = re.match(r"\d+", number)
            if digits:
                count = int(digits.group())
            out.append(number)
        else:
            count += 1
            out.append(str(count))
    return out


def _scene(s: str, i: int, forced: bool) -> Element:
    s = s.strip()
    m = SCENE_NUMBER.search(s)
    number = m.group(1) if m else ""
    if m:
        s = s[: m.start()]
    return Element("scene_heading", [spans(s.strip())], i, i, forced=forced, number=number)


def _speaker(s: str, i: int, before: bool, after: bool) -> Element | None:
    """A character, forced with `@` or a line in capitals after a blank one and before
    dialogue; `^` at the end makes it the right of dual dialogue."""
    forced = s.startswith("@")
    if not forced and (not before or after):
        return None
    line = s[1:] if forced else s
    dual = line.rstrip().endswith("^")
    if dual:
        line = line.rstrip()[:-1]
    if forced:
        name, _, rest = line.partition("(")
        named: tuple[str, str] | None = (name.strip(), f"({rest}".strip() if rest else "")
    else:
        named = _character(line)
    if named is None or not named[0]:
        return None
    return Element(
        "character",
        [spans(named[0])],
        i,
        i,
        forced=forced,
        extension=named[1],
        dual="right" if dual else "",
    )


def _left_of(els: list[Element]) -> None:
    """The character whose speech comes just before a `^` one's is the left of the pair."""
    for e in reversed(els):
        if e.kind in ("dialogue", "parenthetical", "lyrics"):
            continue
        if e.kind == "character":
            e.dual = "left"
        return


def _action(raw: str) -> str:
    """Action keeps its leading spaces, a tab as four."""
    return raw.replace("\t", "    ").rstrip()
