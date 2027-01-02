"""The Spreadsheet editor's windows of a sheet (docs/editors/spreadsheet.md#how-it-works): values
as Read Spreadsheet gives them, formulas as written, columns' widths, and the sheet kept until its
file changes."""

import asyncio
import os
import re
import time
import zipfile

import openpyxl
import pytest
from helpers import make_ops
from spreadsheet_files import write_xlsx

from jig import sheet_layout, spreadsheet_editing, spreadsheet_view, spreadsheets
from jig.operations.base import Invalid

ROWS = [
    ["Name", "Price", "Double", "Error"],
    ["Ann", 3, ("=B2*2", 6), ("=1/0", "#DIV/0!")],
    ["Bob", 4.5, None, None],
]


def with_parts(path, change):
    """The XLSX at `path` with its first sheet's XML put through `change`."""
    with zipfile.ZipFile(path) as z:
        parts = {n: z.read(n) for n in z.namelist()}
    parts["xl/worksheets/sheet1.xml"] = change(parts["xl/worksheets/sheet1.xml"].decode()).encode()
    with zipfile.ZipFile(path, "w") as z:
        for name, data in parts.items():
            z.writestr(name, data)
    return path


@pytest.fixture(name="book")
def sheet_book(tmp_path):
    path = write_xlsx(tmp_path / "prices.xlsx", {"Prices": ROWS, "Hidden": [["x"]]}, ("Hidden",))

    def change(xml):
        # Column B 20 characters wide, C hidden, a shared formula down D4:D5 from D4, an array.
        cols = (
            '<cols><col min="2" max="2" width="20" customWidth="1"/>'
            '<col min="3" max="3" hidden="1"/></cols>'
        )
        shared = (
            '<row r="4"><c r="D4"><f t="shared" ref="D4:D5" si="0">B2+$B$2</f>'
            "<v>6</v></c></row>"
            '<row r="5"><c r="D5"><f t="shared" si="0"/><v>7.5</v></c>'
            '<c r="E5"><f t="array" ref="E5">SUM(B2:B3*2)</f><v>15</v></c></row>'
        )
        xml = xml.replace("<sheetData>", f"{cols}<sheetData>")
        return xml.replace("</sheetData>", f"{shared}</sheetData>")

    return with_parts(path, change)


def test_a_window_has_values_formulas_widths_and_the_sheets(book):
    got = spreadsheet_view.window(book)
    assert got["sheet"] == "Prices" and got["format"] == "xlsx"
    assert got["sheets"] == [
        {"name": "Prices", "hidden": False, "chart": False},
        {"name": "Hidden", "hidden": True, "chart": False},
    ]
    assert (got["rows"], got["columns"]) == (5, 5)
    assert got["cells"][:3] == [ROWS[0], ["Ann", 3, 6, "#DIV/0!"], ["Bob", 4.5]]
    assert got["formulas"] == [
        [1, 2, "=B2*2"],
        [1, 3, "=1/0"],
        [3, 3, "=B2+$B$2"],
        [4, 3, "=B3+$B$2"],
        [4, 4, "{=SUM(B2:B3*2)}"],
    ]
    assert got["widths"] == [[1, 1, 140], [2, 2, 0]] and got["width"] == 64


def test_a_window_is_a_part_of_the_sheet(book):
    got = spreadsheet_view.window(book, "1", top=1, left=1, rows=1, columns=2)
    assert got["cells"] == [[3, 6]] and got["formulas"] == [[1, 2, "=B2*2"]]
    assert spreadsheet_view.window(book, "Hidden")["cells"] == [["x"]]


def test_a_sheet_is_read_again_once_its_file_changes(book):
    assert spreadsheet_view.window(book)["cells"][1][0] == "Ann"
    with_parts(book, lambda xml: xml.replace("Ann", "Ada"))
    stat = book.stat()
    os.utime(book, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000_000))
    assert spreadsheet_view.window(book)["cells"][1][0] == "Ada"


