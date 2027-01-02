# Spreadsheets

> Status: Implemented.

This page covers spreadsheets: reading a sheet's cells as rows, writing a table as a sheet, and changing a workbook's cells, sheets, rows and columns where it is. A spreadsheet is its file, by path, and a sheet's cells are rows, as [CSV's nodes](../data.md#csv) take them, so there's no spreadsheet socket type. Where these depart from n8n, and why, is in [Departures from n8n](README.md#departures-from-n8n).

## Reading spreadsheets

Spreadsheets are read by [calamine](https://github.com/tafia/calamine) (`python-calamine`, MIT). It reads **XLSX** and **XLSM** (Excel's), **XLSB**, the old **XLS**, and **ODS** (LibreOffice Calc's).

A cell's value is the one its spreadsheet program last computed and saved. So a formula's cell is its result, as the program showed it. These nodes write nothing, so they have no side effects, and an agent uses them without asking. They aren't cached, since the file can change.

- **Read Spreadsheet** (Path, Sheet, Header, Range → Rows, Columns, Sheets) gives a sheet's cells as a table, as Parse CSV gives one.
  - **Sheet** is a sheet's name, or its number from 1. Empty is the first sheet shown, passing over a hidden one. A sheet it hasn't is an error naming those it has.
  - With **Header** (on by default), the first row names the columns, as Parse CSV names them, and each row is an object keyed by them. Without it, each row is a list.
  - **Range** is the cells to read, in A1 notation, the sheet's own addresses: `B2:F40`, `B2` (from there to the end), `A:C` (whole columns) or `2:40` (whole rows). `$` is ignored. Empty is every cell in use.
  - **Sheets** lists the workbook's sheets.
- **Spreadsheet Info** (Path → Sheets, Sheet Names, Format, Metadata) says what a workbook is:
  - each sheet's name, the rows and columns it has in use, and whether it's hidden;
  - its format, by extension;
  - its title, subject, author, description, `created` and `modified`, as saved in an XLSX's, XLSM's or XLSB's properties or an ODS's. They're empty for an XLS.
- **Values.**
  - A whole number is an integer, and any other a number.
  - Text is text, and `TRUE` and `FALSE` are true and false.
  - A date, or a date and time, is ISO text (`2026-11-15`, `2026-11-15T09:30:00`). A time is `09:30:00`. A duration is hours, minutes and seconds (`27:05:00`).
  - An error is its text (`#DIV/0!`). In an XLSX or XLSM, where calamine reads it as nothing, it's found in the sheet's own XML. So are Excel's newer `#SPILL!` and `#CALC!`, which calamine refuses: they're read from a copy in memory where they're `#N/A`, and shown as saved. A formula worked out from one sees `#N/A`.
  - An empty cell is nothing. A row with no cells is left out, as Parse CSV leaves out an empty line.
- **Load File** reads a spreadsheet's Contents as its first sheet as CSV: every cell in use, with true and false as words, as it reads a PDF's text. Text that starts as a formula would gets `'` before it, as CSV to String writes it ([data.md](../data.md#csv)), so the CSV saved and opened elsewhere doesn't run it. Read Spreadsheet is for another sheet, a range, or rows to work on.

A workbook with a password isn't read; the node says so. A sheet of 100,000 rows of six cells is read in about 0.7 s, half of it calamine, and Spreadsheet Info takes about 0.3 s.

## Writing spreadsheets

**Write Spreadsheet** (Rows, Folder, File, Sheet, Header, Formulas, If Exists → Path, Folder, File Name) writes a table as a sheet of an **XLSX** (Excel's) or an **ODS** (LibreOffice Calc's), by File's extension (`table.xlsx`).

Rows is a table, as Read Spreadsheet, Parse CSV and a model's JSON give one. It's written as CSV to String writes it ([data.md](../data.md#csv)):

- rows that are objects give the columns, in the order their keys first appear;
- with **Header** (on by default), the columns' names are written first, in bold;
- a row that's a list is written as it is.

**Sheet** is its name, Sheet1 when empty. It's held to Excel's rules for names: 31 characters at most, without `[ ] : * ? / \`.

- **Values.** A number is a number, and true and false are `TRUE` and `FALSE`. ISO text that's a date, or a date and time (`2026-11-15`, `2026-11-15T09:30:00`), is a date shown that way. A list or object is its JSON, and the rest is text. So Read Spreadsheet reads back what was written. An XLSX's cell holds 32,767 characters, as Excel's does; more is an error.
- **Formulas.** Text starting with `=` is text unless **Formulas** is on, because a table from a model or a web page could otherwise run a formula when the file is opened. With it on, the text is a formula in Excel's notation (`=SUM(B2:B9)`, `=Prices!C4*2`).
  - An XLSX's formulas are computed by [formualizer](https://github.com/PSU3D0/formualizer) (MIT or Apache 2.0), so their values are saved with them and Read Spreadsheet reads them. A formula it can't read stops the write before anything is written. A function it hasn't (`WEBSERVICE`, which it never runs) is `#NAME?` until the workbook is opened.
  - An ODS's formulas are written for LibreOffice to compute when it opens the file (`msoxl:`, its name for Excel's notation), with no value saved yet.
  - Either way, the spreadsheet program computes every formula again when it opens the file.
- **If Exists** is as Save Text has it, except that **Add Sheet** takes Append's place. Add Sheet adds the sheet to the workbook that's there: at the end, or in place of a sheet of its name, where that one was. When nothing is there, it makes a new workbook.
  - Adding to an XLSX rewrites it through `openpyxl` (MIT), which keeps its cells, styles, formulas, charts, pictures and comments, but not shapes, and computes its formulas again.
  - Adding to an ODS changes only its `content.xml`.

JIG writes a new XLSX's and an ODS's parts itself, since `openpyxl` and `odfpy` take seconds for ten thousand rows. 100,000 rows of six cells are written in about 1.2 s as an XLSX and 1.8 s as an ODS, and 100,000 formulas are computed in about 1.7 s more. Adding a sheet to an XLSX of that size takes about 11 s, as `openpyxl` reads and writes it whole.

Write Spreadsheet writes a file, so it has side effects, and an agent asks before using it. XLSM, XLSB and XLS aren't written.

## Changing spreadsheets

These nodes change a spreadsheet where it is, as the [Spreadsheet editor](../../editors/spreadsheet.md) does, through the same operations. So each has side effects, and outputs the file's path, to link on.

- **An XLSX or XLSM** is changed in its own XML, keeping every part it doesn't touch as it was, so styles, charts, pictures and macros stay. Then its formulas are computed by formualizer and their values saved, as Write Spreadsheet's are.
- **An ODS**'s cells and sheets are changed in its `content.xml`. Its formulas are left for LibreOffice to compute, since formualizer reads only XLSX. Its rows and columns aren't inserted or deleted.
- **XLSB and XLS** aren't changed.

**Sheet** is a name or a number from 1, and empty is the first shown, as Read Spreadsheet takes it. One change to a file waits for another to finish.

- **Set Cells** (Path, Sheet, Cell, Values, Formulas, Copied From → Path) sets Values from **Cell** (`B2`, the top left), across and down. Values is a table as Write Spreadsheet takes one, without a header, its values written as it writes them; or one value, for one cell.
  - A null clears its cell.
  - A cell keeps its style, and a date gets one that shows it as ISO text.
  - Setting a table's header cell renames its column, as Excel does.
  - **Formulas** is as Write Spreadsheet's.
  - **Copied From** (`C1`) is the cell the formulas were written for, the top left, when they're copied. Each formula's relative references move as far as Cell is from it, as pasting moves them: `=A1+$B$1` copied from C1 to D2 is `=B2+$B$1`. A reference moved off the sheet is `#REF!`. The editor's Paste sets cells this way.
- **Add Sheet** (Path, Name, Position → Path) adds an empty sheet at Position from 1, or last when 0. A name the workbook has, in any case, is an error.
- **Delete Sheet** (Path, Sheet → Path) deletes a sheet and its cells. Every reference to it becomes `#REF!`, as Excel has it. The last sheet shown can't be deleted.
- **Insert Rows or Columns** and **Delete Rows or Columns** (Path, Sheet, Of, At, Count → Path) insert Count rows or columns before row or column **At** (`5`, or `C` or `3`), or delete them from it.
  - Every reference to the cells that move moves with them, as Excel moves it: formulas in every sheet, defined names, charts' series, tables' formulas, and pivot tables' sources.
  - So does what's on the sheet: its merged cells (one shrunk to a cell is unmerged), conditional formats and validations (newer Excel's data bars and icon sets too), sparklines, links, filter, page breaks, ignored errors, protected ranges, column widths, tables, pivot tables, and comments with their boxes.
  - A range across the change grows or shrinks. A reference to cells deleted is `#REF!`, and what's only on them is taken out.
  - Pictures and charts stay where they're drawn.
- **Recalculate** (Path → Path) computes an XLSX's or XLSM's formulas and saves their values, for a file a program wrote without them, so Read Spreadsheet reads them.

**Sorting and filtering** are in [their own section](#sorting-and-filtering).

**Tables.** A table gains a column for each one inserted within it, and keeps an empty row when its data rows are deleted, as Excel's do.

**What's refused.** A change through a pivot table is refused, as Excel refuses it, and so is inserting what would push cells past the sheet's end. A formula formualizer can't read stops the change before anything is written. So do a few things in a workbook it doesn't take yet, such as a table whose header cells don't match its columns' names; the error names what it is.

A change to an XLSX of 100,000 rows of formulas takes about 2 s, half of it computing. Inserting a row takes about 4 s, as every formula is read again.

## Sorting and filtering

These change a workbook's data as the [Spreadsheet editor](../../editors/spreadsheet.md#sorting-and-filtering)'s Data menu and Insert Sheet from CSV… do, through the same operations. Each has side effects and outputs the file's path. **Range** is the cells in A1 notation (`A1:F200`), empty for every cell in use from A1. Sort Cells and Filter Sheet change an XLSX or XLSM; an ODS is refused.

- **Sort Cells** (Path, Sheet, Range, By, Header → Path) sorts the rows by **By**, columns in turn by letters or the header's name, `desc` after one for largest first: `C, Name desc`. Numbers, dates and TRUE or FALSE come before text, text ignores case, and empty cells come last; descending turns that round, empty cells still last, and ties keep their order. With **Header** (on by default) the first row stays. A row's cells move with their styles, and a formula's relative references to its own row move with it. Merged cells or an array formula in the range refuse it. A sheet's AutoFilter is applied again afterwards, so the rows it hides are the same ones, wherever they went; with a filter JIG can't read (Excel's by colour, say), each row stays hidden or shown as it moves.
- **Filter Sheet** (Path, Sheet, Range, Filters, Remove → Path) sets the sheet's AutoFilter on Range, its first row the header, and hides the rows that don't pass. **Filters** is by column (letters or the header's name): the values shown as they're shown in the cells, ignoring case (`{"C": ["Paris", "Lyon", null]}`, null for empty cells), or a condition in Filter Rows' operations (`{"D": {"operation": "greater", "value": 10}}`), where a number's greater or less is passed by numbers only, never text, or two joined by `any` or `all`; one read back (`{"conditions": […], "any": false}`) is taken as it is. Empty puts the filter's buttons on without hiding anything. **Remove** takes the filter off, showing every row. The filter is saved as Excel saves one, so a spreadsheet program opens the file filtered.
- **Import CSV** (Path, CSV, Sheet, Cell, Delimiter, Encoding → Path) brings a CSV or TSV into **Sheet** from **Cell**: a name the workbook hasn't, in any case, adds it last. Sheet is a name here, never a sheet's number: `1` adds a sheet named 1. An XLSX, XLSM or ODS takes one.
  - Delimiter and Encoding are found when empty: the delimiter as Parse CSV finds it ([data.md](../data.md#csv)), the encoding from a byte-order mark, else UTF-8, else Windows-1252.
  - A column of numbers is numbers, its first row aside, and one with a leading zero (`007`) stays text, as Parse CSV's Numbers decides. ISO dates become dates.
  - Text starting with `=`, `+`, `-` or `@` stays text, so the CSV can't run a formula once the file is opened. Empty lines are kept as empty rows.

On 100,000 rows of six columns, Sort Cells takes about 5 s, Filter Sheet about 3 s and Import CSV about 4 s.
