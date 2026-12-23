"""Spreadsheets changed in place (docs/nodes/documents/spreadsheets.md#changing-spreadsheets): Set
Cells, Add Sheet, Delete Sheet, Insert and Delete Rows or Columns and Recalculate, on an XLSX in its
own XML, its formulas computed, and on an ODS's cells and sheets."""

import asyncio
import re
import time
import zipfile
from pathlib import Path

import openpyxl
import pytest
from helpers import link, make_ops, node, sock
from openpyxl.comments import Comment
from openpyxl.formatting.rule import CellIsRule
from openpyxl.styles import Font
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.table import Table
from spreadsheet_files import write_xlsx
from test_files import run_root

from jig import default_registry, spreadsheets
from jig.calls import NodeError


@pytest.fixture(name="sheets")
def spreadsheet_home(tmp_path):
    (tmp_path / "files").mkdir()
    return tmp_path


def rows(path: Path, sheet: str = "") -> list:
    return spreadsheets.read(path, sheet, header=False)["rows"]


def run(home: Path, type_: str, **values) -> str:
    out, _ = run_root(
        [node("n", type_, values=values)],
        [link("n", "path", "out", "p")],
        [sock("p", "string")],
        home,
    )
    return out["p"]


def rich(path: Path) -> Path:
    """A workbook with what moves with rows and columns: formulas on its own sheet and
    another's, a shared formula, a defined name, merged cells, a table, a conditional format, a
    validation, a comment and column widths."""
    book = openpyxl.Workbook()
    data = book.active
    assert data is not None
    data.title = "Data"
    data.append(["Name", "Count", "Price", "Double"])
    for r in range(2, 6):
        data.append([f"r{r}", r, r * 10, None])
    for r in range(2, 6):
        data[f"D{r}"] = f"=B{r}*2"
    data["E1"] = "=SUM(B1:B5)"
    data.merge_cells("A7:B7")
    data.add_table(Table(displayName="Prices", ref="A1:C5"))
    data.conditional_formatting.add("B1:B5", CellIsRule(operator="greaterThan", formula=["B1"]))
    check = DataValidation(type="whole", operator="greaterThan", formula1="0", sqref="C1:C5")
    data.add_data_validation(check)
    data["B4"].comment = Comment("four", "JIG")
    data.column_dimensions["C"].width = 30
    data["A1"].font = Font(bold=True)
    other = book.create_sheet("Other")
    other["A1"] = "=Data!B4+Data!C5"
    book.defined_names["Total"] = DefinedName("Total", attr_text="Data!$B$1:$B$5")
    book.save(path)
    # D2:D5 as Excel saves a formula filled down: shared, written once.
    with zipfile.ZipFile(path) as z:
        parts = {i.filename: z.read(i) for i in z.infolist()}
    sheet = parts["xl/worksheets/sheet1.xml"].decode()
    sheet = sheet.replace("<f>B2*2</f>", '<f t="shared" ref="D2:D5" si="0">B2*2</f>')
    sheet = re.sub(r"<f>B[3-5]\*2</f>", '<f t="shared" si="0"/>', sheet)
    parts["xl/worksheets/sheet1.xml"] = sheet.encode()
    with zipfile.ZipFile(path, "w") as z:
        for name, data_ in parts.items():
            z.writestr(name, data_)
    return path


def test_set_cells_sets_values_and_computes_formulas(sheets):
    path = write_xlsx(sheets / "files" / "a.xlsx", {"S": [[1, 2, ("=A1+B1", 3)]]})
    ops = make_ops(sheets)
    asyncio.run(ops.set_cells(path, [[5, None], ["x", "2026-01-02", True]], "S", "A1"))
    assert rows(path) == [[5, None, 5], ["x", "2026-01-02", True]]
    # Off, text with = is text; on, a formula, computed, the cells after it set too.
    asyncio.run(ops.set_cells(path, [["=A1*3"]], cell="D1"))
    assert rows(path)[0][3] == "=A1*3"
    asyncio.run(ops.set_cells(path, [["=A1*3", 7]], cell="$D$1", formulas=True))
    assert rows(path)[0][3:] == [15, 7]
    # One value is one cell.
    asyncio.run(ops.set_cells(path, "one", cell="B2"))
    assert rows(path)[1][1] == "one"
    with pytest.raises(Exception, match="The formulas can't be computed"):
        asyncio.run(ops.set_cells(path, [["=1+"]], formulas=True))
    assert rows(path)[0][0] == 5


