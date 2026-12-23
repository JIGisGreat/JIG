"""Charts of how values spread (docs/graph/charts.md#the-chart-node): violins, a density's shape
drawn by the window's own `violin` series, points counted into hexagons by its `hexbin` series
(`chart-series.ts`), and a word cloud. A dimension left null is named in the window's language."""

import math
from typing import Any

from ...operations.errors import Invalid
from .chart_columns import (
    Columns,
    columns_of,
    distinct,
    first_number,
    label,
    legend,
    number_columns,
    weight,
    weight_column,
)
from .chart_math import as_number, quantile
from .tables import _get

# Points along a violin's outline, and the bins its values are counted into to estimate it.
OUTLINE = 40
DENSITY_BINS = 200
# Hexagons across a hexbin chart when Bins is 0.
HEXES = 20
# Most words a word cloud lays out: more take long and are too small to read.
MOST_WORDS = 200


def _shape(values: list[float]) -> list[list[float]]:
    """A density's outline from the least value to the greatest, each [value, density]: a
    Gaussian kernel whose width is Silverman's rule of thumb, over the values counted into bins
    so a long column takes no longer than a short one. A single value has no width."""
    low, high = values[0], values[-1]
    if low == high:
        return [[low, 0.0]]
    n = len(values)
    mean = sum(values) / n
    sd = math.sqrt(sum((v - mean) ** 2 for v in values) / max(n - 1, 1))
    iqr = quantile(values, 0.75) - quantile(values, 0.25)
    spread = min(sd, iqr / 1.34) if iqr > 0 else sd
    h = 0.9 * spread * n**-0.2 or (high - low) / 20
    step = (high - low) / DENSITY_BINS
    counts = [0] * DENSITY_BINS
    for v in values:
        counts[min(int((v - low) / step), DENSITY_BINS - 1)] += 1
    centres = [(low + (i + 0.5) * step, k) for i, k in enumerate(counts) if k]
    out = []
    for j in range(OUTLINE):
        y = low + (high - low) * j / (OUTLINE - 1)
        d = sum(k * math.exp(-0.5 * ((y - m) / h) ** 2) for m, k in centres) / (n * h)
        out.append([y, d])
    return out


def violin(rows: list, c: Columns) -> dict:
    """Violins: the first column of Values' spread for each name in X (one violin with no X),
    a series per value of Group side by side, each with its quartiles and median."""
    column = first_number(rows, c.values[0] if c.values else "", {c.x, c.group}, "the violins")
    names = distinct([_get(r, c.x) for r in rows]) if c.x else [""]
    groups = distinct([_get(r, c.group) for r in rows]) if c.group else [column]
    found: dict[tuple[Any, Any], list[float]] = {}
    for r in rows:
        v = as_number(_get(r, column))
        if v is not None:
            key = (
                label(_get(r, c.x)) if c.x else "",
                label(_get(r, c.group)) if c.group else column,
            )
            found.setdefault(key, []).append(float(v))
    shapes = {key: _shape(sorted(vs)) for key, vs in found.items()}
    widest = max((d for s in shapes.values() for _, d in s), default=1) or 1
    series = []
    for slot, g in enumerate(groups):
        data, outlines = [], []
        for i, name in enumerate(names):
            vs = sorted(found.get((name, g), []))
            if not vs:
                continue
            q = [quantile(vs, p) for p in (0.25, 0.5, 0.75)]
            data.append([i, vs[0], *q, vs[-1]])
            outlines.append([[y, round(d / widest, 4)] for y, d in shapes[(name, g)]])
        series.append(
            {
                "name": str(g),
                "type": "custom",
                "renderItem": "violin",
                "itemPayload": {"outlines": outlines, "slot": slot, "slots": len(groups)},
                "dimensions": [c.x or "x", None, None, None, None, None],
                "encode": {"x": 0, "y": [1, 2, 3, 4, 5], "tooltip": [1, 2, 3, 4, 5]},
                "data": data,
            }
        )
    return {
        "xAxis": {"type": "category", "data": names},
        "yAxis": {"type": "value", "scale": True},
        "tooltip": {"trigger": "item"},
        "series": series,
        **legend(series),
    }


