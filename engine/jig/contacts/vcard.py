"""vCard's content lines (RFC 6350 for 4.0, RFC 2426 for 3.0, docs/communication/contacts.md):
they're unfolded here (`logical_lines`), vobject reads each (groups, parameters), and values,
vCard 2.1's quoted-printable too, are decoded here. vobject's own vCard behaviour isn't used:
it reads 4.0 as 3.0, cuts a value at an unescaped comma (`FN:Doe, Jane` is "Doe", a `data:`
photo loses its picture) and writes the properties in another order. A line JIG doesn't
change is written back as it was read."""

from __future__ import annotations

import math
import quopri
import re
from collections.abc import Iterator
from dataclasses import dataclass, field

import vobject.base

from ..messages import Said

# The longest a written line is before it's folded, in octets.
FOLD = 75
# The most a contact's vCard may be, in bytes, imported or synced: a photo is shown up to 2 MB
# (`fields.PHOTO_MAX`), so this leaves room for one well over it and everything else.
MOST_CARD = 8 * 1024 * 1024
# The most a `.vcf` file imported may be, in bytes (as much as the API takes in one request,
# `bodies.MOST_BODY`), and how many contacts it may hold.
MOST_FILE = 256 * 1024 * 1024
MOST_CARDS = 50_000


class CardError(Said, ValueError):
    pass


@dataclass
class Line:
    name: str
    value: str
    # Each parameter's name, upper case, and its values; a bare one (vCard 2.1's `TEL;CELL:`)
    # is a TYPE.
    params: list[tuple[str, list[str]]] = field(default_factory=list)
    group: str | None = None

    def param(self, name: str) -> list[str]:
        """A parameter's values, split at commas, as written."""
        out: list[str] = []
        for n, values in self.params:
            if n == name:
                out += [v for x in values for v in x.split(",") if v]
        return out

    def types(self) -> set[str]:
        return {t.lower() for t in self.param("TYPE")}

    def text(self) -> str:
        return unescaped(self.value)

    def parts(self) -> list[str]:
        """A structured value's parts (N, ADR, ORG), split at unescaped semicolons."""
        return [unescaped(p) for p in split(self.value, ";")]

    def items(self) -> list[str]:
        """A list's items (CATEGORIES), split at unescaped commas."""
        return [unescaped(p) for p in split(self.value, ",")]

    def written(self) -> str:
        head = f"{self.group}." if self.group else ""
        params = "".join(
            f";{n}={','.join(_quoted(v) for v in values)}" if values else f";{n}"
            for n, values in self.params
        )
        return folded(f"{head}{self.name}{params}:{self.value}")


@dataclass
class Card:
    lines: list[Line] = field(default_factory=list)

    @property
    def version(self) -> str:
        found = self.first("VERSION")
        return found.value.strip() if found else "3.0"

    def first(self, name: str) -> Line | None:
        return next((x for x in self.lines if x.name == name), None)

    def all(self, *names: str) -> list[Line]:
        return [x for x in self.lines if x.name in names]

    def labels(self) -> dict[str, str]:
        """Apple's labels (`item1.X-ABLABEL`), by group."""
        return {x.group: x.text() for x in self.all("X-ABLABEL") if x.group}

    def text(self) -> str:
        body = "".join(x.written() for x in self.lines)
        return f"BEGIN:VCARD\r\n{body}END:VCARD\r\n"


def split(value: str, sep: str) -> list[str]:
    """`value` split at each `sep` not escaped by a backslash."""
    out, cur, i = [], [], 0
    while i < len(value):
        ch = value[i]
        if ch == "\\" and i + 1 < len(value):
            cur.append(value[i : i + 2])
            i += 2
            continue
        if ch == sep:
            out.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
        i += 1
    out.append("".join(cur))
    return out


def unescaped(value: str) -> str:
    return re.sub(r"\\(.)", lambda m: "\n" if m.group(1) in "nN" else m.group(1), value)


def escaped(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace("\r\n", "\n")
        .replace("\n", "\\n")
        .replace(",", "\\,")
        .replace(";", "\\;")
    )


def structured(parts: list[str]) -> str:
    return ";".join(escaped(p) for p in parts)


def _quoted(value: str) -> str:
    value = value.replace('"', "'")
    return f'"{value}"' if any(ch in value for ch in ",;:") else value


def folded(line: str) -> str:
    """A line folded at 75 octets, never inside a character, ending in CRLF."""
    if line.isascii():  # a character an octet: cut by slicing (a photo is megabytes of these)
        cuts = [line[:FOLD], *(line[i : i + FOLD - 1] for i in range(FOLD, len(line), FOLD - 1))]
        return "\r\n ".join(cuts) + "\r\n"
    out, size = [], 0
    for ch in line:
        n = len(ch.encode())
        if size + n > FOLD:
            out.append("\r\n ")
            size = 1
        out.append(ch)
        size += n
    return "".join(out) + "\r\n"


