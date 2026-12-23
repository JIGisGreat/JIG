"""The rest of an XLSX's references moved as `xlsx_shifting` moves its cells
(docs/nodes/documents/spreadsheets.md#changing-spreadsheets): the areas of what newer Excel keeps in
its own extension (`x14` conditional formats and validations, sparklines; their formulas are moved
with every other, as `Package.formulas` gives them), page breaks, pivot tables' places and sources,
tables' formulas, comments' boxes (their VML anchors), and a table left without a data row given
one, as Excel keeps one. A holder emptied is taken out, as Excel's schema wants none empty."""

from __future__ import annotations

import re
from typing import Any

from lxml import etree  # pyright: ignore[reportAttributeAccessIssue] (compiled, no stubs)

from . import formula_references as refs
from .formula_references import COLUMN, MOST, ROW, moved
from .spreadsheets import SpreadsheetError
from .xlsx_editing import address
from .xlsx_package import Package, target_of

XM = "{http://schemas.microsoft.com/office/excel/2006/main}"
# What holds what's taken out, itself taken out once empty.
_HOLDERS = {
    "mergeCells", "dataValidations", "hyperlinks", "ignoredErrors", "protectedRanges",
    "rowBreaks", "colBreaks", "conditionalFormattings", "sparklineGroups", "ext", "extLst",
}  # fmt: skip
_TABLE_FORMULAS = ("{*}calculatedColumnFormula", "{*}totalsRowFormula")


def drop(item: Any) -> None:
    """An element taken out, its holder's count kept, and holders it leaves empty taken out too:
    a sparkline group with no sparklines, and the extension with nothing in it."""
    parent = item.getparent()
    parent.remove(item)
    while parent is not None:
        name = etree.QName(parent).localname
        if name == "sparklines" and not len(parent):
            parent = parent.getparent()  # its group goes with it
        elif name not in _HOLDERS or len(parent):
            if parent.get("count") is not None:
                parent.set("count", str(len(parent)))
            if parent.get("manualBreakCount") is not None:
                parent.set("manualBreakCount", str(sum(b.get("man") == "1" for b in parent)))
            return
        up = parent.getparent()
        if up is None:
            return
        up.remove(parent)
        parent = up


def move(pkg: Package, part: str, name: str, axis: str, at: int, count: int) -> None:
    """Everything here moved for sheet `name` (its part `part`); the sheet's tables are moved by
    `xlsx_shifting` before."""
    root = pkg.xml(part)
    _pivot_places(pkg, part, axis, at, count)
    for sqref in list(root.iter(f"{XM}sqref")):
        area = refs.shift_area(sqref.text or "", axis, at, count)
        if area is None:
            drop(sqref.getparent())  # the format, validation or sparkline it's of
        else:
            sqref.text = area
    _breaks(root, pkg.tag("rowBreaks" if axis == ROW else "colBreaks"), at, count)
    for sheet in pkg.sheets():
        there = pkg.sheet_part(sheet)
        for table in pkg.related(there, "/table") if there in pkg.data else []:
            for f in pkg.xml(table).iter(*_TABLE_FORMULAS):
                if f.text:
                    f.text = refs.shift(f.text, sheet.get("name"), name, axis, at, count)
    _pivot_sources(pkg, name, axis, at, count)
    for vml in pkg.related(part, "/vmlDrawing"):
        if vml in pkg.data and vml not in pkg.parsed:
            pkg.data[vml] = _boxes(pkg.data[vml].decode("latin-1"), axis, at, count).encode(
                "latin-1"
            )


def _breaks(root: Any, holder: str, at: int, count: int) -> None:
    """Page breaks of the axis moved with the row (or column) they're above (or left of), and
    taken out with it."""
    for breaks in list(root.iter(holder)):
        for brk in list(breaks):
            n = int(brk.get("id", 0)) + 1  # from 0, and the row after the break
            span = moved(n, n, at, count, MOST[ROW if holder.endswith("rowBreaks") else COLUMN])
            if span is None:
                drop(brk)
            else:
                brk.set("id", str(span[0] - 1))