def _hex(u: float, v: float, dx: float, dy: float) -> tuple[float, float]:
    """The centre of the hexagon (pointed at the top) a point is in, as d3-hexbin finds it."""
    py = v / dy
    pj = round(py)
    px = u / dx - (pj & 1) / 2
    pi = round(px)
    py1 = py - pj
    if abs(py1) * 3 > 1:
        px1 = px - pi
        pi2 = pi + (-1 if px < pi else 1) / 2
        pj2 = pj + (-1 if py < pj else 1)
        px2, py2 = px - pi2, py - pj2
        if px1 * px1 + py1 * py1 > px2 * px2 + py2 * py2:
            pi, pj = pi2 + (1 if pj & 1 else -1) / 2, pj2
    return (pi + (pj & 1) / 2) * dx, pj * dy


def hexbin(rows: list, c: Columns, count: int) -> dict:
    """A hexbin chart: the points at X and Y counted into hexagons, Bins of them across (0 for
    20), each coloured by how many on the sequential ramp."""
    x = c.x or first_number(rows, "", {c.y}, "X")
    y = first_number(rows, c.y, {x}, "Y")
    points = [
        (float(a), float(b))
        for r in rows
        if (a := as_number(_get(r, x))) is not None and (b := as_number(_get(r, y))) is not None
    ]
    if not points:
        raise Invalid("No points with numbers in {x} and {y}", x=x, y=y)
    x0, x1 = min(p[0] for p in points), max(p[0] for p in points)
    y0, y1 = min(p[1] for p in points), max(p[1] for p in points)
    sx, sy = (x1 - x0) or 1, (y1 - y0) or 1
    # In a unit square, hexagons of radius r, `across` of them side by side.
    r = 1 / ((count or HEXES) * math.sqrt(3))
    dx, dy = r * math.sqrt(3), r * 1.5
    counts: dict[tuple[float, float], int] = {}
    for a, b in points:
        key = _hex((a - x0) / sx, (b - y0) / sy, dx, dy)
        counts[key] = counts.get(key, 0) + 1
    data = [[x0 + u * sx, y0 + v * sy, n] for (u, v), n in counts.items()]
    most = max(counts.values())
    return {
        "xAxis": {
            "type": "value",
            "scale": True,
            "name": x,
            "nameLocation": "middle",
            "nameGap": 28,
        },
        "yAxis": {
            "type": "value",
            "scale": True,
            "name": y,
            "nameLocation": "middle",
            "nameGap": 40,
        },
        "visualMap": {
            "min": 1,
            "max": max(most, 2),
            "dimension": 2,
            "calculable": True,
            "orient": "horizontal",
            "left": "center",
            "bottom": 0,
        },
        "grid": {"bottom": 56},
        "tooltip": {"trigger": "item"},
        "series": [
            {
                "name": f"{x}, {y}",
                "type": "custom",
                "renderItem": "hexbin",
                "clip": True,
                "itemPayload": {"rx": r * sx, "ry": r * sy},
                "dimensions": [x, y, None],
                "encode": {"x": 0, "y": 1, "tooltip": [2]},
                "data": data,
            }
        ],
    }


def word_cloud(rows: list, c: Columns) -> dict:
    """A word cloud: a word per name in X (or the first column that isn't numbers), as big as
    its rows' first column of Values summed, or how many rows have it."""
    numbers = number_columns(rows, set())
    words = c.x or next((k for k in columns_of(rows) if k not in numbers), "")
    if not words:
        raise Invalid("No column of words to use")
    column = weight_column(rows, c, {words})
    sums: dict[str, float] = {}
    for r in rows:
        word, w = _get(r, words), weight(r, column)
        if word is None or word == "" or w is None or w <= 0:
            continue
        sums[str(word)] = sums.get(str(word), 0) + w
    kept = sorted(sums.items(), key=lambda kv: -kv[1])[:MOST_WORDS]
    return {
        "series": [
            {
                "name": column or words,
                "type": "wordCloud",
                "shape": "circle",
                "width": "96%",
                "height": "92%",
                "sizeRange": [11, 48],
                "rotationRange": [0, 0],
                "gridSize": 6,
                "shrinkToFit": True,
                "emphasis": {"focus": "self"},
                "data": [{"name": k, "value": v} for k, v in kept],
            }
        ]
    }
