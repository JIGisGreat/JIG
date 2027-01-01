"""The CSV and date nodes (docs/nodes/data.md, docs/nodes/dates.md)."""

import pytest
from test_list_nodes import json_node

from jig.executor import NodeError

CSV = (
    'name,age,postcode,note\nAda,36,01234,"likes, commas"\n\n'
    'Bob,,02139,\nCy,7.5,90210,"two\nlines"\n'
)


TABLE = [
    {"name": "Ada", "age": 36, "postcode": "01234", "note": "likes, commas"},
    {"name": "Bob", "age": None, "postcode": "02139", "note": ""},
    {"name": "Cy", "age": 7.5, "postcode": "90210", "note": "two\nlines"},
]


def test_parse_csv(tmp_path):
    got = json_node("data.parse_csv", tmp_path, text=CSV)
    assert got == {"rows": TABLE, "columns": ["name", "age", "postcode", "note"]}
    got = json_node("data.parse_csv", tmp_path, text="a;b\n1;x\n", delimiter="", numbers=False)
    assert got == {"rows": [{"a": "1", "b": "x"}], "columns": ["a", "b"]}
    got = json_node("data.parse_csv", tmp_path, text="﻿a\tb\n1\t2\t3\n", delimiter="\\t")
    assert got["columns"] == ["a", "b", "Column 3"]
    assert got["rows"] == [{"a": 1, "b": 2, "Column 3": 3}]
    got = json_node("data.parse_csv", tmp_path, text="x,x,\n", header=True)
    assert got["columns"] == ["x", "x 2", "Column 3"]
    got = json_node("data.parse_csv", tmp_path, text="1,a\n2\n", header=False)
    assert got == {"rows": [[1, "a"], [2, ""]], "columns": []}
    assert json_node("data.parse_csv", tmp_path, text="") == {"rows": [], "columns": []}
    with pytest.raises(NodeError, match="must be one character"):
        json_node("data.parse_csv", tmp_path, text="a", delimiter="::")


def test_csv_to_string_reads_back_as_it_was(tmp_path):
    got = json_node("data.csv_to_string", tmp_path, [("rows", TABLE)])["string"]
    assert got.startswith('name,age,postcode,note\nAda,36,01234,"likes, commas"\nBob,,02139,\n')
    assert json_node("data.parse_csv", tmp_path, text=got)["rows"] == TABLE
    rows = [{"a": 1}, {"b": True, "a": [1]}, ["x", None]]
    got = json_node("data.csv_to_string", tmp_path, [("rows", rows)], delimiter="\\t")
    assert got == {"string": "a\tb\n1\t\n[1]\ttrue\nx\t\n"}
    got = json_node("data.csv_to_string", tmp_path, [("rows", [[1, "a"]])], header=False)
    assert got == {"string": "1,a\n"}
    with pytest.raises(NodeError, match="Rows is dict, not a list"):
        json_node("data.csv_to_string", tmp_path, [("rows", {})])


def test_csv_to_string_keeps_formulas_as_text_unless_asked(tmp_path):
    rows = [{"=cmd": "=HYPERLINK(1)", "n": -5, "t": "-5", "u": "@SUM(1)", "v": "-x"}]
    got = json_node("data.csv_to_string", tmp_path, [("rows", rows)])["string"]
    assert got == "'=cmd,n,t,u,v\n'=HYPERLINK(1),-5,-5,'@SUM(1),'-x\n"
    got = json_node("data.csv_to_string", tmp_path, [("rows", rows)], formulas=True)["string"]
    assert got == "=cmd,n,t,u,v\n=HYPERLINK(1),-5,-5,@SUM(1),-x\n"


def test_get_column(tmp_path):
    got = json_node("data.get_column", tmp_path, [("rows", TABLE)], column="age")
    assert got == {"values": [36, None, 7.5]}
    got = json_node("data.get_column", tmp_path, [("rows", [[1, 2], [3], "x"])], column="-1")
    assert got == {"values": [2, 3, None]}
    assert json_node("data.get_column", tmp_path, column="a") == {"values": []}


@pytest.mark.parametrize(
    ("column", "operation", "value", "ignore_case", "names"),
    [
        ("age", "greater", "10", False, ["Ada"]),
        ("age", "less_equal", "36", False, ["Ada", "Cy"]),
        ("postcode", "equal", "01234", False, ["Ada"]),
        ("postcode", "equal", "1234", False, []),
        ("name", "equal", "ada", False, []),
        ("name", "equal", "ada", True, ["Ada"]),
        ("note", "contains", "COMMA", True, ["Ada"]),
        ("name", "starts_with", "B", False, ["Bob"]),
        ("postcode", "ends_with", "10", False, ["Cy"]),
        ("age", "empty", "", False, ["Bob"]),
        ("note", "not_empty", "", False, ["Ada", "Cy"]),
        ("name", "greater", "B", False, ["Bob", "Cy"]),
    ],
)
def test_filter_rows(tmp_path, column, operation, value, ignore_case, names):
    got = json_node(
        "data.filter_rows",
        tmp_path,
        [("rows", TABLE)],
        column=column,
        operation=operation,
        value=value,
        ignore_case=ignore_case,
    )
    assert [r["name"] for r in got["rows"]] == names
    assert len(got["rows"]) + len(got["rejected"]) == len(TABLE)


