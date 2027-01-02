"""What the Spreadsheet editor shows of a sheet beyond its values
(docs/editors/spreadsheet.md#how-it-works): its formulas as written, its columns' widths and rows'
heights in pixels, and its cells' styles (docs/editors/spreadsheet.md#styles). An XLSX's or
XLSM's from its sheet's part, found by a scan of its bytes rather than parsed, so a sheet of
100,000 rows takes a moment, and its styles from `xlsx_styles`; an ODS's from its content
(`ods_layout`); an XLSB's or XLS's neither, which calamine doesn't read."""

from __future__ import annotations

import html
import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import sheet_filters, xlsx_styles
from .formula_references import column, translate
from .sheet_errors import sheet_part
from .spreadsheets import SpreadsheetError, parse_range

# Excel's default column, 8.43 characters of Calibri 11, and LibreOffice's, 2.258 cm; Excel's
# default row, 15 points, and LibreOffice's, 0.452 cm.
XLSX_WIDTH = 64
ODS_WIDTH = 85
XLSX_HEIGHT = 20
ODS_HEIGHT = 17
# A character of Excel's widths, in pixels: its default font's widest digit.
_DIGIT = 7

_FORMULA = re.compile(rb"<(?:\w+:)?f\b([^>]*?)(?:/>|>([^<]*)</(?:\w+:)?f>)")
# What follows a formula whose value wasn't saved: its cell's end, or an empty value (which,
# as text, is a saved empty string).
_NO_VALUE = re.compile(rb"\s*(?:</(?:\w+:)?c>|(<(?:\w+:)?v\s*/>|<(?:\w+:)?v\s*></(?:\w+:)?v>))")
_ARRAY = re.compile(rb'\bref="([A-Z]+\d+(?::[A-Z]+\d+)?)"')
# The most cells of an array formula filled in from one saved without its values.
_MOST_SPILLED = 100_000
_CELL = re.compile(rb'\br="([A-Z]+)(\d+)"')
_TYPE = re.compile(rb'\bt="(\w+)"')
_SHARED = re.compile(rb'\bsi="(\d+)"')
_COL = re.compile(rb"<(?:\w+:)?col\b([^>]*)/?>")
_ROW = re.compile(rb"<(?:\w+:)?row\b([^>]*)>")
# A styled cell's reference and style, in either order; and every cell's, its style empty for
# style 0, for a sheet whose rows or columns have styles a cell without one doesn't take.
_STYLED = re.compile(
    rb'<(?:\w+:)?c\b[^>]*?(?:\br="([A-Z]+)(\d+)"[^>]*?\bs="(\d+)"'
    rb'|\bs="(\d+)"[^>]*?\br="([A-Z]+)(\d+)")'
)
_EVERY = re.compile(rb'<(?:\w+:)?c\b(?=[^>]*?\br="([A-Z]+)(\d+)")(?:(?=[^>]*?\bs="(\d+)"))?')
_FORMAT = re.compile(rb"<(?:\w+:)?sheetFormatPr\b([^>]*)>")


def _attribute(name: bytes) -> re.Pattern[bytes]:
    return re.compile(rb"\b" + name + rb'="([^"]*)"')


_MIN, _MAX, _WIDTH, _HIDDEN = (_attribute(n) for n in (b"min", b"max", b"width", b"hidden"))
_R, _HT, _S, _STYLE = (_attribute(n) for n in (b"r", b"ht", b"s", b"style"))
_DEFAULT_WIDTH, _DEFAULT_HEIGHT = _attribute(b"defaultColWidth"), _attribute(b"defaultRowHeight")
_CUSTOM_FORMAT = _attribute(b"customFormat")

Runs = list[tuple[int, int, int]]