def test_formulas_copied_move_their_relative_references(sheets):
    path = write_xlsx(sheets / "files" / "a.xlsx", {"S": [[1, 2], [3, 4]]})
    ops = make_ops(sheets)
    # =A1+$B$1, written for C1, pasted at D2: A1 moves one down and across, $B$1 stays.
    formulas = [["=A1+$B$1", "=SUM(A1:A2)"]]
    asyncio.run(ops.set_cells(path, formulas, "S", "D2", True, copied_from="C1"))
    with zipfile.ZipFile(path) as z:
        xml = z.read("xl/worksheets/sheet1.xml").decode()
    assert "<f>B2+$B$1</f>" in xml and "<f>SUM(B2:B3)</f>" in xml
    assert rows(path)[1][3] == 6
    # One moved off the sheet is #REF!.
    asyncio.run(ops.set_cells(path, [["=B2"]], "S", "A1", True, copied_from="C3"))
    assert "#REF!" in str(spreadsheets.read(path, "S", header=False)["rows"][0][0])


def test_the_editors_endpoints_change_the_file(sheets):
    from fastapi.testclient import TestClient

    from jig.app import create_app
    from jig.paths import Paths

    path = write_xlsx(sheets / "files" / "a.xlsx", {"S": [[1, 2], [3, 4]]})
    c = TestClient(create_app(paths=Paths.under(sheets), log_stderr=False))
    body = {"path": "a.xlsx", "sheet": "S", "cell": "C1", "values": [["=A1*2"]]}
    assert c.post("/api/spreadsheets/cells", json={**body, "formulas": True}).status_code == 200
    assert rows(path)[0] == [1, 2, 2]
    assert c.post("/api/spreadsheets/insert", json={"path": "a.xlsx", "at": "1"}).is_success
    assert spreadsheets.read(path, "S", False, "A2:C2")["rows"] == [[1, 2, 2]]
    lines = {"path": "a.xlsx", "of": "column", "at": "A", "count": 1}
    assert c.post("/api/spreadsheets/delete", json=lines).is_success
    assert spreadsheets.read(path, "S", False, "A2:B2")["rows"] == [[2, "#REF!"]]
    assert c.post("/api/spreadsheets/sheets", json={"path": "a.xlsx", "name": "T"}).is_success
    assert [s["name"] for s in spreadsheets.info(path)["sheets"]] == ["S", "T"]
    assert c.delete("/api/spreadsheets/sheets", params={"path": "a.xlsx", "sheet": "T"}).is_success
    refused = c.post("/api/spreadsheets/insert", json={"path": "a.xlsx", "at": "x"})
    assert refused.status_code == 400


def test_a_new_spreadsheet_is_made_empty_and_opens(sheets):
    from fastapi.testclient import TestClient

    from jig.app import create_app
    from jig.paths import Paths

    c = TestClient(create_app(paths=Paths.under(sheets), log_stderr=False))
    made = c.post("/api/spreadsheets", json={"path": "new.xlsx"})
    assert made.is_success and made.json()["path"].endswith("new.xlsx")
    info = spreadsheets.info(sheets / "files" / "new.xlsx")
    assert [s["name"] for s in info["sheets"]] == ["Sheet1"]
    assert c.get("/api/spreadsheets/window", params={"path": "new.xlsx"}).is_success
    cells = {"path": "new.xlsx", "cell": "A1", "values": [["hi"]]}
    assert c.post("/api/spreadsheets/cells", json=cells).is_success
    assert c.post("/api/spreadsheets", json={"path": "new.xlsx"}).status_code >= 400


def test_a_cell_set_keeps_its_style(sheets):
    path = rich(sheets / "files" / "r.xlsx")
    asyncio.run(make_ops(sheets).set_cells(path, [["Name"]], "Data", "A1"))
    sheet = openpyxl.load_workbook(path)["Data"]
    assert sheet["A1"].value == "Name" and sheet["A1"].font.b
    assert sheet.column_dimensions["C"].width == 30


def test_inserting_rows_moves_every_reference(sheets):
    path = rich(sheets / "files" / "r.xlsx")
    asyncio.run(make_ops(sheets).insert_rows(path, 3, 2, "Data"))
    book = openpyxl.load_workbook(path)
    data = book["Data"]
    assert [data[f"A{r}"].value for r in range(1, 8)] == [
        "Name",
        "r2",
        None,
        None,
        "r3",
        "r4",
        "r5",
    ]
    # The shared formula written out for each cell, each moved; the rest moved too.
    assert [data[f"D{r}"].value for r in (2, 5, 6, 7)] == ["=B2*2", "=B5*2", "=B6*2", "=B7*2"]
    assert data["E1"].value == "=SUM(B1:B7)"
    assert book["Other"]["A1"].value == "=Data!B6+Data!C7"
    assert book.defined_names["Total"].attr_text == "Data!$B$1:$B$7"
    assert [str(m) for m in data.merged_cells.ranges] == ["A9:B9"]
    assert data.tables["Prices"].ref == "A1:C7"
    assert [str(r.sqref) for r in data.conditional_formatting] == ["B1:B7"]
    assert str(data.data_validations.dataValidation[0].sqref) == "C1:C7"
    assert data["B6"].comment.text == "four"
    # And computed.
    assert rows(path, "Data")[2][3] == 6 and rows(path, "Other") == [[54]]