def test_sort_rows(tmp_path):
    rows = [{"v": "b"}, {"v": 10}, {"v": ""}, {"v": "A"}, {"v": 2}, {}, {"v": "2.5"}]
    got = json_node("data.sort_rows", tmp_path, [("rows", rows)], column="v")["rows"]
    assert got == [{"v": 2}, {"v": "2.5"}, {"v": 10}, {"v": "A"}, {"v": "b"}, {"v": ""}, {}]
    got = json_node("data.sort_rows", tmp_path, [("rows", rows)], column="v", descending=True)
    assert got["rows"] == [{"v": 10}, {"v": "2.5"}, {"v": 2}, {"v": "b"}, {"v": "A"}, {"v": ""}, {}]


def test_csv_at_scale():
    import time

    from jig.nodes.data.csv_text import parse_csv, write_csv
    from jig.nodes.data.tables import sort_rows
    from jig.table_rows import keep

    text = "id,name,score\n" + "".join(f"{i},name {i},{i * 7 % 1000}.5\n" for i in range(100_000))
    start = time.perf_counter()
    rows, _ = parse_csv(text, ",", True, True)
    parsed = time.perf_counter()
    kept = [r for r in rows if keep(r["score"], "greater", "500", False)]
    ordered = sort_rows(rows, "score", True)
    written = write_csv(rows, ",", True)
    done = time.perf_counter()
    assert len(rows) == 100_000 and rows[-1] == {"id": 99_999, "name": "name 99999", "score": 993.5}
    assert len(kept) == 50_000 and ordered[0]["score"] == 999.5 and written == text
    assert parsed - start < 2 and done - parsed < 2, (parsed - start, done - parsed)


@pytest.fixture
def toronto(monkeypatch):
    """The engine in Toronto's time zone, whose clocks go back an hour on 2026-11-01."""
    import time

    monkeypatch.setenv("TZ", "America/Toronto")
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


def test_separate_date(tmp_path, toronto):
    got = json_node("utility.separate_date", tmp_path, date="2026-01-01T15:04:05-04:00")
    assert got == {
        "year": 2026,
        "month": 1,
        "day": 1,
        "hour": 15,
        "minute": 4,
        "second": 5,
        "month_name": "January",
        "weekday": "Thursday",
        "weekday_number": 4,
        "day_of_year": 1,
        "week": 1,
        "hour_12": 3,
        "am_pm": "p.m.",
        "timezone": "-04:00",
    }
    got = json_node("utility.separate_date", tmp_path, date="2027-01-01")
    assert (got["week"], got["hour_12"], got["am_pm"], got["timezone"]) == (53, 12, "a.m.", "")
    with pytest.raises(NodeError, match="'Friday' isn't a date"):
        json_node("utility.separate_date", tmp_path, date="Friday")
    got = json_node("utility.separate_date", tmp_path, date="")  # now
    assert got["timezone"] in ("-04:00", "-05:00")


def test_combine_date_carries_parts_over_as_a_spreadsheet_does(tmp_path):
    got = json_node("utility.combine_date", tmp_path, year=2026, month=10, day=19, hour=9)
    assert got == {"date_time": "2026-10-19T09:00:00", "date": "2026-10-19"}
    got = json_node("utility.combine_date", tmp_path, year=2026, month=13, day=0, hour=25)
    assert got == {"date_time": "2027-01-01T01:00:00", "date": "2027-01-01"}
    with pytest.raises(NodeError, match="out of range"):
        json_node("utility.combine_date", tmp_path, year=9999, month=13)


def test_parse_and_format_dates(tmp_path):
    parsed = json_node("utility.parse_date", tmp_path, text="19/10/2026", format="%d/%m/%Y")
    assert parsed == {"date": "2026-10-19"}
    got = json_node(
        "utility.parse_date", tmp_path, text="Oct 19 2026 3:30 PM", format="%b %d %Y %I:%M %p"
    )
    assert got == {"date": "2026-10-19T15:30:00"}
    got = json_node("utility.parse_date", tmp_path, text="2026-10-19 09:30Z")
    assert got == {"date": "2026-10-19T09:30:00+00:00"}
    with pytest.raises(NodeError, match="isn't written as"):
        json_node("utility.parse_date", tmp_path, text="2026-10-19", format="%d/%m/%Y")
    got = json_node("utility.format_date", tmp_path, date="2026-10-19T09:30")
    assert got == {"string": "Monday, October 19, 2026"}
    got = json_node(
        "utility.format_date", tmp_path, date="2026-10-19T15:30", format="%I:%M %p, day %j"
    )
    assert got == {"string": "03:30 PM, day 292"}