@dataclass
class Layout:
    """`formulas` by row, then column, from 0; `widths` `(first, last, px)`, every other column
    `width` px, and `heights` likewise for rows. Styles: `looks` by row, runs of `(first, last,
    style)` of its cells; `row_looks` and `column_looks` for the cells a file leaves out; each
    style's look in `palette` and number format in `formats` (an XLSX's), from 0, a plain cell;
    `shown`, by row then column, a cell's text as its file has it (an ODS's)."""

    formulas: dict[int, dict[int, str]] = field(default_factory=dict)
    # An XLSX's formula cells saved without a value, `(row, column)`.
    uncomputed: list[tuple[int, int]] = field(default_factory=list)
    widths: Runs = field(default_factory=list)
    width: int = XLSX_WIDTH
    heights: Runs = field(default_factory=list)
    height: int = XLSX_HEIGHT
    looks: dict[int, Runs] = field(default_factory=dict)
    row_looks: dict[int, int] = field(default_factory=dict)
    column_looks: Runs = field(default_factory=list)
    palette: list[dict[str, Any]] = field(default_factory=lambda: [{}])
    formats: list[str] = field(default_factory=list)
    shown: dict[int, dict[int, str]] = field(default_factory=dict)
    # An XLSX's AutoFilter: its range and its columns' filters (`sheet_filters.read`).
    auto_filter: tuple[str, dict[int, dict[str, Any]]] | None = None


def add_run(runs: Runs, first: int, last: int, value: int) -> None:
    """Add `(first, last, value)`, joining the run before when it's next to it and the same."""
    if runs and runs[-1][1] == first - 1 and runs[-1][2] == value:
        runs[-1] = (runs[-1][0], last, value)
    else:
        runs.append((first, last, value))


def read(path: Path, index: int) -> Layout:
    kind = path.suffix.lower()
    if not zipfile.is_zipfile(path):
        return Layout()
    with zipfile.ZipFile(path) as z:
        if kind in (".xlsx", ".xlsm"):
            part = sheet_part(z, index)
            try:
                found = _xlsx(z.read(part)) if part else Layout()
            except KeyError:
                return Layout()
            styles = xlsx_styles.read(z)
            found.palette, found.formats = styles.looks or [{}], styles.formats
            return found
        if kind == ".ods":
            from . import ods_layout  # it builds on this module's Layout

            return ods_layout.read(z, index)
    return Layout()


def put(formulas: dict[int, dict[int, str]], row: int, col: int, text: str) -> None:
    formulas.setdefault(row, {})[col] = text


def _xlsx(data: bytes) -> Layout:
    found = Layout()
    head = data[: max(data.find(b"sheetData"), 0)]
    if fmt := _FORMAT.search(head):
        if default := _DEFAULT_WIDTH.search(fmt[1]):
            found.width = round(float(default[1]) * _DIGIT)
        if default := _DEFAULT_HEIGHT.search(fmt[1]):
            found.height = round(float(default[1]) * 4 / 3)
    for col in _COL.finditer(head):
        attrs = col[1]
        first, last, width = _MIN.search(attrs), _MAX.search(attrs), _WIDTH.search(attrs)
        if not first or not last:
            continue
        hidden = _HIDDEN.search(attrs)
        px = 0 if hidden and hidden[1] in (b"1", b"true") else None
        if px is None:
            px = round(float(width[1]) * _DIGIT) if width else found.width
        a, b = int(first[1]) - 1, int(last[1]) - 1
        found.widths.append((a, b, px))
        if (style := _STYLE.search(attrs)) and style[1] != b"0":
            found.column_looks.append((a, b, int(style[1])))
    _rows(data, found)
    _styles(data, found)
    _formulas(data, found)
    found.auto_filter = sheet_filters.from_sheet(data)
    return found


def _rows(data: bytes, found: Layout) -> None:
    """Rows' heights, in points in the file, and the styles of the cells a row leaves out."""
    for row in _ROW.finditer(data):
        attrs = row[1]
        if b"ht=" not in attrs and b"hidden=" not in attrs and b"customFormat=" not in attrs:
            continue
        if not (r := _R.search(attrs)):
            continue
        n = int(r[1]) - 1
        hidden, height = _HIDDEN.search(attrs), _HT.search(attrs)
        if hidden and hidden[1] in (b"1", b"true"):
            add_run(found.heights, n, n, 0)
        elif height and (px := round(float(height[1]) * 4 / 3)) != found.height:
            add_run(found.heights, n, n, px)
        custom = _CUSTOM_FORMAT.search(attrs)
        if custom and custom[1] in (b"1", b"true") and (s := _S.search(attrs)) and s[1] != b"0":
            found.row_looks[n] = int(s[1])


