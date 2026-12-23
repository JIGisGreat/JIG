"""Charts that measure (docs/graph/charts.md#the-chart-node): a radar and parallel axes for rows
of several numbers, a gauge for one, bullets against targets, and a pictogram's bars of shapes."""

from typing import Any

from ...operations.errors import Invalid
from .chart_columns import (
    Columns,
    distinct,
    first_number,
    label,
    legend,
    nice_ceiling,
    number_columns,
)
from .chart_math import as_number, axis_kind, place
from .tables import _get

# A bullet's bands, grey whatever the theme: each over the last, so the nearest 0 is darkest.
BAND = "rgba(128,128,128,0.16)"


def _names(rows: list, c: Columns) -> list[Any]:
    """Each row's name from X, or its number counted from 1."""
    return [label(_get(r, c.x)) if c.x else n + 1 for n, r in enumerate(rows)]


def _values_or_numbers(rows: list, c: Columns, leave: set[str], what: str) -> list[str]:
    found = c.values or number_columns(rows, leave)
    if not found:
        raise Invalid("No column of numbers to use for {what}", what=what)
    return found


def radar(rows: list, c: Columns) -> dict:
    """A radar: an axis per column of Values, a shape per row named by X, each axis from 0 (or
    its least) to a round number at or above its biggest."""
    axes = _values_or_numbers(rows, c, {c.x}, "the radar")
    if len(axes) < 3:
        raise Invalid("A radar needs three columns of values or more")
    indicator = []
    for column in axes:
        numbers = [n for r in rows if (n := as_number(_get(r, column))) is not None]
        low = min(numbers, default=0)
        one: dict[str, Any] = {"name": column, "max": nice_ceiling(max(numbers, default=1)) or 1}
        if low < 0:
            one["min"] = nice_ceiling(low)
        indicator.append(one)
    data = [
        {"name": str(n), "value": [as_number(_get(r, a)) for a in axes]}
        for n, r in zip(_names(rows, c), rows, strict=True)
    ]
    option: dict[str, Any] = {
        "radar": {"indicator": indicator, "radius": "68%", "center": ["50%", "54%"]},
        "series": [{"name": c.x or axes[0], "type": "radar", "data": data}],
    }
    if 1 < len(data) <= 20:
        option["legend"] = {"type": "scroll", "top": 0}
    return option


def parallel(rows: list, c: Columns) -> dict:
    """Parallel axes: an axis per column of Values (numbers, dates or names), a line per row,
    a series per value of Group."""
    axes = c.values or number_columns(rows, {c.group})
    if not axes:
        raise Invalid("No columns to use for the axes")
    kinds = [axis_kind([_get(r, a) for r in rows]) for a in axes]
    parallel_axis = []
    for i, (column, kind) in enumerate(zip(axes, kinds, strict=True)):
        one: dict[str, Any] = {"dim": i, "name": column, "type": kind}
        if kind == "category":
            one["data"] = distinct([_get(r, column) for r in rows])
        else:
            one["scale"] = True
        parallel_axis.append(one)

    def cell(row: Any, column: str, kind: str) -> Any:
        v = _get(row, column)
        if kind == "value":
            return as_number(v)
        if kind == "time":
            return v if place(v, kind) is not None else None
        return label(v)

    groups: dict[str, list] = {}
    for r in rows:
        name = str(label(_get(r, c.group))) if c.group else axes[0]
        groups.setdefault(name, []).append(
            [cell(r, a, k) for a, k in zip(axes, kinds, strict=True)]
        )
    faint = len(rows) > 50
    series = [
        {
            "name": name,
            "type": "parallel",
            "lineStyle": {"width": 1, "opacity": 0.45 if faint else 0.8},
            "data": data,
        }
        for name, data in groups.items()
    ]
    top = 36 if len(series) > 1 else 28
    return {
        "parallel": {"left": 24, "right": 48, "top": top, "bottom": 24},
        "parallelAxis": parallel_axis,
        "series": series,
        **legend(series),
    }


def gauge(rows: list, c: Columns) -> dict:
    """A gauge: the last row's first column of Values, from 0 to 100, or to a round number at
    or above it."""
    column = first_number(rows, c.values[0] if c.values else "", {c.x}, "the gauge")
    last = next((r for r in reversed(rows) if as_number(_get(r, column)) is not None), None)
    value = as_number(_get(last, column)) if last is not None else None
    if value is None:
        raise Invalid("No number in {column} to show", column=column)
    name = str(label(_get(last, c.x))) if c.x else column
    one: dict[str, Any] = {
        "name": column,
        "type": "gauge",
        "min": min(0, nice_ceiling(value)),
        "max": max(100, nice_ceiling(value)),
        "progress": {"show": True, "width": 10},
        "axisLine": {"lineStyle": {"width": 10}},
        "pointer": {"show": False},
        "radius": "88%",
        "center": ["50%", "58%"],
        "title": {"offsetCenter": [0, "72%"]},
        "detail": {"offsetCenter": [0, "30%"], "fontSize": 24},
        "data": [{"value": value, "name": name}],
    }
    return {"series": [one]}


def bullet(rows: list, c: Columns) -> dict:
    """Bullets, a row each down the side: a bar of the first column of Values, a mark at its
    Target, and the rest of Values drawn behind as grey bands."""
    columns = _values_or_numbers(rows, c, {c.x, c.target}, "the bullets")
    measure, bands = columns[0], columns[1:]
    names = _names(rows, c)
    series: list[dict] = [
        {
            "name": measure,
            "type": "bar",
            "barWidth": "36%",
            "barGap": "-100%",
            "data": [as_number(_get(r, measure)) for r in rows],
        }
    ]
    if c.target:
        series.append(
            {
                "name": c.target,
                "type": "scatter",
                "symbol": "rect",
                "symbolSize": [3, 22],
                "z": 3,
                "data": [
                    [t, i]
                    for i, r in enumerate(rows)
                    if (t := as_number(_get(r, c.target))) is not None
                ],
            }
        )
    for band in bands:
        series.append(
            {
                "name": band,
                "type": "bar",
                "barWidth": "72%",
                "barGap": "-100%",
                "z": 1,
                "itemStyle": {"color": BAND, "borderRadius": 0},
                "data": [as_number(_get(r, band)) for r in rows],
            }
        )
    return {
        "xAxis": {"type": "value"},
        "yAxis": {"type": "category", "data": names, "inverse": True},
        "series": series,
        **legend(series),
    }


def pictogram(rows: list, c: Columns, horizontal: bool) -> dict:
    """A pictogram: a bar of repeated shapes per row along X, a series per column of Values."""
    columns = _values_or_numbers(rows, c, {c.x}, "the pictogram")
    names = _names(rows, c)
    series = [
        {
            "name": column,
            "type": "pictorialBar",
            "symbol": "roundRect",
            "symbolRepeat": True,
            "symbolSize": [6, "60%"] if horizontal else ["60%", 6],
            "symbolMargin": 2,
            "barGap": "20%" if len(columns) > 1 else "-100%",
            "data": [as_number(_get(r, column)) for r in rows],
        }
        for column in columns
    ]
    x_axis: dict[str, Any] = {"type": "category", "data": names}
    y_axis: dict[str, Any] = {"type": "value"}
    if horizontal:
        x_axis, y_axis = y_axis, {**x_axis, "inverse": True}
    return {"xAxis": x_axis, "yAxis": y_axis, "series": series, **legend(series)}
