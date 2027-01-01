"""A new XLSX of one sheet (docs/nodes/documents/spreadsheets.md#writing-spreadsheets), its parts
written here as text, as openpyxl takes seconds for ten thousand rows: the workbook, its styles (the
header's bold, dates as ISO text) and the sheet, its text inline. openpyxl adds a sheet to a
workbook that's there (`spreadsheet_writing`)."""

from __future__ import annotations

import math
import zipfile
from datetime import UTC, date, datetime
from io import BytesIO
from typing import Any
from xml.sax.saxutils import escape

from .formula_references import letters
from .spreadsheet_writing import Formula

_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_PKG = "http://schemas.openxmlformats.org/package/2006/relationships"
_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml"
_HEAD = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
_EPOCH = datetime(1899, 12, 30)
# Styles by their place in cellXfs: 0 plain, 1 bold (the header), 2 a date, 3 a date and time.
_STYLES = (
    f'{_HEAD}<styleSheet xmlns="{_MAIN}"><numFmts count="2"><numFmt numFmtId="164" '
    'formatCode="yyyy-mm-dd"/><numFmt numFmtId="165" formatCode="yyyy-mm-dd h:mm:ss"/></numFmts>'
    '<fonts count="2"><font><sz val="11"/><name val="Calibri"/><family val="2"/><scheme '
    'val="minor"/></font><font><b/><sz val="11"/><name val="Calibri"/><family val="2"/><scheme '
    'val="minor"/></font></fonts><fills count="2"><fill><patternFill patternType="none"/></fill>'
    '<fill><patternFill patternType="gray125"/></fill></fills><borders count="1"><border><left/>'
    '<right/><top/><bottom/><diagonal/></border></borders><cellStyleXfs count="1"><xf '
    'numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="4"><xf '
    'numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="0" fontId="1" '
    'fillId="0" borderId="0" xfId="0" applyFont="1"/><xf numFmtId="164" fontId="0" fillId="0" '
    'borderId="0" xfId="0" applyNumberFormat="1"/><xf numFmtId="165" fontId="0" fillId="0" '
    'borderId="0" xfId="0" applyNumberFormat="1"/></cellXfs><cellStyles count="1"><cellStyle '
    'name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>'
)


def _text(ref: str, text: str, style: str) -> str:
    return (
        f'<c r="{ref}"{style} t="inlineStr"><is><t xml:space="preserve">{escape(text)}</t></is></c>'
    )


def cell_xml(ref: str, value: Any, bold: bool) -> str:
    """A cell's XML, its text inline; nothing for an empty one."""
    if value is None:
        return ""
    kind = type(value)
    if kind is int or (kind is float and math.isfinite(value)):
        return f'<c r="{ref}"><v>{value!r}</v></c>'
    if kind is bool:
        return f'<c r="{ref}" t="b"><v>{int(value)}</v></c>'
    if kind is Formula:
        return f'<c r="{ref}"><f>{escape(value[1:])}</f></c>'
    if kind is datetime:
        serial = (value - _EPOCH).total_seconds() / 86400
        return f'<c r="{ref}" s="3"><v>{serial!r}</v></c>'
    if kind is date:
        return f'<c r="{ref}" s="2"><v>{(value - _EPOCH.date()).days}</v></c>'
    return _text(ref, str(value), ' s="1"' if bold else "")


def _sheet(rows: list[list[Any]], header: bool) -> str:
    width = max((len(r) for r in rows), default=0)
    names = [letters(c + 1) for c in range(width)]
    body = "".join(
        f'<row r="{r + 1}">'
        + "".join(cell_xml(f"{names[c]}{r + 1}", v, header and r == 0) for c, v in enumerate(row))
        + "</row>"
        for r, row in enumerate(rows)
    )
    return f'{_HEAD}<worksheet xmlns="{_MAIN}"><sheetData>{body}</sheetData></worksheet>'


def new_xlsx(rows: list[list[Any]], name: str, header: bool) -> bytes:
    """An XLSX with `rows` its one sheet, `name`; with `header`, the first row bold. Its program
    computes its formulas when it opens it (`fullCalcOnLoad`)."""
    made = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    parts = {
        "[Content_Types].xml": f'{_HEAD}<Types xmlns="http://schemas.openxmlformats.org/package/'
        '2006/content-types"><Default Extension="rels" ContentType="application/vnd.'
        'openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType='
        f'"application/xml"/><Override PartName="/xl/workbook.xml" ContentType="{_TYPE}.sheet.'
        f'main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="{_TYPE}.'
        f'worksheet+xml"/><Override PartName="/xl/styles.xml" ContentType="{_TYPE}.styles+xml"/>'
        '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-'
        'package.core-properties+xml"/></Types>',
        "_rels/.rels": f'{_HEAD}<Relationships xmlns="{_PKG}"><Relationship Id="rId1" Type="'
        f'{_R}/officeDocument" Target="xl/workbook.xml"/><Relationship Id="rId2" Type="{_PKG}/'
        'metadata/core-properties" Target="docProps/core.xml"/></Relationships>',
        "docProps/core.xml": f'{_HEAD}<cp:coreProperties xmlns:cp="http://schemas.openxmlformats'
        '.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/" '
        'xmlns:dcterms="http://purl.org/dc/terms/" xmlns:xsi="http://www.w3.org/2001/'
        'XMLSchema-instance"><dcterms:created xsi:type="dcterms:W3CDTF">'
        f"{made}</dcterms:created></cp:coreProperties>",
        "xl/workbook.xml": f'{_HEAD}<workbook xmlns="{_MAIN}" xmlns:r="{_R}"><sheets><sheet '
        f'name="{escape(name, {chr(34): "&quot;"})}" sheetId="1" r:id="rId1"/></sheets><calcPr '
        'calcId="191029" fullCalcOnLoad="1"/></workbook>',
        "xl/_rels/workbook.xml.rels": f'{_HEAD}<Relationships xmlns="{_PKG}"><Relationship '
        f'Id="rId1" Type="{_R}/worksheet" Target="worksheets/sheet1.xml"/><Relationship '
        f'Id="rId2" Type="{_R}/styles" Target="styles.xml"/></Relationships>',
        "xl/styles.xml": _STYLES,
        "xl/worksheets/sheet1.xml": _sheet(rows, header),
    }
    out = BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for path, text in parts.items():
            z.writestr(path, text)
    return out.getvalue()