def _pivot_places(pkg: Package, part: str, axis: str, at: int, count: int) -> None:
    """The sheet's pivot tables moved, one wholly deleted taken out; a change through one is
    refused, as Excel refuses it, as its rows are its data's."""
    for pivot in pkg.related(part, "/pivotTable"):
        root = pkg.xml(pivot)
        location = root.find("{*}location")
        if location is None or not location.get("ref"):
            continue
        ends = [address(e) for e in location.get("ref").split(":")]
        i = 0 if axis == ROW else 1
        lo, hi = ends[0][i], ends[-1][i]
        end = at - count - 1
        if (
            count > 0
            and lo < at <= hi
            or count < 0
            and not (end < lo or at > hi or at <= lo <= hi <= end)
        ):
            raise SpreadsheetError(
                "Rows and columns can't be inserted or deleted through pivot table {name}: move "
                "it or change its data",
                name=root.get("name", ""),
            )
        area = refs.shift_area(location.get("ref"), axis, at, count)
        if area is not None:
            location.set("ref", area)
            continue
        rels = pkg.rels(part)
        for r in list(rels):
            if target_of(part, r.get("Target", "")) == pivot:
                rels.remove(r)
        pkg.remove(pivot)


def _pivot_sources(pkg: Package, name: str, axis: str, at: int, count: int) -> None:
    """Pivot caches' sources on the sheet moved; one by a defined name follows the name. One
    wholly deleted is left, for Excel to say so as it refreshes."""
    for part in [p for p in pkg.data if p.startswith("xl/pivotCache/pivotCacheDefinition")]:
        for source in pkg.xml(part).iter("{*}worksheetSource"):
            if source.get("ref") and source.get("sheet", "").casefold() == name.casefold():
                area = refs.shift_area(source.get("ref"), axis, at, count)
                if area is not None:
                    source.set("ref", area)


# Any prefix: Excel writes v: and x:, openpyxl ns0: and ns2:.
_SHAPE = re.compile(r"<(?:\w+:)?shape\b[^>]*>.*?</(?:\w+:)?shape>", re.S)
_ANCHOR = re.compile(r"(<(?:\w+:)?Anchor>)([^<]*)(</(?:\w+:)?Anchor>)")


def _boxes(vml: str, axis: str, at: int, count: int) -> str:
    """Comments' boxes in a VML drawing moved with their cells, kept beside them, and taken out
    with them. Read as text, as Excel's VML isn't always XML."""
    tag = "Row" if axis == ROW else "Column"
    own = re.compile(rf"(<(?:\w+:)?{tag}>)(\d+)(</(?:\w+:)?{tag}>)")
    sides = (2, 6) if axis == ROW else (0, 4)  # the anchor's top and bottom, or left and right

    def shape(m: re.Match) -> str:
        text = m[0]
        cell = own.search(text)
        if not re.search(r"ObjectType=[\"']Note[\"']", text) or cell is None:
            return text
        n = int(cell[2]) + 1
        span = moved(n, n, at, count, MOST[axis])
        if span is None:
            return ""
        by = span[0] - n

        def anchor(a: re.Match) -> str:
            numbers = [int(x) for x in a[2].split(",")]
            for i in sides:
                numbers[i] = max(numbers[i] + by, 0)
            return a[1] + ", ".join(map(str, numbers)) + a[3]

        text = _ANCHOR.sub(anchor, text) if by else text
        return own.sub(lambda c: f"{c[1]}{span[0] - 1}{c[3]}", text, count=1)

    return _SHAPE.sub(shape, vml)


def bare_tables(pkg: Package, part: str) -> list[tuple[str, int]]:
    """The sheet's tables left without a data row, and the row one goes in, the lowest first."""
    out = []
    for table in pkg.related(part, "/table"):
        root = pkg.xml(table)
        (top, _), (bottom, _) = (address(e) for e in root.get("ref", "A1:A1").split(":"))
        header = 0 if root.get("headerRowCount") == "0" else 1
        if bottom - top + 1 < header + int(root.get("totalsRowCount", 0)) + 1:
            out.append((table, top + header))
    return sorted(out, key=lambda t: -t[1])


def give_a_row(pkg: Package, table: str) -> None:
    """A table its row inserted under its header: its area header, the row and totals."""
    root = pkg.xml(table)
    (top, left), (_, right) = (address(e) for e in root.get("ref", "A1:A1").split(":"))
    header = 0 if root.get("headerRowCount") == "0" else 1
    last = top + header + int(root.get("totalsRowCount", 0))
    root.set("ref", f"{refs.letters(left)}{top}:{refs.letters(right)}{last}")
    for f in root.iter("{*}autoFilter"):
        f.set("ref", f"{refs.letters(left)}{top}:{refs.letters(right)}{top + header}")
