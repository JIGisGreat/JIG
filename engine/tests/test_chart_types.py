"""The Chart node's other types (docs/graph/charts.md#the-chart-node): parts and links, measures,
spans and spreads. The common types are in test_charts.py."""

import random

import pytest
from test_charts import chart

from jig.executor import NodeError
from jig.nodes.data.chart_columns import nice_ceiling
from jig.nodes.data.chart_spread import _hex

PLACES = [
    {"region": "East", "city": "Ottawa", "people": 10},
    {"region": "East", "city": "Montréal", "people": 20},
    {"region": "West", "city": "Calgary", "people": 15},
    {"region": "East", "city": "Ottawa", "people": 5},
    {"region": "West", "city": "", "people": 4},
]


def test_treemap_and_sunburst_nest_rows_by_their_levels(tmp_path):
    got = chart(tmp_path, PLACES, kind="treemap", levels="region, city")
    series = got["series"][0]
    assert series["type"] == "treemap" and series["name"] == "people"
    assert series["upperLabel"] == {"show": True}
    assert series["data"] == [
        {
            "name": "East",
            "value": 35,
            "children": [{"name": "Ottawa", "value": 15}, {"name": "Montréal", "value": 20}],
        },
        # The row without a city counts in West's own space.
        {"name": "West", "value": 19, "children": [{"name": "Calgary", "value": 15}]},
    ]
    # Every column that isn't numbers is a level when none are given, and rows counted when
    # there's no column of numbers.
    got = chart(tmp_path, [{"a": "x", "b": "y"}, {"a": "x", "b": "z"}], kind="sunburst")
    assert got["series"][0]["data"] == [
        {
            "name": "x",
            "value": 2,
            "children": [{"name": "y", "value": 1}, {"name": "z", "value": 1}],
        }
    ]


def test_a_network_graph_links_source_to_target(tmp_path):
    rows = [
        {"from": "a", "to": "b", "w": 2},
        {"from": "a", "to": "c", "w": 1},
        {"from": "a", "to": "b", "w": 1},
    ]
    series = chart(tmp_path, rows, kind="graph", source="from", target="to")["series"][0]
    assert series["layout"] == "force"
    assert [(d["name"], d["value"]) for d in series["data"]] == [("a", 4), ("b", 3), ("c", 1)]
    assert [(k["source"], k["target"], k["value"]) for k in series["links"]] == [
        ("a", "b", 3),
        ("a", "c", 1),
    ]
    with pytest.raises(NodeError, match="needs a Source column and a Target column"):
        chart(tmp_path, rows, kind="graph", source="from")


def test_radar_and_parallel_take_an_axis_per_column(tmp_path):
    rows = [
        {"model": "small", "speed": 9, "cost": 3, "size": -2},
        {"model": "large", "speed": 4, "cost": 13, "size": 7},
    ]
    got = chart(tmp_path, rows, kind="radar", x="model")
    assert got["radar"]["indicator"] == [
        {"name": "speed", "max": 10},
        {"name": "cost", "max": 20},
        {"name": "size", "max": 10, "min": -2},
    ]
    assert got["series"][0]["data"] == [
        {"name": "small", "value": [9, 3, -2]},
        {"name": "large", "value": [4, 13, 7]},
    ]
    with pytest.raises(NodeError, match="three columns of values or more"):
        chart(tmp_path, rows, kind="radar", x="model", values="speed,cost")
    got = chart(tmp_path, rows, kind="parallel", values="model,speed", group="model")
    assert got["parallelAxis"] == [
        {"dim": 0, "name": "model", "type": "category", "data": ["small", "large"]},
        {"dim": 1, "name": "speed", "type": "value", "scale": True},
    ]
    assert [(s["name"], s["data"]) for s in got["series"]] == [
        ("small", [["small", 9]]),
        ("large", [["large", 4]]),
    ]


def test_gauge_shows_the_last_value(tmp_path):
    rows = [{"day": "Mon", "done": 40}, {"day": "Tue", "done": 72}, {"day": "Wed", "done": None}]
    series = chart(tmp_path, rows, kind="gauge", x="day")["series"][0]
    assert (series["min"], series["max"], series["data"]) == (
        0,
        100,
        [{"value": 72, "name": "Tue"}],
    )
    series = chart(tmp_path, [{"n": 340}], kind="gauge")["series"][0]
    assert (series["max"], series["data"][0]["name"]) == (500, "n")
    assert nice_ceiling(-37) == -50 and nice_ceiling(0.3) == 0.5


def test_bullet_and_pictogram(tmp_path):
    rows = [{"k": "Revenue", "actual": 70, "goal": 80, "ok": 60, "good": 90}]
    got = chart(tmp_path, rows, kind="bullet", x="k", values="actual,ok,good", target="goal")
    assert [(s["name"], s["type"], s["data"]) for s in got["series"]] == [
        ("actual", "bar", [70]),
        ("goal", "scatter", [[80, 0]]),
        ("ok", "bar", [60]),
        ("good", "bar", [90]),
    ]
    assert got["yAxis"]["inverse"] and got["series"][2]["z"] == 1
    got = chart(tmp_path, rows, kind="pictogram", x="k", values="actual", horizontal=True)
    assert got["series"][0]["type"] == "pictorialBar" and got["yAxis"]["data"] == ["Revenue"]