def test_an_ods_shows_its_formulas_in_excels_notation_and_its_widths(tmp_path):
    t = "urn:oasis:names:tc:opendocument:xmlns:table:1.0"
    content = (
        '<?xml version="1.0" encoding="UTF-8"?><office:document-content '
        'xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
        'xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0" '
        'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" '
        f'xmlns:table="{t}" office:version="1.2"><office:automatic-styles>'
        '<style:style style:name="co1" style:family="table-column">'
        '<style:table-column-properties style:column-width="1in"/></style:style>'
        "</office:automatic-styles><office:body><office:spreadsheet>"
        '<table:table table:name="Data"><table:table-column table:number-columns-repeated="2"/>'
        '<table:table-column table:style-name="co1"/>'
        '<table:table-row><table:table-cell office:value-type="float" office:value="2">'
        "<text:p>2</text:p></table:table-cell>"
        '<table:table-cell table:number-columns-repeated="1"/>'
        '<table:table-cell table:formula="of:=SUM([.A1:.A3];[$Other.B2])&amp;&quot;;[.A1]&quot;" '
        'office:value-type="string"><text:p>x</text:p></table:table-cell></table:table-row>'
        "</table:table></office:spreadsheet></office:body></office:document-content>"
    )
    path = tmp_path / "data.ods"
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
        z.writestr("content.xml", content)
    got = spreadsheet_view.window(path)
    assert got["cells"] == [[2, None, "x"]]
    assert got["formulas"] == [[0, 2, '=SUM(A1:A3,Other!B2)&";[.A1]"']]
    assert got["widths"] == [[2, 2, 96]] and got["width"] == sheet_layout.ODS_WIDTH


def test_the_operation_refuses_what_it_cant_show(tmp_path):
    ops = make_ops(tmp_path)
    ops.paths.files.mkdir(parents=True, exist_ok=True)
    (ops.paths.files / "notes.txt").write_text("hi")
    with pytest.raises(Invalid):
        asyncio.run(ops.spreadsheet_window("notes.txt"))
    write_xlsx(ops.paths.files / "a.xlsx", {"A": [[1]]})
    with pytest.raises(Invalid, match="No sheet B"):
        asyncio.run(ops.spreadsheet_window("a.xlsx", "B"))
    assert asyncio.run(ops.spreadsheet_window("a.xlsx", rows=9999))["cells"] == [[1]]


def test_a_100000_row_sheet_opens_in_a_moment_and_scrolls_at_once(tmp_path):
    """F27d's check at scale: the first window reads the sheet; the next ones read what's kept."""
    rows = [["Id", "Name", "Price", "Double", "Note"]] + [
        [i, f"Item {i}", i * 1.25, (f"=C{i + 2}*2", i * 2.5), "x" * (i % 5)] for i in range(100_000)
    ]
    path = write_xlsx(tmp_path / "big.xlsx", {"Big": rows})
    began = time.perf_counter()
    first = spreadsheet_view.window(path, rows=60, columns=10)
    opened = time.perf_counter() - began
    began = time.perf_counter()
    last = spreadsheet_view.window(path, top=99_950, rows=60, columns=10)
    scrolled = time.perf_counter() - began
    assert first["rows"] == 100_001 and last["cells"][-1][0] == 99_999
    assert last["formulas"][-1] == [100_000, 3, "=C100001*2"]
    assert opened < 5 and scrolled < 0.05, (opened, scrolled)


