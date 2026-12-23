"""Spreadsheets written (docs/nodes/documents/spreadsheets.md#writing-spreadsheets): Write
Spreadsheet's XLSX and ODS read back as written, formulas computed only when asked, a sheet added to
a workbook or put in place of one, and its limits."""

import asyncio
import time
import zipfile

import openpyxl
import pytest
from helpers import link, make_ops, node, sock
from spreadsheet_files import write_xlsx
from test_files import run_root

from jig import default_registry, spreadsheets
from jig.calls import NodeError

TABLE = [
    {"Name": "Pen", "Cost": 1.5, "Count": 4, "When": "2026-01-02", "Ok": True},
    {"Name": "Ink", "Cost": 3, "When": "2026-01-02T03:04:05", "Note": "  two  spaces\nand a line"},
    {"Name": "=1+1", "Cost": None, "Note": {"a": [1, 2]}},
]


@pytest.fixture(name="home")
def spreadsheet_home(tmp_path):
    (tmp_path / "files").mkdir()
    return tmp_path


def write(home, rows, file="out.xlsx", **values):
    out, _ = run_root(
        [node("w", "document.write_spreadsheet", values={"rows": rows, "file": file, **values})],
        [link("w", "path", "out", "p"), link("w", "file_name", "out", "n")],
        [sock("p", "string"), sock("n", "string")],
        home,
    )
    return out


@pytest.mark.parametrize("file", ["out.xlsx", "out.ods"])
def test_a_table_is_read_back_as_it_was_written(home, file):
    out = write(home, TABLE, file)
    path = home / "files" / file
    assert out["p"] == str(path) and out["n"] == file
    found = spreadsheets.read(path)
    assert found["columns"] == ["Name", "Cost", "Count", "When", "Ok", "Note"]
    # Numbers, true and false and ISO dates as such, text with = as text (Formulas is off), and
    # a list or object as JSON.
    assert found["rows"] == [
        {"Name": "Pen", "Cost": 1.5, "Count": 4, "When": "2026-01-02", "Ok": True, "Note": None},
        {
            "Name": "Ink",
            "Cost": 3,
            "Count": None,
            "When": "2026-01-02T03:04:05",
            "Ok": None,
            "Note": "  two  spaces\nand a line",
        },
        {
            "Name": "=1+1",
            "Cost": None,
            "Count": None,
            "When": None,
            "Ok": None,
            "Note": '{"a": [1, 2]}',
        },
    ]
    assert found["sheets"] == ["Sheet1"]


def test_the_header_is_bold_and_dates_are_shown_as_dates(home):
    write(home, TABLE)
    book = openpyxl.load_workbook(home / "files" / "out.xlsx")
    sheet = book.active
    assert sheet is not None and sheet["A1"].font.b and not sheet["A2"].font.b
    assert sheet["D2"].is_date and sheet["D2"].number_format == "yyyy-mm-dd"
    assert book.calculation.fullCalcOnLoad
    # Rows that are lists are written as they are, the first row not bold.
    write(home, [["a", 1], ["b"]], "lists.xlsx", header=False)
    found = spreadsheets.read(home / "files" / "lists.xlsx", header=False)
    assert found["rows"] == [["a", 1], ["b", None]]


def test_formulas_are_written_and_computed_only_when_asked(home):
    rows = [[2, 3, "=A1*B1", "=1/0", '=SUM(A1:B1)&" in all"']]
    write(home, rows, "f.xlsx", formulas=True)
    found = spreadsheets.read(home / "files" / "f.xlsx", header=False)
    assert found["rows"] == [[2, 3, 6, "#DIV/0!", "5 in all"]]
    sheet = openpyxl.load_workbook(home / "files" / "f.xlsx").active
    assert sheet is not None and sheet["C1"].value == "=A1*B1"
    # A formula that can't be read stops the write before anything is written.
    with pytest.raises(NodeError, match="The formulas can't be computed"):
        write(home, [["=1+"]], "bad.xlsx", formulas=True)
    assert not (home / "files" / "bad.xlsx").exists()
    # An ODS's formula is in Excel's notation, for LibreOffice to compute when it opens it.
    write(home, rows, "f.ods", formulas=True)
    content = zipfile.ZipFile(home / "files" / "f.ods").read("content.xml").decode()
    assert 'table:formula="msoxl:=A1*B1"' in content
    assert 'xmlns:msoxl="http://schemas.microsoft.com/office/excel/formula"' in content