def test_streamgraph_waterfall_and_gantt(tmp_path):
    rows = [
        {"day": "2026-01-02", "kind": "a", "n": 3},
        {"day": "2026-01-01", "kind": "b", "n": 2},
        {"day": "2026-01-01", "kind": "a", "n": 1},
    ]
    got = chart(tmp_path, rows, kind="stream", x="day", values="n", group="kind")
    assert got["singleAxis"]["type"] == "time"
    assert got["series"][0]["data"] == [
        ["2026-01-01", 1, "a"],
        ["2026-01-02", 3, "a"],
        ["2026-01-01", 2, "b"],
        ["2026-01-02", 0, "b"],
    ]

    steps = [{"step": "Start", "v": 10}, {"step": "Costs", "v": -4}, {"step": "Sales", "v": 6}]
    got = chart(tmp_path, steps, kind="waterfall", x="step")
    rises, falls = got["series"]
    assert (rises["name"], falls["name"], rises["renderItem"]) == ("v +", "v \u2212", "span")
    assert rises["data"] == [[0, 0, 10, 10], [2, 6, 12, 6]]
    assert falls["data"] == [[1, 10, 6, -4]]

    tasks = [
        {"task": "Plan", "from": "2026-01-05", "to": "2026-01-09", "who": "Ann"},
        {"task": "Build", "from": "2026-01-08", "to": "nope", "who": "Bo"},
        {"task": "Plan", "from": "2026-01-12", "to": "2026-01-14", "who": "Bo"},
    ]
    got = chart(tmp_path, tasks, kind="gantt", x="task", start="from", end="to", group="who")
    assert got["xAxis"]["type"] == "time" and got["yAxis"]["data"] == ["Plan", "Build"]
    assert [(s["name"], [d["value"] for d in s["data"]]) for s in got["series"]] == [
        ("Ann", [[0, "2026-01-05", "2026-01-09"]]),
        ("Bo", [[0, "2026-01-12", "2026-01-14"]]),
    ]
    with pytest.raises(NodeError, match="needs a Start column and an End column"):
        chart(tmp_path, tasks, kind="gantt", start="from")


def test_violins_have_an_outline_and_quartiles(tmp_path):
    rng = random.Random(3)
    rows = [{"g": g, "v": rng.gauss(m, 1)} for g, m in (("a", 0), ("b", 5)) for _ in range(200)]
    rows.append({"g": "c", "v": 7})
    got = chart(tmp_path, rows, kind="violin", x="g")
    series = got["series"][0]
    assert series["renderItem"] == "violin" and got["xAxis"]["data"] == ["a", "b", "c"]
    assert series["dimensions"] == ["g", None, None, None, None, None]
    low, q1, median, q3, high = series["data"][1][1:]
    assert low < q1 < median < q3 < high and abs(median - 5) < 0.3
    outlines = series["itemPayload"]["outlines"]
    assert len(outlines[0]) == 40 and outlines[2] == [[7.0, 0.0]]
    assert max(w for o in outlines[:2] for _, w in o) == 1


def test_hexbin_counts_points_into_hexagons(tmp_path):
    # Points at a hexagon's centre stay in it; one just inside a neighbour's edge goes there.
    r = 0.1
    dx, dy = r * 3**0.5, r * 1.5
    assert _hex(dx, 0, dx, dy) == pytest.approx((dx, 0))
    assert _hex(dx / 2 + 0.001, dy - 0.001, dx, dy) == pytest.approx((dx / 2, dy))
    rows = [{"x": i % 10, "y": i // 10} for i in range(100)] + [{"x": 0, "y": 0}]
    got = chart(tmp_path, rows, kind="hexbin", bins=5)
    series = got["series"][0]
    assert series["renderItem"] == "hexbin" and series["dimensions"] == ["x", "y", None]
    assert sum(n for _, _, n in series["data"]) == 101
    assert got["visualMap"]["max"] == max(n for _, _, n in series["data"])


def test_a_word_cloud_sizes_words_by_value_or_count(tmp_path):
    rows = [{"w": "cat"}, {"w": "dog"}, {"w": "cat"}, {"w": ""}]
    series = chart(tmp_path, rows, kind="wordcloud")["series"][0]
    assert series["type"] == "wordCloud"
    assert series["data"] == [{"name": "cat", "value": 2}, {"name": "dog", "value": 1}]
    rows = [{"w": "cat", "n": 1}, {"w": "dog", "n": 5}]
    assert chart(tmp_path, rows, kind="wordcloud", x="w")["series"][0]["data"][0]["name"] == "dog"


def test_a_map_finds_places_by_name_or_code(tmp_path):
    rows = [
        {"place": "Canada", "n": 3},
        {"place": "fra", "n": 2},
        {"place": "Deutschland", "n": 1},
        {"place": "CA", "n": 4},
        {"place": "Atlantis", "n": 9},
    ]
    got = chart(tmp_path, rows, kind="map")
    series = got["series"][0]
    assert (series["type"], series["map"]) == ("map", "world")
    assert series["data"] == [
        {"name": "Canada", "value": 7},
        {"name": "France", "value": 2},
        {"name": "Germany", "value": 1},
    ]
    assert (series["unplaced"], series["unplacedCount"]) == (["Atlantis"], 1)
    assert (got["visualMap"]["min"], got["visualMap"]["max"]) == (1, 7)


def test_a_country_map_has_its_provinces(tmp_path):
    rows = [{"p": "Ontario"}, {"p": "QC"}, {"p": "ca-on"}, {"p": "Île-du-Prince-Édouard"}]
    series = chart(tmp_path, rows, kind="map", map="Canada")["series"][0]
    assert series["map"] == "CA"
    assert series["data"] == [
        {"name": "Ontario", "value": 2},
        {"name": "Québec", "value": 1},
        {"name": "Prince Edward Island", "value": 1},
    ]
    assert chart(tmp_path, rows, kind="map", map="can")["series"][0]["map"] == "CA"
    with pytest.raises(NodeError, match="no map of Narnia"):
        chart(tmp_path, rows, kind="map", map="Narnia")
    with pytest.raises(NodeError, match="None of p's places are on the map of France"):
        chart(tmp_path, rows, kind="map", map="FR")
