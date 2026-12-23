"""A sheet's styles in the Spreadsheet editor (docs/editors/spreadsheet.md#styles): rows'
heights, cells' fonts, colours and alignment, and their number formats, an XLSX's from its styles
and an ODS's from its content."""

import datetime
import time
import zipfile

import pytest
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from jig import sheet_layout, spreadsheet_view
from jig.number_formats import format_value
from jig.xlsx_styles import coloured


@pytest.mark.parametrize(
    ("code", "value", "shown"),
    [
        ("0.00", 3.14159, "3.14"),
        ("#,##0", 1234567.8, "1,234,568"),
        ("#,##0.00", -1234.5, "-1,234.50"),
        ("0%", 0.256, "26%"),
        ("0.00E+00", 12345, "1.23E+04"),
        ("##0.0E+0", 12345, "12.3E+3"),
        ("# ?/?", 1.5, "1 1/2"),
        ("?/16", 0.5, "8/16"),
        ("# ?/10", 0.35, "4/10"),
        ("# ??/100", 1.237, "1 24/100"),
        ("0\\;0", 12, "1;2"),
        ('0.0,," M"', 12345678, "12.3 M"),
        ("000-0000", 5551234, "555-1234"),
        ("#.00", 0.5, ".50"),
        ("0.0", -0.04, "-0.0"),
        ("0.0;(0.0)", -0.04, "(0.0)"),
        ("[$€-407] #,##0.00", 1234.5, "€ 1,234.50"),
        ('0;-0;"zero"', 0, "zero"),
        ('0;-0;"zero";"text: "@', "hey", "text: hey"),
        ("yyyy-mm-dd", "2026-11-15T00:00:00", "2026-11-15"),
        ("dddd, mmmm d, yyyy", "2026-11-15", "Sunday, November 15, 2026"),
        ("h:mm AM/PM", "2026-11-15T13:05:09", "1:05 PM"),
        ("hh:mm:ss", "13:05:09", "13:05:09"),
        ("[h]:mm:ss", "27:30:15", "27:30:15"),
    ],
)
def test_a_number_format_shows_a_value_as_excel_does(code, value, shown):
    got = format_value(code, value)
    assert got and got[0] == shown


def test_a_sections_colour_and_conditions_are_kept():
    assert format_value('"$"#,##0.00_);[Red]("$"#,##0.00)', -12.5) == ("($12.50)", "#ff0000")
    assert format_value("[>=100][Red]0;[Blue]0", 150) == ("150", "#ff0000")
    assert format_value("[>=100][Red]0;[Blue]0", 5) == ("5", "#0000ff")
    assert format_value("General", 5) is None and format_value("@", 5) is None
    assert format_value("0.00", True) is None


def test_only_a_colour_is_taken_as_one():
    # A file's colour goes into a cell's style, so nothing more may come with it.
    look: dict = {}
    coloured(look, "red; background-image: url(https://example.invalid/x)", "#fff; outline: 0")
    assert look == {}
    coloured(look, "#00AA00", None)
    assert look == {"colour": "#00aa00"}