@pytest.mark.parametrize(
    ("date", "operation", "amount", "unit", "expected"),
    [
        ("2026-10-19", "add", 3, "days", "2026-10-22"),
        ("2026-10-19", "subtract", 2, "weeks", "2026-10-05"),
        ("2026-10-19", "add", 1.5, "days", "2026-10-20T12:00:00"),
        ("2026-10-19", "add", 2, "hours", "2026-10-19T02:00:00"),
        ("2026-01-31", "add", 1, "months", "2026-02-28"),
        ("2024-02-29", "subtract", 4, "years", "2020-02-29"),
        ("2024-02-29T08:00", "add", 1, "years", "2025-02-28T08:00:00"),
        # Days go by the clock across the change, hours as time passes.
        ("2026-10-31T09:00:00-04:00", "add", 2, "days", "2026-11-02T09:00:00-05:00"),
        ("2026-10-31T09:00:00-04:00", "add", 48, "hours", "2026-11-02T08:00:00-05:00"),
        # Another zone keeps its offset.
        ("2026-10-31T09:00:00+09:00", "add", 2, "days", "2026-11-02T09:00:00+09:00"),
        ("2026-10-31T09:00:00Z", "add", 90, "minutes", "2026-10-31T10:30:00+00:00"),
        ("2026-10-22T13:45:10.5", "start_of", 0, "seconds", "2026-10-22T13:45:10"),
        ("2026-10-22T13:45:10", "start_of", 0, "hours", "2026-10-22T13:00:00"),
        ("2026-10-22T13:45:10", "start_of", 0, "weeks", "2026-10-19T00:00:00"),
        ("2026-10-22", "start_of", 0, "months", "2026-10-01"),
        ("2026-10-22", "start_of", 0, "years", "2026-01-01"),
        ("2026-11-01T13:00:00-05:00", "start_of", 0, "days", "2026-11-01T00:00:00-04:00"),
    ],
)
def test_date_math(tmp_path, toronto, date, operation, amount, unit, expected):
    values = {"date": date, "operation": operation, "amount": amount, "unit": unit}
    assert json_node("utility.date_math", tmp_path, **values) == {"date": expected}


def test_date_math_refuses_part_months_and_dates_out_of_range(tmp_path):
    with pytest.raises(NodeError, match="Months are added whole: Amount is 1.5"):
        json_node("utility.date_math", tmp_path, date="2026-10-19", amount=1.5, unit="months")
    with pytest.raises(NodeError, match="out of range"):
        json_node("utility.date_math", tmp_path, date="9999-12-31", amount=1, unit="days")
    with pytest.raises(NodeError, match="out of range"):
        json_node("utility.date_math", tmp_path, date="2026-10-19", amount=1e12, unit="years")


@pytest.mark.parametrize(
    ("start", "end", "unit", "expected"),
    [
        ("2026-10-19", "2026-10-22T12:00", "days", 3.5),
        ("2026-10-22", "2026-10-19", "days", -3),
        ("2026-10-19T09:00", "2026-10-19T10:30", "minutes", 90),
        ("2026-10-31", "2026-11-02", "days", 2),  # by the clock across the change
        ("2026-10-31", "2026-11-02", "hours", 49),  # as time passes
        ("2026-10-19T09:00-04:00", "2026-10-19T13:00Z", "hours", 0),
        ("2026-01-31", "2026-02-28", "months", 0),
        ("2026-01-31", "2026-03-31", "months", 2),
        ("2026-01-31", "2027-03-01", "years", 1),
        ("2027-03-01", "2026-01-31", "months", -13),
        ("2026-10-19", "2026-11-02", "weeks", 2),
    ],
)
def test_date_difference(tmp_path, toronto, start, end, unit, expected):
    got = json_node("utility.date_difference", tmp_path, start=start, end=end, unit=unit)
    assert got == {"difference": expected}


def test_date_math_at_scale():
    import time

    from jig.nodes.utility.date_math import add, difference, start_of
    from jig.nodes.utility.dates import read_date, write_date

    t0 = time.perf_counter()
    for i in range(20_000):
        when = read_date(f"2026-10-{i % 28 + 1:02}T09:{i % 60:02}:00-04:00")
        later = add(when, i, "days")
        write_date(start_of(later, "weeks"))
        difference(when, later, "months")
    assert time.perf_counter() - t0 < 2
