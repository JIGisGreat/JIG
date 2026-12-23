"""The Chart node (docs/graph/charts.md#the-chart-node): a table's rows as a chart, an Apache
ECharts option, with options set by path and a whole option merged over it for the rest."""

import re
from typing import Any

from ...node import Input, Items, Node, Output, node
from ...operations.errors import Invalid, WrongType
from .chart_build import Columns, build
from .chart_maps import region_map
from .chart_math import MOST_ASKED
from .csv_text import ROWS, _rows

KINDS = [
    ("bar", "Bar"),
    ("line", "Line"),
    ("area", "Area"),
    ("stream", "Streamgraph"),
    ("waterfall", "Waterfall"),
    ("pictogram", "Pictogram"),
    ("pie", "Pie"),
    ("donut", "Donut"),
    ("treemap", "Treemap"),
    ("sunburst", "Sunburst"),
    ("scatter", "Scatter"),
    ("bubble", "Bubble"),
    ("hexbin", "Hexbin"),
    ("histogram", "Histogram"),
    ("violin", "Violin"),
    ("heatmap", "Heatmap"),
    ("radar", "Radar"),
    ("parallel", "Parallel"),
    ("bullet", "Bullet"),
    ("gauge", "Gauge"),
    ("gantt", "Gantt"),
    ("graph", "Network Graph"),
    ("wordcloud", "Word Cloud"),
    ("map", "Map"),
]
# The types that draw from an X column.
WITH_X = [
    *("bar", "line", "area", "stream", "waterfall", "pictogram", "pie", "donut"),
    *("scatter", "bubble", "hexbin", "violin", "heatmap", "radar", "bullet", "gauge", "gantt"),
    *("wordcloud", "map"),
]
WITH_VALUES = [k for k, _ in KINDS if k not in ("scatter", "bubble", "hexbin", "gantt")]

# A name's ending Blender adds to keep names apart ("title.text.001"), not a list's position.
_SUFFIX = re.compile(r"0\d\d")
# How far past a list's end an Options item may set: the items between are made empty, so a
# position far past them would fill memory.
FURTHEST = 1000
_HEX8 = re.compile(r"#[0-9a-fA-F]{8}")


def merged(base: Any, over: Any) -> Any:
    """over laid on base: objects merged key by key, lists of objects item by item, as ECharts
    merges an option given after another; anything else from over. Neither is changed."""
    if isinstance(base, dict) and isinstance(over, dict):
        out = dict(base)
        for key, value in over.items():
            out[key] = merged(base[key], value) if key in base else value
        return out
    if isinstance(base, list) and isinstance(over, list) and all(isinstance(o, dict) for o in over):
        return [merged(base[i], o) if i < len(base) else o for i, o in enumerate(over)] + base[
            len(over) :
        ]
    return over


def _colour(value: Any) -> Any:
    """A colour socket's #rrggbbaa as ECharts reads colours."""
    if not isinstance(value, str) or not _HEX8.fullmatch(value):
        return value
    if value[7:].lower() == "ff":
        return value[:7]
    r, g, b, a = (int(value[i : i + 2], 16) for i in (1, 3, 5, 7))
    return f"rgba({r},{g},{b},{round(a / 255, 3)})"


def _set(at: Any, parts: list[str], value: Any) -> Any:
    """A copy of `at` with value under the path; a key before a list sets it in every item."""
    if not parts:
        return value
    head, rest = parts[0], parts[1:]
    if at is None and head.isdigit():
        at = []
    if isinstance(at, list):
        if not head.isdigit():
            return [_set(item, parts, value) if isinstance(item, dict) else item for item in at]
        out = list(at)
        index = int(head)
        if index > len(out) + FURTHEST:
            raise Invalid("No item {index} in a list of {count}", index=index, count=len(out))
        while len(out) <= index:
            out.append({})
        out[index] = _set(out[index], rest, value)
        return out
    out = dict(at) if isinstance(at, dict) else {}
    out[head] = _set(out.get(head), rest, value)
    return out


def set_option(option: dict, name: str, value: Any) -> dict:
    """option with value at an Options item's path: `title.text`, `series.0.smooth`, or
    `series.smooth` for every series."""
    parts = [p for p in name.split(".") if p]
    if len(parts) > 1 and _SUFFIX.fullmatch(parts[-1]):
        parts.pop()
    return _set(option, parts, _colour(value)) if parts else option


def _names(columns: str) -> list[str]:
    return [v.strip() for v in columns.split(",") if v.strip()]


