"""A sheet's data sorted, filtered and brought in from a CSV
(docs/nodes/documents/spreadsheets.md#sorting-and-filtering): Sort Cells, Filter Sheet and Import
CSV, each through its operation, as the Spreadsheet editor does them, each outputting the file's
path to link on."""

from typing import Any

from ...node import Input, Node, node
from ..common import RELATIVE
from .spreadsheet_edits import SHEET, _out, _path

RANGE = "The cells, in A1 notation (A1:F200), the first row the header. Empty: every cell in use"


@node(
    "document.sort_cells",
    label="Sort Cells",
    category="Document",
    side_effects="Changes a file",
    icon="lucide:arrow-down-wide-narrow",
    search=("xlsx", "excel", "sort", "order", "rows", "ascending", "descending"),
)
class SortCells(Node):
    """Sort a sheet's rows by one or more columns, in an XLSX or XLSM: numbers (and dates)
    before text, text without regard to case, empty cells last. The cells move with their
    styles, and a formula's references to its own row move with it."""

    path = _path()
    sheet = Input(str, description=SHEET)
    range = Input(str, description=RANGE)
    by = Input(
        str,
        default="A",
        description="The columns to sort by, in turn, by letters (C) or the header's name, "
        "desc after one for largest first: C, Name desc",
    )
    header = Input(bool, default=True, description="The first row names the columns, and stays")
    changed = _out()

    async def run(self, path: str, sheet: str, range: str, by: str, header: bool) -> dict:
        ops = self.ctx.ops
        done = await ops.sort_cells(path, by, sheet, range, header, self.ctx.cause)
        return {"path": str(done)}


@node(
    "document.filter_sheet",
    label="Filter Sheet",
    category="Document",
    side_effects="Changes a file",
    icon="lucide:filter",
    search=("xlsx", "excel", "autofilter", "filter", "hide rows"),
)
class FilterSheet(Node):
    """Set a sheet's AutoFilter, in an XLSX or XLSM: the rows whose cells don't pass are
    hidden, and the filter is saved in the file, so a spreadsheet program opens it filtered.
    Nothing in a cell changes."""

    path = _path()
    sheet = Input(str, description=SHEET)
    range = Input(str, description=RANGE)
    filters = Input(
        "json",
        default={},
        hide_value=True,
        description='By column (letters or the header\'s name): the values shown, as {"C": '
        '["Paris", "Lyon", null]}, null for empty cells; or a condition, as {"D": '
        '{"operation": "greater", "value": 10}}, Filter Rows\' operations. Empty: filter '
        "nothing yet",
    )
    remove = Input(bool, description="Take the filter off, showing every row again")
    changed = _out()

    async def run(self, path: str, sheet: str, range: str, filters: Any, remove: bool) -> dict:
        ops = self.ctx.ops
        done = await ops.filter_sheet(path, filters, sheet, range, remove, self.ctx.cause)
        return {"path": str(done)}


@node(
    "document.import_csv",
    label="Import CSV",
    category="Document",
    side_effects="Changes a file",
    icon="lucide:file-input",
    search=("xlsx", "excel", "ods", "csv", "tsv", "import", "sheet"),
)
class ImportCSV(Node):
    """Bring a CSV or TSV file into a spreadsheet's sheet, from Cell across and down. A column
    of numbers is numbers, the rest text, and text starting with = stays text."""

    path = _path()
    csv = Input(str, subtype="file_path", description=f"The CSV or TSV file. {RELATIVE}")
    sheet = Input(
        str,
        description="A sheet's name, added at the end when the workbook hasn't it, or its "
        "number from 1. Empty: the first sheet shown",
    )
    cell = Input(str, default="A1", description="Where the first row's first cell goes: B2")
    delimiter = Input(
        str, description="The character between cells: \\t is a tab. Empty finds , tab ; or |"
    )
    encoding = Input(
        str, description="The file's encoding (utf-8, cp1252). Empty: UTF-8, else Windows-1252"
    )
    changed = _out()

    async def run(
        self, path: str, csv: str, sheet: str, cell: str, delimiter: str, encoding: str
    ) -> dict:
        ops = self.ctx.ops
        done = await ops.import_csv(path, csv, sheet, cell, delimiter, encoding, self.ctx.cause)
        return {"path": str(done)}
