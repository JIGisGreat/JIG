"""A sheet written into an ODS (docs/nodes/documents/spreadsheets.md#writing-spreadsheets): its
table as content.xml has it, written here as text, since odfpy takes seconds a thousand rows; a new
workbook's package around it, or an ODS's content.xml read by lxml, the table put in, and every
other part kept as it was. A formula is in Excel's notation, as LibreOffice reads `msoxl:`, and has
no saved value, as nothing here computes an ODS."""

from __future__ import annotations

import re
import zipfile
from collections.abc import Callable
from datetime import date, datetime
from io import BytesIO
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from lxml import etree  # pyright: ignore[reportAttributeAccessIssue] (compiled, no stubs)

from .spreadsheet_writing import Formula
from .spreadsheets import SpreadsheetError

_NS = {
    "office": "urn:oasis:names:tc:opendocument:xmlns:office:1.0",
    "style": "urn:oasis:names:tc:opendocument:xmlns:style:1.0",
    "text": "urn:oasis:names:tc:opendocument:xmlns:text:1.0",
    "table": "urn:oasis:names:tc:opendocument:xmlns:table:1.0",
    "number": "urn:oasis:names:tc:opendocument:xmlns:datastyle:1.0",
    "fo": "urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0",
    "meta": "urn:oasis:names:tc:opendocument:xmlns:meta:1.0",
    "msoxl": "http://schemas.microsoft.com/office/excel/formula",
}
_XMLNS = " ".join(f'xmlns:{k}="{v}"' for k, v in _NS.items())
_MIME = "application/vnd.oasis.opendocument.spreadsheet"
_PARSER = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=True)
_SPACES = re.compile(r"^ | {2,}")
_YMD = (
    '<number:year number:style="long"/><number:text>-</number:text><number:month '
    'number:style="long"/><number:text>-</number:text><number:day number:style="long"/>'
)
_HMS = (
    '<number:text> </number:text><number:hours number:style="long"/><number:text>:</number:text>'
    '<number:minutes number:style="long"/><number:text>:</number:text><number:seconds '
    'number:style="long"/>'
)
# JIG's styles, by name: dates shown as ISO text, and the header row bold.
_STYLES = {
    "jig-date": f'<number:date-style style:name="jig-date">{_YMD}</number:date-style>',
    "jig-date-time": f'<number:date-style style:name="jig-date-time">{_YMD}{_HMS}'
    "</number:date-style>",
    "jig-date-cell": '<style:style style:name="jig-date-cell" style:family="table-cell" '
    'style:data-style-name="jig-date"/>',
    "jig-date-time-cell": '<style:style style:name="jig-date-time-cell" '
    'style:family="table-cell" style:data-style-name="jig-date-time"/>',
    "jig-header": '<style:style style:name="jig-header" style:family="table-cell">'
    '<style:text-properties fo:font-weight="bold"/></style:style>',
}


def _n(prefix: str, name: str) -> str:
    """A name in a namespace, as lxml has it: {urn:…}table."""
    return f"{{{_NS[prefix]}}}{name}"


def _q(text: str) -> str:
    return escape(text, {'"': "&quot;"})


def _para(text: str) -> str:
    """A line as a paragraph's text, its runs of spaces and its tabs kept as ODF keeps them."""
    out = _SPACES.sub(
        lambda m: "<text:s/>" if m[0] == " " else f' <text:s text:c="{len(m[0]) - 1}"/>',
        escape(text),
    )
    return out.replace("\t", "<text:tab/>")


def _cell(value: Any, bold: bool) -> str:
    style = ' table:style-name="jig-header"' if bold else ""
    if value is None:
        return f"<table:table-cell{style}/>"
    if isinstance(value, Formula):
        return f'<table:table-cell table:formula="msoxl:{_q(value)}"/>'
    if isinstance(value, bool):
        word = "true" if value else "false"
        return (
            f'<table:table-cell{style} office:value-type="boolean" office:boolean-value="{word}">'
            f"<text:p>{word.upper()}</text:p></table:table-cell>"
        )
    if isinstance(value, int | float):
        return (
            f'<table:table-cell{style} office:value-type="float" office:value="{value!r}">'
            f"<text:p>{value}</text:p></table:table-cell>"
        )
    if isinstance(value, date):
        shown = value.isoformat(sep=" ") if isinstance(value, datetime) else value.isoformat()
        kind = "jig-date-time-cell" if isinstance(value, datetime) else "jig-date-cell"
        return (
            f'<table:table-cell table:style-name="{kind}" office:value-type="date" '
            f'office:date-value="{value.isoformat()}"><text:p>{shown}</text:p></table:table-cell>'
        )
    lines = "".join(f"<text:p>{_para(line)}</text:p>" for line in str(value).split("\n"))
    return f'<table:table-cell{style} office:value-type="string">{lines}</table:table-cell>'


def _table(rows: list[list[Any]], name: str, header: bool) -> str:
    width = max((len(r) for r in rows), default=1) or 1
    body = "".join(
        "<table:table-row>"
        + "".join(_cell(v, header and r == 0) for v in row)
        + "</table:table-row>"
        for r, row in enumerate(rows)
    )
    return (
        f'<table:table {_XMLNS} table:name="{_q(name)}"><table:table-column '
        f'table:number-columns-repeated="{width}"/>{body}</table:table>'
    )


