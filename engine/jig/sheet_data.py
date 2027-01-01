"""A sheet's data sorted, filtered and brought in from a CSV
(docs/nodes/documents/spreadsheets.md#sorting-and-filtering), each giving the file's new bytes,
nothing written to disk here, as `spreadsheet_editing`'s changes do. Sorting and filtering are an
XLSX's or XLSM's (`sheet_sorting`, `sheet_filters`); a CSV goes into an ODS's sheet too. The
values an AutoFilter lists for a column are read from the sheet the editor is shown
(`spreadsheet_view`), so they're the cells' text as it shows."""

from __future__ import annotations

import csv
import io
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path
from typing import Any

from . import (
    matching,
    ods_editing,
    sheet_filters,
    sheet_sorting,
    spreadsheet_view,
    xlsx_editing,
    xlsx_writing,
)
from .formula_references import letters
from .ods_writing import rewrite
from .spreadsheet_editing import COMPUTES, _xlsx, computed, kind
from .spreadsheet_writing import grid, sheet_name
from .spreadsheets import SpreadsheetError
from .table_rows import delimiter as find_delimiter
from .table_rows import numbers
from .xlsx_package import Package

_EPOCH = datetime(1899, 12, 30)
# The encodings as the CSV dialog names them.
_ENCODINGS = {
    "utf-8": "UTF-8",
    "cp1252": "Windows-1252",
    "utf-16": "UTF-16",
    "latin-1": "ISO-8859-1",
}
# The most distinct values a column's AutoFilter lists.
MOST_VALUES = 10_000


def _xlsx_only(path: Path, doing: str) -> None:
    if kind(path) not in COMPUTES:
        raise SpreadsheetError(
            "JIG {doing} an XLSX's or XLSM's cells, not {name}'s", doing=doing, name=path.name
        )


def sort(path: Path, sheet: str, cells: str, by: Any, header: bool) -> tuple[bytes, str, int]:
    """The rows of `cells` sorted (`sheet_sorting.sort`); the bytes, the sheet's name and how
    many rows were sorted."""
    _xlsx_only(path, "sorts")
    values = sheet_sorting.values(path, sheet)

    def change(pkg: Package) -> tuple[str, int]:
        name, count, moved = sheet_sorting.sort(pkg, values, sheet, cells, by, header)
        if moved is not None:
            _filter_again(pkg, path, sheet, *moved)
        return name, count

    data, (name, count) = _xlsx(path, change)
    return data, name, count


def _filter_again(
    pkg: Package,
    path: Path,
    sheet: str,
    first: int,
    left: int,
    right: int,
    new: list[int],
) -> None:
    """The rows hidden by a sheet's AutoFilter worked out again once `sheet_sorting.sort` has
    moved them, from the file at `path`, as it was before. Where the filter has a column JIG can't
    read (Excel's by colour, say), each row stays hidden or shown as it moves."""
    tag = pkg.tag
    root = pkg.xml(pkg.sheet_part(pkg.find(sheet)[1]))
    auto = root.find(tag("autoFilter"))
    data = root.find(tag("sheetData"))
    if auto is None or data is None:
        return
    _, found = spreadsheet_view.sheet(path, sheet)
    ref, own = sheet_filters.read(auto)
    top, bottom, start, _ = sheet_sorting.area(found.cells, ref)
    columns = {start + c: f for c, f in own.items()}

    def source(r: int, c: int) -> int:
        """The row the cell now at `r`, `c` was in."""
        return new[r - first] if 0 <= r - first < len(new) and left <= c <= right else r

    if len(columns) < len(auto.findall(tag("filterColumn"))):
        was = {
            int(r.get("r")) - 1 for r in data.iter(tag("row")) if r.get("hidden") in ("1", "true")
        }
        _show(data, tag, top + 1, bottom, lambda r: source(r, left) not in was)
        return
    _show(data, tag, top + 1, bottom, _passing(found, columns, source))


def _passing(
    found: Any,
    columns: dict[int, sheet_filters.Criterion],
    source: Callable[[int, int], int],
) -> Callable[[int], bool]:
    """Whether a row passes every column's filter, its cells read from `source`'s rows."""

    def passes(r: int, c: int, f: sheet_filters.Criterion) -> bool:
        at = source(r, c)
        row = found.cells[at] if at < len(found.cells) else []
        value = row[c] if c < len(row) else None
        return sheet_filters.passes(f, spreadsheet_view.text_at(found, at, c), value)

    return lambda r: all(passes(r, c, f) for c, f in columns.items())


# ── Filtering ────────────────────────────────────────────────────────────────


