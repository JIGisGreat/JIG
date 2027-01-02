"""Spreadsheets read (docs/nodes/documents/spreadsheets.md#reading-spreadsheets): XLSX, XLSM, XLSB,
XLS and ODS by calamine (`python-calamine`), a cell's value being the one its spreadsheet program
last computed and saved. A sheet's cells come as rows, as CSV's nodes take them: numbers as numbers,
dates and times as ISO text, an empty cell as nothing, and an error (#DIV/0!) as its text."""

from __future__ import annotations

import csv
import html
import io
import logging
import re
import zipfile
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any

import python_calamine as calamine
from lxml import etree  # pyright: ignore[reportAttributeAccessIssue] (compiled, no stubs)

from .formula_references import column
from .messages import Said

log = logging.getLogger("jig.spreadsheets")

FORMATS = ("xlsx", "xlsm", "xlsb", "xls", "ods")

# A range in A1 notation: B2:D20, or a part of one: B2 (on to the end), A:C, 2:10.
_RANGE = re.compile(r"([A-Z]*)(\d*)(?::([A-Z]*)(\d*))?", re.I)
_PARSER = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=False)
_DC = "{http://purl.org/dc/elements/1.1/}"
_DCTERMS = "{http://purl.org/dc/terms/}"
_ODF_META = "{urn:oasis:names:tc:opendocument:xmlns:meta:1.0}"
_ODF_OFFICE = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"
_REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
# An XLSX's error cell, `<c r="B4" t="e"><f>1/0</f><v>#DIV/0!</v></c>`, its address and value.
_ERROR_CELL = re.compile(rb'<(?:\w+:)?c\b([^>/]*?\bt="e"[^>/]*)>(.*?)</(?:\w+:)?c>', re.S)
_ADDRESS = re.compile(rb'\br="([A-Z]+)(\d+)"')
_VALUE = re.compile(rb"<(?:\w+:)?v>([^<]*)</")


class SpreadsheetError(Said, ValueError):
    pass


# What a spreadsheet opening a CSV takes as a formula's start (docs/nodes/data.md#csv), and a
# number written as text, which it reads as the number and never runs.
FORMULA_STARTS = ("=", "+", "-", "@", "\t", "\r")
_NUMBER = re.compile(r"[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?")


def formula_safe(text: str) -> str:
    """Text for a CSV cell that a spreadsheet won't run: with ' before it when it starts as a
    formula would (`=HYPERLINK(…)`, `@SUM(1)`, `+1+1`, a tab), as the spreadsheet programs
    themselves keep text that looks like one. A number (`-5`, `+1.5e3`) is left as it is."""
    if text.startswith(FORMULA_STARTS) and not _NUMBER.fullmatch(text):
        return "'" + text
    return text


def is_spreadsheet(path: Path) -> bool:
    return path.suffix.lower().lstrip(".") in FORMATS


def column_names(header: list[Any], width: int) -> list[str]:
    """Column names from a header row: an empty one is Column and its number from 1, a repeated
    one gets its number too, and columns past the header are named as empty ones are."""
    names: list[str] = []
    for c in range(width):
        cell = header[c] if c < len(header) else None
        name = ("" if cell is None else str(cell)).strip() or f"Column {c + 1}"
        base, n = name, 2
        while name in names:
            name, n = f"{base} {n}", n + 1
        names.append(name)
    return names


def parse_range(text: str) -> tuple[int, int, int | None, int | None]:
    """A range's first row and column and its last ones, from 0, None for on to the end."""
    found = _RANGE.fullmatch(text.replace("$", "").strip())
    if not found or not any(found.groups()):
        raise SpreadsheetError("Range is {range}: write it as A1:D20, A1, A:D or 1:20", range=text)
    c0, r0, c1, r1 = found.groups()
    start = (int(r0) - 1 if r0 else 0, column(c0) - 1 if c0 else 0)
    if found[0].find(":") < 0:
        return (*start, None, None)
    end = (int(r1) - 1 if r1 else None, column(c1) - 1 if c1 else None)
    if (
        min(start) < 0
        or (end[0] is not None and end[0] < start[0])
        or (end[1] is not None and end[1] < start[1])
    ):
        raise SpreadsheetError("Range is {range}: its end is before its start", range=text)
    return (*start, *end)


def _hours(span: timedelta) -> str:
    seconds = int(span.total_seconds())
    sign, seconds = ("-", -seconds) if seconds < 0 else ("", seconds)
    return f"{sign}{seconds // 3600}:{seconds // 60 % 60:02}:{seconds % 60:02}"


