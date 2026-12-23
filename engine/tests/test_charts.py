"""The Chart node and the `chart` type (docs/graph/charts.md#the-chart-node)."""

import math
import random

import pytest
from helpers import items, link, node, run_root, sock
from test_list_nodes import json_node

from jig.executor import NodeError
from jig.nodes.data.chart_math import MOST_ASKED, THIN_TO, bins, lttb
from jig.nodes.data.charts import merged, set_option
from jig.operations.errors import Invalid
from jig.types import can_convert, convert

SALES = [
    {"month": "Jan", "north": 10, "south": "4", "region": "N"},
    {"month": "Feb", "north": 12, "south": None, "region": "S"},
    {"month": "Jan", "north": 3, "south": 6, "region": "S"},
]


def chart(tmp_path, rows, **values):
    return json_node(
        "data.chart", tmp_path, [("rows", rows)] if rows is not None else [], **values
    )["chart"]


def test_bar_line_and_area_take_a_series_per_column_of_numbers(tmp_path):
    got = chart(tmp_path, SALES, kind="bar", x="month")
    assert got["xAxis"] == {"type": "category", "data": ["Jan", "Feb", "Jan"], "boundaryGap": True}
    assert [(s["name"], s["type"], s["data"]) for s in got["series"]] == [
        ("north", "bar", [10, 12, 3]),
        ("south", "bar", [4, None, 6]),
    ]
    assert got["legend"]["top"] == 0
    got = chart(
        tmp_path, SALES, kind="area", x="month", values="north", stacked=True, title="Sales"
    )
    assert got["series"] == [
        {
            "name": "north",
            "type": "line",
            "data": [10, 12, 3],
            "areaStyle": {"opacity": 0.8},
            "stack": "total",
        }
    ]
    assert got["title"] == {"text": "Sales", "left": "center"}
    assert "legend" not in got


def test_a_group_column_makes_a_series_of_each_value_summed(tmp_path):
    got = chart(
        tmp_path, SALES, kind="bar", x="month", values="north", group="region", horizontal=True
    )
    assert got["yAxis"] == {
        "type": "category",
        "data": ["Jan", "Feb"],
        "boundaryGap": True,
        "inverse": True,
    }
    assert got["xAxis"] == {"type": "value"}
    assert [(s["name"], s["data"]) for s in got["series"]] == [("N", [10, None]), ("S", [3, 12])]


def test_lines_along_numbers_or_dates_are_sorted_and_long_ones_thinned(tmp_path):
    rows = [{"t": "2026-03-02", "v": 2}, {"t": "2026-03-01", "v": 1}, {"t": "", "v": 9}]
    got = chart(tmp_path, rows, kind="line", x="t")
    assert got["xAxis"] == {"type": "time", "scale": True}
    assert got["series"][0]["data"] == [["2026-03-01", 1], ["2026-03-02", 2]]
    r = random.Random(3)
    walk = [{"x": i, "y": math.sin(i / 500) + r.random()} for i in range(20_000)]
    got = chart(tmp_path, walk, kind="line", x="x")
    data = got["series"][0]["data"]
    assert len(data) == THIN_TO and data[0] == [0, walk[0]["y"]] and data[-1][0] == 19_999
    assert got["series"][0]["showSymbol"] is False
    # Without X, the rows are numbered, and the categories thinned with their values.
    got = chart(tmp_path, [{"a": i, "b": -i} for i in range(5000)], kind="line")
    assert len(got["xAxis"]["data"]) <= THIN_TO
    assert [len(s["data"]) for s in got["series"]] == [len(got["xAxis"]["data"])] * 2


def test_pie_and_donut_sum_slices_by_name(tmp_path):
    got = chart(tmp_path, SALES, kind="donut", x="month", values="north")
    assert got["series"][0]["radius"] == ["40%", "70%"]
    assert got["series"][0]["data"] == [{"name": "Jan", "value": 13}, {"name": "Feb", "value": 12}]
    assert chart(tmp_path, SALES, kind="pie", x="month")["series"][0]["radius"] == "70%"


def test_scatter_and_bubble(tmp_path):
    rows = [
        {"w": 1, "h": 2, "n": 4, "k": "a"},
        {"w": 3, "h": 5, "n": 16, "k": "b"},
        {"w": "x", "h": 1},
    ]
    got = chart(tmp_path, rows[:2], kind="scatter", x="w", y="h", group="k")
    assert [(s["name"], s["data"]) for s in got["series"]] == [("a", [[1, 2]]), ("b", [[3, 5]])]
    assert got["xAxis"]["type"] == "value" and got["yAxis"]["name"] == "h"
    got = chart(tmp_path, rows[:2], kind="bubble", x="w", y="h", size="n")
    assert got["series"][0]["data"] == [
        {"value": [1, 2, 4], "symbolSize": 20.0},
        {"value": [3, 5, 16], "symbolSize": 40.0},
    ]
    with pytest.raises(NodeError, match="No column of numbers to use for Y"):
        chart(tmp_path, [{"a": "x"}], kind="scatter", x="a")


def test_histogram_bins(tmp_path):
    got = chart(tmp_path, [{"v": v} for v in [1, 2, 2, 3, 9]], kind="histogram", values="v", bins=4)
    assert got["xAxis"]["data"] == ["1–3", "3–5", "5–7", "7–9"]
    assert got["series"][0]["data"] == [3, 1, 0, 1]
    assert bins([], 0) == [] and bins([5, 5], 0) == [(5, 5, 2)]
    normal = random.Random(1)
    counted = bins([normal.gauss(0, 1) for _ in range(1000)], 0)
    assert 10 <= len(counted) <= 30 and sum(n for *_, n in counted) == 1000
    width = counted[0][1] - counted[0][0]
    assert width in (0.2, 0.25, 0.5) or math.isclose(width, 0.2) or math.isclose(width, 0.5)
    # Bins asks for at most a thousand, however many it's given.
    many = chart(tmp_path, [{"v": 0}, {"v": 1}], kind="histogram", values="v", bins=10**9)
    assert len(many["series"][0]["data"]) == MOST_ASKED


