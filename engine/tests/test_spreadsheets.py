"""Spreadsheets read (docs/nodes/documents/spreadsheets.md#reading-spreadsheets): Read Spreadsheet,
Spreadsheet Info, and Load File's CSV of the first sheet."""

import asyncio
import time

import pytest
from helpers import link, make_ops, node, sock
from spreadsheet_files import write_ods, write_xlsx
from test_files import run_root

from jig import spreadsheets
from jig.calls import NodeError

PEOPLE = [
    ["Name", "Age", "Joined", "Active", "Double", ""],
    ["Ann", 31, ("date", 46000), True, ("=B2*2", 62), None],
    ["Bob", 2.5, None, False, ("=1/0", "#DIV/0!"), None],
    [None, None, None, None, None, None],
    ["Cy", "0123", None, None, ('=A4&"!"', "Cy!"), "late"],
]


@pytest.fixture(name="book")
def workbook(tmp_path):
    files = tmp_path / "files"
    files.mkdir()
    write_xlsx(
        files / "people.xlsx",
        {"People": PEOPLE, "Notes": [["a", "b"], ["c", "d"]], "Secret": [["x"]]},
        hidden=("Secret",),
        title="Staff",
        author="Ann",
        top=1,
    )
    return tmp_path


def read(home, **values):
    out, _ = run_root(
        [node("r", "document.read_spreadsheet", values={"path": "people.xlsx", **values})],
        [
            link("r", "rows", "out", "r"),
            link("r", "columns", "out", "c"),
            link("r", "sheets", "out", "s"),
        ],
        [sock("r", "json"), sock("c", "json"), sock("s", "json")],
        home,
    )
    return out


def test_read_spreadsheet_gives_a_sheets_rows_as_parse_csv_does(book):
    out = read(book)
    assert out["s"] == ["People", "Notes", "Secret"]
    assert out["c"] == ["Name", "Age", "Joined", "Active", "Double", "Column 6"]
    # Whole numbers as integers, dates as ISO text, a formula as its saved value, an error as
    # its text, an empty cell as nothing, and the empty row left out.
    assert out["r"] == [
        {
            "Name": "Ann",
            "Age": 31,
            "Joined": "2025-12-09",
            "Active": True,
            "Double": 62,
            "Column 6": None,
        },
        {
            "Name": "Bob",
            "Age": 2.5,
            "Joined": None,
            "Active": False,
            "Double": "#DIV/0!",
            "Column 6": None,
        },
        {
            "Name": "Cy",
            "Age": "0123",
            "Joined": None,
            "Active": None,
            "Double": "Cy!",
            "Column 6": "late",
        },
    ]


def test_read_spreadsheet_takes_a_sheet_by_name_or_number_and_a_range(book):
    assert read(book, sheet="Notes", header=False)["r"] == [["a", "b"], ["c", "d"]]
    assert read(book, sheet="2", header=False)["r"] == [["a", "b"], ["c", "d"]]
    # The range is the sheet's own cells, the empty row above them counted.
    assert read(book, header=False, range="A3:B4")["r"] == [["Ann", 31], ["Bob", 2.5]]
    assert read(book, header=False, range="b5")["r"] == [["0123", None, None, "Cy!", "late"]]
    assert read(book, range="A:B")["r"][-1] == {"Name": "Cy", "Age": "0123"}
    assert read(book, header=False, range="3:3")["r"][0][:2] == ["Ann", 31]
    with pytest.raises(NodeError, match="No sheet Gone: the sheets are People, Notes, Secret"):
        read(book, sheet="Gone")
    for bad, said in (("A1:-", "write it as A1:D20"), ("C1:A1", "its end is before its start")):
        with pytest.raises(NodeError, match=said):
            read(book, range=bad)


def test_the_first_sheet_is_the_first_shown(tmp_path):
    path = write_xlsx(
        tmp_path / "h.xlsx", {"Hidden": [["no"]], "Shown": [["yes"]]}, hidden=("Hidden",)
    )
    assert spreadsheets.read(path, header=False)["rows"] == [["yes"]]
    assert spreadsheets.read(path, "1", header=False)["rows"] == [["no"]]


