"""A sheet's rows sorted in an XLSX or XLSM (docs/nodes/documents/spreadsheets.md#sorting-and-
filtering), as LibreOffice Calc sorts them: by one or more columns in turn, each ascending or
descending, numbers (dates and times too) before text, text without regard to case, empty cells
last either way, rows that are equal kept in their order. The cells move with their styles and
formulas, each formula's relative references moved as copying it would move them, so a row's
formula still reads its own row; references from elsewhere stay where they were, as Calc's do
unless told to follow. Row heights, comments and links stay where they are."""

from __future__ import annotations

from bisect import bisect_left
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any

from lxml import etree  # pyright: ignore[reportAttributeAccessIssue] (compiled, no stubs)

from . import spreadsheets
from .formula_references import column, letters, translate
from .spreadsheets import SpreadsheetError
from .xlsx_editing import _numbered as numbered
from .xlsx_editing import address, unshare
from .xlsx_package import Package

_EPOCH = datetime(1899, 12, 30)
_DIGITS = "0123456789"
_DIRECTIONS = {"asc": False, "ascending": False, "desc": True, "descending": True}


def values(path: Path, sheet: str) -> list[list[Any]]:
    """A sheet's cells as calamine reads them, from A1, every row and column there."""
    book = spreadsheets.open_book(path)
    try:
        index = spreadsheets.sheet_index(book.sheets_metadata, sheet)
        grid = spreadsheets.open_sheet(book, index, path).to_python(skip_empty_area=False)
    finally:
        book.close()
    spreadsheets.with_errors(grid, spreadsheets.error_cells(path, index), (0, 0))
    return grid


def used(grid: list[list[Any]]) -> tuple[int, int, int, int]:
    """The cells in use: first and last row, first and last column, from 0; (0, -1, 0, -1) for
    a sheet with none."""
    rows = [r for r, row in enumerate(grid) if any(v not in ("", None) for v in row)]
    if not rows:
        return 0, -1, 0, -1
    columns = [c for r in rows for c, v in enumerate(grid[r]) if v not in ("", None)]
    return rows[0], rows[-1], min(columns), max(columns)


def area(grid: list[list[Any]], text: str) -> tuple[int, int, int, int]:
    """A range's first and last row and column from 0 (A1 notation, its open ends the cells in
    use); empty is every cell in use."""
    top, bottom, left, right = used(grid)
    if not text.strip():
        return top, bottom, left, right
    r0, c0, r1, c1 = spreadsheets.parse_range(text)
    if ":" not in text:  # one cell: from it to the end of the cells in use
        return r0, max(bottom, r0), c0, max(right, c0)
    return r0, bottom if r1 is None else r1, c0, right if c1 is None else c1


def _text(v: Any) -> str:
    return "" if v is None else str(v).strip()


def keys(by: Any, header: list[Any], left: int, right: int) -> list[tuple[int, bool]]:
    """What to sort by, each a column from 0 and whether it's descending: text such as `C, A
    desc` (a column by its letters, or by its header's name), or a list of `{column,
    descending}`. Each must be within the columns sorted."""
    if isinstance(by, str):
        parts = [p.strip() for p in by.split(",") if p.strip()]
        items: list[tuple[str, bool]] = []
        for p in parts:
            *name, last = p.split()
            if name and last.casefold() in _DIRECTIONS:
                items.append((" ".join(name), _DIRECTIONS[last.casefold()]))
            else:
                items.append((p, False))
    elif isinstance(by, list):
        items = [
            (str(k.get("column", "")), bool(k.get("descending")))
            if isinstance(k, dict)
            else (str(k), False)
            for k in by
        ]
    else:
        raise SpreadsheetError("By is the columns to sort by, as C, A desc")
    names = {_text(v).casefold(): left + i for i, v in enumerate(header) if _text(v)}
    out: list[tuple[int, bool]] = []
    for name, descending in items:
        found = names.get(name.strip().casefold())
        if found is None and name.strip().isalpha() and len(name.strip()) <= 3:
            found = column(name.strip().upper()) - 1
        if found is None or not left <= found <= right:
            raise SpreadsheetError(
                "There's no column {column} in the cells sorted, {first} to {last}",
                column=name,
                first=letters(left + 1),
                last=letters(right + 1),
            )
        out.append((found, descending))
    if not out:
        raise SpreadsheetError("No column to sort by was given")
    return out


