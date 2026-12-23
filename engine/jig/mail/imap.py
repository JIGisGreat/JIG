"""IMAP's responses as values (RFC 9051 §4, §9): atoms, quoted strings, literals and lists, as
`aioimaplib` gives them (a line ending `{n}` followed by the literal's bytes as a part of its
own), and UID sets. Folder names in IMAP's modified UTF-7 (RFC 3501 §5.1.3) are `utf7.py`'s."""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from typing import Any

from ..messages import Said

# A value: bytes for an atom, quoted string or literal; None for NIL; a list for a list.
Value = bytes | None | list[Any]

LITERAL = re.compile(rb"\{(\d+)\+?\}$")
ATOM_END = b' ()[]"{\r\n'


class Unreadable(Said, ValueError):
    pass


def _pieces(parts: Sequence[bytes | bytearray]) -> Iterable[bytes | bytearray]:
    """The parts as text and literals: a line's `{n}` taken off, its literal the next part."""
    for p in parts:
        if isinstance(p, bytearray):
            yield p
            continue
        m = LITERAL.search(p)
        yield p[: m.start()] if m else p


def parse(parts: Sequence[bytes | bytearray]) -> list[Value]:
    """A response's values in order, its lists nested; a literal's bytes are a value whole."""
    stack: list[list[Value]] = [[]]
    for piece in _pieces(parts):
        if isinstance(piece, bytearray):
            stack[-1].append(bytes(piece))
            continue
        i, n = 0, len(piece)
        while i < n:
            ch = piece[i : i + 1]
            if ch in (b" ", b"\r", b"\n"):
                i += 1
            elif ch == b"(":
                stack.append([])
                i += 1
            elif ch == b")":
                if len(stack) == 1:
                    raise Unreadable("a ) with no ( before it")
                done = stack.pop()
                stack[-1].append(done)
                i += 1
            elif ch == b'"':
                out, i = bytearray(), i + 1
                while i < n and piece[i : i + 1] != b'"':
                    if piece[i : i + 1] == b"\\":
                        i += 1
                    out += piece[i : i + 1]
                    i += 1
                stack[-1].append(bytes(out))
                i += 1
            else:
                j = i
                # A section in brackets is part of its atom, spaces and lists and all:
                # BODY[HEADER.FIELDS (FROM TO)] is one name, as is BODY[]<0>.
                while j < n and piece[j : j + 1] not in ATOM_END:
                    j += 1
                if piece[j : j + 1] == b"[":
                    depth = 0
                    while j < n:
                        if piece[j : j + 1] == b"[":
                            depth += 1
                        elif piece[j : j + 1] == b"]":
                            depth -= 1
                            if depth == 0:
                                j += 1
                                break
                        j += 1
                    while j < n and piece[j : j + 1] not in ATOM_END:
                        j += 1
                atom = piece[i:j] if j > i else piece[i : i + 1]
                stack[-1].append(None if atom.upper() == b"NIL" else bytes(atom))
                i = max(j, i + 1)
    while len(stack) > 1:  # a response cut short: what came is kept
        done = stack.pop()
        stack[-1].append(done)
    return stack[0]


def text(v: Value) -> str:
    """A value as text: empty for NIL, UTF-8 where the server sends it, else Latin-1."""
    if not isinstance(v, bytes):
        return ""
    try:
        return v.decode()
    except UnicodeDecodeError:
        return v.decode("latin-1")


def number(v: Value, default: int = 0) -> int:
    try:
        return int(v) if isinstance(v, bytes) else default
    except ValueError:
        return default


def fetched(lines: Sequence[bytes | bytearray]) -> list[dict[str, Value]]:
    """Each message a FETCH response gives, its items by name (`UID`, `FLAGS`, `BODY[]`…), from
    the response's lines: `n FETCH (…)`, a literal's bytes and the rest of its line apart."""
    out: list[dict[str, Value]] = []
    group: list[bytes | bytearray] = []

    def done() -> None:
        if not group:
            return
        values = parse(group)
        group.clear()
        if len(values) >= 3 and values[1] == b"FETCH" and isinstance(values[2], list):
            items = values[2]
            out.append(
                {
                    text(items[k]).upper(): items[k + 1]
                    for k in range(0, len(items) - 1, 2)
                    if isinstance(items[k], bytes)
                }
            )

    for line in lines:
        if isinstance(line, bytes) and re.match(rb"\d+ FETCH ", line):
            done()
        group.append(line)
    done()
    return out


