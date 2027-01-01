"""A sheet's data sorted, filtered and brought in from a CSV
(docs/nodes/documents/spreadsheets.md#sorting-and-filtering): Sort Cells, Filter Sheet and Import
CSV, their operations, endpoints and nodes, and each at scale."""

import asyncio
import re
import time
import zipfile
from pathlib import Path

import openpyxl
import pytest
from helpers import make_ops
from spreadsheet_files import write_ods, write_xlsx
from test_spreadsheet_editing import rows, run

from jig import sheet_data, sheet_filters, spreadsheet_view, spreadsheets
from jig.operations.errors import Invalid


@pytest.fixture(name="home")
def data_home(tmp_path):
    (tmp_path / "files").mkdir()
    return tmp_path


def people(home: Path) -> Path:
    return write_xlsx(
        home / "files" / "people.xlsx",
        {
            "S": [
                ["Name", "City", "Age", "Twice"],
                ["bea", "Lyon", 30, ("=C2*2", 60)],
                ["Al", "Paris", 25, ("=C3*2", 50)],
                ["cy", "lyon", None, ("=C4*2", 0)],
                ["Di", "Oslo", 41, ("=C5*2", 82)],
            ]
        },
    )


def sheet_xml(path: Path) -> str:
    with zipfile.ZipFile(path) as z:
        return z.read("xl/worksheets/sheet1.xml").decode()


def hidden(path: Path) -> list[int]:
    book = openpyxl.load_workbook(path)
    sheet = book.worksheets[0]
    return [r for r, d in sheet.row_dimensions.items() if d.hidden]


def test_sorting_moves_rows_with_their_formulas(home):
    path = people(home)
    ops = make_ops(home)
    asyncio.run(ops.sort_cells(path, "Age desc", "S"))
    got = rows(path, "S")
    # Largest first, the empty cell last, each formula reading its own row still.
    assert [r[0] for r in got[1:]] == ["Di", "bea", "Al", "cy"]
    assert [r[3] for r in got[1:]] == [82, 60, 50, 0]
    assert "<f>C2*2</f>" in sheet_xml(path)
    # By two keys, by the header's name and letters: City then Name, text without case.
    asyncio.run(ops.sort_cells(path, [{"column": "City"}, {"column": "A"}], "S"))
    assert [r[0] for r in rows(path, "S")[1:]] == ["bea", "cy", "Di", "Al"]
    with pytest.raises(Invalid, match="no column"):
        asyncio.run(ops.sort_cells(path, "Height", "S"))


def test_sorting_a_range_without_a_header(home):
    path = write_xlsx(home / "files" / "a.xlsx", {"S": [[3, "x"], [1, "y"], [2, "z"], [0, "w"]]})
    asyncio.run(make_ops(home).sort_cells(path, "A", "S", "A1:B3", header=False))
    assert rows(path, "S") == [[1, "y"], [2, "z"], [3, "x"], [0, "w"]]


def test_numbers_come_before_text_and_ods_isnt_sorted(home):
    path = write_xlsx(home / "files" / "a.xlsx", {"S": [["b"], [10], ["A"], [2], [True]]})
    asyncio.run(make_ops(home).sort_cells(path, "A", "S", header=False))
    assert rows(path, "S") == [[True], [2], [10], ["A"], ["b"]]
    ods = write_ods(home / "files" / "a.ods", {"S": [[2], [1]]})
    with pytest.raises(Invalid, match="sorts an XLSX"):
        asyncio.run(make_ops(home).sort_cells(ods, "A", "S", header=False))