def _key(v: Any) -> tuple[int, Any]:
    """A cell's place in an ascending sort: numbers (true and false as 1 and 0, dates and times
    as the days they are) before text, which is compared without regard to case."""
    kind = type(v)
    if kind is float or kind is int:
        return 0, v
    if kind is bool:
        return 0, int(v)
    if isinstance(v, datetime):
        return 0, (v - _EPOCH).total_seconds() / 86400
    if isinstance(v, date):
        return 0, (v - _EPOCH.date()).days
    if isinstance(v, time):
        return 0, (v.hour * 3600 + v.minute * 60 + v.second) / 86400
    if isinstance(v, timedelta):
        return 0, v.total_seconds() / 86400
    return 1, str(v).casefold()


def order(grid: list[list[Any]], rows: range, by: list[tuple[int, bool]]) -> list[int]:
    """The rows in their sorted order, each by its place from 0: sorted by the last key first,
    then each before it, as a sort that keeps equal rows' order does several keys."""
    out = list(rows)
    for c, descending in reversed(by):

        def cell(r: int, c: int = c) -> Any:
            row = grid[r] if r < len(grid) else []
            return row[c] if c < len(row) else None

        filled = [r for r in out if cell(r) not in ("", None)]
        empty = [r for r in out if cell(r) in ("", None)]
        filled.sort(key=lambda r: _key(cell(r)), reverse=descending)
        out = filled + empty
    return out


def sort(
    pkg: Package, grid: list[list[Any]], sheet: str, cells: str, by: Any, header: bool
) -> tuple[str, int, tuple[int, int, int, list[int]] | None]:
    """The rows of `cells` (A1 notation; empty, those in use) sorted by `by`, the first row left
    where it is with `header`; the sheet's name, how many rows were sorted, and what moved: the
    first row, the first and last column, and the row each came from, or None."""
    top, bottom, left, right = area(grid, cells)
    first = top + 1 if header else top
    head = grid[top] if header and top < len(grid) else []
    by_columns = keys(by, head[left : right + 1], left, right)
    if bottom - first < 1 or right < left:
        return pkg.find(sheet)[1].get("name", ""), max(bottom - first + 1, 0), None
    new = order(grid, range(first, bottom + 1), by_columns)
    _, found = pkg.find(sheet)
    _move(pkg, pkg.sheet_part(found), first, left, right, new)
    return found.get("name", ""), len(new), (first, left, right, new)


def _refused(root: Any, tag: Any, top: int, bottom: int, left: int, right: int) -> None:
    """Merged cells and array formulas across the rows sorted, which Calc refuses too."""
    for merged in root.iter(tag("mergeCell")):
        ends = [address(e) for e in merged.get("ref", "A1").split(":")]
        rows = [e[0] - 1 for e in ends]
        cols = [e[1] - 1 for e in ends]
        if min(rows) <= bottom and max(rows) >= top and min(cols) <= right and max(cols) >= left:
            raise SpreadsheetError(
                "The cells sorted have merged cells ({cells}), which can't be sorted",
                cells=merged.get("ref"),
            )
    for f in root.iter(tag("f")):
        if f.get("t") == "array":
            r, c = address(f.getparent().get("r"))
            if top <= r - 1 <= bottom and left <= c - 1 <= right:
                raise SpreadsheetError(
                    "The cells sorted have an array formula ({cell}), which can't be sorted",
                    cell=f.getparent().get("r"),
                )


def _move(pkg: Package, part: str, first: int, left: int, right: int, new: list[int]) -> None:
    """Each row `new[i]` of the columns from `left` to `right` (from 0) moved to row `first +
    i`, its cells' formulas moved as far."""
    root = pkg.xml(part)
    tag = pkg.tag
    data = root.find(tag("sheetData"))
    if data is None:
        return
    numbered(data, tag)
    if any(f.get("t") == "shared" for f in root.iter(tag("f"))):
        unshare(root, tag)
    bottom = first + len(new) - 1
    _refused(root, tag, first, bottom, left, right)
    by_row = {int(r.get("r")) - 1: r for r in data.iter(tag("row"))}
    if _whole(by_row, first, bottom, left, right):
        _move_rows(data, by_row, first, new, tag)
    else:
        _move_cells(data, by_row, first, left, right, new, tag)
    for state in list(root.iter(tag("sortState"))):
        state.getparent().remove(state)


