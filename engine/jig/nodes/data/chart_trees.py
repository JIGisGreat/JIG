"""Charts of parts and links (docs/graph/charts.md#the-chart-node): a treemap or sunburst of a
table's rows nested by their levels' columns, and a network graph of rows that each link two
names."""

import math
from typing import Any

from ...operations.errors import Invalid
from .chart_columns import Columns, columns_of, label, number_columns, weight, weight_column
from .tables import _get

# Past this many names a network graph is laid in a circle: a force layout of more settles slowly.
MOST_FORCED = 400
# Up to this many names, each is labelled.
MOST_LABELLED = 40


def _tree(rows: list, levels: list[str], column: str) -> list[dict]:
    """The rows nested by their levels' names, each with its total; a row whose level is empty
    stops there, its weight its parent's own."""
    root: dict[str, Any] = {"children": {}}
    for row in rows:
        w = weight(row, column)
        if w is None or w <= 0:
            continue
        at = root
        for level in levels:
            cell = _get(row, level)
            if cell is None or cell == "":
                break
            name = str(label(cell))
            at = at["children"].setdefault(name, {"value": 0, "children": {}})
            at["value"] += w
    # Out of the dicts into ECharts' lists, without recursion: a stack of (dict, list it fills).
    out: list[dict] = []
    stack: list[tuple[dict, list]] = [(root, out)]
    while stack:
        node, into = stack.pop()
        for name, child in node["children"].items():
            item: dict[str, Any] = {"name": name, "value": child["value"]}
            if child["children"]:
                item["children"] = []
                stack.append((child, item["children"]))
            into.append(item)
    return out


def tree(kind: str, rows: list, c: Columns) -> dict:
    """A treemap or sunburst: a rectangle or ring per name in each level's column, nested
    outermost first, each the size of its rows' first column of Values, or how many rows."""
    numbers = number_columns(rows, set())
    levels = c.levels or [k for k in columns_of(rows) if k not in numbers]
    if not levels:
        raise Invalid("No columns to use for the levels")
    column = weight_column(rows, c, set(levels))
    data = _tree(rows, levels, column)
    if kind == "sunburst":
        series: dict[str, Any] = {
            "type": "sunburst",
            "radius": ["12%", "92%"],
            "emphasis": {"focus": "ancestor"},
            "label": {"minAngle": 6},
        }
    else:
        series = {
            "type": "treemap",
            "roam": False,
            "breadcrumb": {"show": False},
            "width": "100%",
            "height": "100%",
            "top": 0,
            "left": 0,
            "upperLabel": {"show": len(levels) > 1},
        }
    return {"series": [{"name": column or levels[-1], **series, "data": data}]}


def network(rows: list, c: Columns) -> dict:
    """A network graph: a node per name in Source or Target, a link per row between them, as wide
    as the first column of Values; each node as big as the links it has."""
    if not c.source or not c.target:
        raise Invalid("A network graph needs a Source column and a Target column")
    column = weight_column(rows, c, {c.source, c.target, c.group})
    links: dict[tuple[str, str], float] = {}
    sizes: dict[str, float] = {}
    for row in rows:
        a, b = _get(row, c.source), _get(row, c.target)
        if a is None or a == "":
            continue
        a = str(a)
        sizes.setdefault(a, 0)
        if b is None or b == "":
            continue
        b = str(b)
        w = weight(row, column)
        w = 1 if w is None else abs(w)
        links[(a, b)] = links.get((a, b), 0) + w
        sizes[a] += w
        sizes[b] = sizes.get(b, 0) + w
    biggest = max(sizes.values(), default=0) or 1
    widest = max(links.values(), default=0) or 1
    many = len(sizes) > MOST_FORCED
    series: dict[str, Any] = {
        "name": column or c.target,
        "type": "graph",
        "layout": "circular" if many else "force",
        "roam": True,
        "draggable": not many,
        "label": {"show": len(sizes) <= MOST_LABELLED, "position": "right"},
        "emphasis": {"focus": "adjacency"},
        "lineStyle": {"opacity": 0.6},
        "data": [
            {"name": n, "value": s, "symbolSize": round(6 + 22 * math.sqrt(s / biggest), 1)}
            for n, s in sizes.items()
        ],
        "links": [
            {
                "source": a,
                "target": b,
                "value": w,
                "lineStyle": {"width": round(1 + 3 * w / widest, 1)},
            }
            for (a, b), w in links.items()
        ],
    }
    if not many:
        series["force"] = {"repulsion": 140, "edgeLength": [30, 90], "gravity": 0.08}
    return {"series": [series]}
