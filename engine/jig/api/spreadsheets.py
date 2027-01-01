"""Endpoints: spreadsheets, for the Spreadsheet editor (docs/editors/spreadsheet.md): a window of a
sheet read, and the sheet changed, each change through the operation its node runs. Thin adapters
over `Operations` (docs/architecture/operations/README.md)."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import FastAPI
from pydantic import BaseModel

from .common import Engine, aop


class Cells(BaseModel):
    path: str
    sheet: str = ""
    cell: str = "A1"
    values: Any = None
    formulas: bool | list[list[bool]] = False
    copied_from: str = ""


class NewSheet(BaseModel):
    path: str
    name: str
    position: int = 0


class NewSpreadsheet(BaseModel):
    path: str


class Lines(BaseModel):
    """Rows or columns inserted or deleted."""

    path: str
    sheet: str = ""
    of: Literal["row", "column"] = "row"
    at: str
    count: int = 1


class Sorting(BaseModel):
    path: str
    sheet: str = ""
    range: str = ""
    by: Any = "A"
    header: bool = True


class Filtering(BaseModel):
    path: str
    sheet: str = ""
    range: str = ""
    filters: Any = None
    remove: bool = False


class CsvImport(BaseModel):
    path: str
    csv: str
    sheet: str = ""
    cell: str = "A1"
    delimiter: str = ""
    encoding: str = ""


def add(app: FastAPI, e: Engine) -> None:
    ops = e.ops

    @app.get("/api/spreadsheets/window")
    async def spreadsheet_window(
        path: str, sheet: str = "", top: int = 0, left: int = 0, rows: int = 100, columns: int = 30
    ) -> dict:
        """A window of a sheet: its values and formulas, with the sheet's size and widths."""
        return await aop(ops.spreadsheet_window, path, sheet, top, left, rows, columns)

    @app.get("/api/spreadsheets/filter-values")
    async def filter_values(path: str, column: int, sheet: str = "", query: str = "") -> dict:
        """What a column's AutoFilter lists, and which of them it shows."""
        return await aop(ops.spreadsheet_filter_values, path, column, sheet, query=query)

    @app.post("/api/spreadsheets")
    async def new_spreadsheet(body: NewSpreadsheet) -> dict:
        """An empty workbook (one blank sheet) at `path`, an XLSX or ODS that isn't there yet."""
        return {"path": str(await aop(ops.write_spreadsheet, [], body.path, if_exists="error"))}

    @app.post("/api/spreadsheets/cells")
    async def set_cells(body: Cells) -> dict:
        found = await aop(
            ops.set_cells,
            body.path,
            body.values,
            body.sheet,
            body.cell,
            body.formulas,
            copied_from=body.copied_from,
        )
        return {"path": str(found)}

    @app.post("/api/spreadsheets/sheets")
    async def add_sheet(body: NewSheet) -> dict:
        return {"path": str(await aop(ops.add_sheet, body.path, body.name, body.position))}

    @app.delete("/api/spreadsheets/sheets")
    async def delete_sheet(path: str, sheet: str) -> dict:
        return {"path": str(await aop(ops.delete_sheet, path, sheet))}

    @app.post("/api/spreadsheets/insert")
    async def insert_lines(body: Lines) -> dict:
        job = ops.insert_rows if body.of == "row" else ops.insert_columns
        return {"path": str(await aop(job, body.path, body.at, body.count, body.sheet))}

    @app.post("/api/spreadsheets/delete")
    async def delete_lines(body: Lines) -> dict:
        job = ops.delete_rows if body.of == "row" else ops.delete_columns
        return {"path": str(await aop(job, body.path, body.at, body.count, body.sheet))}

    @app.post("/api/spreadsheets/sort")
    async def sort_cells(body: Sorting) -> dict:
        found = await aop(ops.sort_cells, body.path, body.by, body.sheet, body.range, body.header)
        return {"path": str(found)}

    @app.post("/api/spreadsheets/filter")
    async def filter_sheet(body: Filtering) -> dict:
        b = body
        found = await aop(ops.filter_sheet, b.path, b.filters, b.sheet, b.range, b.remove)
        return {"path": str(found)}

    @app.post("/api/spreadsheets/import")
    async def import_csv(body: CsvImport) -> dict:
        b = body
        found = await aop(ops.import_csv, b.path, b.csv, b.sheet, b.cell, b.delimiter, b.encoding)
        return {"path": str(found)}
