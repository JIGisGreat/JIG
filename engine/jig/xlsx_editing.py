"""An XLSX's cells set in its own XML (docs/nodes/documents/spreadsheets.md#changing-spreadsheets):
each keeps its style, a date gets one that shows it as ISO text, and a table's column is named again
for a header cell set, as Excel names it. Shared formulas are written out, a cell each, before
cells they're in change or move (`unshare`). `xlsx_package` holds the parts, `xlsx_shifting`
moves rows and columns."""

from __future__ import annotations

import math
import re
from bisect import bisect_left
from datetime import date, datetime
from typing import Any

from lxml import etree  # pyright: ignore[reportAttributeAccessIssue] (compiled, no stubs)

from . import formula_references as refs
from .formula_references import COLUMN, MOST, ROW, column, letters
from .spreadsheet_writing import Formula
from .spreadsheets import SpreadsheetError
from .xlsx_package import Package

_ADDRESS = re.compile(r"\$?([A-Za-z]{1,3})\$?(\d+)")
_XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"
_EPOCH = datetime(1899, 12, 30)
_DATE_FORMATS = {False: "yyyy-mm-dd", True: "yyyy-mm-dd h:mm:ss"}
# Elements of a sheet with an area of it, and the attribute that has it.
_AREAS = (
    ("dimension", "ref"),
    ("mergeCell", "ref"),
    ("conditionalFormatting", "sqref"),
    ("dataValidation", "sqref"),
    ("hyperlink", "ref"),
    ("ignoredError", "sqref"),
    ("protectedRange", "sqref"),
    ("autoFilter", "ref"),
    ("selection", "sqref"),
    ("selection", "activeCell"),
    ("pane", "topLeftCell"),
)
# Elements with formulas of the sheet's own that aren't cells': conditional formats' rules and
# validations' bounds.
_SHEET_FORMULAS = ("formula", "formula1", "formula2")


def address(text: str) -> tuple[int, int]:
    """A cell's row and column from 1, by its A1 address: B2 is (2, 2)."""
    m = _ADDRESS.fullmatch(text.strip())
    if m is None:
        raise SpreadsheetError("{cell} isn't a cell: give one as B2", cell=text)
    r, c = int(m[2]), column(m[1].upper())
    if not (1 <= r <= MOST[ROW] and 1 <= c <= MOST[COLUMN]):
        raise SpreadsheetError("{cell} is past the sheet's end, XFD1048576", cell=text)
    return r, c


def _numbered(data: Any, tag: Any) -> None:
    """Rows and cells given their addresses where they've none (an XLSX may leave them out)."""
    ns = {"m": etree.QName(data).namespace}
    if not data.xpath("boolean(m:row[not(@r)] | m:row/m:c[not(@r)])", namespaces=ns):
        return
    r = 0
    for row in data.iter(tag("row")):
        r = int(row.get("r") or r + 1)
        row.set("r", str(r))
        c = 0
        for cell in row.iter(tag("c")):
            c = address(cell.get("r"))[1] if cell.get("r") else c + 1
            cell.set("r", f"{letters(c)}{r}")


def unshare(root: Any, tag: Any) -> None:
    """A sheet's shared formulas written out, each cell's its own, so cells can move apart."""
    masters: dict[str, tuple[int, int, str]] = {}
    shared = [f for f in root.iter(tag("f")) if f.get("t") == "shared"]
    for f in shared:
        if f.get("ref") is not None and f.text:
            masters[f.get("si", "")] = (*address(f.getparent().get("r")), f.text)
    for f in shared:
        master = masters.get(f.get("si", ""))
        for key in ("t", "ref", "si"):
            f.attrib.pop(key, None)
        if master and not f.text:
            r, c = address(f.getparent().get("r"))
            f.text = refs.translate(master[2], r - master[0], c - master[1])


def _date_style(pkg: Package, with_time: bool) -> str:
    """The cell style that shows a date as ISO text, added to the workbook's styles if needed."""
    key = f"date-{with_time}"
    if key in pkg.made:
        return pkg.made[key]
    parts = pkg.related(pkg.book_part, "/styles")
    if not parts:
        raise SpreadsheetError("{name} has no styles", name=pkg.name)
    root = pkg.xml(parts[0])
    ns = etree.QName(root).namespace
    formats = root.find(f"{{{ns}}}numFmts")
    if formats is None:
        formats = etree.Element(f"{{{ns}}}numFmts")
        root.insert(0, formats)
    code = _DATE_FORMATS[with_time]
    there = next((f for f in formats if f.get("formatCode") == code), None)
    if there is None:
        ids = [int(f.get("numFmtId", 0)) for f in formats]
        there = etree.SubElement(formats, f"{{{ns}}}numFmt")
        there.set("numFmtId", str(max([163, *ids]) + 1))
        there.set("formatCode", code)
        formats.set("count", str(len(formats)))
    xfs = root.find(f"{{{ns}}}cellXfs")
    if xfs is None:
        raise SpreadsheetError("{name} has no cell styles", name=pkg.name)
    xf = etree.SubElement(xfs, f"{{{ns}}}xf")
    for k, v in (("numFmtId", there.get("numFmtId")), ("fontId", "0"), ("fillId", "0")):
        xf.set(k, v)
    xf.set("borderId", "0")
    xf.set("xfId", "0")
    xf.set("applyNumberFormat", "1")
    xfs.set("count", str(len(xfs)))
    pkg.made[key] = str(len(xfs) - 1)
    return pkg.made[key]