def uid_set(uids: Iterable[int]) -> str:
    """UIDs as IMAP writes a set of them: `1:4,7,9:10`."""
    ordered = sorted(set(uids))
    out: list[str] = []
    i = 0
    while i < len(ordered):
        j = i
        while j + 1 < len(ordered) and ordered[j + 1] == ordered[j] + 1:
            j += 1
        out.append(str(ordered[i]) if i == j else f"{ordered[i]}:{ordered[j]}")
        i = j + 1
    return ",".join(out)


def uids_in(given: str) -> list[int]:
    """A UID set's UIDs: `41,43:45` is 41, 43, 44, 45. `*` isn't taken."""
    out: list[int] = []
    for part in given.split(","):
        lo, _, hi = part.strip().partition(":")
        if not lo.isdigit() or (hi and not hi.isdigit()):
            continue
        a, b = int(lo), int(hi or lo)
        out.extend(range(min(a, b), max(a, b) + 1))
    return out


def searched(lines: Sequence[bytes | bytearray]) -> list[int]:
    """The UIDs a `UID SEARCH` found (`SEARCH 3 7 9`, its MODSEQ left out)."""
    found: list[int] = []
    for line in lines:
        if isinstance(line, bytes) and line.startswith(b"SEARCH"):
            body = re.sub(rb"\(MODSEQ \d+\)", b"", line[6:])
            found.extend(int(x) for x in body.split() if x.isdigit())
    return found


def status(lines: Sequence[bytes | bytearray]) -> dict[str, int]:
    """What a SELECT says of the folder: `UIDVALIDITY`, `UIDNEXT`, `HIGHESTMODSEQ`, `EXISTS`."""
    out: dict[str, int] = {}
    for line in lines:
        if not isinstance(line, bytes):
            continue
        if m := re.search(rb"\[(UIDVALIDITY|UIDNEXT|HIGHESTMODSEQ) (\d+)\]", line):
            out[m.group(1).decode()] = int(m.group(2))
        elif m := re.match(rb"(\d+) EXISTS", line):
            out["EXISTS"] = int(m.group(1))
        elif re.search(rb"\[NOMODSEQ\]", line):
            out["NOMODSEQ"] = 1
    return out


def vanished(lines: Sequence[bytes | bytearray]) -> list[int]:
    """The UIDs QRESYNC says are gone (`VANISHED (EARLIER) 41,43:116`)."""
    gone: list[int] = []
    for line in lines:
        if isinstance(line, bytes) and line.startswith(b"VANISHED"):
            gone.extend(uids_in(line.split()[-1].decode()))
    return gone


def copied(lines: Sequence[bytes | bytearray]) -> dict[int, int]:
    """Each message's new UID from a COPY's or MOVE's `[COPYUID uidvalidity from to]` (RFC
    4315), the old UIDs paired with the new in order; empty when the server didn't say."""
    out: dict[int, int] = {}
    for line in lines:
        if isinstance(line, bytes) and (
            m := re.search(rb"\[COPYUID \d+ ([\d:,]+) ([\d:,]+)\]", line)
        ):
            out.update(
                zip(uids_in(m.group(1).decode()), uids_in(m.group(2).decode()), strict=False)
            )
    return out


def appended(lines: Sequence[bytes | bytearray]) -> int | None:
    """The UID an APPEND's `[APPENDUID uidvalidity uid]` (RFC 4315) gives; None without it."""
    for line in lines:
        if isinstance(line, bytes | bytearray) and (
            m := re.search(rb"\[APPENDUID \d+ (\d+)\]", line)
        ):
            return int(m.group(1))
    return None