def test_deleting_columns_moves_references_and_breaks_those_to_them(sheets):
    path = rich(sheets / "files" / "r.xlsx")
    asyncio.run(make_ops(sheets).delete_columns(path, "B", 1, "Data"))
    book = openpyxl.load_workbook(path)
    data = book["Data"]
    assert [c.value for c in data[2]][:3] == ["r2", 20, "=#REF!*2"]
    assert book["Other"]["A1"].value == "=Data!#REF!+Data!B5"
    assert data.tables["Prices"].ref == "A1:B5"
    assert [c.name for c in data.tables["Prices"].tableColumns] == ["Name", "Price"]
    assert data.column_dimensions["B"].width == 30
    assert not data.conditional_formatting
    assert rows(path, "Other") == [["#REF!"]]
    # Inserting columns in a table gives it a column for each.
    asyncio.run(make_ops(sheets).insert_columns(path, 2, 2, "Data"))
    table = openpyxl.load_workbook(path)["Data"].tables["Prices"]
    assert table.ref == "A1:D5" and len(table.tableColumns) == 4


def test_sheets_are_added_and_deleted(sheets):
    path = rich(sheets / "files" / "r.xlsx")
    ops = make_ops(sheets)
    asyncio.run(ops.add_sheet(path, "First", 1))
    asyncio.run(ops.add_sheet(path, "", 0))
    assert spreadsheets.read(path)["sheets"] == ["First", "Data", "Other", "Sheet1"]
    with pytest.raises(Exception, match="There's a sheet Data already"):
        asyncio.run(ops.add_sheet(path, "data"))
    asyncio.run(ops.set_cells(path, [["=Other!A1"]], "Sheet1", formulas=True))
    assert rows(path, "Sheet1") == [[54]]
    asyncio.run(ops.delete_sheet(path, "Data"))
    assert spreadsheets.read(path)["sheets"] == ["First", "Other", "Sheet1"]
    assert rows(path, "Other") == [["#REF!"]] and rows(path, "Sheet1") == [["#REF!"]]
    assert openpyxl.load_workbook(path).defined_names["Total"].attr_text == "#REF!"
    asyncio.run(ops.delete_sheet(path, "1"))
    asyncio.run(ops.delete_sheet(path, "Other"))
    with pytest.raises(Exception, match="the workbook's last sheet shown"):
        asyncio.run(ops.delete_sheet(path, "Sheet1"))


def test_an_ods_has_its_cells_and_sheets_changed(sheets):
    ops = make_ops(sheets)
    path = asyncio.run(ops.write_spreadsheet([[1, 2]], "b.ods", header=False))
    # A cell far past the rest, then one among the blank rows made before it.
    asyncio.run(ops.set_cells(path, [["far"]], cell="C9"))
    asyncio.run(ops.set_cells(path, [[3, "2026-01-02"]], cell="A5"))
    asyncio.run(ops.set_cells(path, [[None]], cell="B1"))
    assert rows(path) == [[1, None, None], [3, "2026-01-02", None], [None, None, "far"]]
    found = spreadsheets.read(path, header=False, range="A5:C9")["rows"]
    assert found == [[3, "2026-01-02", None], [None, None, "far"]]
    assert spreadsheets.read(path, header=False, range="C9")["rows"] == [["far"]]
    asyncio.run(ops.set_cells(path, [["=A1*2"]], cell="D1", formulas=True))
    assert 'table:formula="msoxl:=A1*2"' in zipfile.ZipFile(path).read("content.xml").decode()
    asyncio.run(ops.add_sheet(path, "Front", 1))
    asyncio.run(ops.delete_sheet(path, "Sheet1"))
    assert spreadsheets.read(path)["sheets"] == ["Front"]
    with pytest.raises(Exception, match="not b.ods's"):
        asyncio.run(ops.insert_rows(path, 1))
    with pytest.raises(Exception, match="LibreOffice computes an ODS's"):
        asyncio.run(ops.recalculate(path))


def test_recalculate_saves_formulas_values(sheets):
    path = sheets / "files" / "plain.xlsx"
    book = openpyxl.Workbook()
    assert book.active is not None
    book.active.append([2, 3, "=A1*B1"])
    book.save(path)
    assert rows(path) == [[2, 3]]  # openpyxl saves no values
    assert run(sheets, "document.recalculate", path="plain.xlsx") == str(path)
    assert rows(path) == [[2, 3, 6]]