def _put(pkg: Package, cell: Any, value: Any) -> bool:
    """`value` into a cell, its style kept; False when it's left with nothing to keep."""
    for child in list(cell):
        cell.remove(child)
    for key in ("t", "cm", "vm"):
        cell.attrib.pop(key, None)
    tag = pkg.tag
    kind = type(value)
    if value is None:
        return cell.get("s") is not None
    if kind is int or (kind is float and math.isfinite(value)):
        etree.SubElement(cell, tag("v")).text = repr(value)
    elif kind is bool:
        cell.set("t", "b")
        etree.SubElement(cell, tag("v")).text = str(int(value))
    elif kind is Formula:
        etree.SubElement(cell, tag("f")).text = value[1:]
    elif kind in (datetime, date):
        cell.set("s", _date_style(pkg, kind is datetime))
        serial = (
            (value - _EPOCH).total_seconds() / 86400
            if kind is datetime
            else (value - _EPOCH.date()).days
        )
        etree.SubElement(cell, tag("v")).text = repr(serial)
    else:
        cell.set("t", "inlineStr")
        text = etree.SubElement(etree.SubElement(cell, tag("is")), tag("t"))
        text.text = str(value)
        text.set(_XML_SPACE, "preserve")
    return True


def set_cells(pkg: Package, sheet: str, top: int, left: int, rows: list[list[Any]]) -> str:
    """`rows` put into a sheet from row `top` and column `left`, a None clearing its cell; the
    sheet's name."""
    _, found = pkg.find(sheet)
    root = pkg.xml(pkg.sheet_part(found))
    tag = pkg.tag
    data = root.find(tag("sheetData"))
    if data is None:
        raise SpreadsheetError("Sheet {sheet} has no cells to set", sheet=found.get("name"))
    _numbered(data, tag)
    if any(f.get("t") == "shared" for f in root.iter(tag("f"))):
        unshare(root, tag)
    width = max((len(r) for r in rows), default=0)
    if top + len(rows) - 1 > MOST[ROW] or left + width - 1 > MOST[COLUMN]:
        raise SpreadsheetError("The cells go past the sheet's end, XFD1048576")
    by_row = {int(r.get("r")): r for r in data.iter(tag("row"))}
    numbers = sorted(by_row)  # to find where a new row goes without looking at every row
    for i, values in enumerate(rows):
        n = top + i
        row = by_row.get(n)
        if row is None:
            row = etree.Element(tag("row"))
            row.set("r", str(n))
            at = bisect_left(numbers, n)
            if at:
                by_row[numbers[at - 1]].addnext(row)
            else:
                data.insert(0, row)
            by_row[n] = row
            numbers.insert(at, n)
        row.attrib.pop("spans", None)
        cells = {address(c.get("r"))[1]: c for c in row.iter(tag("c"))}
        columns = sorted(cells)
        for j, value in enumerate(values):
            col = left + j
            cell = cells.get(col)
            if cell is None:
                if value is None:
                    continue
                cell = etree.Element(tag("c"))
                cell.set("r", f"{letters(col)}{n}")
                at = bisect_left(columns, col)
                if at:
                    cells[columns[at - 1]].addnext(cell)
                else:
                    row.insert(0, cell)
                cells[col] = cell
                columns.insert(at, col)
            if not _put(pkg, cell, value):
                row.remove(cell)
                del cells[col]
                columns.remove(col)
    _cover(root, tag, top, left, top + len(rows) - 1, left + width - 1)
    _headers(pkg, pkg.sheet_part(found), top, left, rows)
    return found.get("name", "")


def _headers(pkg: Package, part: str, top: int, left: int, rows: list[list[Any]]) -> None:
    """A table's columns named again for header cells set, as Excel names them: by the text,
    Column and its number when empty."""
    for table_part in pkg.related(part, "/table"):
        table = pkg.xml(table_part)
        first, last = (address(e) for e in table.get("ref", "A1:A1").split(":"))
        columns = table.find("{*}tableColumns")
        if table.get("headerRowCount") == "0" or columns is None:
            continue
        if not top <= first[0] < top + len(rows):
            continue
        values = rows[first[0] - top]
        for c in range(max(first[1], left), min(last[1], left + len(values) - 1) + 1):
            if c - first[1] >= len(columns):
                break
            value = values[c - left]
            named = "" if value is None else str(value)
            taken = {col.get("name") for col in columns} - {columns[c - first[1]].get("name")}
            name, n = named or f"Column{c - first[1] + 1}", 2
            while name in taken:
                name, n = f"{named or 'Column'}{n}", n + 1
            columns[c - first[1]].set("name", name)


def _cover(root: Any, tag: Any, top: int, left: int, bottom: int, right: int) -> None:
    """The sheet's dimension grown to the cells set."""
    dimension = root.find(tag("dimension"))
    if dimension is None or bottom < top or right < left:
        return
    ends = [address(e) for e in dimension.get("ref", "A1").split(":")]
    rows = [e[0] for e in ends] + [top, bottom]
    cols = [e[1] for e in ends] + [left, right]
    first, last = f"{letters(min(cols))}{min(rows)}", f"{letters(max(cols))}{max(rows)}"
    dimension.set("ref", first if first == last else f"{first}:{last}")
