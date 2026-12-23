"""An XLSX's rows or columns inserted or deleted
(docs/nodes/documents/spreadsheets.md#changing-spreadsheets): the sheet's cells moved in its XML,
and every reference to them moved as Excel moves them (`formula_references`): formulas in every
sheet, defined names, charts' series, and the sheet's merged cells, conditional formats,
validations, links, ignored errors, protected ranges, filter, view, column widths, tables and
comments; the rest in `xlsx_shifting_more`. Pictures and charts stay where they're drawn."""

from __future__ import annotations

import re
from typing import Any

from lxml import etree  # pyright: ignore[reportAttributeAccessIssue] (compiled, no stubs)

from . import formula_references as refs
from . import xlsx_shifting_more as more
from .formula_references import COLUMN, MOST, ROW, letters, moved
from .spreadsheets import SpreadsheetError
from .xlsx_editing import _AREAS, _SHEET_FORMULAS, _numbered, address, set_cells, unshare
from .xlsx_package import Package, target_of

_ROW = re.compile(r"\d+$")  # a cell's row, taken off its address


def shift(pkg: Package, sheet: str, axis: str, at: int, count: int) -> str:
    """`count` rows or columns (`axis`) inserted before `at`, from 1, or deleted from it when
    `count` is negative; the sheet's name."""
    _, found = pkg.find(sheet)
    name = found.get("name", "")
    part = pkg.sheet_part(found)
    root = pkg.xml(part)
    tag = pkg.tag
    for other in pkg.sheets():
        there = pkg.sheet_part(other)
        if there in pkg.data:
            unshare(pkg.xml(there), tag)
    data = root.find(tag("sheetData"))
    if data is not None:
        _numbered(data, tag)
        _cells(data, tag, axis, at, count)
    for own, f in pkg.formulas():
        if f.text:
            f.text = refs.shift(f.text, own, name, axis, at, count)
    for f in root.iter(tag("f")):
        if f.get("ref"):
            _area(f, "ref", axis, at, count)
    for element in root.iter(*(tag(t) for t in _SHEET_FORMULAS)):
        if element.text:
            element.text = refs.shift(element.text, name, name, axis, at, count)
    for kind, key in _AREAS:
        for element in list(root.iter(tag(kind))):
            if element.get(key) is None:
                continue
            kept = _area(element, key, axis, at, count)
            if not kept or (kind == "mergeCell" and _one_cell(element.get(key))):
                if kind == "dimension":
                    element.set(key, "A1")
                elif kind in ("selection", "pane"):
                    element.attrib.pop(key)
                else:
                    more.drop(element)
    if axis == COLUMN:
        _widths(root, tag, at, count)
    headers = [_table(pkg, part, table, axis, at, count) for table in pkg.related(part, "/table")]
    for top, names in (h for h in headers if h):
        set_cells(pkg, name, top, at, [names])  # as Excel names a column it adds
    for notes in pkg.related(part, "/comments") + pkg.related(part, "/threadedComment"):
        for note in list(pkg.xml(notes).iter("{*}comment", "{*}threadedComment")):
            if note.get("ref") and not _area(note, "ref", axis, at, count):
                note.getparent().remove(note)
    more.move(pkg, part, name, axis, at, count)
    if axis == ROW and count < 0:
        for table, row in more.bare_tables(pkg, part):
            shift(pkg, sheet, ROW, row, 1)
            more.give_a_row(pkg, table)
    return name


def _area(element: Any, key: str, axis: str, at: int, count: int) -> bool:
    """An element's area moved; False when it's wholly deleted."""
    area = refs.shift_area(element.get(key), axis, at, count)
    if area is not None:
        element.set(key, area)
    return area is not None


def _one_cell(area: str) -> bool:
    """Whether an area is one cell (`B2`, `B2:B2`), which Excel doesn't keep merged."""
    ends = area.replace("$", "").split(":")
    return len(ends) == 1 or ends[0] == ends[1]


