"""An ODS changed (docs/nodes/documents/spreadsheets.md#changing-spreadsheets): cells set, and
sheets added and deleted, in its content.xml, every other part kept as it was
(`ods_writing.rewrite`). A formula is written as Write Spreadsheet writes one, for LibreOffice to
compute when it opens the file, as nothing here computes an ODS; rows and columns aren't inserted or
deleted, as an ODS's references in its own notation aren't moved here."""

from __future__ import annotations

from collections.abc import Callable
from copy import deepcopy
from typing import Any

from lxml import etree  # pyright: ignore[reportAttributeAccessIssue] (compiled, no stubs)

from .formula_references import COLUMN, MOST, ROW
from .ods_writing import _n, cell_element, spreadsheet, with_styles
from .spreadsheets import SpreadsheetError, pick_sheet

NAME = _n("table", "name")
_TABLE = _n("table", "table")
_STYLE = _n("table", "style-name")
_ROW = _n("table", "table-row")
_CELLS = (_n("table", "table-cell"), _n("table", "covered-table-cell"))
_ROWS_REPEATED = _n("table", "number-rows-repeated")
_COLUMNS_REPEATED = _n("table", "number-columns-repeated")
# What a cell set keeps of the one it replaces, when the new one hasn't its own.
_KEPT = ("style-name", "number-columns-spanned", "number-rows-spanned", "content-validation-name")


def _hidden(root: Any) -> set[str]:
    """The names of the automatic table styles that hide a sheet (`table:display="false"`)."""
    out = set()
    for style in root.iter(_n("style", "style")):
        props = style.find(_n("style", "table-properties"))
        if props is not None and props.get(_n("table", "display")) == "false":
            out.add(style.get(_n("style", "name"), ""))
    return out


def find(root: Any, sheet: str) -> Any:
    """A table by its name or number from 1, empty the first shown (`pick_sheet`)."""
    tables = spreadsheet(root).findall(_TABLE)
    hidden = _hidden(root)
    shown = [t.get(_STYLE) not in hidden for t in tables]
    return tables[pick_sheet([t.get(NAME, "") for t in tables], shown, sheet)]


def _alone(element: Any, offset: int, key: str) -> Any:
    """The `offset`th of an element repeated, made one of its own, the rest repeated around it."""
    n = int(element.get(key, "1"))
    if n == 1:
        return element
    element.attrib.pop(key)
    for count, place in ((offset, element.addprevious), (n - offset - 1, element.addnext)):
        if count:
            copy = deepcopy(element)
            if count > 1:
                copy.set(key, str(count))
            place(copy)
    return element


def _blank_row(repeated: int = 1) -> Any:
    row = etree.Element(_ROW)
    if repeated > 1:
        row.set(_ROWS_REPEATED, str(repeated))
    etree.SubElement(row, _CELLS[0])
    return row


class _Walk:
    """Elements repeated by `key` (a table's rows, a row's cells), walked forward once, as cells
    are set in order: the one at each index asked for made one of its own, made where it's
    past the end, so setting many takes one pass rather than one from the start each."""

    def __init__(self, items: list[Any], key: str, end: Callable[[int], Any]) -> None:
        self.items, self.key, self.end = items, key, end
        self.k = self.seen = 0  # items[k] is at index `seen`

    def at(self, index: int) -> Any:
        """The element at `index` from 0, no earlier than the last asked for."""
        while self.k < len(self.items):
            element = self.items[self.k]
            n = int(element.get(self.key, "1"))
            if index < self.seen + n:
                offset = index - self.seen
                _alone(element, offset, self.key)
                around = [element.getprevious()] if offset else []
                around += [element]
                around += [element.getnext()] if n - offset - 1 else []
                self.items[self.k : self.k + 1] = around
                self.k, self.seen = self.k + (1 if offset else 0), index
                return element
            self.seen += n
            self.k += 1
        made = self.end(index - self.seen)
        self.items += made
        self.k, self.seen = len(self.items) - 1, index
        return made[-1]

    def replace(self, new: Any) -> None:
        """The element last given replaced by `new`, in the tree and the walk."""
        old = self.items[self.k]
        old.addprevious(new)
        old.getparent().remove(old)
        self.items[self.k] = new


def _rows(table: Any) -> _Walk:
    rows = list(table.iter(_ROW))

    def end(gap: int) -> list[Any]:
        """Rows made past the last: `gap` blank ones repeated, then the one asked for."""
        made = ([_blank_row(gap)] if gap else []) + [_blank_row()]
        last = rows[-1] if rows else None
        for row in made:
            last.addnext(row) if last is not None else table.append(row)
            last = row
        return made

    return _Walk(rows, _ROWS_REPEATED, end)


def _cells(row: Any) -> _Walk:
    def end(gap: int) -> list[Any]:
        made = []
        if gap:
            made.append(etree.SubElement(row, _CELLS[0]))
            if gap > 1:
                made[0].set(_COLUMNS_REPEATED, str(gap))
        return [*made, etree.SubElement(row, _CELLS[0])]

    return _Walk([c for c in row if c.tag in _CELLS], _COLUMNS_REPEATED, end)


def set_cells(root: Any, sheet: str, top: int, left: int, rows: list[list[Any]]) -> Any:
    """`rows` put into a sheet from row `top` and column `left`, from 1, a None clearing its
    cell; the root to write."""
    root = with_styles(root)
    table = find(root, sheet)
    width = max((len(r) for r in rows), default=0)
    if top + len(rows) - 1 > MOST[ROW] or left + width - 1 > MOST[COLUMN]:
        raise SpreadsheetError("The cells go past the sheet's end, XFD1048576")
    walk = _rows(table)
    for i, values in enumerate(rows):
        cells = _cells(walk.at(top - 1 + i))
        for j, value in enumerate(values):
            old = cells.at(left - 1 + j)
            new = cell_element(value)
            for key in (_n("table", k) for k in _KEPT):
                if old.get(key) is not None and new.get(key) is None:
                    new.set(key, old.get(key))
            cells.replace(new)
    return root


def add_sheet(root: Any, name: str, position: int) -> Any:
    """An empty sheet `name` put at `position` from 0 (the end when past it)."""
    holder = spreadsheet(root)
    tables = holder.findall(_TABLE)
    for t in tables:
        if t.get(NAME, "").casefold() == name.casefold():
            raise SpreadsheetError("There's a sheet {sheet} already", sheet=t.get(NAME))
    table = etree.Element(_TABLE)
    table.set(NAME, name)
    etree.SubElement(table, _n("table", "table-column"))
    table.append(_blank_row())
    if position < len(tables):
        tables[position].addprevious(table)
    elif tables:
        tables[-1].addnext(table)
    else:
        holder.append(table)
    return root


def delete_sheet(root: Any, sheet: str) -> tuple[Any, str]:
    """A sheet deleted; the root and the sheet's name."""
    table = find(root, sheet)
    name = table.get(NAME, "")
    hidden = _hidden(root)
    shown = [t for t in spreadsheet(root).findall(_TABLE) if t.get(_STYLE) not in hidden]
    if shown == [table] or len(spreadsheet(root).findall(_TABLE)) == 1:
        raise SpreadsheetError("Sheet {sheet} is the workbook's last sheet shown", sheet=name)
    table.getparent().remove(table)
    return root, name