def test_an_xlsm_keeps_its_macros(sheets):
    path = write_xlsx(sheets / "files" / "m.xlsm", {"S": [[1]]})
    with zipfile.ZipFile(path) as z:
        parts = {i.filename: z.read(i) for i in z.infolist()}
    types = parts["[Content_Types].xml"].decode()
    parts["[Content_Types].xml"] = types.replace(
        "<Default ",
        '<Default Extension="bin" ContentType="application/vnd.ms-office.vbaProject"/><Default ',
        1,
    ).encode()
    parts["xl/vbaProject.bin"] = b"macros"
    with zipfile.ZipFile(path, "w") as z:
        for name, data in parts.items():
            z.writestr(name, data)
    asyncio.run(make_ops(sheets).set_cells(path, [[2]]))
    assert zipfile.ZipFile(path).read("xl/vbaProject.bin") == b"macros"
    assert rows(path) == [[2]]


def test_what_cant_be_changed_is_said(sheets):
    path = write_xlsx(sheets / "files" / "a.xlsx", {"S": [[1]]})
    (sheets / "files" / "a.xlsb").write_bytes(b"x")
    ops = make_ops(sheets)
    for job, said in (
        (ops.set_cells("a.xlsb", [[1]]), "isn't a spreadsheet JIG changes"),
        (ops.set_cells(path, [[1]], cell="B"), "B isn't a cell"),
        (ops.set_cells(path, [[1]], cell="XFE1"), "past the sheet's end"),
        (ops.set_cells(path, [[1]], "Nope"), "No sheet Nope: the sheets are S"),
        (ops.insert_rows(path, 1, 0), "Count is 0"),
        (ops.insert_rows(path, "C"), "give it a row's number"),
        (ops.insert_rows(path, 1, 1_048_576), "push cells past the sheet's end"),
        (ops.delete_sheet(path, ""), "No sheet to delete"),
        (ops.add_sheet(path, "a/b"), "31 characters at most"),
    ):
        with pytest.raises(Exception, match=said):
            asyncio.run(job)


def test_the_nodes_change_the_file_and_have_side_effects(sheets):
    path = write_xlsx(sheets / "files" / "a.xlsx", {"S": [[1, 2]]})
    run(sheets, "document.insert_rows", path="a.xlsx", of="column", at="A", count=1)
    run(sheets, "document.set_cells", path="a.xlsx", cell="A2", values=[["=B1+C1"]], formulas=True)
    assert rows(path) == [[None, 1, 2], [3, None, None]]
    run(sheets, "document.delete_rows", path="a.xlsx", at="1")
    assert rows(path) == [["#REF!"]]
    run(sheets, "document.add_sheet", path="a.xlsx", name="New")
    run(sheets, "document.delete_sheet", path="a.xlsx", sheet="S")
    assert spreadsheets.read(path)["sheets"] == ["New"]
    with pytest.raises(NodeError, match="Count is 0"):
        run(sheets, "document.delete_rows", path="a.xlsx", count=0)
    registry = default_registry()
    for type_ in ("set_cells", "add_sheet", "delete_sheet", "insert_rows", "recalculate"):
        spec = registry.nodes[f"document.{type_}"]
        assert spec.side_effects and not spec.cache


def test_changes_to_one_file_wait_for_each_other(sheets):
    path = write_xlsx(sheets / "files" / "a.xlsx", {"S": [[0]]})
    ops = make_ops(sheets)

    async def both() -> None:
        await asyncio.gather(*(ops.set_cells(path, [[i]], cell=f"A{i}") for i in range(1, 9)))

    asyncio.run(both())
    assert rows(path) == [[i] for i in range(1, 9)]


def test_100000_rows_are_changed_in_a_few_seconds(sheets):
    """F27c's check at scale: a cell set and a row inserted in 100,000 rows, a formula each."""
    table = [
        {"Id": i, "Price": i * 1.25, "Count": i % 7, "Total": f"=B{i + 2}*C{i + 2}"}
        for i in range(100_000)
    ]
    ops = make_ops(sheets)
    path = asyncio.run(ops.write_spreadsheet(table, "big.xlsx", formulas=True))
    began = time.perf_counter()
    asyncio.run(ops.set_cells(path, [[2]], cell="C3"))
    set_took = time.perf_counter() - began
    began = time.perf_counter()
    asyncio.run(ops.insert_rows(path, 2))
    insert_took = time.perf_counter() - began
    found = rows(path)
    assert found[2] == [1, 1.25, 2, 2.5] and found[-1][0] == 99_999
    assert set_took < 4 and insert_took < 8, (set_took, insert_took)
