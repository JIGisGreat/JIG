"""The columns a chart is drawn from (docs/graph/charts.md#the-chart-node): those the Chart node
names, which a table's rows have, which of them hold numbers, and the helpers each type's
builder shares."""

import math
from dataclasses import dataclass, field
from typing import Any

from ...operations.errors import Invalid
from .chart_math import as_number
from .tables import _get


@dataclass
class Columns:
    """The columns a chart is drawn from, as the node names them; empty when not given."""

    x: str = ""
    values: list[str] = field(default_factory=list)
    y: str = ""
    size: str = ""
    group: str = ""
    levels: list[str] = field(default_factory=list)
    source: str = ""
    target: str = ""
    start: str = ""
    end: str = ""


def columns_of(rows: list) -> list[str]:
    """Every column the rows have, in the order they first appear: an object's keys, or a list's
    positions counted from 0."""
    seen: dict[str, None] = {}
    for row in rows:
        if isinstance(row, dict):
            seen.update(dict.fromkeys(str(k) for k in row))
        elif isinstance(row, list):
            seen.update(dict.fromkeys(str(i) for i in range(len(row))))
    return list(seen)


def number_columns(rows: list, leave: set[str]) -> list[str]:
    """The columns of numbers (some cells numbers, the rest empty), but those in `leave`."""
    found = []
    for column in columns_of(rows):
        if column in leave:
            continue
        cells = [_get(r, column) for r in rows]
        filled = [c for c in cells if c is not None and c != ""]
        if filled and all(as_number(c) is not None for c in filled):
            found.append(column)
    return found


def label(cell: Any) -> Any:
    """A cell as a name on a chart: nothing is empty text."""
    return "" if cell is None else cell


def distinct(cells: list[Any]) -> list[Any]:
    """The cells' names, each once, in the order they first appear."""
    return list(dict.fromkeys(label(c) for c in cells))


def first_number(rows: list, given: str, leave: set[str], what: str) -> str:
    """The column given, or the first of numbers not in `leave`."""
    if given:
        return given
    found = number_columns(rows, leave)
    if not found:
        raise Invalid("No column of numbers to use for {what}", what=what)
    return found[0]


def weight_column(rows: list, c: Columns, leave: set[str]) -> str:
    """The first column of Values, or the first of numbers not in `leave`; empty when there's
    none, and each row then counts 1."""
    if c.values:
        return c.values[0]
    found = number_columns(rows, leave)
    return found[0] if found else ""


def weight(row: Any, column: str) -> float | None:
    """A row's weight in `column`, or 1 with no column (counting rows)."""
    return as_number(_get(row, column)) if column else 1


def legend(series: list) -> dict:
    """A legend along the top when there's more than one series."""
    return {"legend": {"type": "scroll", "top": 0}} if len(series) > 1 else {}


def nice_ceiling(n: float) -> float:
    """The least of 1, 2 or 5 times a power of ten at or above n (0 for 0), for an axis' end."""
    if n <= 0:
        return -nice_ceiling(-n) if n < 0 else 0
    power = 10 ** math.floor(math.log10(n))
    for m in (1, 2, 5, 10):
        if n <= m * power * (1 + 1e-9):
            return m * power
    return 10 * power
