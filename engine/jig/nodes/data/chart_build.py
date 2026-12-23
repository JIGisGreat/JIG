"""A table's rows as an ECharts option, for each of the Chart node's types
(docs/graph/charts.md#the-chart-node): the common ones here, the rest in `chart_measures`,
`chart_spans`, `chart_spread` and `chart_trees`. Series take their names from columns or a Group
column's values; the window adds the colours, the tooltip and the rest of the look."""

from typing import Any

from ...operations.errors import Invalid
from .chart_columns import Columns, distinct, first_number, label, legend, number_columns
from .chart_math import as_number, axis_kind, bins, figure, place, thinned
from .chart_measures import bullet, gauge, parallel, pictogram, radar
from .chart_spans import gantt, stream, waterfall
from .chart_spread import hexbin, violin, word_cloud
from .chart_trees import network, tree
from .tables import _get

# The types whose series run along an X axis, one per column of values or per group.
ALONG = ("bar", "line", "area")


def along(kind: str, rows: list, c: Columns, stacked: bool, horizontal: bool) -> dict:
    """A bar, line or area chart: a series per column of values, or per value of Group."""
    values = c.values or number_columns(rows, {c.x, c.group})
    x_cells = [_get(r, c.x) for r in rows] if c.x else list(range(1, len(rows) + 1))
    axis = "category" if kind == "bar" or not c.x else axis_kind(x_cells)
    named: list[tuple[str, list]] = []  # each series' name and data
    categories: list[Any] = []
    if axis == "category":
        if c.group:
            categories = distinct(x_cells)
            for g in distinct([_get(r, c.group) for r in rows]):
                sums: dict[Any, float] = {}
                for r, x in zip(rows, x_cells, strict=True):
                    v = as_number(_get(r, values[0])) if values else None
                    if label(_get(r, c.group)) == g and v is not None:
                        sums[label(x)] = sums.get(label(x), 0) + v
                named.append((str(g), [sums.get(x) for x in categories]))
        else:
            categories = [label(x) for x in x_cells]
            named = [(v, [as_number(_get(r, v)) for r in rows]) for v in values]
        if kind != "bar" and (keep := thinned(list(range(len(categories))), [d for _, d in named])):
            categories = [categories[i] for i in keep]
            named = [(name, [data[i] for i in keep]) for name, data in named]
    else:
        placed = sorted(
            (
                (p, x, r)
                for x, r in zip(x_cells, rows, strict=True)
                if (p := place(x, axis)) is not None
            ),
            key=lambda t: t[0],
        )
        groups = distinct([_get(r, c.group) for _, _, r in placed]) if c.group else [None]
        for g in groups:
            mine = [t for t in placed if g is None or label(_get(t[2], c.group)) == g]
            columns = values[:1] if c.group else values
            ys = [[as_number(_get(r, v)) for _, _, r in mine] for v in columns]
            keep = thinned([p for p, _, _ in mine], ys) or range(len(mine))
            for v, data in zip(columns, ys, strict=True):
                x_of = (lambda t: t[0]) if axis == "value" else (lambda t: t[1])
                points = [[x_of(mine[i]), data[i]] for i in keep]
                named.append((str(g) if c.group else v, points))
    series = []
    for name, data in named:
        one: dict[str, Any] = {
            "name": name,
            "type": "bar" if kind == "bar" else "line",
            "data": data,
        }
        if kind == "area":
            one["areaStyle"] = {"opacity": 0.8 if stacked else 0.25}
        if stacked:
            one["stack"] = "total"
        if kind != "bar" and len(data) > 100:
            one["showSymbol"] = False
        series.append(one)
    x_axis: dict[str, Any] = {"type": axis}
    if axis == "category":
        x_axis["data"] = categories
        x_axis["boundaryGap"] = kind == "bar"
    else:
        x_axis["scale"] = True
    y_axis: dict[str, Any] = {"type": "value"}
    if horizontal and kind == "bar":
        x_axis, y_axis = y_axis, {**x_axis, "inverse": True}
    return {"xAxis": x_axis, "yAxis": y_axis, "series": series, **legend(series)}


def pie(kind: str, rows: list, c: Columns) -> dict:
    """A pie or donut: a slice per name in X, its size the first column of values, summed where a
    name repeats."""
    value = first_number(rows, c.values[0] if c.values else "", {c.x}, "the slices")
    sums: dict[Any, float] = {}
    for n, r in enumerate(rows):
        v = as_number(_get(r, value))
        if v is not None and v > 0:
            name = label(_get(r, c.x)) if c.x else n + 1
            sums[name] = sums.get(name, 0) + v
    radius: Any = ["40%", "70%"] if kind == "donut" else "70%"
    data = [{"name": str(k), "value": v} for k, v in sums.items()]
    return {
        "legend": {"type": "scroll", "bottom": 0},
        "series": [
            {"name": value, "type": "pie", "radius": radius, "center": ["50%", "45%"], "data": data}
        ],
    }


