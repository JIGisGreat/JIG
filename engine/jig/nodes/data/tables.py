"""Table nodes (docs/nodes/data.md#csv): a table's column, its rows filtered and its rows
sorted, for a list of objects from anywhere, as Parse CSV gives one."""

from typing import Any

from ...node import Input, Node, Output, node
from ...table_rows import FILTERS, as_number, keep
from ...table_rows import cell_text as _cell
from ...table_rows import is_empty as _empty
from .csv_text import ROWS, _rows
from .json_values import _step

COLUMN = "A column's name, or a position counted from 0 for rows that are lists"

WITH_VALUE = [k for k, _ in FILTERS if k not in ("empty", "not_empty")]


def _get(row: Any, column: str) -> Any:
    """A row's cell in a column, or None when it has none."""
    return _step(row, column)[1]


def sort_rows(rows: list, column: str, descending: bool) -> list:
    """Rows sorted by a column: numbers first, by value, then text, empty cells last either way."""
    filled = [row for row in rows if not _empty(_get(row, column))]
    empty = [row for row in rows if _empty(_get(row, column))]

    def key(row: Any) -> tuple[int, Any]:
        cell = _get(row, column)
        n = as_number(cell)
        return (0, n) if n is not None else (1, _cell(cell).casefold())

    filled.sort(key=key, reverse=descending)
    if descending:
        # Numbers first either way, as empty cells are last either way.
        filled = [r for r in filled if key(r)[0] == 0] + [r for r in filled if key(r)[0] == 1]
    return filled + empty


@node("data.get_column", label="Get Column", category="CSV")
class GetColumn(Node):
    """A column's cells, a list in the rows' order. A row without the column gives nothing."""

    rows = Input("json", default=[], hide_value=True, description=ROWS)
    column = Input(str, description=COLUMN)
    values = Output("json", description="The column's cells, one per row")

    def run(self, rows: Any, column: str) -> dict:
        return {"values": [_get(row, column) for row in _rows(rows)]}


@node("data.filter_rows", label="Filter Rows", category="CSV")
class FilterRows(Node):
    """The rows whose cell in a column passes a test, in order. The cell and Value are compared
    as numbers when both are, else as text."""

    rows = Input("json", default=[], hide_value=True, description=ROWS)
    column = Input(str, description=COLUMN)
    operation = Input("enum", options=FILTERS, description="The test the cell must pass")
    value = Input(
        str,
        description="What the cell is compared with",
        usage_by_menu=("operation", WITH_VALUE),
    )
    ignore_case = Input(
        bool,
        description="Compare text without regard to upper and lower case",
        usage_by_menu=("operation", WITH_VALUE),
    )
    result = Output("json", id="rows", name="Rows", description="The rows that pass")
    rejected = Output("json", description="The rows that don't")

    def run(self, rows: Any, column: str, operation: str, value: str, ignore_case: bool) -> dict:
        kept: list = []
        rejected: list = []
        for row in _rows(rows):
            passes = keep(_get(row, column), operation, value, ignore_case)
            (kept if passes else rejected).append(row)
        return {"rows": kept, "rejected": rejected}


@node("data.sort_rows", label="Sort Rows", category="CSV")
class SortRows(Node):
    """Rows sorted by a column: numbers by value, then text in alphabetical order, ignoring case,
    with empty cells last. Rows with equal cells keep their order."""

    rows = Input("json", default=[], hide_value=True, description=ROWS)
    column = Input(str, description=COLUMN)
    descending = Input(bool, description="Largest first, and text from Z to A")
    result = Output("json", id="rows", name="Rows")

    def run(self, rows: Any, column: str, descending: bool) -> dict:
        return {"rows": sort_rows(_rows(rows), column, descending)}
