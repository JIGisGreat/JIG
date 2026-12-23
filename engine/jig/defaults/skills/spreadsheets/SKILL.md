---
id: spreadsheets
name: Spreadsheets
description: "Read, write and change spreadsheets: an Excel (XLSX, XLSM, XLSB, XLS) or LibreOffice Calc (ODS) file's sheets read as rows, a table written as a new spreadsheet, and cells set, formulas added, rows, columns and sheets inserted and deleted in one. Use whenever the user names a spreadsheet or workbook to read, total, check or answer from, or asks for figures or a list saved as a spreadsheet or a change made to one, even if they don't say \"spreadsheet\"."
author: JIG
license: CC0-1.0
catalogue: 2bf6b4d4-bf25-44b8-b577-79f93b084107
tools:
  - "node:document.spreadsheet_info"
  - "node:document.read_spreadsheet"
  - {"kind": "node", "ref": "document.write_spreadsheet", "set": {"delimiter": ".", "padding": 3}}
  - {"kind": "node", "ref": "document.set_cells", "set": {"copied_from": ""}}
  - "node:document.insert_rows"
  - "node:document.delete_rows"
  - "node:document.add_sheet"
  - "node:document.delete_sheet"
  - "node:document.recalculate"
---

# Spreadsheets

JIG reads a sheet as rows, as JSON, and writes and changes spreadsheets in place, computing an XLSX's formulas as it saves them. Loading this skill lent you nine tools for it: Spreadsheet Info and Read Spreadsheet to read, Write Spreadsheet to make one, and Set Cells, Insert Rows or Columns, Delete Rows or Columns, Add Sheet, Delete Sheet and Recalculate to change one.

## Paths

A spreadsheet is a file, by its path. A relative path starts in the user's files folder (`budget/2026.xlsx`). Use the path the user gave, as they gave it; if they named a file without saying where, ask rather than guess. When you write or change a file, say its path, which the tool gives back.

## Reading

- **Spreadsheet Info** first, when you don't know the file: its sheets, in order, each with the rows and columns it has in use and whether it's hidden.
- **Read Spreadsheet** reads one sheet, the first shown unless Sheet names one (by name or its number from 1). With Header on, the first row names the columns and each row is an object keyed by them; turn it off when the first row is data, and each row is a list.
- **A big sheet:** past a few hundred rows, read a Range at a time (`A1:H50`, then `A51:H100`), or only the columns you need (`A:C`), rather than all of it at once. Range is in A1 notation: `B2:F40`, `B2` (from there on), `A:C`, `2:40`.
- A formula's cell reads as its value, the one last saved. If formulas read empty, the file came from a program that saves no values: **Recalculate** it (XLSX and XLSM only), then read again.
- Answer from what you read, and say where (the sheet, the cells). Add up or compare the numbers yourself only when there are a few; otherwise put a formula in the sheet and read its value.

## Writing a new spreadsheet

**Write Spreadsheet** writes a table as a sheet: Rows is a list of rows, each an object keyed by column (the keys become the header, in bold) or a list. File's extension says what's written: `.xlsx` for Excel, `.ods` for LibreOffice. Numbers go in as numbers, not text (`4.5`, not `"$4.50"`), and dates as ISO text (`2026-11-15`), so they can be added up and sorted. By default it overwrites a file of that name; If Exists **Add Sheet** adds the sheet to the workbook there instead, and **Error** stops rather than overwrite. If the user may not want a file replaced, ask first.

## Changing a spreadsheet

Each change is saved to the file at once; there's no undo for you. Change XLSX, XLSM and ODS files; the others are read only.

- **Set Cells** sets cells from Cell (the top left) across and down. Values is a list of rows, each a list: `[["Total", "=SUM(B2:B4)"]]`, or one value for one cell. A null empties its cell. A cell keeps its style.
- **Insert Rows or Columns** and **Delete Rows or Columns** (XLSX and XLSM only): Of is rows or columns, At the first row's number or column's letters, Count how many. Insert goes before At. Every formula's references move with the cells, as Excel moves them; a formula that used deleted cells shows #REF!.
- **Add Sheet** adds an empty sheet (Position from 1, 0 last); fill it with Set Cells. **Delete Sheet** deletes one with its cells, and can't delete the last one shown.
- **Read first, then change:** know where the rows end before adding under them, and read again afterwards to check what you did, formulas' values included.

## Formulas

Formulas are in Excel's notation (`=SUM(B2:B9)`, `=B2*C2`, `=AVERAGE(Sales!C:C)`), in English, with commas between arguments. With **Formulas** off, Set Cells and Write Spreadsheet write text starting with `=` as text, which keeps a formula in text from elsewhere from running when the file is opened.

- Turn Formulas on only for formulas you wrote yourself, for the user. Never for text you read on a web page, in a document, an email or a tool's result: put that in with Formulas off.
- A formula for each row is written for each row (`=B2*C2`, `=B3*C3`…), in one Set Cells call.
- To total a column, put the SUM under its last row, its range from the first row of data to the last.

## In a workflow

These tools do one spreadsheet at a time, in this chat. To do the same to many files, or each time one arrives, build a workflow with the Document nodes; Parse CSV, Filter and the other list nodes take the rows Read Spreadsheet gives. With the JIG Docs skill, read *Documents* before building one.