@pytest.mark.parametrize("ext", ["xlsx", "ods"])
def test_add_sheet_adds_one_or_puts_it_in_place_of_one(home, ext):
    file = f"book.{ext}"
    write(home, [["first"]], file, sheet="One", header=False, if_exists="sheet")
    write(home, [[1, 2]], file, sheet="Two", header=False, if_exists="sheet")
    write(home, [["again"]], file, sheet="One", header=False, if_exists="sheet")
    path = home / "files" / file
    assert [s["name"] for s in spreadsheets.info(path)["sheets"]] == ["One", "Two"]
    assert spreadsheets.read(path, "One", header=False)["rows"] == [["again"]]
    assert spreadsheets.read(path, "Two", header=False)["rows"] == [[1, 2]]
    # Overwrite starts a new workbook.
    write(home, [["only"]], file, sheet="Three")
    assert spreadsheets.read(path, header=False)["sheets"] == ["Three"]


def test_adding_a_sheet_keeps_the_workbooks_other_sheets_computed(home):
    path = write_xlsx(home / "files" / "had.xlsx", {"Data": [[2, ("=A1*10", 20)]]})
    rows = [["=Data!B1+1"]]
    write(home, rows, "had.xlsx", sheet="Sum", header=False, formulas=True, if_exists="sheet")
    assert spreadsheets.read(path, "Data", header=False)["rows"] == [[2, 20]]
    assert spreadsheets.read(path, "Sum", header=False)["rows"] == [[21]]


def test_if_exists_number_and_error(home):
    write(home, [["a"]], "n.xlsx")
    out = write(home, [["b"]], "n.xlsx", if_exists="number")
    assert out["n"] == "n.001.xlsx"
    with pytest.raises(NodeError, match="If Exists is Error"):
        write(home, [["c"]], "n.xlsx", if_exists="error")


def test_what_cant_be_written_is_said(home):
    ops = make_ops(home)
    for rows, path, values, said in (
        ([], "a.csv", {}, "isn't a spreadsheet Write Spreadsheet writes"),
        ([], "a.xlsm", {}, "give it .xlsx or .ods"),
        ([], "", {}, "No file to write was given"),
        ({"a": 1}, "a.xlsx", {}, "Rows is dict, not a list"),
        ([], "a.xlsx", {"sheet": "a/b"}, "a sheet's name is 31 characters at most"),
        ([], "a.xlsx", {"sheet": "x" * 32}, "a sheet's name is 31 characters at most"),
        ([["x" * 32_768]], "a.xlsx", {}, "32,767 characters at most"),
        ([], "a.xlsx", {"if_exists": "append"}, "If Exists is one of"),
    ):
        with pytest.raises(Exception, match=said):
            asyncio.run(ops.write_spreadsheet(rows, path, **values))
    (home / "files" / "bad.xlsx").write_bytes(b"not a zip")
    with pytest.raises(Exception, match="bad.xlsx can't be read"):
        asyncio.run(ops.write_spreadsheet([[1]], "bad.xlsx", if_exists="sheet"))


def test_write_spreadsheet_writes_a_file_so_has_side_effects():
    spec = default_registry().nodes["document.write_spreadsheet"]
    assert spec.side_effects and not spec.cache


@pytest.mark.parametrize("ext", ["xlsx", "ods"])
def test_100000_rows_are_written_in_a_few_seconds(home, ext):
    """F27b's check at scale: 100,000 rows of six cells, a date among them, written whole."""
    rows = [
        {
            "Id": i,
            "Name": f"Item {i}",
            "Price": i * 1.25,
            "Count": i % 7,
            "Joined": f"2026-01-{i % 28 + 1:02}",
            "Note": "x" * (i % 5),
        }
        for i in range(100_000)
    ]
    ops = make_ops(home)
    began = time.perf_counter()
    path = asyncio.run(ops.write_spreadsheet(rows, f"big.{ext}"))
    took = time.perf_counter() - began
    found = spreadsheets.read(path)
    assert len(found["rows"]) == 100_000 and found["rows"][-1]["Joined"] == "2026-01-12"
    assert took < 6, took