def test_a_filter_hides_rows_and_is_saved(home):
    path = people(home)
    ops = make_ops(home)
    asyncio.run(ops.filter_sheet(path, {"City": ["LYON"]}, "S"))
    # Values match without regard to case; the filter is in the file, as Excel keeps it.
    assert hidden(path) == [3, 5]
    xml = sheet_xml(path)
    assert '<autoFilter ref="A1:D5"><filterColumn colId="1"><filters><filter val="LYON"/>' in xml
    with zipfile.ZipFile(path) as z:
        assert "_xlnm._FilterDatabase" in z.read("xl/workbook.xml").decode()
    window = spreadsheet_view.window(path, "S")
    assert window["filter"]["columns"] == {"1": {"values": ["LYON"]}}
    assert window["heights"] == [[2, 2, 0], [4, 4, 0]]
    # A condition, Filter Rows' test: numbers as numbers, an empty cell never greater.
    asyncio.run(ops.filter_sheet(path, {"C": {"operation": "greater", "value": "26"}}, "S"))
    assert hidden(path) == [3, 4]
    assert spreadsheets.read(path, "S")["rows"][0]["Name"] == "bea"  # nothing in a cell changed
    listed = sheet_data.filter_values(path, "S", 2)
    assert [v["text"] for v in listed["values"]] == ["25", "30", "41"]
    assert [v["shown"] for v in listed["values"]] == [False, True, True]
    assert listed["empty"] == {"shown": False}
    asyncio.run(ops.filter_sheet(path, remove=True, sheet="S"))
    assert hidden(path) == [] and "autoFilter" not in sheet_xml(path)


def test_sorting_filtered_cells_hides_the_same_rows_wherever_they_went(home):
    path = people(home)
    ops = make_ops(home)
    asyncio.run(ops.filter_sheet(path, {"City": ["Paris"]}, "S"))
    asyncio.run(ops.sort_cells(path, "Name", "S"))
    got = rows(path, "S")
    assert [r[0] for r in got[1:]] == ["Al", "bea", "cy", "Di"]
    assert hidden(path) == [3, 4, 5]
    asyncio.run(ops.sort_cells(path, "Name desc", "S"))
    assert hidden(path) == [2, 3, 4]
    # A filter JIG can't read (a top ten): each row stays as it was, where it goes.
    with zipfile.ZipFile(path) as z:
        parts = {n: z.read(n) for n in z.namelist()}
    sheet = parts["xl/worksheets/sheet1.xml"].decode()
    start, end = sheet.index("<filters"), sheet.index("</filters>") + len("</filters>")
    sheet = sheet[:start] + '<top10 val="2"/>' + sheet[end:]
    parts["xl/worksheets/sheet1.xml"] = sheet.encode()
    with zipfile.ZipFile(path, "w") as z:
        for name, data in parts.items():
            z.writestr(name, data)
    asyncio.run(ops.sort_cells(path, "Name", "S"))
    assert hidden(path) == [3, 4, 5]


def test_a_filters_name_goes_where_the_format_has_names(home):
    path = people(home)
    with zipfile.ZipFile(path) as z:
        parts = {n: z.read(n) for n in z.namelist()}
    book = parts["xl/workbook.xml"].decode()
    outside = (
        '<externalReferences><externalReference xmlns:r="http://schemas.openxmlformats.org/'
        'officeDocument/2006/relationships" r:id="rId99"/></externalReferences>'
    )
    book = re.sub(r"<definedNames\s*/>|<definedNames>.*?</definedNames>", "", book)
    if "<calcPr" not in book:
        book = book.replace("</workbook>", "<calcPr/></workbook>")
    parts["xl/workbook.xml"] = book.replace("</sheets>", "</sheets>" + outside).encode()
    with zipfile.ZipFile(path, "w") as z:
        for name, data in parts.items():
            z.writestr(name, data)
    asyncio.run(make_ops(home).filter_sheet(path, {"City": ["Paris"]}, "S"))
    with zipfile.ZipFile(path) as z:
        book = z.read("xl/workbook.xml").decode()
    at = [book.index(t) for t in ("<sheets", "<externalReferences", "<definedNames", "<calcPr")]
    assert at == sorted(at), book