def filter(
    path: Path, sheet: str, cells: str, filters: Any, remove: bool
) -> tuple[bytes, str, int]:
    """The sheet's AutoFilter set on `cells` (empty: the one there, or the cells in use), the
    first row its header, with `filters` by column, the rows that don't pass hidden; or with
    `remove`, taken out and its rows shown. The bytes, the sheet's name and the rows hidden."""
    _xlsx_only(path, "filters")
    name, found = spreadsheet_view.sheet(path, sheet)
    pkg = Package(path)
    index, element = pkg.find(sheet)
    root = pkg.xml(pkg.sheet_part(element))
    tag = pkg.tag
    data = root.find(tag("sheetData"))
    if data is None:
        raise SpreadsheetError("Sheet {sheet} has no cells to filter", sheet=name)
    xlsx_editing._numbered(data, tag)
    there = root.find(tag("autoFilter"))
    old = sheet_filters.read(there)[0] if there is not None else ""
    if remove or (not cells.strip() and not old and not found.cells):
        if old:
            _show(data, tag, *sheet_sorting.area(found.cells, old)[:2], None)
        sheet_filters.put(root, tag, None)
        sheet_filters.name_range(pkg.book, tag, index, name, None)
        return pkg.save(), name, 0
    top, bottom, left, right = sheet_sorting.area(found.cells, cells or old)
    if bottom < top or right < left:
        raise SpreadsheetError("Sheet {sheet} has no cells to filter", sheet=name)
    head = [
        found.cells[top][c] if c < len(found.cells[top]) else None for c in range(left, right + 1)
    ]
    columns = sheet_filters.criteria(filters, head, left, right)
    ref = f"{letters(left + 1)}{top + 1}:{letters(right + 1)}{bottom + 1}"
    if old and old != ref:
        _show(data, tag, *sheet_sorting.area(found.cells, old)[:2], None)

    shown = _passing(found, columns, lambda r, c: r)

    hidden = _show(data, tag, top + 1, bottom, shown)
    sheet_filters.put(root, tag, sheet_filters.element(tag, ref, columns, left))
    sheet_filters.name_range(pkg.book, tag, index, name, ref)
    return pkg.save(), name, hidden


def _show(data: Any, tag: Any, first: int, last: int, shown: Any) -> int:
    """Rows `first` to `last` (from 0) hidden where `shown(r)` is false, the rest shown; every
    one shown when `shown` is None. How many are hidden."""
    by_row = {int(r.get("r")) - 1: r for r in data.iter(tag("row"))}
    numbers_ = sorted(by_row)
    hidden = 0
    for r in range(first, last + 1):
        row = by_row.get(r)
        if shown is None or shown(r):
            if row is not None:
                row.attrib.pop("hidden", None)
            continue
        hidden += 1
        if row is None:
            row = sheet_sorting._row(data, by_row, numbers_, r, tag)
        row.set("hidden", "1")
    return hidden


def filter_values(path: Path, sheet: str, col: int, query: str = "") -> dict[str, Any]:
    """What a column's AutoFilter lists: each text its cells show, once, in sorted order, and
    whether its rows pass the column's own filter; `empty`, whether there are empty cells and
    whether they pass; `more`, past `MOST_VALUES`. With `query`, only the values it finds, as
    the app's other searches do (`matching.matches`), among all the column's."""
    _, found = spreadsheet_view.sheet(path, sheet)
    auto = spreadsheet_view.auto_filter(found.layout)
    if auto is None or not auto["left"] <= col <= auto["right"]:
        raise SpreadsheetError("Column {column} has no AutoFilter", column=letters(col + 1))
    own = auto["columns"].get(str(col))
    seen: dict[str, Any] = {}
    empty = False
    for r in range(auto["top"] + 1, auto["bottom"] + 1):
        row = found.cells[r] if r < len(found.cells) else []
        value = row[col] if col < len(row) else None
        if value is None or value == "":
            empty = True
            continue
        text = spreadsheet_view.text_at(found, r, col)
        folded = text.casefold()
        if folded not in seen and len(seen) < MOST_VALUES + 1 and matching.matches(query, text):
            seen[folded] = (text, value)
    listed = sorted(seen.values(), key=lambda tv: sheet_sorting._key(tv[1]))
    return {
        "values": [
            {"text": t, "shown": own is None or sheet_filters.passes(own, t, v)}
            for t, v in listed[:MOST_VALUES]
        ],
        "empty": {"shown": own is None or sheet_filters.passes(own, "", None)} if empty else None,
        "more": len(listed) > MOST_VALUES,
        "filter": None if own is None else sheet_filters.plain(own),
    }


# ── A CSV brought in ─────────────────────────────────────────────────────────


