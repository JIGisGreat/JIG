"""The arithmetic behind the Chart node (docs/graph/charts.md#the-chart-node): a column's cells
read as numbers or dates, which axis they need, long series thinned (largest triangle, three
buckets) and values counted into a histogram's bins."""

import math
from collections.abc import Sequence
from datetime import datetime
from typing import Any

from ...table_rows import as_number as _as_number

# Points a line keeps of a series; past this it's thinned before it reaches the window.
THIN_TO = 2000
# Most bins a histogram makes by itself, however spread its values.
MOST_BINS = 200
# Most a chart's Bins may ask for: more is a list too long to draw, and to make.
MOST_ASKED = 1000


def as_number(value: Any) -> int | float | None:
    """A cell as a number, as a table's are read, but none when it's infinite or not a number
    (`1e400`, `nan`): nothing can be drawn there, or counted."""
    n = _as_number(value)
    return n if n is None or math.isfinite(n) else None


def when(cell: Any) -> float | None:
    """A cell as a moment (seconds since 1970), when it's an ISO 8601 date or date and time."""
    if not isinstance(cell, str) or len(cell) < 8 or not cell[:4].isdigit():
        return None
    try:
        moment = datetime.fromisoformat(cell.strip())
    except ValueError:
        return None
    return moment.timestamp() if moment.tzinfo else moment.replace(tzinfo=None).timestamp()


def axis_kind(cells: list[Any]) -> str:
    """ECharts' axis for a column: `value` when every filled cell is a number, `time` when every
    one is a date, else `category`."""
    filled = [c for c in cells if c is not None and c != ""]
    if not filled:
        return "category"
    if all(as_number(c) is not None for c in filled):
        return "value"
    if all(when(c) is not None for c in filled):
        return "time"
    return "category"


def place(cell: Any, kind: str) -> float | None:
    """Where a cell sits along an axis of `kind`, as a number to sort and thin by."""
    return when(cell) if kind == "time" else as_number(cell)


def lttb(xs: Sequence[float], ys: Sequence[float | None], keep: int) -> list[int]:
    """The positions of the `keep` points that best keep a line's shape (Steinarsson's largest
    triangle, three buckets): the first and last, and from each bucket between, the point making
    the largest triangle with the one kept before it and the next bucket's mean. A gap (None)
    counts as 0."""
    n = len(xs)
    if keep >= n or keep < 3:
        return list(range(n))
    y = [v or 0.0 for v in ys]
    every = (n - 2) / (keep - 2)
    kept = [0]
    a = 0
    for i in range(keep - 2):
        start = int(i * every) + 1
        end = int((i + 1) * every) + 1
        after_end = min(int((i + 2) * every) + 1, n)
        span = range(end, after_end) if after_end > end else range(n - 1, n)
        mx = sum(xs[j] for j in span) / len(span)
        my = sum(y[j] for j in span) / len(span)
        best, area = start, -1.0
        for j in range(start, end):
            here = abs((xs[a] - mx) * (y[j] - y[a]) - (xs[a] - xs[j]) * (my - y[a]))
            if here > area:
                best, area = j, here
        kept.append(best)
        a = best
    kept.append(n - 1)
    return kept


def thinned(xs: Sequence[float], series: Sequence[Sequence[float | None]]) -> list[int] | None:
    """The positions to keep of points shared by several series along xs, so that together they
    keep at most THIN_TO: each series' own largest triangles, joined. None when none are thinned."""
    if len(xs) <= THIN_TO or not series:
        return None
    keep = max(3, THIN_TO // len(series))
    kept: set[int] = set()
    for ys in series:
        kept.update(lttb(xs, ys, keep))
    return sorted(kept)


def quantile(sorted_values: list[float], q: float) -> float:
    at = (len(sorted_values) - 1) * q
    lo = math.floor(at)
    hi = min(lo + 1, len(sorted_values) - 1)
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * (at - lo)


def _nice(step: float) -> float:
    """A step of 1, 2 or 5 times a power of ten, the nearest at or above `step`."""
    power = 10 ** math.floor(math.log10(step))
    for m in (1, 2, 5, 10):
        if step <= m * power * (1 + 1e-9):
            return m * power
    return 10 * power


def bins(values: list[float], count: int) -> list[tuple[float, float, int]]:
    """Values counted into bins, each (from, to, how many), the last including its end. With a
    count of 0 the bins are chosen as NumPy's `auto` does (the more of Sturges' rule and
    Freedman and Diaconis'), with round edges; otherwise there are `count`, of equal width."""
    if not values:
        return []
    lo, hi = min(values), max(values)
    if lo == hi:
        return [(lo, hi, len(values))]
    if count > 0:
        width = (hi - lo) / count
        start = lo
    else:
        ordered = sorted(values)
        sturges = math.ceil(math.log2(len(values))) + 1
        iqr = quantile(ordered, 0.75) - quantile(ordered, 0.25)
        fd = math.ceil((hi - lo) / (2 * iqr / len(values) ** (1 / 3))) if iqr > 0 else 0
        width = _nice((hi - lo) / min(max(sturges, fd), MOST_BINS))
        start = math.floor(lo / width) * width
        count = max(1, math.ceil((hi - start) / width - 1e-9))
        if start + count * width <= hi:
            count += 1
    counts = [0] * count
    for v in values:
        counts[max(0, min(int((v - start) / width), count - 1))] += 1
    return [(start + i * width, start + (i + 1) * width, n) for i, n in enumerate(counts)]


def figure(n: float) -> str:
    """A bin's edge in a few figures: 0.1, not 0.30000000000000004."""
    return f"{round(n, 10):.6g}"
