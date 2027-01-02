"""A spreadsheet as the Spreadsheet editor shows it (docs/editors/spreadsheet.md#how-it-works): a
sheet read once, its values by calamine and its formulas, columns' widths, rows' heights and
styles from its file (`sheet_layout`), the values of formulas an XLSX was saved without worked
out (formualizer), in memory, and kept while the file's time and size hold, so scrolling
reads a window of what's kept rather than the file. A change to the file, JIG's or another
program's, changes its time, so the next window reads it again."""

from __future__ import annotations

import io
import logging
import threading
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import python_calamine as calamine

from . import sheet_layout, spreadsheet_editing, spreadsheets
from .number_formats import format_value, is_general

log = logging.getLogger("jig.spreadsheets")

# The most of a window one request reads, and the workbooks kept.
MOST_ROWS = 500
MOST_COLUMNS = 200
_KEPT = 4


@dataclass
class _Sheet:
    cells: list[list[Any]]
    columns: int
    layout: sheet_layout.Layout


@dataclass
class _Book:
    stamp: tuple[int, int]
    meta: list[Any]
    metadata: dict[str, str]
    sheets: dict[int, _Sheet] = field(default_factory=dict)
    # The workbook's bytes with its formulas computed, from when a sheet needs them until every
    # sheet is read; empty when they can't be.
    computed: bytes | None = None


_books: OrderedDict[Path, _Book] = OrderedDict()
# One reading at a time: the editor asks for several windows of a sheet at once when it opens,
# and each after the first finds it kept.
_reading = threading.Lock()


def _stamp(path: Path) -> tuple[int, int]:
    found = path.stat()
    return found.st_mtime_ns, found.st_size


def _book(path: Path) -> _Book:
    stamp = _stamp(path)
    kept = _books.get(path)
    if kept and kept.stamp == stamp:
        _books.move_to_end(path)
        return kept
    book = spreadsheets.open_book(path)
    try:
        meta = list(book.sheets_metadata)
    finally:
        book.close()
    made = _Book(stamp, meta, spreadsheets.metadata(path))
    _books[path] = made
    while len(_books) > _KEPT:
        _books.popitem(last=False)
    return made


def _work_out(
    made: _Book, path: Path, index: int, cells: list[list[Any]], at: list[tuple[int, int]]
) -> None:
    """Put in `cells` the values of the formulas `at` these places, saved without one: computed
    from the whole workbook, and never written to the file. Left empty, and not tried again, when
    it can't be computed or read."""
    if made.computed == b"":
        return
    try:
        if made.computed is None:
            made.computed = spreadsheet_editing.computed(path.read_bytes())
        book = calamine.CalamineWorkbook.from_filelike(io.BytesIO(made.computed))
        try:
            grid = spreadsheets.open_sheet(book, index, made.computed).to_python(
                skip_empty_area=False
            )
        finally:
            book.close()
        errors = spreadsheets.error_cells(path, index, made.computed)
        spreadsheets.with_errors(grid, errors, (0, 0))
    except BaseException as e:
        if not spreadsheet_editing.crashed(e):
            raise
        log.warning(
            "The formulas saved without values in %s couldn't be worked out, so their cells "
            "show empty: %s",
            path.name,
            e,
        )
        made.computed = b""
        return
    for r, c in at:
        if r >= len(grid) or c >= len(grid[r]):
            continue
        if (value := spreadsheets.value(grid[r][c])) is None:
            continue
        cells.extend([] for _ in range(r + 1 - len(cells)))
        cells[r].extend([None] * (c + 1 - len(cells[r])))
        cells[r][c] = value


def _read(made: _Book, path: Path, index: int) -> _Sheet:
    book = spreadsheets.open_book(path)
    try:
        grid = spreadsheets.open_sheet(book, index, path).to_python(skip_empty_area=False)
    finally:
        book.close()
    spreadsheets.with_errors(grid, spreadsheets.error_cells(path, index), (0, 0))
    value = spreadsheets.value
    cells = [[value(c) for c in row] for row in grid]
    layout = sheet_layout.read(path, index)
    if layout.uncomputed and spreadsheet_editing.kind(path) in spreadsheet_editing.COMPUTES:
        _work_out(made, path, index, cells, layout.uncomputed)
    while cells and all(c is None for c in cells[-1]):
        cells.pop()
    # Short rows end at their last value, which keeps a sparse sheet small to send.
    for row in cells:
        while row and row[-1] is None:
            row.pop()
    columns = max(
        max((len(r) for r in cells), default=0),
        max((c + 1 for r in layout.formulas.values() for c in r), default=0),
    )
    rows = max(len(cells), max(layout.formulas, default=-1) + 1)
    cells.extend([] for _ in range(rows - len(cells)))
    return _Sheet(cells, columns, layout)


def _kept(path: Path, sheet: str) -> tuple[_Book, int, _Sheet]:
    with _reading:
        book = _book(path)
        index = spreadsheets.sheet_index(book.meta, sheet)
        if book.meta[index].typ != calamine.SheetTypeEnum.WorkSheet:
            raise spreadsheets.SpreadsheetError(
                "{sheet} is a chart, which JIG doesn't show yet", sheet=book.meta[index].name
            )
        found = book.sheets.get(index)
        if found is None:
            found = book.sheets[index] = _read(book, path, index)
            # Every worksheet read: none will ask for the computed copy again.
            if book.computed and len(book.sheets) == sum(
                m.typ == calamine.SheetTypeEnum.WorkSheet for m in book.meta
            ):
                book.computed = None
        return book, index, found