def test_spreadsheet_info_gives_its_sheets_and_metadata(book):
    out, _ = run_root(
        [node("i", "document.spreadsheet_info", values={"path": "people.xlsx"})],
        [
            link("i", "sheets", "out", "s"),
            link("i", "names", "out", "n"),
            link("i", "format", "out", "f"),
            link("i", "metadata", "out", "m"),
        ],
        [sock("s", "json"), sock("n", "json"), sock("f", "string"), sock("m", "json")],
        book,
    )
    assert out["s"] == [
        {"name": "People", "rows": 5, "columns": 6, "hidden": False},
        {"name": "Notes", "rows": 2, "columns": 2, "hidden": False},
        {"name": "Secret", "rows": 1, "columns": 1, "hidden": True},
    ]
    assert out["n"] == ["People", "Notes", "Secret"] and out["f"] == "xlsx"
    assert out["m"]["title"] == "Staff" and out["m"]["author"] == "Ann"
    assert out["m"]["created"] == "2026-01-02T03:04:05Z"


def test_an_ods_is_read_too(tmp_path):
    path = write_ods(
        tmp_path / "a.ods", {"S1": [["Item", "Cost"], ["Pen", 1.5], ["Ink", 3]]}, title="Shop"
    )
    assert spreadsheets.read(path)["rows"] == [
        {"Item": "Pen", "Cost": 1.5},
        {"Item": "Ink", "Cost": 3},
    ]
    found = spreadsheets.info(path)
    assert found["format"] == "ods" and found["metadata"]["title"] == "Shop"
    assert found["sheets"] == [{"name": "S1", "rows": 3, "columns": 2, "hidden": False}]


def test_values_are_json(tmp_path):
    from datetime import date, datetime, time, timedelta

    assert spreadsheets.value(3.0) == 3 and isinstance(spreadsheets.value(3.0), int)
    assert spreadsheets.value(datetime(2026, 1, 2, 3, 4, 5)) == "2026-01-02T03:04:05"
    assert spreadsheets.value(date(2026, 1, 2)) == "2026-01-02"
    assert spreadsheets.value(time(9, 30)) == "09:30:00"
    assert spreadsheets.value(timedelta(hours=27, minutes=5)) == "27:05:00"
    assert spreadsheets.value("") is None


def test_what_isnt_a_spreadsheet_is_said(tmp_path):
    files = tmp_path / "files"
    files.mkdir()
    (files / "notes.txt").write_text("hi")
    (files / "bad.xlsx").write_bytes(b"not a zip")
    ops = make_ops(tmp_path)
    for name, said in (
        ("notes.txt", "isn't a spreadsheet JIG reads"),
        # QA-131: not "invalid Zip archive: Could not find EOCD".
        ("bad.xlsx", "bad.xlsx can't be read: it's damaged, or isn't the kind of spreadsheet"),
        ("gone.ods", "There's no file"),
        ("", "No spreadsheet was given"),
    ):
        with pytest.raises(Exception, match=said):
            asyncio.run(ops.read_spreadsheet(name))


def test_load_file_reads_a_spreadsheets_first_sheet_as_csv(book):
    out, _ = run_root(
        [node("l", "file.load", values={"file": "people.xlsx"})],
        [link("l", "contents", "out", "c")],
        [sock("c", "string")],
        book,
    )
    assert out["c"].splitlines() == [
        "Name,Age,Joined,Active,Double,",
        "Ann,31,2025-12-09,true,62,",
        "Bob,2.5,,false,#DIV/0!,",
        "Cy,0123,,,Cy!,late",
    ]


def test_csv_of_a_spreadsheet_keeps_formulas_as_text(tmp_path):
    # QA-21: text a spreadsheet would run once the CSV is opened gets ' before it; numbers don't.
    rows = [['=HYPERLINK("https://x","y")', "@SUM(1)", "+1+1", "-1+1", "\tx", -5, "-5", "a"]]
    text = spreadsheets.as_csv(write_xlsx(tmp_path / "f.xlsx", {"S": rows}))
    assert text == '"\'=HYPERLINK(""https://x"",""y"")",\'@SUM(1),\'+1+1,\'-1+1,\'\tx,-5,-5,a\n'
    assert spreadsheets.formula_safe("+1.5e3") == "+1.5e3"
    assert spreadsheets.formula_safe("\r=1") == "'\r=1"