def test_an_xlsxs_heights_looks_and_formats_come_with_its_windows(tmp_path):
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "S"
    ws["A1"] = "Title"
    ws["A1"].font = Font(bold=True, size=22, color="FF0000")
    ws["B1"], ws["B1"].number_format = 1234.5, "#,##0.00"
    ws["C1"], ws["C1"].number_format = datetime.date(2026, 11, 15), "d mmm yyyy"
    ws["D1"], ws["D1"].number_format = -0.25, "0%;[Red]-0%"
    ws["A2"] = "Filled"
    ws["A2"].fill = PatternFill("solid", fgColor="FFFF00")
    ws["A2"].alignment = Alignment(horizontal="center", vertical="top", wrap_text=True)
    ws["B2"] = "Plain black"
    ws["B2"].font = Font(color="000000", italic=True, name="Arial")
    ws.row_dimensions[1].height = 30
    ws.row_dimensions[3].hidden = True
    ws.column_dimensions["E"].font = Font(underline="single")
    wb.save(tmp_path / "s.xlsx")
    got = spreadsheet_view.window(tmp_path / "s.xlsx", rows=4, columns=6)
    assert got["height"] == 20 and got["heights"] == [[0, 0, 40], [2, 2, 0]]
    looks = {(r, c): got["styles"][str(s)] for r, c, s in got["looks"]}
    assert looks[0, 0] == {"bold": True, "size": 2.0, "colour": "#ff0000"}
    assert looks[1, 0] == {
        "fill": "#ffff00", "colour": "#000000", "align": "center", "valign": "start", "wrap": True
    }  # fmt: skip
    assert looks[1, 1] == {"italic": True, "font": "Arial"}  # black text follows the theme
    assert looks[3, 4] == {"underline": True}  # the column's style, on a cell it leaves out
    assert got["shown"] == [[0, 1, "1,234.50"], [0, 2, "15 Nov 2026"], [0, 3, "-25%", "#ff0000"]]
    assert got["cells"][0][1:] == [1234.5, "2026-11-15", -0.25]


def test_a_cells_style_whatever_its_attributes_order_and_none_is_style_0():
    """`s` before `r`, as some writers have it; and a cell without `s` in a row or column with a
    style is style 0, as OOXML says, while the cells the file leaves out take the row's."""
    sheet = (
        b'<worksheet><cols><col min="4" max="4" style="5"/></cols><sheetData>'
        b'<row r="1"><c s="3" r="A1"><v>1</v></c><c r="B1" t="n" s="4"><v>2</v></c></row>'
        b'<row r="2" s="7" customFormat="1"><c r="A2"><v>3</v></c><c r="C2" s="2"/></row>'
        b'<row r="3"><c r="D3"><v>4</v></c></row></sheetData></worksheet>'
    )
    found = sheet_layout._xlsx(sheet)
    at = lambda r, c: sheet_layout.look_at(found, r, c)  # noqa: E731
    assert (at(0, 0), at(0, 1)) == (3, 4)
    assert (at(1, 0), at(1, 1), at(1, 2)) == (0, 7, 2)
    assert (at(2, 3), at(5, 3)) == (0, 5)
    # Without them, only the styled cells are kept.
    sheet = sheet.replace(b' s="7" customFormat="1"', b"").replace(b' style="5"', b"")
    plain = sheet_layout._xlsx(sheet)
    assert plain.looks == {0: [(0, 0, 3), (1, 1, 4)], 1: [(2, 2, 2)]}


