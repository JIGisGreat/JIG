"""Spreadsheets changed (docs/nodes/documents/spreadsheets.md#changing-spreadsheets): cells set,
sheets added and deleted, rows and columns inserted and deleted, and formulas computed, each giving
the file's new bytes, nothing written to disk here. An XLSX or XLSM is changed in its own XML
(`xlsx_package`, `xlsx_editing`, `xlsx_shifting`) and its formulas then computed by formualizer,
so their values are saved with them; an ODS's cells and sheets are changed in its content.xml
(`ods_editing`), its formulas left for LibreOffice."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import formualizer

from . import ods_editing, xlsx_editing, xlsx_shifting
from .formula_references import COLUMN, ROW, column, translate
from .ods_writing import rewrite
from .spreadsheet_writing import Formula, grid, sheet_name
from .spreadsheets import SpreadsheetError
from .xlsx_package import Package

CHANGES = ("xlsx", "xlsm", "ods")
COMPUTES = ("xlsx", "xlsm")
AXES = (ROW, COLUMN)


def kind(path: Path) -> str:
    return path.suffix.lower().lstrip(".")


def crashed(e: BaseException) -> bool:
    """Whether computing or reading failed, rather than JIG being stopped: any error, and a
    panic in formualizer's Rust, which isn't an `Exception`."""
    return isinstance(e, Exception) or type(e).__name__ == "PanicException"


def computed(data: bytes) -> bytes:
    """An XLSX's formulas computed by formualizer, their values saved with them."""
    try:
        return formualizer.recalculate_xlsx_bytes(data, external_links="cached")["bytes"]
    except BaseException as e:
        if not crashed(e):
            raise
        raise SpreadsheetError("The formulas can't be computed: {error}", error=e) from e


def _xlsx(path: Path, change: Callable[[Package], Any]) -> tuple[bytes, Any]:
    pkg = Package(path)
    said = change(pkg)
    return computed(pkg.save()), said


def recalculate(path: Path) -> bytes:
    if kind(path) not in COMPUTES:
        raise SpreadsheetError(
            "JIG computes an XLSX's or XLSM's formulas, not {name}'s: LibreOffice computes an "
            "ODS's when it opens it",
            name=path.name,
        )
    return _xlsx(path, lambda pkg: None)[0]


def _start(cell: str) -> tuple[int, int]:
    return xlsx_editing.address(cell or "A1")


def moved_from(table: list[list[Any]], copied_from: str, top: int, left: int) -> None:
    """The formulas of `table`, written for the cells from `copied_from`, moved to start at row
    `top` and column `left`, as pasting moves them: their relative references go as far."""
    if not copied_from.strip():
        return
    rows, columns = (a - b for a, b in zip((top, left), _start(copied_from), strict=True))
    for row in table:
        for j, v in enumerate(row):
            if isinstance(v, Formula):
                row[j] = Formula("=" + translate(v[1:], rows, columns))


def _only(table: list[list[Any]], mask: list[list[bool]]) -> None:
    """The formulas of `table` kept only where `mask` says a cell is one, the rest text."""
    for i, row in enumerate(table):
        marks = mask[i] if i < len(mask) and isinstance(mask[i], list) else []
        for j, v in enumerate(row):
            if isinstance(v, Formula) and not (j < len(marks) and marks[j] is True):
                row[j] = str(v)


def set_cells(
    path: Path,
    sheet: str,
    cell: str,
    rows: Any,
    formulas: bool | list[list[bool]],
    copied_from: str = "",
) -> tuple[bytes, str, int]:
    """`rows` (a table as Write Spreadsheet takes one, but no header; a value that isn't a list
    is one cell) set from `cell`; the bytes, the sheet's name and how many cells were set.
    `formulas` is for every cell, or rows of a flag a cell, as the editor pastes cells some of
    which were formulas and some text. With `copied_from`, the formulas were written for the
    cells from there (`moved_from`)."""
    top, left = _start(cell)
    table, _ = grid(rows if isinstance(rows, list) else [[rows]], False, bool(formulas))
    if isinstance(formulas, list):
        _only(table, formulas)
    moved_from(table, copied_from, top, left)
    count = sum(len(r) for r in table)
    if kind(path) == "ods":
        found: list[str] = []

        def change(root: Any) -> Any:
            found.append(ods_editing.find(root, sheet).get(ods_editing.NAME, ""))
            return ods_editing.set_cells(root, sheet, top, left, table)

        return rewrite(path, change), found[0], count
    data, name = _xlsx(path, lambda pkg: xlsx_editing.set_cells(pkg, sheet, top, left, table))
    return data, name, count


def add_sheet(path: Path, name: str, position: int) -> tuple[bytes, str]:
    """An empty sheet put at `position` from 1, 0 the end; the bytes and its name."""
    name = sheet_name(name)
    place = position - 1 if position > 0 else 1 << 30
    if kind(path) == "ods":
        return rewrite(path, lambda root: ods_editing.add_sheet(root, name, place)), name
    return _xlsx(path, lambda pkg: pkg.add_sheet(name, place))[0], name


def delete_sheet(path: Path, sheet: str) -> tuple[bytes, str]:
    if not sheet.strip():
        raise SpreadsheetError("No sheet to delete was given")
    if kind(path) == "ods":
        found: list[str] = []

        def change(root: Any) -> Any:
            root, name = ods_editing.delete_sheet(root, sheet)
            found.append(name)
            return root

        return rewrite(path, change), found[0]
    return _xlsx(path, lambda pkg: pkg.delete_sheet(sheet))


def place(axis: str, at: str | int) -> int:
    """A row's number or a column's, from 1: a column by its letters (C) or its number."""
    text = str(at).strip().replace("$", "")
    if text.isdigit() and int(text) >= 1:
        return int(text)
    if axis == COLUMN and text.isalpha() and len(text) <= 3:
        return column(text)
    what = "a row's number (5)" if axis == ROW else "a column's letters (C) or number (3)"
    raise SpreadsheetError("At is {at}: give it {what}", at=str(at), what=what)


def shift(path: Path, sheet: str, axis: str, at: str | int, count: int) -> tuple[bytes, str]:
    """`count` rows or columns inserted before `at`, or deleted from it when negative; the
    bytes and the sheet's name."""
    if kind(path) not in COMPUTES:
        raise SpreadsheetError(
            "JIG inserts and deletes an XLSX's or XLSM's rows and columns, not {name}'s",
            name=path.name,
        )
    if axis not in AXES:
        raise SpreadsheetError("Of is rows or columns, not {axis}", axis=axis)
    n = place(axis, at)
    return _xlsx(path, lambda pkg: xlsx_shifting.shift(pkg, sheet, axis, n, count))