def _styles(data: bytes, found: Layout) -> None:
    """Each cell's style, as runs along its row: joined here rather than by `add_run`, as a sheet
    can have a million cells. A cell without `s` is style 0, not its row's or column's, so its
    run is kept only where a row or column has a style of its own."""
    columns: dict[bytes, int] = {}
    looks = found.looks
    runs: list[tuple[int, int, int]] = []
    at = None
    if found.row_looks or found.column_looks:
        cells = _EVERY.findall(data)
    else:
        cells = [(a or e, b or f, c or d) for a, b, c, d, e, f in _STYLED.findall(data)]
    for letters, number, style in cells:
        c = columns.get(letters)
        if c is None:
            c = columns[letters] = column(letters.decode()) - 1
        if number != at:
            at, runs = number, looks.setdefault(int(number) - 1, [])
        s = int(style) if style else 0
        if runs and runs[-1][1] == c - 1 and runs[-1][2] == s:
            runs[-1] = (runs[-1][0], c, s)
        else:
            runs.append((c, c, s))
    if not found.column_looks:
        for row in [r for r in looks if r not in found.row_looks]:
            if not (kept := [run for run in looks[row] if run[2]]):
                del looks[row]
            elif len(kept) < len(looks[row]):
                looks[row] = kept


def _formulas(data: bytes, found: Layout) -> None:
    if b"<f" not in data and b":f" not in data:
        return
    masters: dict[bytes, tuple[int, int, str]] = {}
    pending: list[tuple[int, int, bytes]] = []
    for f in _FORMULA.finditer(data):
        # A formula's element comes first in its cell, so the tag before it is the cell's.
        start = data.rfind(b"<", 0, f.start())
        cell = _CELL.search(data, start, f.start())
        if not cell:
            continue
        row, col = int(cell[2]) - 1, column(cell[1].decode()) - 1
        attrs, text = f[1], html.unescape((f[2] or b"").decode("utf-8", "replace"))
        kind = _TYPE.search(attrs)
        if (none := _NO_VALUE.match(data, f.end())) and (
            none[1] is None or b't="str"' not in data[start : f.start()]
        ):
            _without_value(found, row, col, attrs if kind and kind[1] == b"array" else b"")
        shared = _SHARED.search(attrs) if kind and kind[1] == b"shared" else None
        if shared and not text:
            pending.append((row, col, shared[1]))
            continue
        if shared:
            masters[shared[1]] = (row, col, text)
        if text:
            array = kind is not None and kind[1] == b"array"
            put(found.formulas, row, col, f"{{={text}}}" if array else f"={text}")
    for row, col, si in pending:
        if si in masters:
            r, c, text = masters[si]
            put(found.formulas, row, col, f"={translate(text, row - r, col - c)}")


def _without_value(found: Layout, row: int, col: int, array: bytes) -> None:
    """Note a formula cell saved without its value, and an `array` formula's other cells."""
    found.uncomputed.append((row, col))
    if not (ref := _ARRAY.search(array)):
        return
    try:
        r0, c0, r1, c1 = parse_range(ref[1].decode())
    except SpreadsheetError:
        return
    if r1 is None or c1 is None or (r1 - r0 + 1) * (c1 - c0 + 1) > _MOST_SPILLED:
        return
    found.uncomputed.extend(
        (r, c) for r in range(r0, r1 + 1) for c in range(c0, c1 + 1) if (r, c) != (row, col)
    )


def look_at(found: Layout, row: int, col: int) -> int:
    """A cell's style: its own, else its row's, else its column's; 0 for a plain cell."""
    for first, last, style in found.looks.get(row, ()):
        if first > col:
            break
        if col <= last:
            return style
    if row in found.row_looks:
        return found.row_looks[row]
    for first, last, style in found.column_looks:
        if first <= col <= last:
            return style
    return 0