def write_ods(rows: list[list[Any]], name: str, header: bool, into: Path | None) -> bytes:
    table = _table(rows, name, header)
    if into is None:
        return _package(table)
    return rewrite(into, lambda root: _put(root, etree.fromstring(table, _PARSER), name))


def rewrite(into: Path, change: Callable[[Any], Any]) -> bytes:
    """The ODS at `into` with its content.xml changed by `change`, given the root and giving
    the root to write (a new one when it declares `msoxl:`); every other part kept as it was."""
    try:
        with zipfile.ZipFile(into) as z:
            if b"encryption-data" in z.read("META-INF/manifest.xml"):
                raise SpreadsheetError(
                    "{name} has a password, which JIG can't open", name=into.name
                )
            root = change(etree.fromstring(z.read("content.xml"), _PARSER))
            content = etree.tostring(root, xml_declaration=True, encoding="UTF-8")
            out = BytesIO()
            with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as w:
                for info in z.infolist():
                    data = content if info.filename == "content.xml" else z.read(info)
                    w.writestr(info, data, compress_type=info.compress_type)
            return out.getvalue()
    except (zipfile.BadZipFile, KeyError, etree.XMLSyntaxError, OSError) as e:
        raise SpreadsheetError("{name} can't be read: {error}", name=into.name, error=e) from e


def spreadsheet(root: Any) -> Any:
    """content.xml's spreadsheet, which holds the tables."""
    office = _n("office", "")
    sheet = root.find(f"{office}body/{office}spreadsheet")
    if sheet is None:
        raise SpreadsheetError("The workbook has no spreadsheet in it")
    return sheet


def with_styles(root: Any) -> Any:
    """content.xml's root with JIG's styles and the formulas' prefix, as a cell JIG writes may
    use them: a new root when the prefix wasn't declared."""
    office = _n("office", "")
    if root.nsmap.get("msoxl") is None:
        nsmap = {**root.nsmap, "msoxl": _NS["msoxl"]}
        new = etree.Element(root.tag, attrib=dict(root.attrib), nsmap=nsmap)
        new.extend(list(root))
        root = new
    styles = root.find(f"{office}automatic-styles")
    if styles is None:
        styles = etree.Element(f"{office}automatic-styles")
        root.find(f"{office}body").addprevious(styles)
    have = {s.get(_n("style", "name")) for s in styles}
    for style, xml in _STYLES.items():
        if style not in have:
            styles.append(etree.fromstring(f"<x {_XMLNS}>{xml}</x>", _PARSER)[0])
    return root


def cell_element(value: Any) -> Any:
    """A cell as `write_ods` writes one, as an element."""
    return etree.fromstring(f"<x {_XMLNS}>{_cell(value, False)}</x>", _PARSER)[0]


def _put(root: Any, table: Any, name: str) -> Any:
    """`table` put in content.xml's spreadsheet in place of the one of its name, else after its
    last table, JIG's styles added if they're missing, and the formulas' prefix declared."""
    root = with_styles(root)
    sheet = spreadsheet(root)
    tables = sheet.findall(_n("table", "table"))
    named = _n("table", "name")
    there = next((t for t in tables if t.get(named) == name), None)
    if there is not None:
        there.addprevious(table)
        sheet.remove(there)
    elif tables:
        tables[-1].addnext(table)
    else:
        sheet.append(table)
    return root


def _package(table: str) -> bytes:
    """A new ODS with `table` its one sheet."""
    head = '<?xml version="1.0" encoding="UTF-8"?>'
    content = (
        f'{head}<office:document-content {_XMLNS} office:version="1.3"><office:automatic-styles>'
        f"{''.join(_STYLES.values())}</office:automatic-styles><office:body><office:spreadsheet>"
        f"{table}</office:spreadsheet></office:body></office:document-content>"
    )
    made = datetime.now().isoformat(timespec="seconds")
    parts = {
        "content.xml": content,
        "styles.xml": f'{head}<office:document-styles {_XMLNS} office:version="1.3"/>',
        "meta.xml": f'{head}<office:document-meta {_XMLNS} office:version="1.3"><office:meta>'
        f"<meta:generator>JIG</meta:generator><meta:creation-date>{made}</meta:creation-date>"
        "</office:meta></office:document-meta>",
    }
    entries = "".join(
        f'<manifest:file-entry manifest:full-path="{p}" manifest:media-type="text/xml"/>'
        for p in parts
    )
    manifest = (
        f'{head}<manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:'
        f'manifest:1.0" manifest:version="1.3"><manifest:file-entry manifest:full-path="/" '
        f'manifest:media-type="{_MIME}"/>{entries}</manifest:manifest>'
    )
    out = BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(zipfile.ZipInfo("mimetype"), _MIME, compress_type=zipfile.ZIP_STORED)
        z.writestr("META-INF/manifest.xml", manifest)
        for path, text in parts.items():
            z.writestr(path, text)
    return out.getvalue()