def test_formulas_saved_without_values_are_worked_out_in_memory(tmp_path):
    """As a program that leaves computing to the reader saves them (openpyxl): filled in as the
    sheet is read, the file left as it was, and a value that was saved kept."""
    wb = openpyxl.Workbook()
    ws = wb.worksheets[0]
    ws.title = "Sums"
    ws.append([2, "=A1*3", "=1/0", '=Other!A1&"!"'])
    ws.append([None, None, None, None, "=B1+1"])
    wb.create_sheet("Other").append(["hi"])
    path = tmp_path / "bare.xlsx"
    wb.save(path)
    was = path.read_bytes()
    got = spreadsheet_view.window(path)
    assert got["cells"] == [[2, 6, "#DIV/0!", "hi!"], [None, None, None, None, 7]]
    assert (got["rows"], got["columns"]) == (2, 5)
    assert path.read_bytes() == was

    # A saved value isn't worked out again, and a saved empty text stays empty.
    def change(xml):
        row = (
            '<row r="3"><c r="A3"><f>1+1</f><v>9</v></c>'
            '<c r="B3" t="str"><f>"x"</f><v></v></c><c r="C3"><f>2+2</f><v/></c></row>'
        )
        xml = re.sub(r"<dimension [^>]*/>", "", xml)
        return xml.replace("</sheetData>", f"{row}</sheetData>")

    got = spreadsheet_view.window(with_parts(path, change))
    assert got["cells"][2] == [9, None, 4]


@pytest.mark.parametrize(
    ("formula", "shown"),
    [("=SEQUENCE(1,2)", "#SPILL!"), ("=FILTER(B1:B2,B1:B2>5)", "#CALC!")],
    ids=["spill", "no-match"],
)
def test_a_spill_or_calc_error_shows_in_its_cell_and_the_rest_is_worked_out(
    tmp_path, formula, shown
):
    """calamine can't read these two, so they're read for it: one once emptied every formula
    of the workbook."""
    wb = openpyxl.Workbook()
    wb.worksheets[0].append([formula, 1, "=B1+1"])
    wb.create_sheet("Two").append(["=2+2"])
    path = tmp_path / "spill.xlsx"
    wb.save(path)
    got = spreadsheet_view.window(path)
    assert got["cells"] == [[shown, 1, 2]] and got["formulas"][0] == [0, 0, formula]
    assert spreadsheet_view.window(path, "Two")["cells"] == [[4]]


def test_a_saved_spill_or_calc_error_is_read_everywhere(tmp_path):
    """As Excel saves them, and as a recalculation here writes them."""
    wb = openpyxl.Workbook()
    wb.worksheets[0].append([1])
    path = tmp_path / "saved.xlsx"
    wb.save(path)

    def change(xml):
        row = (
            '<row r="2"><c r="A2" t="e"><f>SEQUENCE(3)</f><v>#SPILL!</v></c>'
            '<c r="B2" t="e"><v>#CALC!</v></c><c r="C2" t="e"><v>#FIELD!</v></c>'
            '<c r="D2" t="e"><v>#N/A</v></c></row>'
        )
        xml = re.sub(r"<dimension [^>]*/>", "", xml)
        return xml.replace("</sheetData>", f"{row}</sheetData>")

    path = with_parts(path, change)
    was = path.read_bytes()
    errors = ["#SPILL!", "#CALC!", "#FIELD!", "#N/A"]
    assert spreadsheet_view.window(path)["cells"][1] == errors
    assert spreadsheets.read(path, header=False)["rows"][1] == errors
    assert spreadsheets.info(path)["sheets"][0]["rows"] == 2
    assert path.read_bytes() == was

    # A change recalculates the workbook, which writes them again, and it still opens.
    changed, _, _ = spreadsheet_editing.set_cells(path, "", "A3", [["=A1+1"]], True)
    path.write_bytes(changed)
    got = spreadsheet_view.window(path)
    # The typed errors are still what they were; SEQUENCE, a formula, is worked out afresh.
    assert got["cells"][2] == [2]
    assert got["cells"][1][1:] == ["#CALC!", "#FIELD!", "#N/A"]


def test_the_computed_copy_is_dropped_once_every_sheet_is_read(tmp_path):
    wb = openpyxl.Workbook()
    wb.worksheets[0].append(["=1+1"])
    wb.create_sheet("Two").append(["=2+2"])
    path = tmp_path / "two.xlsx"
    wb.save(path)
    assert spreadsheet_view.window(path)["cells"] == [[2]]
    assert spreadsheet_view._books[path].computed
    assert spreadsheet_view.window(path, "Two")["cells"] == [[4]]
    assert spreadsheet_view._books[path].computed is None