def test_an_ods_shows_its_styles_the_text_it_saved_and_hides_what_it_hides(tmp_path):
    ns = (
        'xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
        'xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0" '
        'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" '
        'xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0" '
        'xmlns:number="urn:oasis:names:tc:opendocument:xmlns:datastyle:1.0" '
        'xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0"'
    )
    styles = (
        f'<?xml version="1.0" encoding="UTF-8"?><office:document-styles {ns}><office:styles>'
        '<style:style style:name="Default" style:family="table-cell">'
        '<style:text-properties fo:font-size="10pt"/></style:style>'
        '<style:style style:name="Heading" style:family="table-cell" '
        'style:parent-style-name="Default"><style:text-properties fo:font-weight="bold" '
        'fo:font-size="20pt"/></style:style></office:styles></office:document-styles>'
    )
    content = (
        f'<?xml version="1.0" encoding="UTF-8"?><office:document-content {ns}>'
        "<office:automatic-styles>"
        '<style:style style:name="ro1" style:family="table-row">'
        '<style:table-row-properties style:row-height="0.5in"/></style:style>'
        '<style:style style:name="ce1" style:family="table-cell" style:parent-style-name="Heading">'
        '<style:table-cell-properties fo:background-color="#ccffcc" '
        'style:text-align-source="fix"/><style:paragraph-properties fo:text-align="center"/>'
        "</style:style>"
        '<style:style style:name="ce2" style:family="table-cell" '
        'style:data-style-name="N1"/>'
        '<style:style style:name="ce3" style:family="table-cell"><style:text-properties '
        'fo:color="red; background-image: url(https://example.invalid/x)"/>'
        '<style:table-cell-properties fo:background-color="#fff; outline: 9px solid red"/>'
        "</style:style></office:automatic-styles>"
        '<office:body><office:spreadsheet><table:table table:name="Data">'
        '<table:table-column table:number-columns-repeated="2"/>'
        '<table:table-column table:visibility="collapse"/>'
        '<table:table-row table:style-name="ro1"><table:table-cell table:style-name="ce1" '
        'office:value-type="string"><text:p>Head</text:p></table:table-cell>'
        '<table:table-cell table:style-name="ce2" office:value-type="float" office:value="0.5">'
        "<office:annotation><text:p>A comment</text:p></office:annotation>"
        "<text:p>50.00%</text:p></table:table-cell>"
        '<table:table-cell table:style-name="ce3" office:value-type="string"><text:p>Odd</text:p>'
        "</table:table-cell></table:table-row>"
        '<table:table-row table:visibility="collapse"><table:table-cell office:value-type="float" '
        'office:value="1"><text:p>1</text:p></table:table-cell></table:table-row>'
        "</table:table></office:spreadsheet></office:body></office:document-content>"
    )
    path = tmp_path / "s.ods"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("mimetype", "application/vnd.oasis.opendocument.spreadsheet")
        z.writestr(
            "META-INF/manifest.xml",
            '<?xml version="1.0" encoding="UTF-8"?><manifest:manifest xmlns:manifest='
            '"urn:oasis:names:tc:opendocument:xmlns:manifest:1.0"><manifest:file-entry '
            'manifest:full-path="/" manifest:media-type="application/vnd.oasis.opendocument.'
            'spreadsheet"/><manifest:file-entry manifest:full-path="content.xml" '
            'manifest:media-type="text/xml"/></manifest:manifest>',
        )
        z.writestr("styles.xml", styles)
        z.writestr("content.xml", content)
    got = spreadsheet_view.window(path)
    assert got["height"] == 17 and got["heights"] == [[0, 0, 48], [1, 1, 0]]
    assert got["widths"] == [[2, 2, 0]]  # a hidden column too (H67)
    assert [[r, c] for r, c, _ in got["looks"]] == [[0, 0]]  # C1's colours aren't colours
    assert got["styles"][str(got["looks"][0][2])] == {
        "bold": True, "size": 2.0, "fill": "#ccffcc", "colour": "#000000", "align": "center"
    }  # fmt: skip
    assert got["shown"] == [[0, 1, "50.00%"]]  # its comment left out


def test_a_100000_row_styled_sheet_still_opens_in_a_moment(tmp_path):
    wb = Workbook(write_only=True)
    ws = wb.create_sheet("Big")
    from openpyxl.cell import WriteOnlyCell

    bold = Font(bold=True)
    for i in range(100_000):
        price = WriteOnlyCell(ws, value=i * 1.25)
        price.number_format = "#,##0.00"
        name = WriteOnlyCell(ws, value=f"Item {i}")
        name.font = bold
        ws.append([i, name, price, "x" * (i % 5), i % 7, i * 2])
    wb.save(tmp_path / "big.xlsx")
    began = time.perf_counter()
    first = spreadsheet_view.window(tmp_path / "big.xlsx", rows=60, columns=10)
    opened = time.perf_counter() - began
    began = time.perf_counter()
    last = spreadsheet_view.window(tmp_path / "big.xlsx", top=99_950, rows=60, columns=10)
    scrolled = time.perf_counter() - began
    assert first["shown"][1] == [1, 2, "1.25"] and last["shown"][-1] == [99_999, 2, "124,998.75"]
    assert opened < 5 and scrolled < 0.05, (opened, scrolled)
