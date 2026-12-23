"""References in formulas moved as a sheet's cells move
(docs/nodes/documents/spreadsheets.md#changing-spreadsheets): rows or columns inserted or deleted, a
sheet deleted, a shared formula written out for each of its cells. Formulas are in Excel's notation,
as an XLSX keeps them (no `=`); a reference is found by a pattern that passes over text in quotes,
functions (LOG10( isn't a cell) and a table's columns ([Price]), as LibreOffice moves them: a
reference past the change moves with it, a range across it grows or shrinks, and one wholly deleted
is #REF!."""

from __future__ import annotations

import re
from collections.abc import Callable
from functools import cache

ROW, COLUMN = "row", "column"
MOST = {ROW: 1_048_576, COLUMN: 16_384}
_REF = "#REF!"
_TOKEN = re.compile(
    r"""
    (?P<text>"(?:[^"]|"")*")
    |(?P<ref>
        (?P<sheet>(?P<book>\[\d+\])?(?:'(?:[^']|'')+'|[^\W\d][\w.]*)!)?
        (?:
            (?P<c1>\$?[A-Za-z]{1,3})(?P<r1>\$?\d+)(?::(?P<c2>\$?[A-Za-z]{1,3})(?P<r2>\$?\d+))?
            |(?P<cc1>\$?[A-Za-z]{1,3}):(?P<cc2>\$?[A-Za-z]{1,3})
            |(?P<rr1>\$?\d+):(?P<rr2>\$?\d+)
        )
        (?![\w.(!\[])
    )
    |(?P<bracket>\[(?:[^\[\]]|\[[^\]]*\])*\])
    |(?P<number>\d+(?:\.\d*)?(?:[eE][+-]?\d+)?)
    |(?P<word>[^\W\d][\w.]*)
    """,
    re.X,
)


@cache
def column(letters: str) -> int:
    """A column's number from 1: A is 1, AA 27."""
    n = 0
    for ch in letters.upper():
        n = n * 26 + ord(ch) - 64
    return n


@cache
def letters(n: int) -> str:
    """A column's letters, by its number from 1."""
    out = ""
    while n:
        n, r = divmod(n - 1, 26)
        out = chr(65 + r) + out
    return out


def sheet_named(prefix: str) -> str:
    """A reference's sheet, `'It''s'!` as It's."""
    name = prefix[:-1]
    return name[1:-1].replace("''", "'") if name.startswith("'") else name


def _number(end: str, axis: str) -> int:
    """A reference's row or column by its text, `$B` or `7`, from 1."""
    bare = end.lstrip("$")
    return int(bare) if axis == ROW else column(bare.upper())


def _with(end: str, n: int, axis: str) -> str:
    """A reference's row or column `end` moved to `n`, its $ kept."""
    return ("$" if end[0] == "$" else "") + (str(n) if axis == ROW else letters(n))


def moved(lo: int, hi: int, at: int, count: int, most: int) -> tuple[int, int] | None:
    """A span lo..hi as `count` rows or columns are inserted at `at` (deleted when negative),
    None when it's wholly deleted or pushed off the sheet."""
    if count > 0:
        lo, hi = lo + count * (lo >= at), min(hi + count * (hi >= at), most)
        return (lo, hi) if lo <= most else None
    end = at - count - 1
    lo = lo if lo < at else at if lo <= end else lo + count
    hi = hi if hi < at else at - 1 if hi <= end else hi + count
    return (lo, hi) if lo <= hi else None


def _each(formula: str, change: Callable[[re.Match], str]) -> str:
    return _TOKEN.sub(lambda m: change(m) if m["ref"] else m[0], formula)


def _pairs(m: re.Match) -> list[tuple[str, str, str]]:
    """A reference's ends by axis: (axis, first, last), the last its first for one cell."""
    if m["c1"]:
        return [(COLUMN, m["c1"], m["c2"] or m["c1"]), (ROW, m["r1"], m["r2"] or m["r1"])]
    if m["cc1"]:
        return [(COLUMN, m["cc1"], m["cc2"])]
    return [(ROW, m["rr1"], m["rr2"])]


def _written(m: re.Match, ends: dict[str, tuple[str, str]]) -> str:
    sheet = m["sheet"] or ""
    if m["c1"]:
        first = ends[COLUMN][0] + ends[ROW][0]
        return sheet + (first + ":" + ends[COLUMN][1] + ends[ROW][1] if m["c2"] else first)
    axis = COLUMN if m["cc1"] else ROW
    return f"{sheet}{ends[axis][0]}:{ends[axis][1]}"


def _valid(m: re.Match) -> bool:
    """A match is a reference only within the sheet's bounds: ZZZ1 is a name."""
    return all(_number(e, a) <= MOST[a] for a, first, last in _pairs(m) for e in (first, last))


def shift(formula: str, own: str | None, target: str, axis: str, at: int, count: int) -> str:
    """`formula`, in sheet `own` (None for a defined name's or a chart's), with its references to
    sheet `target` moved as inserting `count` rows or columns at `at` (from 1) moves cells, or
    deleting them when `count` is negative."""
    target = target.casefold()
    at_home = own is not None and own.casefold() == target
    if not at_home and target not in formula.casefold():
        return formula  # nothing in it names the sheet

    def change(m: re.Match) -> str:
        ours = sheet_named(m["sheet"]).casefold() == target if m["sheet"] else at_home
        if m["book"] or not ours:
            return m[0]
        pairs = _pairs(m)
        last = next((e[2] for e in pairs if e[0] == axis), None)
        if last is None or _number(last, axis) < at or not _valid(m):
            return m[0]  # before the change, or not of its axis
        ends: dict[str, tuple[str, str]] = {}
        for a, first, last in pairs:
            if a != axis:
                ends[a] = (first, last)
                continue
            span = moved(_number(first, a), _number(last, a), at, count, MOST[a])
            if span is None:
                return (m["sheet"] or "") + _REF
            ends[a] = (_with(first, span[0], a), _with(last, span[1], a))
        return _written(m, ends)

    return _each(formula, change)


def drop_sheet(formula: str, name: str) -> str:
    """`formula` with its references to the deleted sheet `name` as #REF!, as Excel has it."""
    name = name.casefold()

    def change(m: re.Match) -> str:
        sheet = m["sheet"]
        if sheet and not m["book"] and sheet_named(sheet).casefold() == name:
            return _REF
        return m[0]

    return _each(formula, change)


def translate(formula: str, rows: int, columns: int) -> str:
    """`formula` as copied `rows` down and `columns` across: its relative references moved, as
    a shared formula's cells each have it; one moved off the sheet is #REF!."""
    by = {ROW: rows, COLUMN: columns}

    def change(m: re.Match) -> str:
        if not _valid(m):
            return m[0]
        ends: dict[str, tuple[str, str]] = {}
        for a, first, last in _pairs(m):
            pair = []
            for end in (first, last):
                n = _number(end, a) + (0 if end[0] == "$" else by[a])
                if not 1 <= n <= MOST[a]:
                    return (m["sheet"] or "") + _REF
                pair.append(_with(end, n, a))
            ends[a] = (pair[0], pair[1])
        return _written(m, ends)

    return _each(formula, change)


def shift_area(area: str, axis: str, at: int, count: int) -> str | None:
    """An area of the sheet's own (`B2:D9`, `B2`, `A:C`, a list of them by spaces, as sqref has
    it) moved as `shift` moves a reference; None when it's wholly deleted."""
    kept = [shift(a, "", "", axis, at, count) for a in area.split()]
    kept = [a for a in kept if a != _REF]
    return " ".join(kept) or None
