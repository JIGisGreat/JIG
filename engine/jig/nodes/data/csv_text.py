"""CSV text nodes (docs/nodes/data.md#csv): CSV text read as a table, a JSON list of rows, and
written back."""

import csv
import io
import json
import re
from typing import Any

from ...node import Input, Node, Output, node
from ...operations.errors import Invalid, WrongType
from ...spreadsheets import column_names, formula_safe

DELIMITERS = ",\t;|"
ROWS = "The table: a list of rows, each an object (keyed by column) or a list, as Parse CSV gives"

# A number as a CSV writes one. Integers with a leading zero (01234, a postcode or an id) are text.
_INT = re.compile(r"[-+]?(0|[1-9]\d*)")
_FLOAT = re.compile(r"[-+]?(0|[1-9]\d*)?(\.\d+)?([eE][-+]?\d+)?")


def _delimiter(delimiter: str, text: str) -> str:
    """Delimiter as the csv module takes it: \\t is a tab, and empty is the one of , tab ; | that
    the text's first lines use."""
    if delimiter == "\\t":
        return "\t"
    if delimiter:
        if len(delimiter) != 1:
            raise Invalid(
                "Delimiter is {delimiter}: it must be one character", delimiter=repr(delimiter)
            )
        return delimiter
    try:
        return csv.Sniffer().sniff(text[:8192], delimiters=DELIMITERS).delimiter
    except csv.Error:
        return ","


def _number(cell: str) -> int | float | None:
    """A cell as a number, or None when it isn't one."""
    if _INT.fullmatch(cell):
        return int(cell)
    if any(c.isdigit() for c in cell) and _FLOAT.fullmatch(cell):
        return float(cell)
    return None


def _numbers(rows: list[list[str]], width: int) -> list[list[Any]]:
    """Each column whose cells are all numbers (or empty) with its cells as numbers, empty ones
    None, as Blender's Import CSV gives a column of numbers a number type."""
    columns: list[list[Any] | None] = []
    for c in range(width):
        cells = [row[c] if c < len(row) else "" for row in rows]
        values = [None if not cell.strip() else _number(cell.strip()) for cell in cells]
        numeric = any(v is not None for v in values) and all(
            v is not None or not cell.strip() for v, cell in zip(values, cells, strict=True)
        )
        columns.append(values if numeric else None)
    return [
        [
            col[r] if (col := columns[c]) is not None else (row[c] if c < len(row) else "")
            for c in range(width)
        ]
        for r, row in enumerate(rows)
    ]


def parse_csv(text: str, delimiter: str, header: bool, numbers: bool) -> tuple[list, list[str]]:
    """CSV text as rows and its column names: with header, each row an object keyed by the first
    row's names; without, each a list."""
    text = text.removeprefix("﻿")
    reader = csv.reader(io.StringIO(text), delimiter=_delimiter(delimiter, text))
    rows = [row for row in reader if any(cell.strip() for cell in row)]
    head = rows.pop(0) if header and rows else []
    width = max([len(head), *(len(row) for row in rows)])
    cells = _numbers(rows, width) if numbers else [row + [""] * (width - len(row)) for row in rows]
    if not header:
        return cells, []
    names = column_names(head, width)
    return [dict(zip(names, row, strict=True)) for row in cells], names


def _cell(value: Any, formulas: bool = True) -> str:
    """A value as a CSV cell: text as it is (with ' before one that starts as a formula would,
    without `formulas`), nothing as empty, the rest as JSON."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value if formulas else formula_safe(value)
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int | float):
        return repr(value)
    return json.dumps(value, ensure_ascii=False)


def write_csv(rows: Any, delimiter: str, header: bool, formulas: bool = False) -> str:
    """Rows as CSV text. Rows that are objects give the columns, in the order their keys first
    appear, and the header row names them. Without `formulas`, text that starts as a formula
    would (=, +, -, @) gets ' before it, so a spreadsheet opening the file doesn't run it."""
    rows = _rows(rows)
    out = io.StringIO()
    writer = csv.writer(out, delimiter=_delimiter(delimiter or ",", ""), lineterminator="\n")
    names = list({key: None for row in rows if isinstance(row, dict) for key in row})
    if names and header:
        writer.writerow([_cell(name, formulas) for name in names])
    for row in rows:
        if isinstance(row, dict):
            row = [row.get(name) for name in names]
        writer.writerow([_cell(v, formulas) for v in (row if isinstance(row, list) else [row])])
    return out.getvalue()


def _rows(rows: Any) -> list:
    """A table input's rows: a list, or none when unlinked."""
    if rows is None:
        return []
    if not isinstance(rows, list):
        raise WrongType("Rows is {type}, not a list", type=type(rows).__name__)
    return rows


@node("data.parse_csv", label="Parse CSV", category="CSV")
class ParseCSV(Node):
    """CSV text as a table: a JSON list of rows. With Header, the first row names the columns and
    each row is an object keyed by them; without, each row is a list. Empty lines are left out."""

    text = Input(str, multiline=True, description="The CSV text, such as Load File's")
    delimiter = Input(
        str,
        default=",",
        description="The character between cells: \\t is a tab, and empty finds , tab ; or |",
    )
    header = Input(bool, default=True, description="The first row names the columns")
    numbers = Input(
        bool,
        default=True,
        description="Read a column of numbers as numbers, its empty cells as nothing",
    )
    rows = Output("json", description="The rows, in order")
    columns = Output("json", description="The columns' names, a list of text. Empty without Header")

    def run(self, text: str, delimiter: str, header: bool, numbers: bool) -> dict:
        rows, names = parse_csv(text, delimiter, header, numbers)
        return {"rows": rows, "columns": names}


@node("data.csv_to_string", label="CSV to String", category="CSV")
class CSVToString(Node):
    """A table as CSV text. Rows that are objects give the columns, in the order their keys first
    appear; a cell that isn't text is written as JSON, and an empty one as nothing."""

    rows = Input("json", default=[], hide_value=True, description=ROWS)
    delimiter = Input(str, default=",", description="The character between cells: \\t is a tab")
    header = Input(bool, default=True, description="Write the columns' names first")
    formulas = Input(
        bool,
        default=False,
        description="Write text starting with =, +, - or @ as it is, which a spreadsheet opening "
        "the file runs as a formula; off, it gets ' before it, so a table from a model or a web "
        "page can't run one. Numbers (-5) are written as they are either way",
    )
    string = Output(str)

    def run(self, rows: Any, delimiter: str, header: bool, formulas: bool) -> dict:
        return {"string": write_csv(rows, delimiter, header, formulas)}