def test_a_filter_read_back_as_excel_writes_one():
    from lxml import etree  # pyright: ignore[reportAttributeAccessIssue] (compiled, no stubs)

    from jig import sheet_filters

    auto = etree.fromstring(
        '<autoFilter xmlns="x" ref="A1:D5"><filterColumn colId="0"><customFilters and="1">'
        '<customFilter val="*e*"/><customFilter operator="notEqual" val=" "/></customFilters>'
        '</filterColumn><filterColumn colId="1"><filters blank="1"><filter val="Oslo"/>'
        "</filters></filterColumn></autoFilter>"
    )
    ref, found = sheet_filters.read(auto)
    assert ref == "A1:D5"
    assert found[0] == {
        "conditions": [
            {"operation": "contains", "value": "e"},
            {"operation": "not_empty", "value": ""},
        ],
        "any": False,
    }
    assert found[1] == {"values": ["Oslo", None]}


def test_a_csv_is_brought_in_as_a_new_sheet(home):
    path = people(home)
    csv = home / "files" / "more.csv"
    csv.write_bytes(
        'id;name;zip;note\n1;Zoë;01234;=HYPERLINK("x")\n2;Ann;12345;+1\n'.encode("cp1252")
    )
    ops = make_ops(home)
    asyncio.run(ops.import_csv(path, "more.csv", "More"))
    assert [s["name"] for s in spreadsheets.info(path)["sheets"]] == ["S", "More"]
    got = rows(path, "More")
    # The separator and the encoding found; a postcode with a leading zero stays text, and a
    # formula's text stays text.
    assert got == [
        ["id", "name", "zip", "note"],
        [1, "Zoë", "01234", '=HYPERLINK("x")'],
        [2, "Ann", "12345", "+1"],
    ]
    asyncio.run(ops.import_csv(path, "more.csv", "S", "F2"))
    assert rows(path, "S")[1][5:] == ["id", "name", "zip", "note"]
    ods = write_ods(home / "files" / "a.ods", {"S": [[1]]})
    out = run(home, "document.import_csv", path=str(ods), csv="more.csv", sheet="T")
    assert out == str(ods) and rows(ods, "T")[1][1] == "Zoë"


def test_a_new_sheet_is_matched_by_name_never_by_number(home):
    path = people(home)
    (home / "files" / "1.csv").write_text("x,y\n1,2\n")
    ops = make_ops(home)
    asyncio.run(ops.import_csv(path, "1.csv", "1"))
    assert [s["name"] for s in spreadsheets.info(path)["sheets"]] == ["S", "1"]
    assert rows(path, "S")[0] == ["Name", "City", "Age", "Twice"]
    # Its name in another case is the sheet that's there, as a workbook has them.
    asyncio.run(ops.import_csv(path, "1.csv", "s", "F1"))
    assert [s["name"] for s in spreadsheets.info(path)["sheets"]] == ["S", "1"]
    assert rows(path, "S")[0][5:] == ["x", "y"]
    ods = write_ods(home / "files" / "a.ods", {"S": [[1]]})
    asyncio.run(ops.import_csv(ods, "1.csv", "1"))
    asyncio.run(ops.import_csv(ods, "1.csv", "s", "C1"))
    assert [s["name"] for s in spreadsheets.info(ods)["sheets"]] == ["S", "1"]


def test_the_endpoints_sort_filter_and_bring_in(home):
    from fastapi.testclient import TestClient

    from jig.app import create_app
    from jig.paths import Paths

    path = people(home)
    (home / "files" / "t.tsv").write_text("a\tb\n2\tx\n1\ty\n")
    c = TestClient(create_app(paths=Paths.under(home), log_stderr=False))
    sort = {"path": "people.xlsx", "sheet": "S", "by": [{"column": "A", "descending": True}]}
    assert c.post("/api/spreadsheets/sort", json=sort).is_success
    assert rows(path, "S")[1][0] == "Di"
    body = {"path": "people.xlsx", "sheet": "S", "filters": {"B": ["Oslo"]}}
    assert c.post("/api/spreadsheets/filter", json=body).is_success
    got = c.get("/api/spreadsheets/filter-values", params={"path": "people.xlsx", "column": 1})
    assert [v["text"] for v in got.json()["values"]] == ["lyon", "Oslo", "Paris"]
    imported = {"path": "people.xlsx", "csv": "t.tsv", "sheet": "T"}
    assert c.post("/api/spreadsheets/import", json=imported).is_success
    assert rows(path, "T") == [["a", "b"], [2, "x"], [1, "y"]]
    bad = c.post("/api/spreadsheets/filter", json={**body, "filters": {"Q": ["x"]}})
    assert bad.status_code == 400


