"""Table nodes (docs/nodes/data.md#csv): a table's column, its rows filtered and its rows
sorted, for a list of objects from anywhere, as Parse CSV gives one."""

from typing import Any

from ...node import Input, Node, Output, node
from .csv_text import ROWS, _cell, _number, _rows
from .json_values import _step

COLUMN = "A column's name, or a position counted from 0 for rows that are lists"

FILTERS = [
    ("equal", "Equal"),
    ("not_equal", "Not Equal"),
    ("less", "Less Than"),
    ("less_equal", "Less Than or Equal"),
    ("greater", "Greater Than"),
    ("greater_equal", "Greater Than or Equal"),
    ("contains", "Contains"),
    ("starts_with", "Starts With"),
    ("ends_with", "Ends With"),
    ("empty", "Is Empty"),
    ("not_empty", "Is Not Empty"),
]
WITH_VALUE = [k for k, _ in FILTERS if k not in ("empty", "not_empty")]
ORDERED = ("less", "less_equal", "greater", "greater_equal")


def _get(row: Any, column: str) -> Any:
    """A row's cell in a column, or None when it has none."""
    return _step(row, column)[1]


def _empty(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _as_number(value: Any) -> int | float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return value
    return _number(value.strip()) if isinstance(value, str) else None


def keep(cell: Any, operation: str, value: str, ignore_case: bool) -> bool:
    """Whether a cell passes a filter: compared as numbers when both are, else as text. An empty
    cell is neither less nor greater than anything, as a spreadsheet's filters have it."""
    if operation == "empty":
        return _empty(cell)
    if operation == "not_empty":
        return not _empty(cell)
    if operation in ORDERED and _empty(cell):
        return False
    a: Any = _as_number(cell)
    b: Any = _number(value.strip())
    if a is None or b is None or operation in ("contains", "starts_with", "ends_with"):
        a = _cell(cell)
        b = value
        if ignore_case:
            a, b = a.casefold(), b.casefold()
    match operation:
        case "equal":
            return a == b
        case "not_equal":
            return a != b
        case "less":
            return a < b
        case "less_equal":
            return a <= b
        case "greater":
            return a > b
        case "greater_equal":
            return a >= b
        case "contains":
            return b in a
        case "starts_with":
            return a.startswith(b)
        case _:
            return a.endswith(b)


def sort_rows(rows: list, column: str, descending: bool) -> list:
    """Rows sorted by a column: numbers first, by value, then text, empty cells last either way."""
    filled = [row for row in rows if not _empty(_get(row, column))]
    empty = [row for row in rows if _empty(_get(row, column))]

    def key(row: Any) -> tuple[int, Any]:
        cell = _get(row, column)
        n = _as_number(cell)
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
