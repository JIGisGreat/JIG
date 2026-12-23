"""Spreadsheets written (docs/nodes/documents/spreadsheets.md#writing-spreadsheets): a table, as
CSV's nodes take one, as a sheet of an XLSX, by openpyxl, its formulas computed by formualizer so
their values are saved with them; or of an ODS, its content.xml written here (`ods_writing`). A new
workbook, or a sheet added to one or replacing one of its name. Each returns the file's bytes;
nothing is written to disk here."""

from __future__ import annotations

import io
import json
import re
import warnings
import zipfile
from datetime import date, datetime
from pathlib import Path
from typing import Any

import formualizer
import openpyxl
from openpyxl.cell import Cell, WriteOnlyCell
from openpyxl.styles import Font
from openpyxl.utils.exceptions import InvalidFileException
from openpyxl.workbook.properties import CalcProperties

from .spreadsheets import SpreadsheetError

WRITES = ("xlsx", "ods")
MOST_ROWS, MOST_COLUMNS, MOST_TEXT = 1_048_576, 16_384, 32_767  # an XLSX's, Excel's limits
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_DATE_TIME = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d+)?)?")
_ILLEGAL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")  # not allowed in XML, so left out
_SHEET_NAME = re.compile(r"[\[\]:*?/\\]")
_BOLD = Font(name="Calibri", sz=11, family=2, scheme="minor", bold=True)


class Formula(str):
    """A cell's formula, `=` and all."""


def sheet_name(name: str) -> str:
    """A sheet's name as both formats take it, as Excel has it: 31 characters at most, none of
    [ ] : * ? / \\ or a control character, not starting or ending with '. Empty is Sheet1."""
    name = name.strip() or "Sheet1"
    if (
        len(name) > 31
        or _SHEET_NAME.search(name)
        or _ILLEGAL.search(name)
        or name.startswith("'")
        or name.endswith("'")
    ):
        raise SpreadsheetError(
            "Sheet is {sheet}: a sheet's name is 31 characters at most, without [ ] : * ? / \\ "
            "or a control character, and not starting or ending with '",
            sheet=_ILLEGAL.sub("", name),
        )
    return name


def cell(value: Any, formulas: bool) -> Any:
    """A table's cell as written: nothing, a bool, a number, a date (ISO text: 2026-11-15), a
    Formula (text starting with = when `formulas` is on), text; a list or object as JSON."""
    if value is None or isinstance(value, bool | int | float):
        return value
    if not isinstance(value, str):
        value = json.dumps(value, ensure_ascii=False)
    value = _ILLEGAL.sub("", value)
    if formulas and value.startswith("=") and len(value) > 1:
        return Formula(value)
    if len(value) == 10 and _DATE.fullmatch(value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            return value
    if 16 <= len(value) <= 26 and _DATE_TIME.fullmatch(value):
        try:
            return datetime.fromisoformat(value)
        except ValueError:
            return value
    return value


def grid(rows: Any, header: bool, formulas: bool) -> tuple[list[list[Any]], bool]:
    """A table's rows as a sheet's, and whether the first names the columns: rows that are
    objects give the columns, in the order their keys first appear, and with `header` a first row
    of their names; a list is a row as it is, and anything else a row of one cell."""
    if not isinstance(rows, list):
        raise SpreadsheetError("Rows is {type}, not a list", type=type(rows).__name__)
    names = list({key: None for row in rows if isinstance(row, dict) for key in row})
    headed = bool(names) and header
    out: list[list[Any]] = [[_ILLEGAL.sub("", str(n)) for n in names]] if headed else []
    for row in rows:
        if isinstance(row, dict):
            out.append([cell(row.get(n), formulas) for n in names])
        else:
            out.append([cell(v, formulas) for v in (row if isinstance(row, list) else [row])])
    width = max((len(r) for r in out), default=0)
    if len(out) > MOST_ROWS or width > MOST_COLUMNS:
        raise SpreadsheetError(
            "A sheet has at most 1,048,576 rows and 16,384 columns: these are {rows} by {columns}",
            rows=len(out),
            columns=width,
        )
    return out, headed


def write(rows: list[list[Any]], kind: str, name: str, header: bool, into: Path | None) -> bytes:
    """A workbook's bytes with `rows` as its sheet `name`, the first row bold with `header`: a
    new workbook, or `into` with the sheet added, or put in place of one of its name. An XLSX's
    formulas are computed, its other sheets' too."""
    if kind == "ods":
        from .ods_writing import write_ods

        return write_ods(rows, name, header, into)
    return _xlsx(rows, name, header, into)


def _xlsx(rows: list[list[Any]], name: str, header: bool, into: Path | None) -> bytes:
    has_formulas = into is not None  # the workbook's other sheets' too, as openpyxl drops values
    for r, row in enumerate(rows):
        for value in row:
            if isinstance(value, Formula):
                has_formulas = True
            elif isinstance(value, str) and len(value) > MOST_TEXT:
                raise SpreadsheetError(
                    "A cell's text is 32,767 characters at most: row {row} has {length}",
                    row=r + 1,
                    length=len(value),
                )
    if into is None:
        from .xlsx_writing import new_xlsx

        data = new_xlsx(rows, name, header)
    else:
        data = _into(rows, name, header, into)
    if not has_formulas:
        return data
    try:
        found = formualizer.recalculate_xlsx_bytes(data, external_links="cached")
    except (OSError, ValueError, RuntimeError) as e:
        raise SpreadsheetError("The formulas can't be computed: {error}", error=e) from e
    return found["bytes"]


def _into(rows: list[list[Any]], name: str, header: bool, path: Path) -> bytes:
    """The workbook at `path` with the sheet added, or in place of one of its name, by openpyxl,
    which keeps cells, styles, charts, pictures and comments, but not shapes."""
    book = _opened(path)
    index = len(book.sheetnames)
    if name in book.sheetnames:
        index = book.sheetnames.index(name)
        book.remove(book[name])
    sheet = book.create_sheet(name, index)
    for r, row in enumerate(rows):
        out = []
        for value in row:
            if isinstance(value, str) and not isinstance(value, Formula) and value[:1] == "=":
                value = WriteOnlyCell(sheet, value=value)
                value.data_type = "s"  # text, not a formula
            if header and r == 0:
                value = value if isinstance(value, Cell) else WriteOnlyCell(sheet, value=value)
                value.font = _BOLD
            out.append(value)
        sheet.append(out)
    if book.calculation is None:
        book.calculation = CalcProperties()
    book.calculation.fullCalcOnLoad = True  # its program computes it again when it opens it
    data = io.BytesIO()
    book.save(data)
    return data.getvalue()


def _opened(path: Path) -> Any:
    try:
        with warnings.catch_warnings():  # what openpyxl leaves out, which no one would see
            warnings.simplefilter("ignore")
            return openpyxl.load_workbook(path, rich_text=True)
    except (InvalidFileException, zipfile.BadZipFile, KeyError, ValueError, OSError) as e:
        raise SpreadsheetError("{name} can't be read: {error}", name=path.name, error=e) from e
