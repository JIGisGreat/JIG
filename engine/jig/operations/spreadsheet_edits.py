"""Spreadsheets changed in place (docs/nodes/documents/spreadsheets.md#changing-spreadsheets): cells
set, sheets added and deleted, rows and columns inserted and deleted, and an XLSX's formulas
computed (`spreadsheet_editing`); rows sorted and filtered, and a CSV brought in (`sheet_data`).
Each is written over the file, logged and announced as any file written is. One change to a file
at a time, so two don't each undo the other."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .. import files, sheet_data, spreadsheet_editing
from ..formula_references import COLUMN, ROW
from ..messages import reason
from ..spreadsheets import SpreadsheetError
from .base import Cause, Invalid, NotFound, OperationsBase

# The largest CSV brought into a sheet.
MOST_CSV = 500 * 1024 * 1024


class SpreadsheetEditOps(OperationsBase):
    async def _sheet_change(
        self, path: str | Path, cause: Cause | None, job: Callable[..., Any], *args: Any
    ) -> tuple[Path, Any]:
        """`job(found, *args)` run on the spreadsheet at `path`, giving its new bytes first,
        which are written over it; the file and what else `job` gave."""
        found = self._spreadsheet(path, cause)
        if spreadsheet_editing.kind(found) not in spreadsheet_editing.CHANGES:
            raise Invalid(
                "{name} isn't a spreadsheet JIG changes: XLSX, XLSM or ODS", name=found.name
            )
        async with self._sheet_lock(found):
            got = await self._sheet_read(job, found, *args)
            data, rest = (got, None) if isinstance(got, bytes) else (got[0], got[1:])
            with self._fs():
                await asyncio.to_thread(files.write_bytes, found, data, True)
        return found, rest

    async def set_cells(
        self,
        path: str | Path,
        rows: Any,
        sheet: str = "",
        cell: str = "A1",
        formulas: bool | list[list[bool]] = False,
        cause: Cause | None = None,
        copied_from: str = "",
    ) -> Path:
        """`rows` set from `cell` (A1 notation) of a sheet (a name or number from 1, empty the
        first shown): a table as Write Spreadsheet takes one, without a header, or one value. A
        null clears its cell; a cell keeps its style. `formulas` is for every cell, or rows of a
        flag a cell (the editor's paste, its formulas and text together). With `copied_from`,
        the cell the formulas were written for, their relative references move as pasting moves
        them."""
        job = spreadsheet_editing.set_cells
        found, (name, count) = await self._sheet_change(
            path, cause, job, sheet, cell, rows, formulas, copied_from
        )
        self._files_changed(f"Set {count} cells of sheet {name} in {found}", cause, found)
        return found

    async def add_sheet(
        self, path: str | Path, name: str, position: int = 0, cause: Cause | None = None
    ) -> Path:
        """An empty sheet added at `position`, from 1; 0 puts it last."""
        found, (name,) = await self._sheet_change(
            path, cause, spreadsheet_editing.add_sheet, name, position
        )
        self._files_changed(f"Added sheet {name} to {found}", cause, found)
        return found

    async def delete_sheet(self, path: str | Path, sheet: str, cause: Cause | None = None) -> Path:
        """A sheet deleted, by its name or number from 1; formulas that used it are #REF!."""
        found, (name,) = await self._sheet_change(
            path, cause, spreadsheet_editing.delete_sheet, sheet
        )
        self._files_changed(f"Deleted sheet {name} from {found}", cause, found)
        return found

    async def _shifting(
        self,
        inserting: bool,
        path: str | Path,
        sheet: str,
        axis: str,
        at: str | int,
        count: int,
        cause: Cause | None,
    ) -> Path:
        if count < 1:
            raise Invalid("Count is {count}: give it 1 or more", count=count)
        found, (name,) = await self._sheet_change(
            path, cause, spreadsheet_editing.shift, sheet, axis, at, count if inserting else -count
        )
        what = f"{count} {axis}s" if count > 1 else f"a {axis}"
        verb = "Inserted" if inserting else "Deleted"
        self._files_changed(f"{verb} {what} at {at} in sheet {name} of {found}", cause, found)
        return found

    async def insert_rows(
        self,
        path: str | Path,
        at: str | int,
        count: int = 1,
        sheet: str = "",
        cause: Cause | None = None,
    ) -> Path:
        """`count` empty rows put before row `at`, from 1; references below move down."""
        return await self._shifting(True, path, sheet, ROW, at, count, cause)

    async def delete_rows(
        self,
        path: str | Path,
        at: str | int,
        count: int = 1,
        sheet: str = "",
        cause: Cause | None = None,
    ) -> Path:
        """`count` rows deleted from row `at`; references to them are #REF!."""
        return await self._shifting(False, path, sheet, ROW, at, count, cause)

    async def insert_columns(
        self,
        path: str | Path,
        at: str | int,
        count: int = 1,
        sheet: str = "",
        cause: Cause | None = None,
    ) -> Path:
        """`count` empty columns put before column `at` (C, or its number from 1)."""
        return await self._shifting(True, path, sheet, COLUMN, at, count, cause)

    async def delete_columns(
        self,
        path: str | Path,
        at: str | int,
        count: int = 1,
        sheet: str = "",
        cause: Cause | None = None,
    ) -> Path:
        """`count` columns deleted from column `at`; references to them are #REF!."""
        return await self._shifting(False, path, sheet, COLUMN, at, count, cause)

    async def sort_cells(
        self,
        path: str | Path,
        by: Any,
        sheet: str = "",
        range: str = "",
        header: bool = True,
        cause: Cause | None = None,
    ) -> Path:
        """The rows of `range` (empty: those in use) sorted by `by`, columns in turn (`C, A
        desc`, or a list of `{column, descending}`), the first row left as it is with `header`."""
        found, (name, count) = await self._sheet_change(
            path, cause, sheet_data.sort, sheet, range, by, header
        )
        self._files_changed(f"Sorted {count} rows of sheet {name} in {found}", cause, found)
        return found

    async def filter_sheet(
        self,
        path: str | Path,
        filters: Any = None,
        sheet: str = "",
        range: str = "",
        remove: bool = False,
        cause: Cause | None = None,
    ) -> Path:
        """The sheet's AutoFilter on `range` (empty: the one there, or the cells in use), its
        first row the header, `filters` by column, the rows that don't pass hidden; with
        `remove`, taken out and every row shown again."""
        found, (name, hidden) = await self._sheet_change(
            path, cause, sheet_data.filter, sheet, range, filters, remove
        )
        said = "Took the filter off" if remove else f"Filtered ({hidden} rows hidden)"
        self._files_changed(f"{said} sheet {name} of {found}", cause, found)
        return found

    async def import_csv(
        self,
        path: str | Path,
        csv: str | Path,
        sheet: str = "",
        cell: str = "A1",
        delimiter: str = "",
        encoding: str = "",
        cause: Cause | None = None,
    ) -> Path:
        """A CSV file's rows set from `cell` of `sheet`, added when the workbook hasn't it;
        `delimiter` and `encoding` found when empty. Text is never a formula."""
        if not str(csv or "").strip():
            raise Invalid("No CSV file was given")
        source = self._reading(str(csv), cause)
        if not source.is_file():
            raise NotFound("There's no file at {value}", value=str(csv))
        if source.stat().st_size > MOST_CSV:
            raise Invalid(
                "{name} is over 500 MB, more than JIG brings into a sheet", name=source.name
            )
        data = await asyncio.to_thread(source.read_bytes)
        try:
            rows = sheet_data.csv_rows(sheet_data.decoded(data, encoding), delimiter)
        except SpreadsheetError as e:
            raise Invalid(reason(e)) from e
        found, (name, count) = await self._sheet_change(
            path, cause, sheet_data.import_csv, rows, sheet, cell
        )
        self._files_changed(
            f"Brought {count} rows of {source.name} into sheet {name} of {found}", cause, found
        )
        return found

    async def recalculate(self, path: str | Path, cause: Cause | None = None) -> Path:
        """An XLSX's or XLSM's formulas computed, their values saved with them."""
        found, _ = await self._sheet_change(path, cause, spreadsheet_editing.recalculate)
        self._files_changed(f"Computed the formulas of {found}", cause, found)
        return found
