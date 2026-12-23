"""Spreadsheets changed at their edges (docs/nodes/documents/spreadsheets.md#changing-spreadsheets):
pasted text kept text, an empty Sheet the one read, merges shrunk, names refused, a sheet added
waiting its turn, and rows set below many."""

import asyncio
import re
import time
import zipfile
from pathlib import Path

import openpyxl
import pytest
from helpers import make_ops
from spreadsheet_files import write_xlsx
from test_spreadsheet_editing import rows, spreadsheet_home  # noqa: F401 (the fixture)

from jig import spreadsheets


def test_pasted_text_starting_with_equals_stays_text(sheets):
    """The editor's paste flags each cell a formula or not, so copied text isn't made one."""
    path = write_xlsx(sheets / "files" / "a.xlsx", {"S": [[1]]})
    cells = [["=A1+1", '=WEBSERVICE("http://x")'], [None, "=A1*3"]]
    asyncio.run(make_ops(sheets).set_cells(path, cells, "S", "B1", [[True, False], [False]]))
    assert rows(path) == [[1, 2, '=WEBSERVICE("http://x")'], [None, None, "=A1*3"]]


def _hide_first_table(path: Path) -> None:
    with zipfile.ZipFile(path) as z:
        parts = {i.filename: z.read(i) for i in z.infolist()}
    xml = parts["content.xml"].decode()
    style = (
        '<style:style style:name="hid" style:family="table"><style:table-properties '
        'table:display="false"/></style:style>'
    )
    shut = "</office:automatic-styles>"
    styles = re.compile(r"(<office:automatic-styles[^>]*?)(/>|>)")
    xml = styles.sub(lambda m: f"{m[1]}>{style}{shut if m[2] == '/>' else ''}", xml, count=1)
    xml = xml.replace("<table:table ", '<table:table table:style-name="hid" ', 1)
    parts["content.xml"] = xml.encode()
    with zipfile.ZipFile(path, "w") as z:
        for name, data in parts.items():
            z.writestr(name, data)


def test_an_empty_sheet_is_the_one_read_when_changing(sheets):
    """Hidden sheets and chart sheets are passed over, as Read Spreadsheet passes them."""
    ops = make_ops(sheets)
    book = openpyxl.Workbook()
    hidden = book.active
    assert hidden is not None
    hidden.title, hidden.sheet_state = "Hidden", "hidden"
    book.create_chartsheet("Chart", 1)
    book.create_sheet("Data")["A1"] = "data"
    path = sheets / "files" / "h.xlsx"
    book.save(path)
    asyncio.run(ops.set_cells(path, [["set"]], cell="B1"))
    assert rows(path) == [["data", "set"]]
    ods = asyncio.run(ops.write_spreadsheet([["hidden"]], "h.ods", "Hidden", header=False))
    asyncio.run(ops.add_sheet(ods, "Shown"))
    _hide_first_table(ods)
    assert spreadsheets.read(ods)["sheet"] == "Shown"
    asyncio.run(ops.set_cells(ods, [["set"]]))
    assert rows(ods) == [["set"]] and rows(ods, "Hidden") == [["hidden"]]
    with pytest.raises(Exception, match="the workbook's last sheet shown"):
        asyncio.run(ops.delete_sheet(ods, "Shown"))


def test_a_merge_shrunk_to_one_cell_is_unmerged(sheets):
    path = sheets / "files" / "m.xlsx"
    book = openpyxl.Workbook()
    sheet = book.active
    assert sheet is not None
    sheet.merge_cells("B2:C2")
    sheet.merge_cells("A4:C4")
    book.save(path)
    asyncio.run(make_ops(sheets).delete_columns(path, "C"))
    merged = openpyxl.load_workbook(path).active.merged_cells.ranges  # type: ignore[union-attr]
    assert [str(m) for m in merged] == ["A4:B4"]


def test_a_sheet_name_with_a_control_character_is_refused(sheets):
    path = write_xlsx(sheets / "files" / "a.xlsx", {"S": [[1]]})
    with pytest.raises(Exception, match="or a control character"):
        asyncio.run(make_ops(sheets).add_sheet(path, "a\x01b"))


def test_adding_a_sheet_waits_for_a_change_to_the_file(sheets):
    ops = make_ops(sheets)
    path = asyncio.run(ops.write_spreadsheet([[0]], "w.xlsx", "S", header=False))

    async def both() -> None:
        await asyncio.gather(
            *(ops.set_cells(path, [[i]], "S", f"A{i}") for i in range(1, 5)),
            ops.write_spreadsheet([[9]], "w.xlsx", "T", header=False, if_exists="sheet"),
        )

    asyncio.run(both())
    assert rows(path, "S") == [[i] for i in range(1, 5)] and rows(path, "T") == [[9]]


def test_rows_set_below_many_take_no_longer_than_rows_among_them(sheets):
    """Setting rows past a sheet's end walks it once, in an ODS and an XLSX's XML alike."""
    from jig import ods_editing, xlsx_editing
    from jig.ods_writing import rewrite
    from jig.xlsx_package import Package

    ops = make_ops(sheets)
    table = [[i, i * 2] for i in range(20_000)]
    added = [[i, "x"] for i in range(2_000)]
    ods = asyncio.run(ops.write_spreadsheet(table, "big.ods", header=False))
    began = time.perf_counter()
    rewrite(ods, lambda root: ods_editing.set_cells(root, "", 20_001, 1, added))
    ods_took = time.perf_counter() - began
    xlsx = asyncio.run(ops.write_spreadsheet(table, "big.xlsx", header=False))
    pkg = Package(xlsx)
    began = time.perf_counter()
    xlsx_editing.set_cells(pkg, "", 20_001, 1, added)
    xlsx_took = time.perf_counter() - began
    assert ods_took < 3 and xlsx_took < 1, (ods_took, xlsx_took)