def test_infinite_cells_are_left_out(tmp_path):
    rows = [{"v": 1}, {"v": "1e400"}, {"v": "nan"}, {"v": 3}]
    counted = chart(tmp_path, rows, kind="histogram", values="v", bins=2)
    assert counted["series"][0]["data"] == [1, 1]
    line = chart(
        tmp_path, [{"x": "a", **rows[0]}, {"x": "b", **rows[1]}], kind="line", x="x", values="v"
    )
    assert line["series"][0]["data"] == [1, None]


def test_heatmap(tmp_path):
    got = chart(tmp_path, SALES, kind="heatmap", x="month", y="region", values="north")
    assert got["xAxis"]["data"] == ["Jan", "Feb"] and got["yAxis"]["data"] == ["N", "S"]
    assert got["series"][0]["data"] == [[0, 0, 10], [1, 1, 12], [0, 1, 3]]
    assert (got["visualMap"]["min"], got["visualMap"]["max"]) == (3, 12)
    with pytest.raises(NodeError, match="needs an X column and a Y column"):
        chart(tmp_path, SALES, kind="heatmap", x="month")


def test_option_and_options_items_lay_over_the_chart(tmp_path):
    nodes = [
        node(
            "c",
            "data.chart",
            values={
                "kind": "line",
                "x": "month",
                "values": "north",
                "o1": "#ff000080",
                "o2": "Top",
            },
            items={
                "options": items(
                    ("o1", "series.lineStyle.color", "colour"), ("o2", "title.text", "string")
                )["items"]
            },
        ),
        node("r", "data.parse_json", values={"string": '[{"month": "Jan", "north": 1}]'}),
        node(
            "o",
            "data.parse_json",
            values={"string": '{"series": [{"smooth": true}], "yAxis": {"name": "Units"}}'},
        ),
    ]
    links = [
        link("r", "value", "c", "rows"),
        link("o", "value", "c", "option"),
        link("c", "chart", "out", "c"),
    ]
    got = run_root(nodes, links, [sock("c", "chart")], tmp_path)[0]["c"]
    assert got["series"][0]["smooth"] is True and got["series"][0]["data"] == [1]
    assert got["series"][0]["lineStyle"] == {"color": "rgba(255,0,0,0.502)"}
    assert got["yAxis"] == {"type": "value", "name": "Units"} and got["title"] == {"text": "Top"}
    # With no rows, the option is the chart.
    assert chart(tmp_path, None) == {}


def test_set_option_and_merged():
    assert set_option({"series": [{"a": 1}, {"a": 2}]}, "series.a", 3) == {
        "series": [{"a": 3}, {"a": 3}]
    }
    assert set_option({}, "series.1.name", "B") == {"series": [{}, {"name": "B"}]}
    assert set_option({}, "title.text.001", "T") == {"title": {"text": "T"}}
    # A position far past a list's end is refused, rather than filling memory to reach it.
    with pytest.raises(Invalid):
        set_option({}, "series.100000000.name", "B")
    assert set_option({"x": 1}, "...", 2) == {"x": 1}
    base = {"series": [{"type": "bar", "data": [1]}, {"type": "line"}], "grid": {"top": 1}}
    got = merged(base, {"series": [{"name": "n"}], "grid": 3})
    assert got == {
        "series": [{"type": "bar", "data": [1], "name": "n"}, {"type": "line"}],
        "grid": 3,
    }
    assert base["series"][0] == {"type": "bar", "data": [1]}
    assert merged({"a": [1, 2]}, {"a": [3]}) == {"a": [3]}


def test_lttb_keeps_the_ends_and_the_peaks():
    xs = list(range(1000))
    ys: list[float | None] = [0.0] * 1000
    ys[500] = 100.0
    kept = lttb(xs, ys, 20)
    assert len(kept) == 20 and kept[0] == 0 and kept[-1] == 999 and 500 in kept
    assert lttb(xs[:5], ys[:5], 20) == [0, 1, 2, 3, 4]


def test_json_converts_to_a_chart():
    assert can_convert("json", "chart") and can_convert("chart", "json")
    assert convert('{"series": []}', "json", "chart") == {"series": []}
    with pytest.raises(TypeError, match="a chart is an object"):
        convert([1], "json", "chart")


def test_the_charts_skill_teaches_fences_whose_examples_are_charts(tmp_path, monkeypatch):
    """The shipped Charts skill (docs/ai/skills/documents-and-data.md#the-charts-skill): each
    `chart` fence it shows is a chart as JSON converts to one, and JIG's Assistant has it."""
    import json
    import re
    from pathlib import Path

    from test_agents import client

    from jig import sharing

    defaults = Path(sharing.__file__).parents[1] / "defaults"
    monkeypatch.setattr(sharing, "DEFAULTS_DIR", defaults)
    text = (defaults / "skills" / "charts" / "SKILL.md").read_text()
    fences = re.findall(r"^```chart\n(.*?)^```$", text, re.S | re.M)
    assert len(fences) >= 2
    for fence in fences:
        option = convert(json.loads(fence), "json", "chart")
        assert option["series"]
    with client(tmp_path) as c:
        skill = c.get("/api/skills/charts").json()
        assert skill["name"] == "Charts" and skill["tools"] == []
        assistant = c.get("/api/agents/assistant").json()
        assert "skill:charts" in [s["ref"] for s in assistant["values"]["agent_skills"]]
