"""Tables as CSV's nodes have them (docs/nodes/data.md#csv): the delimiter a CSV's text uses,
its cells read as numbers where a column is one, a cell written as text, and a cell tested as
Filter Rows tests it. Parse CSV, CSV to String and Filter Rows use these, and so do the
Spreadsheet's AutoFilter and Import CSV (docs/editors/spreadsheet.md#sorting-and-filtering), so a
sheet's cells are read and compared as a table's are."""

from __future__ import annotations

import csv
import json
import re
from typing import Any

DELIMITERS = ",\t;|"

# A number as a CSV writes one. Integers with a leading zero (01234, a postcode or an id) are text.
_INT = re.compile(r"[-+]?(0|[1-9]\d*)")
_FLOAT = re.compile(r"[-+]?(0|[1-9]\d*)?(\.\d+)?([eE][-+]?\d+)?")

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
ORDERED = ("less", "less_equal", "greater", "greater_equal")


def delimiter(given: str, text: str) -> str:
    """Delimiter as the csv module takes it: \\t is a tab, and empty is the one of , tab ; | that
    the text's first lines use."""
    if given == "\\t":
        return "\t"
    if given:
        if len(given) != 1:
            from .operations.errors import Invalid  # not at the top: operations imports this

            raise Invalid(
                "Delimiter is {delimiter}: it must be one character", delimiter=repr(given)
            )
        return given
    try:
        return csv.Sniffer().sniff(text[:8192], delimiters=DELIMITERS).delimiter
    except csv.Error:
        return ","


def number(cell: str) -> int | float | None:
    """A cell as a number, or None when it isn't one."""
    if _INT.fullmatch(cell):
        return int(cell)
    if any(c.isdigit() for c in cell) and _FLOAT.fullmatch(cell):
        return float(cell)
    return None


def numbers(rows: list[list[str]], width: int, skip: int = 0) -> list[list[Any]]:
    """Each column whose cells are all numbers (or empty) with its cells as numbers, empty ones
    None, as Blender's Import CSV gives a column of numbers a number type. The first `skip` rows
    (a header) don't decide a column; their cells that are numbers are numbers in one."""
    columns: list[list[Any] | None] = []
    for c in range(width):
        cells = [row[c] if c < len(row) else "" for row in rows]
        values: list[Any] = [None if not cell.strip() else number(cell.strip()) for cell in cells]
        body = list(zip(values, cells, strict=True))[skip:]
        numeric = any(v is not None for v, _ in body) and all(
            v is not None or not cell.strip() for v, cell in body
        )
        if numeric:
            for r in range(min(skip, len(values))):
                if values[r] is None and cells[r].strip():
                    values[r] = cells[r]
        columns.append(values if numeric else None)
    return [
        [
            col[r] if (col := columns[c]) is not None else (row[c] if c < len(row) else "")
            for c in range(width)
        ]
        for r, row in enumerate(rows)
    ]


def cell_text(value: Any, formulas: bool = True) -> str:
    """A value as a CSV cell: text as it is (with ' before one that starts as a formula would,
    without `formulas`), nothing as empty, the rest as JSON."""
    from .spreadsheets import formula_safe

    if value is None:
        return ""
    if isinstance(value, str):
        return value if formulas else formula_safe(value)
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int | float):
        return repr(value)
    return json.dumps(value, ensure_ascii=False)


def is_empty(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def as_number(value: Any) -> int | float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return value
    return number(value.strip()) if isinstance(value, str) else None


def keep(cell: Any, operation: str, value: str, ignore_case: bool) -> bool:
    """Whether a cell passes a filter: compared as numbers when both are, else as text. An empty
    cell is neither less nor greater than anything, as a spreadsheet's filters have it."""
    if operation == "empty":
        return is_empty(cell)
    if operation == "not_empty":
        return not is_empty(cell)
    if operation in ORDERED and is_empty(cell):
        return False
    a: Any = as_number(cell)
    b: Any = number(value.strip())
    if a is None or b is None or operation in ("contains", "starts_with", "ends_with"):
        a = cell_text(cell)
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