def scatter(kind: str, rows: list, c: Columns) -> dict:
    """A scatter or bubble chart: a point per row at X and Y, a bubble's area its Size, a series
    per value of Group."""
    y = first_number(rows, c.y, {c.x, c.size, c.group}, "Y")
    x_cells = [_get(r, c.x) for r in rows] if c.x else list(range(1, len(rows) + 1))
    axis = axis_kind(x_cells)
    sizes = [as_number(_get(r, c.size)) for r in rows] if kind == "bubble" and c.size else []
    biggest = max((s for s in sizes if s is not None and s > 0), default=0)
    groups: dict[str, list] = {}
    for n, (r, x) in enumerate(zip(rows, x_cells, strict=True)):
        yv = as_number(_get(r, y))
        xv = as_number(x) if axis == "value" else label(x)
        if yv is None or xv is None or (axis == "time" and place(x, axis) is None):
            continue
        point: Any = [xv, yv]
        if sizes:
            s = max(sizes[n] or 0, 0)
            # The bubble's area, not its width, in proportion to Size, as the eye reads it.
            point = {
                "value": [xv, yv, s],
                "symbolSize": round(max(4, 40 * (s / biggest) ** 0.5), 1) if biggest else 4,
            }
        groups.setdefault(str(label(_get(r, c.group))) if c.group else y, []).append(point)
    series = [{"name": name, "type": "scatter", "data": data} for name, data in groups.items()]
    x_axis: dict[str, Any] = {"type": axis, "name": c.x, "nameLocation": "middle", "nameGap": 28}
    if axis == "category":
        x_axis["data"] = distinct(x_cells)
    else:
        x_axis["scale"] = True
    y_axis = {"type": "value", "scale": True, "name": y, "nameLocation": "middle", "nameGap": 40}
    return {"xAxis": x_axis, "yAxis": y_axis, "series": series, **legend(series)}


def histogram(rows: list, c: Columns, count: int) -> dict:
    """A histogram: the first column of values counted into bins, a bar each."""
    value = first_number(rows, c.values[0] if c.values else "", set(), "the histogram")
    numbers = [n for r in rows if (n := as_number(_get(r, value))) is not None]
    counted = bins([float(n) for n in numbers], count)
    return {
        "xAxis": {"type": "category", "data": [f"{figure(a)}–{figure(b)}" for a, b, _ in counted]},
        "yAxis": {"type": "value", "minInterval": 1},
        "series": [
            {
                "name": value,
                "type": "bar",
                "barCategoryGap": "4%",
                "data": [n for _, _, n in counted],
            }
        ],
    }


def heatmap(rows: list, c: Columns) -> dict:
    """A heatmap: a cell per X and Y, coloured by the first column of values, summed where a pair
    repeats."""
    if not c.x or not c.y:
        raise Invalid("A heatmap needs an X column and a Y column")
    value = first_number(rows, c.values[0] if c.values else "", {c.x, c.y}, "the cells")
    xs = distinct([_get(r, c.x) for r in rows])
    ys = distinct([_get(r, c.y) for r in rows])
    at_x = {x: i for i, x in enumerate(xs)}
    at_y = {y: i for i, y in enumerate(ys)}
    sums: dict[tuple[int, int], float] = {}
    for r in rows:
        v = as_number(_get(r, value))
        if v is not None:
            key = (at_x[label(_get(r, c.x))], at_y[label(_get(r, c.y))])
            sums[key] = sums.get(key, 0) + v
    low, high = (min(sums.values()), max(sums.values())) if sums else (0, 1)
    return {
        "xAxis": {"type": "category", "data": xs, "splitArea": {"show": True}},
        "yAxis": {"type": "category", "data": ys, "splitArea": {"show": True}},
        "visualMap": {
            "min": low,
            "max": high,
            "calculable": True,
            "orient": "horizontal",
            "left": "center",
            "bottom": 0,
        },
        "grid": {"bottom": 56},
        "series": [
            {"name": value, "type": "heatmap", "data": [[x, y, v] for (x, y), v in sums.items()]}
        ],
    }


def build(kind: str, rows: list, c: Columns, count: int, stacked: bool, horizontal: bool) -> dict:
    """The option for a chart of `kind` from `rows`."""
    if kind in ALONG:
        return along(kind, rows, c, stacked, horizontal)
    if kind in ("pie", "donut"):
        return pie(kind, rows, c)
    if kind in ("scatter", "bubble"):
        return scatter(kind, rows, c)
    if kind == "histogram":
        return histogram(rows, c, count)
    if kind == "heatmap":
        return heatmap(rows, c)
    if kind in ("treemap", "sunburst"):
        return tree(kind, rows, c)
    if kind == "hexbin":
        return hexbin(rows, c, count)
    if kind in ("pictogram", "waterfall"):
        return (pictogram if kind == "pictogram" else waterfall)(rows, c, horizontal)
    others = {
        "graph": network,
        "parallel": parallel,
        "radar": radar,
        "gauge": gauge,
        "bullet": bullet,
        "stream": stream,
        "gantt": gantt,
        "violin": violin,
        "wordcloud": word_cloud,
    }
    if kind in others:
        return others[kind](rows, c)
    raise Invalid("{kind} isn't a type of chart", kind=kind)