def decoded(data: bytes, encoding: str) -> str:
    """A CSV's bytes as text: in `encoding`, else by its byte-order mark, else UTF-8, else
    Windows-1252, the two a CSV is most often in."""
    if encoding.strip():
        try:
            return data.decode(encoding.strip()).removeprefix("\ufeff")
        except LookupError as e:
            raise SpreadsheetError("There's no encoding {encoding}", encoding=encoding) from e
        except UnicodeDecodeError as e:
            named = _ENCODINGS.get(encoding.strip().lower(), encoding)
            raise SpreadsheetError("The file isn't in {encoding}", encoding=named) from e
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def csv_rows(text: str, delimiter: str) -> list[list[Any]]:
    """A CSV's rows as a sheet takes them, an empty line an empty row: a column of numbers as
    numbers (its first row, a header, not deciding it), as Parse CSV reads one; the rest text,
    never a formula."""
    reader = csv.reader(io.StringIO(text), delimiter=find_delimiter(delimiter, text))
    try:
        rows = list(reader)
    except csv.Error as e:
        raise SpreadsheetError("The CSV can't be read: {error}", error=e) from e
    while rows and not any(c.strip() for c in rows[-1]):
        rows.pop()
    width = max((len(r) for r in rows), default=0)
    typed = numbers(rows, width, skip=1)
    return [
        [None if v == "" or v is None else v for v in row[: len(rows[i])]]
        for i, row in enumerate(typed)
    ]


def import_csv(path: Path, rows: list[list[Any]], sheet: str, cell: str) -> tuple[bytes, str, int]:
    """`rows` set from `cell` of a sheet, which is added at the end when the workbook hasn't one
    of that name, whatever its case (a number is a name here: sheet "1" isn't the first sheet);
    the bytes, the sheet's name and how many rows."""
    top, left = xlsx_editing.address(cell or "A1")
    table, _ = grid(rows, False, False)
    if kind(path) == "ods":
        found: list[str] = []

        def change(root: Any) -> Any:
            names = [t.get(ods_editing.NAME) for t in ods_editing.spreadsheet(root)]
            names = [n for n in names if n is not None]
            to = _named(names, sheet)
            if to is None:
                to = sheet_name(sheet)
                root = ods_editing.add_sheet(root, to, 1 << 30)
            found.append(ods_editing.find(root, to).get(ods_editing.NAME, ""))
            return ods_editing.set_cells(root, to, top, left, table)

        return rewrite(path, change), found[0], len(rows)
    pkg = Package(path)
    names = [s.get("name", "") for s in pkg.sheets()]
    to = _named(names, sheet)
    if to is None:
        name = sheet_name(sheet)
        pkg.add_sheet(name, 1 << 30)
        part = pkg.sheet_part(pkg.find(name)[1])
        pkg.data[part] = _sheet_part(pkg, table, top, left)
    else:
        name = xlsx_editing.set_cells(pkg, to, top, left, table)
    return computed(pkg.save()), name, len(rows)


def _sheet_part(pkg: Package, table: list[list[Any]], top: int, left: int) -> bytes:
    """A new sheet's part with `table` from row `top` and column `left` (from 1), written as
    text as Write Spreadsheet writes a sheet, since setting each cell in its XML takes seconds
    for a hundred thousand rows; dates in the workbook's own style for them."""
    names = [letters(left + c) for c in range(max((len(r) for r in table), default=0))]
    styles = {
        kind: xlsx_editing._date_style(pkg, kind is datetime)
        for kind in {type(v) for row in table for v in row if type(v) in (date, datetime)}
    }
    out = []
    for i, row in enumerate(table):
        n = top + i
        cells = []
        for c, v in enumerate(row):
            ref = f"{names[c]}{n}"
            kind = type(v)
            if kind in styles:
                serial = (
                    (v - _EPOCH).total_seconds() / 86400
                    if kind is datetime
                    else (v - _EPOCH.date()).days
                )
                cells.append(f'<c r="{ref}" s="{styles[kind]}"><v>{serial!r}</v></c>')
            else:
                cells.append(xlsx_writing.cell_xml(ref, v, False))
        out.append(f'<row r="{n}">{"".join(cells)}</row>')
    head = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    body = "".join(out)
    return f'{head}<worksheet xmlns="{pkg.ns}"><sheetData>{body}</sheetData></worksheet>'.encode()


def _named(names: list[str], sheet: str) -> str | None:
    """The workbook's sheet of that name, ignoring case as `add_sheet` does; empty for an empty
    `sheet`, the first shown; None when there's none of it."""
    text = sheet.strip()
    if not text:
        return ""
    if sheet in names:
        return sheet
    return next((n for n in names if n.casefold() == text.casefold()), None)