def _ends(ref: str) -> tuple[int, str]:
    """A cell's column letters, ordered as the columns are: by length, then alphabetically."""
    text = ref.rstrip(_DIGITS)
    return len(text), text


def _whole(by_row: dict[int, Any], first: int, bottom: int, left: int, right: int) -> bool:
    """Whether the rows sorted have no cells outside the columns sorted, so whole rows move."""
    lo, hi = _ends(letters(left + 1)), _ends(letters(right + 1))
    for r in range(first, bottom + 1):
        row = by_row.get(r)
        # A row's cells are in order, so its first and last say where they all are.
        if (
            row is not None
            and len(row)
            and not (lo <= _ends(row[0].get("r", "")) and _ends(row[-1].get("r", "")) <= hi)
        ):
            return False
    return True


def _move_rows(data: Any, by_row: dict[int, Any], first: int, new: list[int], tag: Any) -> None:
    """Whole rows moved, each row's own height and look staying where it was."""
    bottom = first + len(new) - 1
    places = [by_row.get(r) for r in range(first, bottom + 1)]
    looks = [None if e is None else dict(e.attrib) for e in places]
    body: list[Any] = []
    f_tag = tag("f")
    for i, source in enumerate(new):
        target = first + i
        row, look = by_row.get(source), looks[i]
        if row is None:
            if look is not None:
                row = etree.Element(tag("row"))
                row.attrib.update(look)
                body.append(row)
            continue
        row.attrib.clear()
        row.attrib.update(look or {})
        row.set("r", str(target + 1))
        row.attrib.pop("spans", None)
        n = str(target + 1)
        for cell in row:
            if (ref := cell.get("r")) is not None:
                cell.set("r", ref.rstrip(_DIGITS) + n)
        if target != source:
            for f in row.iter(f_tag):
                if f.text:
                    f.text = translate(f.text, target - source, 0)
        body.append(row)
    rows = list(data)
    before = [e for e in rows if int(e.get("r", "0")) - 1 < first]
    after = [e for e in rows if int(e.get("r", "0")) - 1 > bottom]
    for e in rows:
        data.remove(e)
    data.extend(before + body + after)


def _move_cells(
    data: Any,
    by_row: dict[int, Any],
    first: int,
    left: int,
    right: int,
    new: list[int],
    tag: Any,
) -> None:
    """The cells of the columns sorted moved from row to row, the rest staying."""
    bottom = first + len(new) - 1
    numbers = sorted(by_row)
    taken: dict[int, list[tuple[int, Any]]] = {}
    for r in range(first, bottom + 1):
        row = by_row.get(r)
        if row is None:
            continue
        for cell in list(row.iter(tag("c"))):
            c = address(cell.get("r"))[1] - 1
            if left <= c <= right:
                row.remove(cell)
                taken.setdefault(r, []).append((c, cell))
    for i, source in enumerate(new):
        target = first + i
        moving = taken.get(source, [])
        if not moving:
            continue
        row = by_row.get(target)
        if row is None:
            row = _row(data, by_row, numbers, target, tag)
        row.attrib.pop("spans", None)
        for c, cell in moving:
            cell.set("r", f"{letters(c + 1)}{target + 1}")
            if target != source:
                for f in cell.iter(tag("f")):
                    if f.text:
                        f.text = translate(f.text, target - source, 0)
        kept = [(address(c.get("r"))[1] - 1, c) for c in row.iter(tag("c"))]
        for _, c in kept:
            row.remove(c)
        # Cells first, in order; what isn't a cell (an extension) stays after them.
        for k, (_, c) in enumerate(sorted(kept + moving, key=lambda x: x[0])):
            row.insert(k, c)


def _row(data: Any, by_row: dict[int, Any], numbers: list[int], r: int, tag: Any) -> Any:
    """Row `r` (from 0) made where it goes among the rows there, `numbers` theirs in order."""
    row = etree.Element(tag("row"))
    row.set("r", str(r + 1))
    at = bisect_left(numbers, r)
    if at:
        by_row[numbers[at - 1]].addnext(row)
    else:
        data.insert(0, row)
    by_row[r] = row
    numbers.insert(at, r)
    return row