def _line(text: str, number: int) -> Line:
    try:
        name, params, value, group = vobject.base.parseLine(text, number)
    except vobject.base.ParseError as e:
        raise CardError(
            "line {number} can't be read: {text}", number=number, text=repr(text[:60])
        ) from e
    pairs: list[tuple[str, list[str]]] = []
    for p in params:
        if len(p) == 1:
            pairs.append(("TYPE", [p[0]]))
        else:
            pairs.append((p[0].upper(), list(p[1:])))
    line = Line(name.upper(), value, pairs, group)
    encoding = [e.upper() for e in line.param("ENCODING")]
    if "QUOTED-PRINTABLE" in encoding:
        # vCard 2.1's: decoded, and written back as 3.0 and 4.0 write text.
        charset = (line.param("CHARSET") or ["utf-8"])[0]
        raw = re.sub(r"=\r?\n[ \t]?", "", value).encode()
        try:
            decoded = quopri.decodestring(raw).decode(charset, errors="replace")
        except LookupError:
            decoded = quopri.decodestring(raw).decode("utf-8", errors="replace")
        line.params = [(n, v) for n, v in line.params if n not in ("ENCODING", "CHARSET")]
        # A structured value's semicolons part it; anything else is text, escaped.
        line.value = decoded if line.name in ("N", "ADR", "ORG") else escaped(decoded)
    return line


def logical_lines(text: str) -> Iterator[tuple[str, int]]:
    """Each logical line, its folds undone, numbered as vobject's `getLogicalLines` gives them
    (with vCard 2.1's quoted-printable lines ending in `=` joined to the next), but in time
    that grows with the text: vobject copies the line so far at each folded line, which took a
    3 MB photo 14 seconds (QA-157)."""
    parts: list[str] = []
    size, start, qp, marked = 0, 0, False, False
    seen, tail = False, ""  # "quoted-printable" met in this line so far; its last 15 characters
    lines = text.split("\n")
    if lines[-1] == "":
        lines.pop()
    for number, line in enumerate(lines, 1):
        line = line.rstrip("\r\n")
        if not line.strip():
            if size:
                yield "".join(parts), start
            parts, size, start, qp, marked = [], 0, number, False, False
            seen, tail = False, ""
            continue
        if qp:
            parts += ["\n", line]
            size += len(line) + 1
            qp = False
            piece = "\n" + line
        elif line[0] in " \t":
            parts.append(line[1:])
            size += len(line) - 1
            piece = line[1:]
        else:
            if size:
                yield "".join(parts), start
                start = number
            parts, size, marked = [line], len(line), False
            seen, tail = False, ""
            piece = line
        # Only the new piece and the end of the line before it are looked at (a fold can split
        # the word), so a long line folded many times is read in time that grows with it.
        joined = tail + piece.lower()
        seen = seen or "quoted-printable" in joined
        tail = joined[-15:]
        if parts[-1].endswith("="):
            marked = marked or seen
            qp = marked
    if size:
        yield "".join(parts), start


def megabytes(n: int) -> str:
    """A size in MB as a message shows it, rounded up to a tenth, so one just past a limit
    doesn't show as it: 8, 256.1."""
    return f"{math.ceil(n * 10 / 1048576) / 10:g}"


def named(card: Card, uid: str) -> str:
    """A contact as a message names it: its name, or its UID when it has none."""
    found = card.first("FN")
    return (found.text().strip() if found else "") or uid


def size(text: str) -> int:
    """Bytes `text` takes as UTF-8."""
    return len(text) if text.isascii() else len(text.encode())


def counted(text: str) -> int:
    """How many vCards `text` begins, counted before it's read."""
    return len(re.findall(r"^BEGIN:[ \t]*VCARD[ \t]*\r?$", text, re.I | re.M))


def parse(text: str) -> list[Card]:
    """Every vCard in `text`, as a `.vcf` file holds them."""
    cards: list[Card] = []
    current: Card | None = None
    for raw, number in logical_lines(text):
        if not raw.strip():
            continue
        head = raw.split(":", 1)[0].upper()
        if head == "BEGIN" and raw.split(":", 1)[1].strip().upper() == "VCARD":
            if current is not None:
                raise CardError("line {number}: a vCard begins inside another", number=number)
            current = Card()
        elif head == "END" and raw.split(":", 1)[1].strip().upper() == "VCARD":
            if current is None:
                raise CardError("line {number}: a vCard ends that didn't begin", number=number)
            cards.append(current)
            current = None
        elif current is not None:
            current.lines.append(_line(raw, number))
    if current is not None:
        raise CardError("the last vCard has no END:VCARD")
    return cards


def one(text: str) -> Card:
    """The one vCard in a resource's text."""
    cards = parse(text)
    if len(cards) != 1:
        raise CardError("a contact is one vCard, not {n}", n=len(cards))
    return cards[0]