def value(cell: Any) -> Any:
    """A cell as a JSON value: a whole number as an integer, a date or time as ISO text, a
    duration as hours:minutes:seconds, an empty cell as None."""
    kind = type(cell)  # by type first: a sheet has a great many cells
    if kind is str:
        return cell or None
    if kind is float:
        return int(cell) if cell.is_integer() and abs(cell) < 2**53 else cell
    if kind is bool or kind is int or cell is None:
        return cell
    if isinstance(cell, datetime):
        return cell.isoformat(timespec="seconds")
    if isinstance(cell, date | time):
        return cell.isoformat()
    if isinstance(cell, timedelta):
        return _hours(cell)
    return cell


def open_book(path: Path) -> calamine.CalamineWorkbook:
    try:
        return calamine.CalamineWorkbook.from_path(str(path))
    except calamine.PasswordError as e:
        raise SpreadsheetError("{name} has a password, which JIG can't open", name=path.name) from e
    except OSError as e:
        raise SpreadsheetError("{name} can't be read: {error}", name=path.name, error=e) from e
    except (calamine.CalamineError, ValueError) as e:
        # Its reader's words ("invalid Zip archive: Could not find EOCD") are for the log.
        log.info("Reading %s: %s", path.name, e)
        raise SpreadsheetError(
            "{name} can't be read: it's damaged, or isn't the kind of spreadsheet its name says",
            name=path.name,
        ) from e


def pick_sheet(names: list[str], shown: list[bool], sheet: str) -> int:
    """A sheet's place from 0, by its name or its number from 1; empty is the first `shown` (a
    worksheet not hidden), the first when none is. Reading and changing a workbook both take a
    sheet by this, so an empty Sheet is the same sheet to each."""
    if not names:
        raise SpreadsheetError("The spreadsheet has no sheets")
    if not sheet.strip():
        return shown.index(True) if True in shown else 0
    if sheet in names:
        return names.index(sheet)
    if sheet.strip().isdigit() and 1 <= int(sheet) <= len(names):
        return int(sheet) - 1
    raise SpreadsheetError(
        "No sheet {sheet}: the sheets are {names}", sheet=sheet, names=", ".join(names)
    )


def sheet_index(meta: list[Any], sheet: str) -> int:
    """A sheet's place from 0 in a workbook's `sheets_metadata` (`pick_sheet`)."""
    shown = [
        m.visible == calamine.SheetVisibleEnum.Visible and m.typ == calamine.SheetTypeEnum.WorkSheet
        for m in meta
    ]
    return pick_sheet([m.name for m in meta], shown, sheet)


def open_sheet(book: calamine.CalamineWorkbook, index: int) -> calamine.CalamineSheet:
    try:
        return book.get_sheet_by_index(index)
    except calamine.CalamineError as e:
        said = "Sheet {sheet} can't be read: {error}"
        raise SpreadsheetError(said, sheet=book.sheet_names[index], error=e) from e


def _sheet(book: calamine.CalamineWorkbook, sheet: str) -> tuple[int, calamine.CalamineSheet]:
    index = sheet_index(book.sheets_metadata, sheet)
    return index, open_sheet(book, index)


def cells(path: Path, sheet: str = "", range: str = "") -> tuple[list[list[Any]], list[str], str]:
    """A sheet's cells in a range (empty: every cell in use), rows in which every cell is empty
    left out; the workbook's sheets; the sheet's name."""
    book = open_book(path)
    try:
        index, found = _sheet(book, sheet)
        if range.strip():
            r0, c0, r1, c1 = parse_range(range)
            grid = found.to_python(skip_empty_area=False, nrows=None if r1 is None else r1 + 1)
            with_errors(grid, error_cells(path, index), (0, 0))
            grid = [row[c0 : None if c1 is None else c1 + 1] for row in grid[r0:]]
        else:
            grid = found.to_python()
            with_errors(grid, error_cells(path, index), found.start or (0, 0))
        rows = [[value(c) for c in row] for row in grid]
        return [r for r in rows if any(c is not None for c in r)], book.sheet_names, found.name
    finally:
        book.close()


def error_cells(path: Path, index: int, data: bytes | None = None) -> dict[tuple[int, int], str]:
    """An XLSX's or XLSM's error cells (#DIV/0!), by row and column from 0, which calamine reads
    as empty: found in the sheet's part, read only if it has one. With `data`, in those bytes of the
    workbook rather than the file's."""
    source = path if data is None else io.BytesIO(data)
    if path.suffix.lower() not in (".xlsx", ".xlsm") or not zipfile.is_zipfile(source):
        return {}
    with zipfile.ZipFile(source) as z:
        part = sheet_part(z, index)
        try:
            xml = z.read(part) if part else b""
        except KeyError:
            return {}
    if b't="e"' not in xml:
        return {}
    found: dict[tuple[int, int], str] = {}
    for cell in _ERROR_CELL.finditer(xml):
        address, value = _ADDRESS.search(cell[1]), _VALUE.search(cell[2])
        if address and value:
            at = (int(address[2]) - 1, column(address[1].decode()) - 1)
            found[at] = html.unescape(value[1].decode("utf-8", "replace"))
    return found


