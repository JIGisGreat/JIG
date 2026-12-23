"""Charts of spans and flows (docs/graph/charts.md#the-chart-node): a streamgraph, a waterfall
of changes on a running total, and a Gantt chart of rows from a start to an end. The waterfall
and Gantt bars are the window's own `span` series, a bar from one value to another
(`chart-series.ts`)."""

from typing import Any

from ...operations.errors import Invalid
from .chart_columns import Columns, distinct, first_number, label, legend, number_columns
from .chart_math import as_number, axis_kind, place, thinned
from .tables import _get


def stream(rows: list, c: Columns) -> dict:
    """A streamgraph: a series per column of Values or per value of Group, stacked around a
    centre line along X."""
    values = c.values or number_columns(rows, {c.x, c.group})
    if not values:
        raise Invalid("No column of numbers to use for {what}", what="the streamgraph")
    x_cells = [_get(r, c.x) for r in rows] if c.x else list(range(1, len(rows) + 1))
    axis = axis_kind(x_cells)
    # Each series' value at each place along X, summed where X repeats.
    sums: dict[str, dict[Any, float]] = {}
    for r, x in zip(rows, x_cells, strict=True):
        if axis != "category" and place(x, axis) is None:
            continue
        pairs = [(str(label(_get(r, c.group))), values[0])] if c.group else [(v, v) for v in values]
        for name, column in pairs:
            v = as_number(_get(r, column))
            if v is not None:
                at = sums.setdefault(name, {})
                at[label(x)] = at.get(label(x), 0) + v
    xs = distinct(x_cells)
    if axis != "category":
        placed = sorted(
            ((p, x) for x in xs if (p := place(x, axis)) is not None), key=lambda t: t[0]
        )
        xs = [x for _, x in placed]
        keep = thinned([p for p, _ in placed], [[s.get(x) for x in xs] for s in sums.values()])
        if keep:
            xs = [xs[i] for i in keep]
    data = [[x, s.get(x, 0), name] for name, s in sums.items() for x in xs]
    single: dict[str, Any] = {"type": axis, "top": 36 if len(sums) > 1 else 12, "bottom": 28}
    single.update({"left": 16, "right": 24})
    if axis == "category":
        single["data"] = xs
    # The legend names the streams; labels at the start would crowd the axis.
    series = [
        {"name": c.group or values[0], "type": "themeRiver", "label": {"show": False}, "data": data}
    ]
    return {
        "singleAxis": single,
        "tooltip": {"trigger": "axis", "axisPointer": {"type": "line"}},
        "series": series,
        **legend(list(sums)),
    }


def waterfall(rows: list, c: Columns, horizontal: bool) -> dict:
    """A waterfall: each row's change, the first column of Values, as a bar from the running
    total before it to the one after, rises and falls each a series."""
    column = first_number(rows, c.values[0] if c.values else "", {c.x}, "the waterfall")
    names = [label(_get(r, c.x)) if c.x else n + 1 for n, r in enumerate(rows)]
    rises: list[list] = []
    falls: list[list] = []
    total = 0.0
    for i, r in enumerate(rows):
        v = as_number(_get(r, column))
        if v is None:
            continue
        (rises if v >= 0 else falls).append([i, total, total + v, v])
        total += v
    encode = {"x": [1, 2], "y": 0} if horizontal else {"x": 0, "y": [1, 2]}
    # Named apart, as ECharts colours a series by its name.
    series = [
        {
            "name": f"{column} {sign}",
            "type": "custom",
            "renderItem": "span",
            "itemPayload": {"across": horizontal},
            "dimensions": [c.x or "x", "from", "to", column],
            "encode": {**encode, "tooltip": [3], "itemName": 0},
            "data": data,
        }
        for sign, data in (("+", rises), ("\u2212", falls))
    ]
    x_axis: dict[str, Any] = {"type": "category", "data": names}
    y_axis: dict[str, Any] = {"type": "value"}
    if horizontal:
        x_axis, y_axis = y_axis, {**x_axis, "inverse": True}
    return {"xAxis": x_axis, "yAxis": y_axis, "tooltip": {"trigger": "item"}, "series": series}


def gantt(rows: list, c: Columns) -> dict:
    """A Gantt chart: a bar per row from its Start to its End (dates or numbers), a row of the
    chart per name in X, a series per value of Group."""
    if not c.start or not c.end:
        raise Invalid("A Gantt chart needs a Start column and an End column")
    cells = [_get(r, k) for r in rows for k in (c.start, c.end)]
    axis = axis_kind(cells)
    if axis == "category":
        axis = "time"
    names = [label(_get(r, c.x)) if c.x else n + 1 for n, r in enumerate(rows)]
    tasks = distinct(names)
    at = {name: i for i, name in enumerate(tasks)}
    groups: dict[str, list] = {}
    for r, name in zip(rows, names, strict=True):
        a, b = _get(r, c.start), _get(r, c.end)
        if place(a, axis) is None or place(b, axis) is None:
            continue
        if axis == "value":
            a, b = as_number(a), as_number(b)
        group = str(label(_get(r, c.group))) if c.group else (c.x or c.start)
        groups.setdefault(group, []).append({"name": str(name), "value": [at[name], a, b]})
    kind = "time" if axis == "time" else "float"
    series = [
        {
            "name": group,
            "type": "custom",
            "renderItem": "span",
            "itemPayload": {"across": True},
            "dimensions": [
                {"name": c.x or "x", "type": "int"},
                {"name": c.start, "type": kind},
                {"name": c.end, "type": kind},
            ],
            "encode": {"x": [1, 2], "y": 0, "tooltip": [1, 2]},
            "data": data,
        }
        for group, data in groups.items()
    ]
    return {
        "xAxis": {"type": axis, "scale": True},
        "yAxis": {"type": "category", "data": tasks, "inverse": True},
        "tooltip": {"trigger": "item"},
        "series": series,
        **legend(series),
    }
