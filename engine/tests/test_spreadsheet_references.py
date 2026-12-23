"""The rest of an XLSX's references moved as rows and columns are inserted and deleted
(docs/nodes/documents/spreadsheets.md#changing-spreadsheets): newer Excel's extension, sparklines,
page breaks, ignored errors, protected ranges, pivot tables, comments' boxes, and a table left
without a data row. Read from the XML, as openpyxl drops most of them."""

import asyncio
import re
import zipfile
from pathlib import Path

import openpyxl
import pytest
from helpers import make_ops
from openpyxl.comments import Comment
from openpyxl.worksheet.pagebreak import Break
from openpyxl.worksheet.table import Table
from test_spreadsheet_editing import spreadsheet_home  # noqa: F401 (the fixture)

_X14 = 'xmlns:x14="http://schemas.microsoft.com/office/spreadsheetml/2009/9/main"'
_XM = 'xmlns:xm="http://schemas.microsoft.com/office/excel/2006/main"'


def _ext(body: str) -> str:
    return f'<ext uri="{{x}}" {_X14}>{body}</ext>'


def _validation(formula: str, sqref: str) -> str:
    return _ext(
        f'<x14:dataValidations count="1" {_XM}><x14:dataValidation type="list"><x14:formula1>'
        f"<xm:f>{formula}</xm:f></x14:formula1><xm:sqref>{sqref}</xm:sqref></x14:dataValidation>"
        "</x14:dataValidations>"
    )


_DATA_EXTENSION = (
    "<extLst>"
    + _ext(
        f'<x14:conditionalFormattings><x14:conditionalFormatting {_XM}><x14:cfRule type="dataBar">'
        '<x14:dataBar><x14:cfvo type="num"><xm:f>$B$1</xm:f></x14:cfvo></x14:dataBar></x14:cfRule>'
        "<xm:sqref>B2:B6</xm:sqref></x14:conditionalFormatting></x14:conditionalFormattings>"
    )
    + _validation("Other!$A$1:$A$3", "C2:C6")
    + _ext(
        f"<x14:sparklineGroups {_XM}><x14:sparklineGroup><x14:sparklines><x14:sparkline>"
        "<xm:f>Data!B2:B6</xm:f><xm:sqref>D1</xm:sqref></x14:sparkline></x14:sparklines>"
        "</x14:sparklineGroup></x14:sparklineGroups>"
    )
    + "</extLst>"
)