@node(
    "data.chart",
    label="Chart",
    category="Chart",
    search=(
        *("graph", "plot", "visualize", "bar chart", "line chart", "pie chart", "histogram"),
        *("treemap", "network", "radar", "gauge", "gantt", "waterfall", "word cloud"),
        *("map", "choropleth", "countries", "provinces", "states"),
    ),
)
class Chart(Node):
    """A chart of a table's rows: an Apache ECharts option, drawn wherever it's shown (a Preview,
    a workflow's results, a widget) in the theme's colours, with the values on hover. Pick the
    columns for its Type; Options set ECharts options by path, and Option merges a whole one
    over the chart (with no rows, it's the whole chart)."""

    kind = Input("enum", name="Type", options=KINDS, default="bar", description="The kind of chart")
    rows = Input("json", default=[], hide_value=True, description=ROWS)
    x = Input(
        str,
        name="X",
        description="The column along the bottom (categories, numbers or dates), or the names: "
        "a pie's slices, a radar's shapes, bullets, a Gantt chart's rows, a word cloud's words, "
        "a map's places (names or codes); empty numbers the rows",
        usage_by_menu=("kind", WITH_X),
    )
    values = Input(
        str,
        description="The columns of values, separated by commas, a series each (a radar's or "
        "parallel chart's axes, a bullet's bar then its bands); empty for every column of "
        "numbers. Most types use the first",
        usage_by_menu=("kind", WITH_VALUES),
    )
    y = Input(
        str,
        name="Y",
        description="The column up the side: a point's height, or a heatmap's rows; empty for the "
        "first column of numbers",
        usage_by_menu=("kind", ["scatter", "bubble", "hexbin", "heatmap"]),
    )
    size = Input(
        str,
        description="The column of each bubble's size, its area in proportion",
        usage_by_menu=("kind", ["bubble"]),
    )
    group = Input(
        str,
        description="A column whose values each make a series, of the first column of values",
        usage_by_menu=(
            "kind",
            ["bar", "line", "area", "stream", "scatter", "bubble", "violin", "parallel", "gantt"],
        ),
    )
    levels = Input(
        str,
        description="The columns of the levels, separated by commas, outermost first; empty for "
        "every column that isn't numbers",
        usage_by_menu=("kind", ["treemap", "sunburst"]),
    )
    source = Input(
        str, description="The column of each link's start", usage_by_menu=("kind", ["graph"])
    )
    target = Input(
        str,
        description="The column of each link's end, or each bullet's target",
        usage_by_menu=("kind", ["graph", "bullet"]),
    )
    start = Input(
        str,
        description="The column of each bar's start, a date or a number",
        usage_by_menu=("kind", ["gantt"]),
    )
    end = Input(
        str,
        description="The column of each bar's end, a date or a number",
        usage_by_menu=("kind", ["gantt"]),
    )
    bins = Input(
        int,
        min=0,
        max=MOST_ASKED,
        soft_max=100,
        description="How many bars, or hexagons across, at most 1,000; 0 chooses",
        usage_by_menu=("kind", ["histogram", "hexbin"]),
    )
    stacked = Input(
        bool,
        description="Each series on top of the one before",
        usage_by_menu=("kind", ["bar", "line", "area"]),
    )
    horizontal = Input(
        bool,
        description="Bars across, the first at the top",
        usage_by_menu=("kind", ["bar", "pictogram", "waterfall"]),
    )
    map = Input(
        str,
        description="The map: empty for the world's countries, or a country's name or code for "
        "its provinces and states",
        usage_by_menu=("kind", ["map"]),
    )
    title = Input(str, description="Shown above the chart; empty for none")
    option = Input(
        "json",
        default={},
        hide_value=True,
        description="An ECharts option merged over the chart, its lists of objects item by item",
    )
    options = Items(
        types=["string", "float", "int", "bool", "colour", "json"],
        name="Options",
        item_name="title.text",
        description="ECharts options by path, each item's name: yAxis.name, series.0.smooth, or "
        "series.smooth for every series",
    )
    chart = Output("chart", description="The chart, an ECharts option")

    def run(
        self,
        kind: str,
        rows: Any,
        x: str,
        values: str,
        y: str,
        size: str,
        group: str,
        levels: str,
        source: str,
        target: str,
        start: str,
        end: str,
        bins: int,
        stacked: bool,
        horizontal: bool,
        map: str,
        title: str,
        option: Any,
        options: dict[str, Any],
    ) -> dict:
        table = _rows(rows)
        bins = min(bins, MOST_ASKED)
        columns = Columns(
            x=x.strip(),
            values=_names(values),
            y=y.strip(),
            size=size.strip(),
            group=group.strip(),
            levels=_names(levels),
            source=source.strip(),
            target=target.strip(),
            start=start.strip(),
            end=end.strip(),
        )
        chart: dict = {}
        if table:
            chart = (
                region_map(table, columns, map)
                if kind == "map"
                else build(kind, table, columns, bins, stacked, horizontal)
            )
        if title:
            chart["title"] = {"text": title, "left": "center"}
            if isinstance(chart.get("legend"), dict) and chart["legend"].get("top") == 0:
                chart["legend"] = {**chart["legend"], "top": 28}
        if option:
            if not isinstance(option, dict):
                raise WrongType("Option is {type}, not an object", type=type(option).__name__)
            chart = merged(chart, option)
        for name, value in options.items():
            chart = set_option(chart, name, value)
        return {"chart": chart}