def _cells(data: Any, tag: Any, axis: str, at: int, count: int) -> None:
    rows = list(data.iter(tag("row")))
    if count > 0:
        if axis == ROW:
            last = int(rows[-1].get("r")) if rows else 0
        else:
            ends = (r[-1].get("r") for r in rows if len(r) and r[-1].tag == tag("c"))
            last = max((address(e)[1] for e in ends), default=0)
        if last > MOST[axis] - count:
            raise SpreadsheetError(
                "Inserting {count} would push cells past the sheet's end", count=count
            )
    for row in rows:
        r = int(row.get("r"))
        if axis == ROW:
            if r < at:
                continue
            span = moved(r, r, at, count, MOST[ROW])
            if span is None:
                data.remove(row)
                continue
            r = span[0]
            row.set("r", str(r))
            for cell in row.iter(tag("c")):
                cell.set("r", f"{_ROW.sub('', cell.get('r'))}{r}")
            continue
        row.attrib.pop("spans", None)
        for cell in list(row.iter(tag("c"))):
            c = address(cell.get("r"))[1]
            if c < at:
                continue
            span = moved(c, c, at, count, MOST[COLUMN])
            if span is None:
                row.remove(cell)
                continue
            cell.set("r", f"{letters(span[0])}{r}")


def _widths(root: Any, tag: Any, at: int, count: int) -> None:
    """Column widths moved with their columns."""
    for col in list(root.iter(tag("col"))):
        span = moved(int(col.get("min", 1)), int(col.get("max", 1)), at, count, MOST[COLUMN])
        if span is None:
            col.getparent().remove(col)
        else:
            col.set("min", str(span[0]))
            col.set("max", str(span[1]))
    for cols in list(root.iter(tag("cols"))):
        if not len(cols):
            root.remove(cols)


def _table(
    pkg: Package, sheet_part: str, part: str, axis: str, at: int, count: int
) -> tuple[int, list[str]] | None:
    """A table's area moved, a column added or taken out where columns are inserted or deleted
    within it, and a table wholly deleted taken out; the header row and the names of the columns
    added, for their header cells."""
    table = pkg.xml(part)
    (top, left), (_, right) = (address(e) for e in table.get("ref", "A1:A1").split(":"))
    if not _area(table, "ref", axis, at, count):
        _drop_table(pkg, sheet_part, part)
        return None
    for f in table.iter("{*}autoFilter"):
        _area(f, "ref", axis, at, count)
    columns = table.find("{*}tableColumns")
    if axis != COLUMN or columns is None:
        return None
    added: list[str] = []
    if count > 0 and left < at <= right:
        names = {c.get("name") for c in columns}
        ids = [int(c.get("id", 0)) for c in columns]
        for i in range(count):
            n = len(columns) + 1
            while f"Column{n}" in names:
                n += 1
            new = etree.Element(columns[0].tag)
            new.set("id", str(max(ids) + i + 1))
            new.set("name", f"Column{n}")
            names.add(f"Column{n}")
            added.append(f"Column{n}")
            columns.insert(at - left + i, new)
    elif count < 0:
        for c in range(min(right, at - count - 1), max(left, at) - 1, -1):
            columns.remove(columns[c - left])
    columns.set("count", str(len(columns)))
    return (top, added) if added and table.get("headerRowCount") != "0" else None


def _drop_table(pkg: Package, sheet_part: str, part: str) -> None:
    rels = pkg.rels(sheet_part)
    gone = {r.get("Id") for r in rels if target_of(sheet_part, r.get("Target", "")) == part}
    for r in list(rels):
        if r.get("Id") in gone:
            rels.remove(r)
    root = pkg.xml(sheet_part)
    for t in list(root.iter(pkg.tag("tablePart"))):
        if any(v in gone for k, v in t.attrib.items() if etree.QName(k).localname == "id"):
            t.getparent().remove(t)
    for holder in list(root.iter(pkg.tag("tableParts"))):
        holder.set("count", str(len(holder)))
        if not len(holder):
            root.remove(holder)
    pkg.remove(part)
