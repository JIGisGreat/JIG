"""An XLSX's or XLSM's error values (docs/nodes/documents/spreadsheets.md#reading-spreadsheets).
calamine, which JIG reads spreadsheets with and formualizer computes them with, gives an error
cell as empty, so what it says is read from the sheet's part (`error_cells`); and it stops at one
it doesn't know, such as #SPILL! or #CALC!, so such a workbook is given to either in memory with
those made #N/A (`readable`, `recalculated`)."""

from __future__ import annotations

import html
import io
import re
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import formualizer
from lxml import etree  # pyright: ignore[reportAttributeAccessIssue] (compiled, no stubs)

from .formula_references import column

_PARSER = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=False)
_REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
# An error cell, `<c r="B4" t="e"><f>1/0</f><v>#DIV/0!</v></c>`, its address and value.
_ERROR_CELL = re.compile(rb'<(?:\w+:)?c\b([^>/]*?\bt="e"[^>/]*)>(.*?)</(?:\w+:)?c>', re.S)
_ADDRESS = re.compile(rb'\br="([A-Z]+)(\d+)"')
_VALUE = re.compile(rb"<(?:\w+:)?v>([^<]*)</")
_FORMULA = re.compile(rb"<(?:\w+:)?f\b")
# The error values calamine knows.
_KNOWN = ("#DIV/0!", "#N/A", "#NAME?", "#NULL!", "#NUM!", "#REF!", "#VALUE!")


def xml_part(z: zipfile.ZipFile, name: str) -> Any:
    try:
        return etree.fromstring(z.read(name), _PARSER)
    except (KeyError, etree.XMLSyntaxError):
        return None


def sheet_part(z: zipfile.ZipFile, index: int) -> str:
    """The part a workbook's sheet is in, by its place from 0, from workbook.xml and its rels."""
    book, rels = xml_part(z, "xl/workbook.xml"), xml_part(z, "xl/_rels/workbook.xml.rels")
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


def _said(value: re.Match[bytes]) -> str:
    return html.unescape(value[1].decode("utf-8", "replace"))


def error_cells(path: Path, index: int, data: bytes | None = None) -> dict[tuple[int, int], str]:
    """An XLSX's or XLSM's error cells (#DIV/0!), by row and column from 0, found in the sheet's
    part, read only if it has one. With `data`, in those bytes of the workbook rather than the
    file's."""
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
            found[(int(address[2]) - 1, column(address[1].decode()) - 1)] = _said(value)
    return found


def with_errors(grid: list[list[Any]], errors: dict, start: tuple[int, int]) -> None:
    top, left = start
    for (r, c), text in errors.items():
        r, c = r - top, c - left
        if 0 <= r < len(grid) and 0 <= c < len(grid[r]) and grid[r][c] == "":
            grid[r][c] = text


def _valued(cell: re.Match[bytes], value: re.Match[bytes], text: bytes) -> bytes:
    """An error cell's XML with `text` as its value."""
    start, end = (cell.start(2) - cell.start(0) + i for i in value.span(1))
    return cell[0][:start] + text + cell[0][end:]


def _rewritten(
    data: Path | bytes,
    parts: Callable[[zipfile.ZipFile], list[str]],
    change: Callable[[str, re.Match[bytes]], bytes],
    compression: int = zipfile.ZIP_STORED,
) -> bytes | None:
    """A workbook's bytes with each error cell of `parts` as `change(part, cell)` gives it;
    None when none changes."""
    held = io.BytesIO(data) if isinstance(data, bytes) else data
    if not zipfile.is_zipfile(held):
        return None
    out = io.BytesIO()
    with zipfile.ZipFile(held) as z:
        names = set(z.namelist())
        changed: dict[str, bytes] = {}
        for part in parts(z):
            if part not in names or b't="e"' not in (xml := z.read(part)):
                continue
            new = _ERROR_CELL.sub(lambda cell, part=part: change(part, cell), xml)
            if new != xml:
                changed[part] = new
        if not changed:
            return None
        with zipfile.ZipFile(out, "w", compression) as made:
            for name in z.namelist():
                made.writestr(name, changed[name] if name in changed else z.read(name))
    return out.getvalue()


def readable(source: Path | bytes, index: int) -> bytes | None:
    """The workbook's bytes with each error value in its sheet that calamine doesn't know made
    #N/A, for it to read, in memory: it gives an error cell as empty whichever it holds, and
    `error_cells` reads what it says from the workbook itself. None when there's nothing to
    change."""
    if isinstance(source, Path) and source.suffix.lower() not in (".xlsx", ".xlsm"):
        return None

    def plain(_part: str, cell: re.Match[bytes]) -> bytes:
        value = _VALUE.search(cell[2])
        if value is None or _said(value) in _KNOWN:
            return cell[0]
        return _valued(cell, value, b"#N/A")

    return _rewritten(source, lambda z: [sheet_part(z, index)], plain)


def _worksheets(z: zipfile.ZipFile) -> list[str]:
    return [n for n in z.namelist() if n.startswith("xl/worksheets/") and n.endswith(".xml")]


def recalculated(data: bytes) -> bytes:
    """An XLSX's formulas computed by formualizer, their values saved with them. An error value
    typed or pasted into a cell that it doesn't know (a formula's is computed again) is #N/A
    while it computes, and put back after."""
    held: dict[tuple[str, bytes], bytes] = {}

    def plain(part: str, cell: re.Match[bytes]) -> bytes:
        address, value = _ADDRESS.search(cell[1]), _VALUE.search(cell[2])
        if not address or not value or _FORMULA.search(cell[2]) or _said(value) in _KNOWN:
            return cell[0]
        held[part, address[0]] = value[1]
        return _valued(cell, value, b"#N/A")

    def back(part: str, cell: re.Match[bytes]) -> bytes:
        address, value = _ADDRESS.search(cell[1]), _VALUE.search(cell[2])
        if not address or not value or (part, address[0]) not in held:
            return cell[0]
        return _valued(cell, value, held[part, address[0]])

    given = _rewritten(data, _worksheets, plain) or data
    made = formualizer.recalculate_xlsx_bytes(given, external_links="cached")["bytes"]
    if not held:
        return made
    return _rewritten(made, _worksheets, back, zipfile.ZIP_DEFLATED) or made
