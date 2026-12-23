"""What the Spreadsheet editor shows of an ODS sheet beyond its values (`sheet_layout`'s Layout,
docs/editors/spreadsheet.md#styles): read from its content in one pass, its formulas, its
OpenFormula written as Excel's notation is; its columns' widths and rows' heights, from their
styles; and its cells' styles, each an automatic style over the named ones of `styles.xml`, with
the text a formatted cell shows as LibreOffice saved it, so its number format needs no reading."""

from __future__ import annotations

import re
import zipfile
from typing import Any

from lxml import etree  # pyright: ignore[reportAttributeAccessIssue] (compiled, no stubs)

from .sheet_layout import ODS_HEIGHT, ODS_WIDTH, Layout, add_run, put
from .xlsx_styles import coloured

# Formulas and shown text past this many cells of one repeated cell, or rows of one repeated
# row, aren't each listed.
_MOST_REPEATED = 1000

_T = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"
_S = "{urn:oasis:names:tc:opendocument:xmlns:style:1.0}"
_FO = "{urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0}"
_SVG = "{urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0}"
_OFFICE = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"
_P = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}p"
_TABLE, _ROW, _COLUMN = f"{_T}table", f"{_T}table-row", f"{_T}table-column"
_CELLS = (f"{_T}table-cell", f"{_T}covered-table-cell")
_STYLE, _DEFAULT, _FACE = f"{_S}style", f"{_S}default-style", f"{_S}font-face"
_UNITS = {"in": 96, "cm": 96 / 2.54, "mm": 96 / 25.4, "pt": 96 / 72, "pc": 16, "px": 1}
_LENGTH = re.compile(r"([\d.]+)\s*([a-z]+)")
# A cell's properties a look is made of, by the element they're on.
_PROPS = {
    f"{_S}text-properties": (
        f"{_FO}font-weight", f"{_FO}font-style", f"{_S}text-underline-style",
        f"{_S}text-line-through-style", f"{_FO}color", f"{_FO}font-size", f"{_S}font-name",
        f"{_FO}font-family",
    ),
    f"{_S}table-cell-properties": (
        f"{_FO}background-color", f"{_S}vertical-align", f"{_FO}wrap-option",
        f"{_S}text-align-source",
    ),
    f"{_S}paragraph-properties": (f"{_FO}text-align",),
}  # fmt: skip
_ALIGN = {"start": "start", "left": "start", "end": "end", "right": "end", "center": "center"}
_NUMERIC = {"float", "percentage", "currency", "date", "time"}


def _px(length: str | None) -> float | None:
    found = _LENGTH.fullmatch((length or "").strip())
    if not found or found[2] not in _UNITS:
        return None
    return float(found[1]) * _UNITS[found[2]]


def _repeated(el: Any, what: str) -> int:
    try:
        return max(int(el.get(f"{_T}number-{what}-repeated", "1")), 1)
    except ValueError:
        return 1