def window(
    path: Path, sheet: str = "", top: int = 0, left: int = 0, rows: int = 100, columns: int = 30
) -> dict[str, Any]:
    """A window of a sheet (a name or number from 1, empty the first shown), `rows` from row `top`
    and `columns` from column `left`, both from 0: `cells`, rows of values as Read Spreadsheet
    gives them, short rows ending at their last value; `formulas`, `[row, column, text]` for
    those in the window; their styles (docs/editors/spreadsheet.md#styles), `looks`, `[row,
    column, style]`, each style's look in `styles`, and `shown`, `[row, column, text, colour]` for
    a cell its number format shows otherwise; and the sheet's size, `widths` (`[first, last,
    px]`, every other column `width` px), `heights` likewise for rows, the workbook's `sheets`
    and its `metadata`."""
    book, index, found = _kept(path, sheet)
    top, left = max(top, 0), max(left, 0)
    rows, columns = min(max(rows, 0), MOST_ROWS), min(max(columns, 0), MOST_COLUMNS)
    cells = [row[left : left + columns] for row in found.cells[top : top + rows]]
    layout = found.layout
    formulas = [
        [r, c, text]
        for r in range(top, min(top + rows, len(found.cells)))
        for c, text in sorted(layout.formulas.get(r, {}).items())
        if left <= c < left + columns
    ]
    looks, shown = _styles(found, top, left, rows, columns)
    return {
        "sheet": book.meta[index].name,
        "index": index,
        "sheets": [
            {
                "name": m.name,
                "hidden": m.visible != calamine.SheetVisibleEnum.Visible,
                "chart": m.typ != calamine.SheetTypeEnum.WorkSheet,
            }
            for m in book.meta
        ],
        "rows": len(found.cells),
        "columns": found.columns,
        "top": top,
        "left": left,
        "cells": cells,
        "formulas": formulas,
        "looks": looks,
        "styles": {str(i): layout.palette[i] for i in sorted({s for _, _, s in looks})},
        "shown": shown,
        "widths": [list(w) for w in layout.widths],
        "width": layout.width,
        "heights": [list(h) for h in layout.heights],
        "height": layout.height,
        "format": path.suffix.lower().lstrip("."),
        "metadata": book.metadata,
        "filter": auto_filter(layout),
    }


def sheet(path: Path, sheet: str = "") -> tuple[str, _Sheet]:
    """A sheet as the editor is shown it, kept as its windows keep it, and its name."""
    book, index, found = _kept(path, sheet)
    return book.meta[index].name, found


def auto_filter(layout: sheet_layout.Layout) -> dict[str, Any] | None:
    """A sheet's AutoFilter for the editor: its cells, from 0, the first row its header, and
    each column's filter by the column's place from 0."""
    if layout.auto_filter is None:
        return None
    ref, columns = layout.auto_filter
    try:
        r0, c0, r1, c1 = spreadsheets.parse_range(ref)
    except spreadsheets.SpreadsheetError:
        return None
    return {
        "top": r0,
        "left": c0,
        "bottom": r0 if r1 is None else r1,
        "right": c0 if c1 is None else c1,
        "columns": {str(c0 + c): f for c, f in columns.items()},
    }


def text_at(found: _Sheet, r: int, c: int) -> str:
    """A cell's text as it shows: in its number format, else as a General cell shows it."""
    row = found.cells[r] if r < len(found.cells) else []
    value = row[c] if c < len(row) else None
    layout = found.layout
    if (written := layout.shown.get(r)) and c in written:
        return written[c]
    if value is None:
        return ""
    style = sheet_layout.look_at(layout, r, c)
    code = layout.formats[style] if style < len(layout.formats) else None
    if not is_general(code) and (got := format_value(code, value)):
        return got[0]
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, float):
        return format(value, ".12g")
    return str(value)


def _styles(
    found: _Sheet, top: int, left: int, rows: int, columns: int
) -> tuple[list[list[int]], list[list[Any]]]:
    """A window's cells' styles, those not plain, and the text of those their number format, or
    their file (an ODS's), shows otherwise than their value."""
    layout = found.layout
    looks: list[list[int]] = []
    shown: list[list[Any]] = []
    plain = not layout.looks and not layout.row_looks and not layout.column_looks
    for r in range(top, top + rows):
        row = found.cells[r] if r < len(found.cells) else []
        written = layout.shown.get(r)
        for c in range(left, left + columns):
            style = 0 if plain else sheet_layout.look_at(layout, r, c)
            if style and style < len(layout.palette) and layout.palette[style]:
                looks.append([r, c, style])
            if written and c in written:
                shown.append([r, c, written[c]])
                continue
            value = row[c] if c < len(row) else None
            code = (
                layout.formats[style] if value is not None and style < len(layout.formats) else None
            )
            if not is_general(code) and (got := format_value(code, value)):
                shown.append([r, c, got[0], got[1]] if got[1] else [r, c, got[0]])
    return looks, shown