def test_the_nodes_sort_and_filter(home):
    path = people(home)
    assert run(home, "document.sort_cells", path=str(path), sheet="S", by="B, A") == str(path)
    assert [r[0] for r in rows(path, "S")[1:]] == ["bea", "cy", "Di", "Al"]
    run(home, "document.filter_sheet", path=str(path), sheet="S", filters={"Name": ["Al"]})
    assert hidden(path) == [2, 3, 4]


def test_sorting_filtering_and_bringing_in_100000_rows(home):
    big = [["id", "name", "score", "city", "when", "n"]] + [
        [i, f"name {i}", i * 7 % 1000 + 0.5, f"city {i % 50}", i % 365, i % 3]
        for i in range(100_000)
    ]
    path = write_xlsx(home / "files" / "big.xlsx", {"S": big})
    ops = make_ops(home)
    start = time.perf_counter()
    asyncio.run(ops.sort_cells(path, "score desc, A", "S"))
    sorted_at = time.perf_counter()
    asyncio.run(ops.filter_sheet(path, {"D": ["city 7"]}, "S"))
    filtered = time.perf_counter()
    csv = home / "files" / "big.csv"
    csv.write_text("\n".join(",".join(str(v) for v in r) for r in big))
    asyncio.run(ops.import_csv(path, "big.csv", "From CSV"))
    imported = time.perf_counter()
    assert rows(path, "S")[1][2] == 999.5 and len(hidden(path)) == 98_000
    times = (sorted_at - start, filtered - sorted_at, imported - filtered)
    print("sort, filter, import:", times)
    assert all(t < 15 for t in times), times


def test_text_never_passes_a_number_condition(home):
    path = write_xlsx(
        home / "files" / "a.xlsx",
        {"S": [["Age"], [56], ["n/a"], [40], [True], ["60"], [None]]},
    )
    ops = make_ops(home)
    for operation, shown in (("greater", [56]), ("less_equal", [40])):
        condition = {"operation": operation, "value": "50"}
        asyncio.run(ops.filter_sheet(path, {"A": condition}, "S"))
        kept = [v for r, [v] in enumerate(rows(path, "S"), 1) if r > 1 and r not in hidden(path)]
        assert kept == shown, operation
    # Text compared with text is Filter Rows' order still, and Not Equal shows it.
    asyncio.run(ops.filter_sheet(path, {"A": {"operation": "not_equal", "value": "40"}}, "S"))
    assert hidden(path) == [4]


def test_a_columns_values_are_searched_past_those_listed(home, monkeypatch):
    monkeypatch.setattr(sheet_data, "MOST_VALUES", 3)
    path = write_xlsx(
        home / "files" / "a.xlsx", {"S": [["Name"], ["ant"], ["bee"], ["cat"], ["Dog 9999"]]}
    )
    ops = make_ops(home)
    asyncio.run(ops.filter_sheet(path, {}, "S"))
    listed = sheet_data.filter_values(path, "S", 0)
    assert listed["more"] and [v["text"] for v in listed["values"]] == ["ant", "bee", "cat"]
    found = sheet_data.filter_values(path, "S", 0, "9999")
    assert [v["text"] for v in found["values"]] == ["Dog 9999"] and not found["more"]


def test_a_wrong_encoding_is_named_as_the_dialog_names_it(home):
    path = people(home)
    (home / "files" / "w.csv").write_bytes("a\nZoë\n".encode("cp1252"))
    with pytest.raises(Invalid, match="The file isn't in UTF-8"):
        asyncio.run(make_ops(home).import_csv(path, "w.csv", "W", encoding="utf-8"))


@pytest.mark.parametrize("either", [False, True])
def test_a_filter_as_read_back_is_taken_as_given(either: bool) -> None:
    given = {"conditions": [{"operation": "greater", "value": "10"}], "any": either}
    assert sheet_filters.criterion(given) == given
