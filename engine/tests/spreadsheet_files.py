"""Spreadsheets for the tests, written by hand: an XLSX's parts as Excel writes them, and an ODS
by odfpy, so the tests read what spreadsheet programs save without a writer of JIG's own."""

import zipfile
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from odf.opendocument import OpenDocumentSpreadsheet
from odf.table import Table, TableCell, TableRow
from odf.text import P

Cell = (
    Any  # text, a number, a bool, None, ("=formula", cached value or "#ERROR!"), ("date", serial)
)

_NS = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_PKG = "http://schemas.openxmlformats.org/package/2006/relationships"


def _letters(n: int) -> str:
    out = ""
    n += 1
    while n:
        n, r = divmod(n - 1, 26)
        out = chr(65 + r) + out
    return out


def _cell(ref: str, value: Cell) -> str:
    if value is None:
        return ""
    if isinstance(value, tuple) and value[0] == "date":
        return f'<c r="{ref}" s="1"><v>{value[1]}</v></c>'
    if isinstance(value, tuple):
        formula, cached = value
        f = f"<f>{escape(formula[1:])}</f>"
        if isinstance(cached, str) and cached.startswith("#"):  # an error, as Excel saves one
            return f'<c r="{ref}" t="e">{f}<v>{escape(cached)}</v></c>'
        if isinstance(cached, str):
            return f'<c r="{ref}" t="str">{f}<v>{escape(cached)}</v></c>'
        return f'<c r="{ref}">{f}<v>{cached}</v></c>'
    if isinstance(value, bool):
        return f'<c r="{ref}" t="b"><v>{int(value)}</v></c>'
    if isinstance(value, int | float):
        return f'<c r="{ref}"><v>{value}</v></c>'
    return f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{escape(value)}</t></is></c>'


def _sheet(rows: list[list[Cell]], top: int = 0) -> str:
    body = "".join(
        f'<row r="{r + 1 + top}">'
        + "".join(_cell(f"{_letters(c)}{r + 1 + top}", v) for c, v in enumerate(row))
        + "</row>"
        for r, row in enumerate(rows)
    )
    head = f'<?xml version="1.0" encoding="UTF-8"?><worksheet {_NS}>'
    return f"{head}<sheetData>{body}</sheetData></worksheet>"


def write_xlsx(
    path: Path,
    sheets: dict[str, list[list[Cell]]],
    hidden: tuple[str, ...] = (),
    title: str = "",
    author: str = "",
    top: int = 0,
) -> Path:
    """An XLSX of the sheets, in order, each a list of rows; `top` empty rows above each sheet's
    cells; `hidden` sheets hidden; a title and author in its core properties."""
    names = list(sheets)
    with zipfile.ZipFile(path, "w") as z:
        overrides = "".join(
            f'<Override PartName="/xl/worksheets/sheet{i + 1}.xml" ContentType="application/'
            'vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            for i in range(len(names))
        )
        z.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/'
            'package/2006/content-types"><Default Extension="rels" ContentType="application/'
            'vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" '
            'ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType='
            '"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-'
            'officedocument.spreadsheetml.styles+xml"/><Override PartName="/docProps/core.xml" '
            'ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
            f"{overrides}</Types>",
        )
        z.writestr(
            "_rels/.rels",
            f'<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="{_PKG}">'
            f'<Relationship Id="rId1" Type="{_R}/officeDocument" Target="xl/workbook.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/'
            'relationships/metadata/core-properties" Target="docProps/core.xml"/></Relationships>',
        )
        z.writestr(
            "docProps/core.xml",
            '<?xml version="1.0" encoding="UTF-8"?><cp:coreProperties xmlns:cp="http://schemas.'
            'openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/'
            'dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" xmlns:xsi="http://www.w3.'
            f'org/2001/XMLSchema-instance"><dc:title>{escape(title)}</dc:title><dc:creator>'
            f'{escape(author)}</dc:creator><dcterms:created xsi:type="dcterms:W3CDTF">'
            "2026-01-02T03:04:05Z</dcterms:created></cp:coreProperties>",
        )
        listed = "".join(
            f'<sheet name="{escape(n)}" sheetId="{i + 1}" r:id="rId{i + 1}"'
            + (' state="hidden"' if n in hidden else "")
            + "/>"
            for i, n in enumerate(names)
        )
        z.writestr(
            "xl/workbook.xml",
            f'<?xml version="1.0" encoding="UTF-8"?><workbook {_NS} xmlns:r="{_R}"><sheets>'
            f"{listed}</sheets></workbook>",
        )
        rels = "".join(
            f'<Relationship Id="rId{i + 1}" Type="{_R}/worksheet" '
            f'Target="worksheets/sheet{i + 1}.xml"/>'
            for i in range(len(names))
        )
        z.writestr(
            "xl/_rels/workbook.xml.rels",
            f'<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="{_PKG}">{rels}'
            f'<Relationship Id="rId{len(names) + 1}" Type="{_R}/styles" Target="styles.xml"/>'
            "</Relationships>",
        )
        z.writestr(
            "xl/styles.xml",
            f'<?xml version="1.0" encoding="UTF-8"?><styleSheet {_NS}><cellXfs count="2">'
            '<xf numFmtId="0"/><xf numFmtId="14" applyNumberFormat="1"/></cellXfs></styleSheet>',
        )
        for i, n in enumerate(names):
            z.writestr(f"xl/worksheets/sheet{i + 1}.xml", _sheet(sheets[n], top))
    return path


def write_ods(path: Path, sheets: dict[str, list[list[Cell]]], title: str = "") -> Path:
    """An ODS of the sheets, text and numbers, written by odfpy."""
    from odf.dc import Title

    doc = OpenDocumentSpreadsheet()
    if title:
        doc.meta.addElement(Title(text=title))
    for name, rows in sheets.items():
        table = Table(name=name)
        for row in rows:
            tr = TableRow()
            for value in row:
                if value is None:
                    tr.addElement(TableCell())
                elif isinstance(value, int | float) and not isinstance(value, bool):
                    cell = TableCell(valuetype="float", value=value)
                    cell.addElement(P(text=str(value)))
                    tr.addElement(cell)
                else:
                    cell = TableCell(valuetype="string")
                    cell.addElement(P(text=str(value)))
                    tr.addElement(cell)
            table.addElement(tr)
        doc.spreadsheet.addElement(table)  # pyright: ignore[reportAttributeAccessIssue]
    doc.save(str(path))
    return path