class _CellStyles:
    """The workbook's cell styles, named and automatic, each a look once used."""

    def __init__(self) -> None:
        self.raw: dict[str, dict[str, str]] = {}
        self.default: dict[str, str] = {}
        self.fonts: dict[str, str] = {}
        self.ids: dict[str, int] = {}
        self.palette: list[dict[str, Any]] = [{}]
        self.formatted: set[str] = set()

    def take(self, el: Any) -> None:
        """A `style:style` or `style:default-style` of cells."""
        props: dict[str, str] = {}
        for child in el:
            for name in _PROPS.get(child.tag, ()):
                if (value := child.get(name)) is not None:
                    props[name] = value
        if el.tag == _DEFAULT:
            self.default = props
            return
        if parent := el.get(f"{_S}parent-style-name"):
            props["parent"] = parent
        if data := el.get(f"{_S}data-style-name"):
            props["data"] = data
        self.raw[el.get(f"{_S}name", "")] = props

    def face(self, el: Any) -> None:
        family = (el.get(f"{_SVG}font-family") or "").strip("'\"")
        self.fonts[el.get(f"{_S}name", "")] = family

    def props(self, name: str) -> dict[str, str]:
        """A style's properties over its parents' and the default's."""
        chain, seen = [], set()
        while name in self.raw and name not in seen:
            seen.add(name)
            chain.append(self.raw[name])
            name = self.raw[name].get("parent", "")
        merged = dict(self.default)
        for props in reversed(chain):
            merged.update(props)
        return merged

    def id(self, name: str) -> int:
        if (found := self.ids.get(name)) is not None:
            return found
        props = self.props(name)
        look = self._look(props)
        if "data" in props:
            self.formatted.add(name)
        self.ids[name] = len(self.palette) if look else 0
        if look:
            self.palette.append(look)
        return self.ids[name]

    def _font(self, props: dict[str, str]) -> str | None:
        name = props.get(f"{_S}font-name")
        return self.fonts.get(name, name) if name else props.get(f"{_FO}font-family")

    def _look(self, props: dict[str, str]) -> dict[str, Any]:
        base = self.props("Default")
        weight = props.get(f"{_FO}font-weight", "normal")
        look: dict[str, Any] = {}
        if weight == "bold" or (weight.isdigit() and int(weight) >= 600):
            look["bold"] = True
        if props.get(f"{_FO}font-style") in ("italic", "oblique"):
            look["italic"] = True
        if props.get(f"{_S}text-underline-style", "none") != "none":
            look["underline"] = True
        if props.get(f"{_S}text-line-through-style", "none") != "none":
            look["strike"] = True
        size, plain = _px(props.get(f"{_FO}font-size")), _px(base.get(f"{_FO}font-size") or "10pt")
        if size and plain and abs(size - plain) > 0.01:
            look["size"] = round(size / plain, 3)
        if (font := self._font(props)) and font != self._font(base):
            look["font"] = font
        fill = props.get(f"{_FO}background-color")  # `transparent` too, not taken
        coloured(look, props.get(f"{_FO}color"), fill)
        if props.get(f"{_S}text-align-source") == "fix":
            if side := _ALIGN.get(props.get(f"{_FO}text-align", "")):
                look["align"] = side
            elif props.get(f"{_FO}text-align") == "justify":
                look["align"] = "justify"
        if up := {"top": "start", "middle": "center"}.get(props.get(f"{_S}vertical-align", "")):
            look["valign"] = up
        if props.get(f"{_FO}wrap-option") == "wrap":
            look["wrap"] = True
        return look


def _styles_part(z: zipfile.ZipFile, styles: _CellStyles) -> None:
    try:
        data = z.read("styles.xml")
    except KeyError:
        return
    parser = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=False)
    try:
        root = etree.fromstring(data, parser)
    except etree.XMLSyntaxError:
        return
    for el in root.iter(_FACE, _STYLE, _DEFAULT):
        if el.tag == _FACE:
            styles.face(el)
        elif el.get(f"{_S}family") == "table-cell":
            styles.take(el)


def read(z: zipfile.ZipFile, index: int) -> Layout:
    styles = _CellStyles()
    _styles_part(z, styles)
    try:
        with z.open("content.xml") as content:
            found = _content(content, index, styles)
    except KeyError:
        return Layout(width=ODS_WIDTH, height=ODS_HEIGHT)
    found.palette = styles.palette
    return found


