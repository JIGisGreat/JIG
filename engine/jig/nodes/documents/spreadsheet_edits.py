"""Spreadsheets changed in place (docs/nodes/documents/spreadsheets.md#changing-spreadsheets): Set
Cells, Add Sheet, Delete Sheet, Insert Rows or Columns, Delete Rows or Columns and Recalculate, each
through its operation, each outputting the file's path to link on."""

from typing import Any

from ...node import Input, Node, Output, node
from ..common import RELATIVE

CHANGED = f"An XLSX, XLSM or ODS file, changed where it is. {RELATIVE}"
SHEET = "A sheet's name, or its number from 1. Empty: the first sheet shown"
OF = [("row", "Rows"), ("column", "Columns")]
AT = "The first row's number (5), or the first column's letters (C) or number"


def _path() -> Input:
    return Input(str, subtype="file_path", description=CHANGED)


def _out() -> Output:
    return Output(str, id="path", name="Path", description="The spreadsheet, once changed")


@node(
    "document.set_cells",
    label="Set Cells",
    category="Document",
    side_effects="Changes a file",
    icon="lucide:sheet",
    search=("xlsx", "excel", "ods", "cell", "update", "edit", "write", "formula"),
)
class SetCells(Node):
    """Set a spreadsheet's cells, from Cell across and down: Values is a table, a JSON list of
    rows, each a list (or an object, its values in order), or a single value for one cell. A null
    clears its cell. Numbers, true and false, and ISO dates (2026-11-15) are set as such, the rest
    as text; a cell keeps its style. An XLSX's formulas are computed again and saved."""

    path = _path()
    sheet = Input(str, description=SHEET)
    cell = Input(str, default="A1", description="The first cell to set, top left: B2")
    values = Input(
        "json",
        default=[],
        hide_value=True,
        description="The values: a list of rows, each a list, or one value",
    )
    formulas = Input(
        bool,
        default=False,
        description="Set text starting with = as a formula (=SUM(B2:B9)), in Excel's notation; "
        "off, it's text, so values from a model or a web page can't run one",
    )
    copied_from = Input(
        str,
        description="The cell the formulas were written for, top left (B2), when they're "
        "copied: their relative references move as far as Cell is from it, as pasting moves "
        "them. Empty: as written",
    )
    changed = _out()

    async def run(
        self, path: str, sheet: str, cell: str, values: Any, formulas: bool, copied_from: str
    ) -> dict:
        ops = self.ctx.ops
        cause = self.ctx.cause
        done = await ops.set_cells(path, values, sheet, cell, formulas, cause, copied_from)
        return {"path": str(done)}


@node(
    "document.add_sheet",
    label="Add Sheet",
    category="Document",
    side_effects="Changes a file",
    icon="lucide:sheet",
    search=("xlsx", "excel", "ods", "new sheet", "tab", "worksheet"),
)
class AddSheet(Node):
    """Add an empty sheet to a spreadsheet. Write Spreadsheet adds one with a table in it."""

    path = _path()
    name = Input(
        str,
        description="The sheet's name: 31 characters at most, without [ ] : * ? / \\. "
        "Empty: Sheet1",
    )
    position = Input(
        int, default=0, min=0, description="Where it goes, from 1: 1 puts it first. 0: last"
    )
    changed = _out()

    async def run(self, path: str, name: str, position: int) -> dict:
        done = await self.ctx.ops.add_sheet(path, name, position, self.ctx.cause)
        return {"path": str(done)}


@node(
    "document.delete_sheet",
    label="Delete Sheet",
    category="Document",
    side_effects="Changes a file",
    icon="lucide:sheet",
    search=("xlsx", "excel", "ods", "remove sheet", "tab", "worksheet"),
)
class DeleteSheet(Node):
    """Delete a sheet from a spreadsheet, with its cells; formulas that used it are #REF!. The
    workbook's last sheet shown can't be deleted."""

    path = _path()
    sheet = Input(str, description="The sheet's name, or its number from 1")
    changed = _out()

    async def run(self, path: str, sheet: str) -> dict:
        done = await self.ctx.ops.delete_sheet(path, sheet, self.ctx.cause)
        return {"path": str(done)}


async def _shift(
    node: Node, inserting: bool, path: str, sheet: str, of: str, at: str, count: int
) -> dict:
    ops, cause = node.ctx.ops, node.ctx.cause
    if of == "column":
        change = ops.insert_columns if inserting else ops.delete_columns
    else:
        change = ops.insert_rows if inserting else ops.delete_rows
    return {"path": str(await change(path, at, count, sheet, cause))}


@node(
    "document.insert_rows",
    label="Insert Rows or Columns",
    category="Document",
    side_effects="Changes a file",
    icon="lucide:between-horizontal-start",
    search=("xlsx", "excel", "insert row", "insert column", "add row", "add column"),
)
class InsertRows(Node):
    """Insert empty rows before row At, or columns before column At, in an XLSX or XLSM. The
    cells after them move down or across, and every reference to them moves with them, in
    formulas, defined names, charts, merged cells and tables."""

    path = _path()
    sheet = Input(str, description=SHEET)
    of = Input("enum", options=OF, default="row", description="Rows or columns")
    at = Input(str, default="1", description=AT)
    count = Input(int, default=1, min=1, description="How many")
    changed = _out()

    async def run(self, path: str, sheet: str, of: str, at: str, count: int) -> dict:
        return await _shift(self, True, path, sheet, of, at, count)


@node(
    "document.delete_rows",
    label="Delete Rows or Columns",
    category="Document",
    side_effects="Changes a file",
    icon="lucide:between-horizontal-end",
    search=("xlsx", "excel", "delete row", "delete column", "remove row", "remove column"),
)
class DeleteRows(Node):
    """Delete rows from row At, or columns from column At, in an XLSX or XLSM, with their cells.
    The cells after them move up or back, references to them move too, and references to cells
    deleted are #REF!."""

    path = _path()
    sheet = Input(str, description=SHEET)
    of = Input("enum", options=OF, default="row", description="Rows or columns")
    at = Input(str, default="1", description=AT)
    count = Input(int, default=1, min=1, description="How many")
    changed = _out()

    async def run(self, path: str, sheet: str, of: str, at: str, count: int) -> dict:
        return await _shift(self, False, path, sheet, of, at, count)


@node(
    "document.recalculate",
    label="Recalculate",
    category="Document",
    side_effects="Changes a file",
    icon="lucide:calculator",
    search=("xlsx", "excel", "formulas", "compute", "calculate", "refresh"),
)
class Recalculate(Node):
    """Compute an XLSX's or XLSM's formulas and save their values with them, so Read Spreadsheet
    reads them: for one written by a program that saves formulas without values. A function JIG
    hasn't (WEBSERVICE, which it never runs) is #NAME? until the workbook is opened."""

    path = Input(str, subtype="file_path", description=f"An XLSX or XLSM file. {RELATIVE}")
    changed = _out()

    async def run(self, path: str) -> dict:
        done = await self.ctx.ops.recalculate(path, self.ctx.cause)
        return {"path": str(done)}