def sheet_part(z: zipfile.ZipFile, index: int) -> str:
    """The part a workbook's sheet is in, by its place from 0, from workbook.xml and its rels."""
    book, rels = _xml(z, "xl/workbook.xml"), _xml(z, "xl/_rels/workbook.xml.rels")
    if book is None or rels is None:
        return ""
    sheets = [s for s in book.iter() if isinstance(s.tag, str) and s.tag.endswith("}sheet")]
    if index >= len(sheets):
        return ""
    rid = sheets[index].get(_REL)
    for rel in rels:
        if rel.get("Id") == rid:
            target = rel.get("Target", "")
            return target.lstrip("/") if target.startswith("/") else f"xl/{target}"
    return ""


def with_errors(grid: list[list[Any]], errors: dict, start: tuple[int, int]) -> None:
    top, left = start
    for (r, c), text in errors.items():
        r, c = r - top, c - left
        if 0 <= r < len(grid) and 0 <= c < len(grid[r]) and grid[r][c] == "":
            grid[r][c] = text


def read(path: Path, sheet: str = "", header: bool = True, range: str = "") -> dict[str, Any]:
    """`rows`, each an object keyed by its column's name with `header` (the first row naming
    them), else a list; `columns`, the names; `sheets`, the workbook's; `sheet`, the one read."""
    rows, sheets, name = cells(path, sheet, range)
    result: dict[str, Any] = {"rows": rows, "columns": [], "sheets": sheets, "sheet": name}
    if header and rows:
        head = rows.pop(0)
        width = max(len(head), *(len(r) for r in rows)) if rows else len(head)
        names = column_names(head, width)
        result["columns"] = names
        result["rows"] = [
            dict(zip(names, r + [None] * (width - len(r)), strict=True)) for r in rows
        ]
    return result


def as_csv(path: Path) -> str:
    """The first sheet as CSV text, as Load File reads a spreadsheet, text that starts as a
    formula would given ' before it (`formula_safe`)."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    for row in cells(path)[0]:
        writer.writerow(
            [
                ""
                if c is None
                else ("true" if c else "false")
                if isinstance(c, bool)
                else formula_safe(c)
                if isinstance(c, str)
                else c
                for c in row
            ]
        )
    return out.getvalue()


def _xml(z: zipfile.ZipFile, name: str) -> Any:
    try:
        return etree.fromstring(z.read(name), _PARSER)
    except (KeyError, etree.XMLSyntaxError):
        return None


def _text(root: Any, *tags: str) -> str:
    for tag in tags:
        found = root.find(f".//{tag}")
        if found is not None and (found.text or "").strip():
            return found.text.strip()
    return ""


# Where each field of a workbook's metadata is, in an XLSX's or XLSB's core properties and in an
# ODS's meta.xml, the first with text winning.
_CORE = {
    "title": (f"{_DC}title",),
    "subject": (f"{_DC}subject",),
    "author": (f"{_DC}creator",),
    "description": (f"{_DC}description",),
    "created": (f"{_DCTERMS}created",),
    "modified": (f"{_DCTERMS}modified",),
}
_META = {
    "title": (f"{_DC}title",),
    "subject": (f"{_DC}subject",),
    "author": (f"{_ODF_META}initial-creator", f"{_DC}creator"),
    "description": (f"{_DC}description",),
    "created": (f"{_ODF_META}creation-date",),
    "modified": (f"{_DC}date",),
}


def metadata(path: Path) -> dict[str, str]:
    """The workbook's title, subject, author, description, and when it was made and changed, as
    its file has them: an XLSX's or XLSB's core properties, an ODS's meta.xml; an XLS's none."""
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            for part, fields in (("docProps/core.xml", _CORE), ("meta.xml", _META)):
                if (root := _xml(z, part)) is not None:
                    return {field: _text(root, *tags) for field, tags in fields.items()}
    return dict.fromkeys(_CORE, "")


def info(path: Path) -> dict[str, Any]:
    """What a spreadsheet is: `format`, `sheets` (each one's `name`, `rows`, `columns` in use,
    and whether it's `hidden`), and `metadata`."""
    book = open_book(path)
    sheets = []
    try:
        for i, meta in enumerate(book.sheets_metadata):
            entry: dict[str, Any] = {
                "name": meta.name,
                "rows": 0,
                "columns": 0,
                "hidden": meta.visible != calamine.SheetVisibleEnum.Visible,
            }
            if meta.typ == calamine.SheetTypeEnum.WorkSheet:
                try:
                    sheet = book.get_sheet_by_index(i)
                    entry["rows"], entry["columns"] = sheet.height, sheet.width
                except calamine.CalamineError:
                    pass
            sheets.append(entry)
    finally:
        book.close()
    return {
        "format": path.suffix.lower().lstrip("."),
        "sheets": sheets,
        "metadata": metadata(path),
    }