def _content(content: object, index: int, styles: _CellStyles) -> Layout:
    found = Layout(width=ODS_WIDTH, height=ODS_HEIGHT)
    widths: dict[str, int] = {}
    heights: dict[str, int] = {}
    defaults: list[tuple[int, int, str]] = []  # columns' cell styles
    table, row, col, at, repeat = -1, 0, 0, 0, 1
    row_style = ""
    events = etree.iterparse(
        content, events=("start", "end"), resolve_entities=False, no_network=True
    )
    for event, el in events:
        tag = el.tag
        if event == "start":
            if tag == _TABLE:
                table, row, col = table + 1, 0, 0
            elif tag == _ROW and table == index:
                at, repeat = 0, _repeated(el, "rows")
                row_style = el.get(f"{_T}default-cell-style-name", "")
                px = heights.get(el.get(f"{_T}style-name", ""), ODS_HEIGHT)
                if el.get(f"{_T}visibility", "visible") != "visible":
                    px = 0
                if px != ODS_HEIGHT:
                    add_run(found.heights, row, row + repeat - 1, px)
            continue
        if tag == _FACE:
            styles.face(el)
        elif tag == _STYLE:
            family = el.get(f"{_S}family")
            if family == "table-cell":
                styles.take(el)
            elif family in ("table-column", "table-row"):
                what = "column-width" if family == "table-column" else "row-height"
                props = el.find(f"{_S}{family}-properties")
                px = _px(props.get(f"{_S}{what}")) if props is not None else None
                if px is not None:
                    (widths if family == "table-column" else heights)[el.get(f"{_S}name", "")] = (
                        round(px)
                    )
        elif table != index:
            if tag == _ROW:
                el.clear()
        elif tag == _COLUMN:
            n = _repeated(el, "columns")
            px = widths.get(el.get(f"{_T}style-name", ""))
            if el.get(f"{_T}visibility", "visible") != "visible":
                px = 0  # collapsed or filtered out, as a row is
            if px is not None and px != found.width:
                found.widths.append((col, col + n - 1, px))
            if cell_style := el.get(f"{_T}default-cell-style-name"):
                defaults.append((col, col + n - 1, cell_style))
            col += n
        elif tag in _CELLS:
            n = _repeated(el, "columns")
            _cell(el, found, styles, row, at, n, row_style, defaults)
            at += n
        elif tag == _ROW:
            _repeat_row(found, row, repeat)
            row += repeat
            el.clear()
        elif tag == _TABLE:
            break
    return found


def _cell(
    el: Any, found: Layout, styles: _CellStyles, row: int, at: int, n: int, row_style: str,
    defaults: list[tuple[int, int, str]],
) -> None:  # fmt: skip
    if formula := el.get(f"{_T}formula"):
        text = excel_notation(formula)
        for c in range(at, at + min(n, _MOST_REPEATED)):
            put(found.formulas, row, c, text)
    name = el.get(f"{_T}style-name") or row_style
    if not name:
        name = next((s for first, last, s in defaults if first <= at <= last), "")
    if not name:
        return
    if look := styles.id(name):
        add_run(found.looks.setdefault(row, []), at, at + n - 1, look)
    if name in styles.formatted and el.get(f"{_OFFICE}value-type") in _NUMERIC:
        # Its own paragraphs, not its comment's (`office:annotation`).
        shown = "\n".join("".join(p.itertext()) for p in el.findall(_P))
        for c in range(at, at + min(n, _MOST_REPEATED)):
            put(found.shown, row, c, shown)


def _repeat_row(found: Layout, row: int, repeat: int) -> None:
    """A row repeated: its cells' styles and shown text for the rows after, as many as are
    listed."""
    looks, shown = found.looks.get(row), found.shown.get(row)
    for r in range(row + 1, row + min(repeat, _MOST_REPEATED)):
        if looks:
            found.looks[r] = looks
        if shown:
            found.shown[r] = dict(shown)


_REFERENCE = re.compile(r"\[([^\]]+)\]")
_PREFIX = re.compile(r"^\w+:(?==)")


def _reference(m: re.Match) -> str:
    parts = []
    for part in m[1].split(":"):
        sheet, dot, cell = part.rpartition(".")
        sheet = sheet.lstrip("$")
        parts.append(f"{sheet}!{cell}" if dot and sheet else cell if dot else part)
    return ":".join(parts)


def excel_notation(formula: str) -> str:
    """An ODS's OpenFormula (`of:=SUM([.A1:.A3];[$Data.B2])`) as Excel writes it
    (`=SUM(A1:A3,Data!B2)`), for showing: references unbracketed and `;` as `,`, outside text."""
    pieces = _PREFIX.sub("", formula).split('"')
    for i in range(0, len(pieces), 2):
        pieces[i] = _REFERENCE.sub(_reference, pieces[i]).replace(";", ",")
    return '"'.join(pieces)