def test_the_spreadsheet_nodes_read_files_so_arent_cached_and_write_nothing():
    from jig import default_registry

    for kind in ("document.read_spreadsheet", "document.spreadsheet_info"):
        spec = default_registry().nodes[kind]
        assert not spec.cache and not spec.side_effects


def test_a_100000_row_sheet_reads_in_a_few_seconds(tmp_path):
    """F27a's check at scale: a sheet of 100,000 rows of six cells read whole as rows."""
    rows = [["Id", "Name", "Price", "Count", "Joined", "Note"]] + [
        [i, f"Item {i}", i * 1.25, i % 7, ("date", 45000 + i % 900), "x" * (i % 5)]
        for i in range(100_000)
    ]
    path = write_xlsx(tmp_path / "big.xlsx", {"Big": rows})
    began = time.perf_counter()
    found = spreadsheets.read(path)
    took = time.perf_counter() - began
    assert len(found["rows"]) == 100_000 and found["rows"][-1]["Id"] == 99_999
    assert took < 5, took


def test_the_spreadsheets_skill_lends_the_spreadsheet_nodes(tmp_path, monkeypatch):
    """The shipped Spreadsheets skill (docs/ai/skills/documents-and-data.md#the-spreadsheets-skill):
    loading it lends the nodes that read, write and change spreadsheets, Set Cells without Copied
    From, a total added by a formula and computed, and JIG's Assistant has it."""
    import json
    from pathlib import Path

    from test_agents import Model, call, client, make_agent, replied, say, send, wait_run

    from jig import sharing

    monkeypatch.setattr(sharing, "DEFAULTS_DIR", Path(sharing.__file__).parents[1] / "defaults")
    files = tmp_path / "files"
    files.mkdir()
    write_xlsx(files / "sales.xlsx", {"Sales": [["Region", "Q1"], ["North", 120], ["East", 90]]})
    total = [["Total", "=SUM(B2:B3)"]]
    model = Model(
        monkeypatch,
        call("load_skill", name="Spreadsheets"),
        call("spreadsheet_info", path="sales.xlsx"),
        call("set_cells", path="sales.xlsx", cell="A4", values=total, formulas=True),
        call("read_spreadsheet", path="sales.xlsx", range="A4:B4", header=False),
        say("The total is 210."),
    )
    lent = [
        "spreadsheet_info", "read_spreadsheet", "write_spreadsheet", "set_cells",
        "insert_rows", "delete_rows", "add_sheet", "delete_sheet", "recalculate",
    ]  # fmt: skip
    with client(tmp_path) as c:
        skill = c.get("/api/skills/spreadsheets").json()
        assert [t["ref"] for t in skill["tools"]] == [f"document.{n}" for n in lent]
        assistant = c.get("/api/agents/assistant").json()
        assert "skill:spreadsheets" in [s["ref"] for s in assistant["values"]["agent_skills"]]

        agent = make_agent(c, [], agent_skills=[{"kind": "skill", "ref": "skill:spreadsheets"}])
        c.patch(f"/api/agents/{agent['id']}", json={"tool_approval": "never"})
        chat = c.post("/api/chats", json={"agent": agent["key"]}).json()
        run = send(c, chat["id"], "Total the sales in sales.xlsx.")["run"]
        wait_run(c, run)
        assert replied(c, chat["id"], run)["messages_list"][-1]["content"] == "The total is 210."
    named = {"insert_rows": "insert_rows_or_columns", "delete_rows": "delete_rows_or_columns"}
    assert {named.get(n, n) for n in lent} <= set(model.tools(1))
    schema = next(t for t in model.requests[1]["tools"] if t["function"]["name"] == "set_cells")
    assert "copied_from" not in schema["function"]["parameters"]["properties"]
    _, *results = (m["content"] for m in model.sent(4) if m["role"] == "tool")
    info, _, rows = (json.loads(r) for r in results)
    assert info["Sheet Names"] == ["Sales"]
    assert rows["Rows"] == [["Total", 210]]
