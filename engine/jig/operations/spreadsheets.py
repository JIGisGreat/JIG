"""Spreadsheets read (docs/nodes/documents/spreadsheets.md#reading-spreadsheets): a sheet's cells as
rows, and what a workbook is (`spreadsheets`, by calamine), and a window of a sheet for the
Spreadsheet editor (`spreadsheet_view`). Reading changes nothing, so nothing is logged or
announced. And written (#writing-spreadsheets, `spreadsheet_writing`): a table as a sheet, logged
and announced as any file written is."""

from __future__ import annotations

import asyncio
import weakref
from functools import cached_property
from pathlib import Path
from typing import Any

from .. import files, sheet_data, spreadsheet_view, spreadsheet_writing, spreadsheets
from ..messages import reason
from .base import Cause, Invalid, NotFound, OperationsBase

# What If Exists does when the spreadsheet is there: Save Text's choices, but Sheet for Append.
IF_EXISTS = ("overwrite", "sheet", "number", "error")


class SpreadsheetOps(OperationsBase):
    @cached_property
    def _sheet_locks(self) -> weakref.WeakValueDictionary[Path, asyncio.Lock]:
        return weakref.WeakValueDictionary()

    def _sheet_lock(self, path: Path) -> asyncio.Lock:
        """A spreadsheet's lock, so one change to it waits for another (`SpreadsheetEditOps`,
        and Write Spreadsheet adding a sheet), kept while it's held or waited for."""
        lock = self._sheet_locks.get(path)
        if lock is None:
            lock = self._sheet_locks[path] = asyncio.Lock()
        return lock

    def _spreadsheet(self, path: str | Path, cause: Cause | None) -> Path:
        """The spreadsheet a path names, read as any file is: not JIG's own by a run or an
        agent."""
        if not str(path or "").strip():
            raise Invalid("No spreadsheet was given")
        found = self._reading(str(path), cause)
        if not found.is_file():
            raise NotFound("There's no file at {value}", value=str(path))
        if not spreadsheets.is_spreadsheet(found):
            raise Invalid(
                "{name} isn't a spreadsheet JIG reads: XLSX, XLSM, XLSB, XLS or ODS",
                name=found.name,
            )
        return found

    async def _sheet_read(self, job: Any, *args: Any) -> Any:
        try:
            return await asyncio.to_thread(job, *args)
        except spreadsheets.SpreadsheetError as e:
            raise Invalid(reason(e)) from e

    async def read_spreadsheet(
        self,
        path: str | Path,
        sheet: str = "",
        header: bool = True,
        range: str = "",
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """A sheet's cells as rows (`spreadsheets.read`): `rows`, `columns`, `sheets` and
        `sheet`. `sheet` is a name or a number from 1, empty the first; `range` is in A1
        notation, empty every cell in use."""
        found = self._spreadsheet(path, cause)
        return await self._sheet_read(spreadsheets.read, found, sheet, header, range)

    async def spreadsheet_info(self, path: str | Path, cause: Cause | None = None) -> dict:
        """What a spreadsheet is (`spreadsheets.info`): its format, sheets and metadata."""
        return await self._sheet_read(spreadsheets.info, self._spreadsheet(path, cause))

    async def spreadsheet_window(
        self,
        path: str | Path,
        sheet: str = "",
        top: int = 0,
        left: int = 0,
        rows: int = 100,
        columns: int = 30,
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """A window of a sheet for the Spreadsheet editor (`spreadsheet_view.window`): its
        values and formulas, its size and columns' widths, the workbook's sheets. The sheet is
        kept while its file is unchanged, so the next window reads none of it again."""
        found = self._spreadsheet(path, cause)
        job = spreadsheet_view.window
        return await self._sheet_read(job, found, sheet, top, left, rows, columns)

    async def spreadsheet_filter_values(
        self,
        path: str | Path,
        column: int,
        sheet: str = "",
        cause: Cause | None = None,
        query: str = "",
    ) -> dict[str, Any]:
        """What a column's AutoFilter lists (`sheet_data.filter_values`): the texts its cells
        show, each once, and whether they pass its filter; `column` from 0, and with `query`,
        only the values it finds."""
        found = self._spreadsheet(path, cause)
        return await self._sheet_read(sheet_data.filter_values, found, sheet, column, query)

    async def spreadsheet_csv(self, path: str | Path, cause: Cause | None = None) -> str:
        """A spreadsheet's first sheet as CSV text, as Load File reads one."""
        return await self._sheet_read(spreadsheets.as_csv, self._spreadsheet(path, cause))

    async def write_spreadsheet(
        self,
        rows: Any,
        path: str | Path,
        sheet: str = "",
        header: bool = True,
        formulas: bool = False,
        cause: Cause | None = None,
        if_exists: str = "overwrite",
        padding: int = 3,
        delimiter: str = ".",
    ) -> Path:
        """A table written as the sheet `sheet` (empty: Sheet1) of an XLSX or ODS at `path`, by
        its extension: a new workbook, or with If Exists `sheet` the workbook there with the
        sheet added, or in place of one of its name. Text starting with = is a formula only with
        `formulas`; an XLSX's formulas are computed, so their values are saved with them."""
        if not str(path or "").strip():
            raise Invalid("No file to write was given")
        dest = self.path(path)
        kind = dest.suffix.lower().lstrip(".")
        if kind not in spreadsheet_writing.WRITES:
            raise Invalid(
                "{name} isn't a spreadsheet Write Spreadsheet writes: give it .xlsx or .ods",
                name=dest.name,
            )
        if if_exists not in IF_EXISTS:
            raise Invalid(
                "If Exists is one of {list}, not {if_exists}",
                list=", ".join(IF_EXISTS),
                if_exists=repr(if_exists),
            )
        try:
            name = spreadsheet_writing.sheet_name(sheet)
            table, headed = spreadsheet_writing.grid(rows, header, formulas)
        except spreadsheets.SpreadsheetError as e:
            raise Invalid(reason(e)) from e
        with self._fs():
            into = None
            if if_exists == "sheet":
                into, overwrite = (dest if dest.is_file() else None), True
            else:
                dest, overwrite = self._replacing(dest, False, if_exists, padding, delimiter)
            self._keep_out(cause, dest)
            made = self._made(dest)
            write = spreadsheet_writing.write
            async with self._sheet_lock(dest):
                data = await self._sheet_read(write, table, kind, name, headed, into)
                await asyncio.to_thread(files.write_bytes, dest, data, overwrite)
        message = f"Wrote sheet {name} into {dest}" if into else f"Wrote {dest}"
        self._files_changed(message, cause, dest, made=made)
        return dest
