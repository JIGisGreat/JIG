"""Spreadsheets read (docs/nodes/documents/spreadsheets.md#reading-spreadsheets): a sheet's cells as
rows, and what a workbook is; and written (#writing-spreadsheets), a table as a sheet."""

from typing import Any

from ...node import Input, Node, Output, node
from ..common import DELIMITER, FILE, FOLDER, NUMBER, PADDING, RELATIVE, join, saved

SPREADSHEET = f"An XLSX, XLSM, XLSB, XLS or ODS file. {RELATIVE}"
IF_EXISTS = [
    ("overwrite", "Overwrite"),
    ("sheet", "Add Sheet"),
    ("number", "Number"),
    ("error", "Error"),
]


@node(
    "document.read_spreadsheet",
    label="Read Spreadsheet",
    category="Document",
    cache=False,
    icon="lucide:sheet",
    search=("xlsx", "excel", "ods", "calc", "workbook", "table", "cells"),
)
class ReadSpreadsheet(Node):
    """A sheet's cells as a table, a JSON list of rows, as Parse CSV gives one: with Header the
    first row names the columns and each row is an object keyed by them; without, each row is a
    list. Numbers are numbers, dates and times ISO text (2026-11-15), an empty cell is nothing,
    and a formula's cell its value as the file last saved it. Rows with no cells are left out."""

    path = Input(str, subtype="file_path", description=SPREADSHEET)
    sheet = Input(
        str,
        description="A sheet's name, or its number from 1. Empty reads the first sheet shown",
    )
    header = Input(bool, default=True, description="The first row names the columns")
    range = Input(
        str,
        description="The cells to read, in A1 notation: B2:F40, B2 (from there on), A:C "
        "(columns) or 2:40 (rows). Empty reads every cell in use",
    )
    rows = Output("json", description="The rows, in order")
    columns = Output("json", description="The columns' names, a list of text. Empty without Header")
    sheets = Output("json", description="The workbook's sheets' names, in order")

    async def run(self, path: str, sheet: str, header: bool, range: str) -> dict:
        found = await self.ctx.ops.read_spreadsheet(path, sheet, header, range, self.ctx.cause)
        return {"rows": found["rows"], "columns": found["columns"], "sheets": found["sheets"]}


@node(
    "document.spreadsheet_info",
    label="Spreadsheet Info",
    category="Document",
    cache=False,
    icon="lucide:sheet",
    search=("xlsx", "excel", "ods", "sheets", "workbook"),
)
class SpreadsheetInfo(Node):
    """What a spreadsheet is: its sheets, each with the rows and columns it has in use and
    whether it's hidden, and its title, subject, author, description and dates."""

    path = Input(str, subtype="file_path", description=SPREADSHEET)
    sheets = Output(
        "json",
        description="Each sheet in order: its name, rows and columns in use, and hidden",
    )
    names = Output("json", name="Sheet Names", description="The sheets' names, in order")
    format = Output(str, description="xlsx, xlsm, xlsb, xls or ods")
    metadata = Output(
        "json",
        description="Its title, subject, author, description, created and modified, as saved",
    )

    async def run(self, path: str) -> dict:
        found = await self.ctx.ops.spreadsheet_info(path, self.ctx.cause)
        return {
            "sheets": found["sheets"],
            "names": [s["name"] for s in found["sheets"]],
            "format": found["format"],
            "metadata": found["metadata"],
        }


@node(
    "document.write_spreadsheet",
    label="Write Spreadsheet",
    category="Document",
    side_effects="Writes a file",
    icon="lucide:sheet",
    search=("xlsx", "excel", "ods", "calc", "workbook", "export", "save", "table"),
)
class WriteSpreadsheet(Node):
    """Write a table, a JSON list of rows as Read Spreadsheet and Parse CSV give, as a sheet of an
    XLSX (Excel) or ODS (LibreOffice) file, by the file's extension. Rows that are objects give
    the columns, in the order their keys first appear; a list is a row as it is. Numbers,
    true and false, and ISO dates (2026-11-15) are written as such, the rest as text. If Exists
    Add Sheet adds the sheet to the workbook there, in place of one of its name. Outputs the file
    written: its path, folder and name."""

    rows = Input(
        "json",
        default=[],
        hide_value=True,
        description="The table: a list of rows, each an object (keyed by column) or a list",
    )
    folder = Input(str, subtype="dir_path", description=FOLDER)
    file = Input(
        str,
        default="table.xlsx",
        subtype="file_path",
        folder="folder",
        description=f"{FILE}. Its extension, .xlsx or .ods, says what's written",
    )
    sheet = Input(str, description="The sheet's name. Empty: Sheet1")
    header = Input(
        bool,
        default=True,
        description="With rows that are objects, write the columns' names first, in bold",
    )
    formulas = Input(
        bool,
        default=False,
        description="Write text starting with = as a formula (=SUM(B2:B9)), in Excel's notation; "
        "off, it's text, so a table from a model or a web page can't run one",
    )
    if_exists = Input(
        "enum",
        options=IF_EXISTS,
        default="overwrite",
        description="If the file is there: overwrite it, add the sheet to it (replacing one of "
        "its name), save under the next numbered name, or stop with an error",
    )
    delimiter = Input(str, default=".", description=DELIMITER, usage_by_menu=NUMBER)
    padding = Input(int, default=3, min=1, soft_max=6, description=PADDING, usage_by_menu=NUMBER)
    saved = Output(str, id="path", name="Path")
    folder_out = Output(str, id="folder", name="Folder")
    file_name = Output(str)

    async def run(
        self,
        rows: Any,
        folder: str,
        file: str,
        sheet: str,
        header: bool,
        formulas: bool,
        **replacing: Any,
    ) -> dict:
        path = await self.ctx.ops.write_spreadsheet(
            rows,
            join(self.ctx, folder, file),
            sheet,
            header,
            formulas,
            cause=self.ctx.cause,
            **replacing,
        )
        return saved(path)