def _parts(path: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(path) as z:
        return {i.filename: z.read(i) for i in z.infolist()}


def _write(path: Path, parts: dict[str, bytes]) -> None:
    with zipfile.ZipFile(path, "w") as z:
        for name, data in parts.items():
            z.writestr(name, data)


def _xml(path: Path, part: str = "xl/worksheets/sheet1.xml") -> str:
    return _parts(path)[part].decode()


def _add(parts: dict[str, bytes], part: str, xml: str) -> None:
    """XML put at the end of a sheet's."""
    parts[part] = parts[part].decode().replace("</worksheet>", f"{xml}</worksheet>").encode()


def _book(path: Path) -> Path:
    book = openpyxl.Workbook()
    data = book.active
    assert data is not None
    data.title = "Data"
    for r in range(1, 7):
        data.append([f"r{r}", r, r * 10])
    data.row_breaks.append(Break(id=3))  # above row 4
    data["B4"].comment = Comment("four", "JIG")
    book.create_sheet("Other")["A1"] = "a"
    book.save(path)
    parts = _parts(path)
    _add(
        parts,
        "xl/worksheets/sheet1.xml",
        '<protectedRanges><protectedRange name="Prices" sqref="B2:C4"/></protectedRanges>',
    )
    _add(
        parts,
        "xl/worksheets/sheet1.xml",
        '<ignoredErrors><ignoredError sqref="A2:A6" numberStoredAsText="1"/></ignoredErrors>',
    )
    _add(parts, "xl/worksheets/sheet1.xml", _DATA_EXTENSION)
    _add(
        parts, "xl/worksheets/sheet2.xml", f"<extLst>{_validation('Data!$B$2:$B$6', 'A1')}</extLst>"
    )
    _write(path, parts)
    return path


def test_newer_excels_references_and_the_sheets_own_move(sheets):
    path = _book(sheets / "files" / "x.xlsx")
    ops = make_ops(sheets)
    asyncio.run(ops.insert_rows(path, 3, 2, "Data"))
    xml = _xml(path)
    assert "<xm:f>$B$1</xm:f><" in xml and "<xm:sqref>B2:B8</xm:sqref>" in xml
    assert "<xm:f>Other!$A$1:$A$3</xm:f>" in xml and "<xm:sqref>C2:C8</xm:sqref>" in xml
    assert "<xm:f>Data!B2:B8</xm:f><xm:sqref>D1</xm:sqref>" in xml
    assert re.search(r'<brk id="5"', xml) and 'sqref="A2:A8"' in xml and 'sqref="B2:C6"' in xml
    assert "<xm:f>Data!$B$2:$B$8</xm:f>" in _xml(path, "xl/worksheets/sheet2.xml")
    # A comment's box moves with its cell, two rows down.
    vml = next(v for k, v in _parts(path).items() if k.endswith(".vml")).decode()
    assert re.search(r"<\w+:Row>5</\w+:Row>", vml)
    # Deleting what they're on takes them out, and the extension emptied with them.
    asyncio.run(ops.delete_columns(path, "B", 3, "Data"))
    xml = _xml(path)
    assert "extLst" not in xml and "protectedRange" not in xml
    assert "<xm:f>Data!#REF!</xm:f>" in _xml(path, "xl/worksheets/sheet2.xml")
    asyncio.run(ops.delete_rows(path, 6, 1, "Data"))  # the row the break is above
    assert "rowBreaks" not in _xml(path)
    asyncio.run(ops.delete_rows(path, 2, 10, "Data"))
    assert "ignoredError" not in _xml(path)
    vml = next(v for k, v in _parts(path).items() if k.endswith(".vml")).decode()
    assert "Note" not in vml


def _pivot(path: Path) -> None:
    """A pivot table on Other at A10:B12, of Data!A1:C6."""
    parts = _parts(path)
    main = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    parts["xl/pivotCache/pivotCacheDefinition1.xml"] = (
        f'<pivotCacheDefinition {main}><cacheSource type="worksheet">'
        '<worksheetSource ref="A1:C6" sheet="Data"/></cacheSource></pivotCacheDefinition>'
    ).encode()
    parts["xl/pivotTables/pivotTable1.xml"] = (
        f'<pivotTableDefinition {main} name="Totals"><location ref="A10:B12" firstHeaderRow="1" '
        'firstDataRow="1" firstDataCol="1"/></pivotTableDefinition>'
    ).encode()
    rels = "xl/worksheets/_rels/sheet2.xml.rels"
    parts[rels] = (
        b'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        b'<Relationship Id="rId9" Target="../pivotTables/pivotTable1.xml" Type="http://schemas.'
        b'openxmlformats.org/officeDocument/2006/relationships/pivotTable"/></Relationships>'
    )
    _write(path, parts)


def test_pivot_tables_move_and_arent_cut_through(sheets):
    path = _book(sheets / "files" / "p.xlsx")
    _pivot(path)
    ops = make_ops(sheets)
    asyncio.run(ops.insert_rows(path, 1, 2, "Data"))
    assert 'ref="A3:C8"' in _xml(path, "xl/pivotCache/pivotCacheDefinition1.xml")
    asyncio.run(ops.insert_rows(path, 10, 1, "Other"))
    assert 'ref="A11:B13"' in _xml(path, "xl/pivotTables/pivotTable1.xml")
    with pytest.raises(Exception, match="through pivot table Totals"):
        asyncio.run(ops.insert_rows(path, 12, 1, "Other"))
    with pytest.raises(Exception, match="through pivot table Totals"):
        asyncio.run(ops.delete_rows(path, 13, 2, "Other"))
    # Deleted whole, it's taken out.
    asyncio.run(ops.delete_rows(path, 11, 3, "Other"))
    parts = _parts(path)
    assert "xl/pivotTables/pivotTable1.xml" not in parts
    assert "pivotTable" not in parts["xl/worksheets/_rels/sheet2.xml.rels"].decode()


def test_a_table_with_its_data_rows_deleted_keeps_one(sheets):
    path = sheets / "files" / "t.xlsx"
    book = openpyxl.Workbook()
    sheet = book.active
    assert sheet is not None
    for row in (["Name", "Price"], ["a", 1], ["b", 2], ["c", 3], [None, None, "below"]):
        sheet.append(row)
    sheet.add_table(Table(displayName="Prices", ref="A1:B4"))
    book.save(path)
    asyncio.run(make_ops(sheets).delete_rows(path, 2, 3))
    sheet = openpyxl.load_workbook(path).active
    assert sheet is not None
    table = sheet.tables["Prices"]
    assert table.ref == "A1:B2" and table.autoFilter.ref == "A1:B2"
    # Its row is a new one, not the one below.
    cells = [[c.value for c in row] for row in sheet.iter_rows()]
    assert cells == [["Name", "Price", None], [None, None, None], [None, None, "below"]]
