# Spreadsheet

> Status: **Implemented:** viewing and editing, sorting, filtering and bringing in a CSV. A spreadsheet file viewed and edited. It follows LibreOffice Calc, since Blender has no spreadsheet of this kind: Blender's Spreadsheet, which the [Database](database.md) editor follows, shows data.

## Layout

- **Header:** the Spreadsheet, Edit, Sheet, Data and View menus, and the workbook shown, by its file's name (the path in its tooltip), in the data-block selector. Its browser ([window/area-header.md](window/area-header.md#browsers)) lists the spreadsheets opened this session, Recent in the order opened. New, Open and Close are beside it.
- **Formula bar:**
  - the **Name Box**: the selected cell's name (`D4`). Typing another (`b1000`) and Enter goes to it, as Calc's does;
  - the cell's **contents**: a formula as written (`=C4*2`), or else its value. What's typed and Enter (or clicking away) sets the cell; Esc leaves it as it was.
- **Body:** the sheet's cells in a grid, drawing only those in view. Their values are as last computed and saved. A formula an XLSX or XLSM was saved without a value for, as a program that leaves computing to the reader saves it, is worked out as the sheet is read ([How it works](#how-it-works)). The column letters are above and the row numbers beside; the selected cell is marked and the selection shaded.
  - Columns are as wide and rows as tall as the file has them, and a hidden one isn't drawn. Cells are in their styles ([below](#styles)).
  - Numbers sit at the cell's end; `TRUE`, `FALSE` and errors (`#DIV/0!`) in its centre; text at its start. All sit at its bottom, unless the style says otherwise.
  - The grid runs left to right in a right-to-left language too, as a sheet's columns do.
  - Past ten million pixels, which is taller than a browser lays out, the scroll bar stands for the sheet scaled. So the last row, the 1,048,576th, is reached.
  - The sheets shown are tabs below the grid. A chart sheet's tab can't be chosen yet.
- **Looks:** the formula bar's fields are sunk and the cells clear, so the window's background shows. The sheets' tabs are padded.
- **Sidebar (N):**
  - the file's path and its format;
  - the sheet shown, and the rows and columns it has in use;
  - the workbook's properties: title, subject, author, description, created and modified;
  - its sheets, the hidden ones too, each shown by a click;
  - Show in File Browser.

**Opening a spreadsheet.** It opens from the File Browser (double-click or Enter on an XLSX, XLSM, XLSB, XLS or ODS), from Find Anything in the command palette, through Spreadsheet › Open… (the file dialog), or dropped from a File Browser onto the editor. Each opens in this workspace's Spreadsheet editor, or one opened as Preferences › Interface › Open Editors says ([window/editor-types.md](window/editor-types.md#opening-editors)). A CSV is text, and opens in the Text Editor; Sheet › Insert Sheet from CSV… brings one into a workbook ([below](#bringing-in-a-csv)).

**Menus:**

- **Spreadsheet:**
  - New…: an empty XLSX or ODS with one blank sheet, made where the file dialog says, and shown. It's the `POST /api/spreadsheets` endpoint, Write Spreadsheet's operation;
  - Open… (Alt+O);
  - Reload (Alt+R);
  - Save a Copy…: the file copied where the file dialog says, through the same operation as the File Browser's Copy;
  - Show in File Browser;
  - Close.
- **Edit**: Cut, Copy, Paste, Delete Contents, Edit Cell, Select All ([below](#editing)).
- **Sheet**: Insert Rows Above and Below, Delete Rows, Insert Columns Before and After, Delete Columns, Insert Sheet, Delete Sheet, Insert Sheet from CSV…, then every sheet, to show it.
- **Data**: Sort Ascending, Sort Descending, Sort…, AutoFilter (Ctrl+Shift+L) and Reset Filter ([below](#sorting-and-filtering)).
- **View**: Sidebar, and **Formulas** (Ctrl+`), which shows every formula as written in place of its value, as Calc's View › Show Formula. Formulas is a view option, set for the kind in Preferences or for the area.

| Key | Does |
|---|---|
| Click, drag, Shift+click | Select a cell, or the cells from one to another |
| Click a row's number or a column's letter | Select the row or column (Shift: the rows or columns to it) |
| Arrows, Tab, Enter | The next cell that way (Shift+Tab and Shift+Enter back; Shift+arrow selects to it) |
| Ctrl+arrow | To the edge of the cells in use that way |
| Page Up, Page Down | A screen up or down |
| Home, Ctrl+Home, Ctrl+End | The row's first cell, A1, the last cell in use |
| Ctrl+A | Every cell |
| Typing, F2, double-click | Edit the cell: typing replaces what's in it, F2 and a double-click change it. A dead key (é, ñ), an input method (中文) or an emoji picker opens the field first, so what's composed lands in it whole |
| Delete, Backspace | Delete the cells' contents |
| Ctrl+X, Ctrl+C, Ctrl+V | Cut, copy, paste |
| Ctrl++, Ctrl+- | Insert or delete the selection's rows, or columns when whole columns are selected |
| Ctrl+` | Formulas or values |
| Ctrl+Shift+L | AutoFilter on or off |
| N | The sidebar, in a file JIG can't change; in one it can, N is typed, as every letter is |

## Styles

An XLSX's or an ODS's cells are drawn as Calc draws them:

- in their fonts: bold, italic, underlined, struck through, their size against the workbook's own font's, and their typeface where it differs and this computer has it;
- in their text's and fills' colours;
- with their alignment across and up and down, wrapped where the file wraps them;
- in their **number formats**: `1234.5` in `#,##0.00` shows `1,234.50`, `0.25` in `0%` shows `25%`, a date in `d mmm yyyy` shows `15 Nov 2026`, and a section's colour (`[Red]`) colours it.

Rows are as tall as the file has them, and a hidden one isn't drawn. The formula bar and editing a cell show its value, not its format, as Calc's do.

**Where styles come from.** An XLSX's styles are read from its `styles.xml` and theme. Its number formats are worked out by the engine as Excel's codes say: sections for negatives, zero and text, conditions, thousands, percentages, exponents, fractions, dates, times and elapsed time, with months in English. A negative keeps its minus when it rounds to zero (`-0.0`), as Excel shows it. An ODS's text is shown as LibreOffice saved it.

**In JIG's theme.** Black text and white fills are left out, so a sheet reads in JIG's theme, dark too. A filled cell's text is black unless it has a colour. An XLSB's or XLS's cells show their values alone, since calamine reads them without styles.

## Editing

An XLSX, XLSM or ODS can be edited. An XLSB or XLS is shown as it is, with its changes greyed, saying why.

Each change is written to the file at once, through the engine's operation that its node runs, as the nodes write it ([nodes/documents/spreadsheets.md](../nodes/documents/spreadsheets.md#changing-spreadsheets)). An XLSX's formulas are computed and saved, and every part the change doesn't touch is kept, so styles, charts and macros stay. A cell set shows what was typed at once, and the file's computed values once the engine has them; a formula's value comes then.

- **A cell** is edited in place over it, growing with what's typed, or in the formula bar.
  - Typing replaces it, and an arrow sets it and moves.
  - F2 or a double-click changes what's in it, the arrows moving in the text.
  - Enter sets it and goes down, Tab goes across (Shift the other way), and Esc leaves it as it was.
  - What's typed is read as Calc reads it: `=` and more is a formula, in Excel's notation (`=SUM(B2:B9)`); TRUE and FALSE; a number (`1.5`, `-2`, `1e3`); an ISO date (`2026-11-15`), set as a date; or else text. A `'` first keeps the rest text (`'=1+1`). Empty clears it.
- **Delete Contents** (Delete or Backspace) empties the selected cells that are in use.
- **Rows and columns:** Insert Rows Above or Below puts as many empty rows there as are selected, and Delete Rows takes the selected rows out. Columns work likewise.
  - With whole columns selected, or every cell, Insert Rows is greyed, as Calc's is, since as many rows would push every cell off the sheet. Insert Columns is greyed likewise with whole rows selected. Delete Rows then empties the sheet.
  - References move as the nodes move them, and a reference to a deleted cell becomes `#REF!`.
  - An ODS's rows and columns aren't inserted or deleted, since the engine doesn't do that yet.
- **Sheets:** Insert Sheet puts an empty sheet after the one shown, named as Calc names one (Sheet2), and shows it. Delete Sheet deletes the one shown, and shows the one beside it. A workbook keeps one sheet shown. Right-clicking a sheet's tab shows that sheet and offers both.

**Right-clicking** the cells offers Cut, Copy, Paste and Delete Contents, Insert Rows Above, Delete Rows, Insert Columns Before and Delete Columns. Right-clicking a row's number or a column's letter offers its rows' or columns' items.

**Undo.** Each change is a step of the window's one history ([window/saving-and-undo.md](window/saving-and-undo.md#undo)), named for what it did (Edit Cell, Paste, Insert Rows). Ctrl+Z undoes it wherever the pointer is. A change the engine refuses leaves no step.

- The file's bytes are kept from before each change and after it, so a big workbook has fewer steps (256 MB in all).
- Undoing writes the bytes from before back, so a step comes back exactly, styles and the references a deletion made `#REF!` too. Redoing writes the bytes from after.
- Each writes only while the file is as the step left it. A change made to the file since, by a node or another program, is never written over: the step is refused with a message saying so, as the Video Sequencer's are ([sequencer.md](sequencer.md#editing)).
- One change to a file is made at a time, in the order made.

### Copying and pasting

- **Copy** (Ctrl+C) gives the clipboard the selected cells in use as text: a row a line, and a tab between cells, each as it's shown. So any program takes them. Text that starts as a formula would (`=`, `+`, `-`, `@`) gets `'` before it, as CSV is written ([nodes/data.md](../nodes/data.md#csv)), so pasting it into another spreadsheet doesn't run it; JIG pastes its own copies as they were.
- **Cut** copies them and empties them, as one step.
- **Paste** (Ctrl+V) puts what's on the clipboard from the selected cell, across and down.

Cells JIG copied come with their formulas, by Set Cells' Copied From. Their relative references move as far as they're pasted from where they were copied, as Calc moves them: `=C2*2` copied from D2 to D5 is `=C5*2`, and `$C$2` stays.

Only the cells that were formulas are pasted as formulas, so a copied cell of text starting with `=` stays text. The endpoint's Formulas takes a flag a cell for this, as a node gets with Formulas on for the formulas and off for the text. Text from elsewhere is read as typed, but text starting with `=` stays text, since a page's or a model's text could run a formula when the file is opened. A million cells are copied at most.

## Sorting and filtering

An XLSX's or XLSM's cells can be sorted and filtered, as Calc's Data menu does; an ODS's can't yet, and the Data menu says so.

**Sorting.** Sort Ascending and Sort Descending sort by the selected cell's column. Sort… asks for up to three columns, each ascending or descending, and whether the first row is the columns' labels. Either sorts the selected cells when more than one is selected, else the sheet's cells in use from A1; the quick sorts guess the labels as Calc does: a first row all text, bold or over a row that isn't.

- Numbers, dates and TRUE or FALSE come before text, text is in alphabetical order ignoring case, and empty cells come last. Descending turns the order round, empty cells still last. Rows that tie keep their order.
- A row's cells move together. A formula's relative references move with its row (`=B5*2` moved to row 2 is `=B2*2`), and references to the sorted cells from elsewhere stay where they point, as Calc's default has them.
- Rows keep their heights where they are. Merged cells or an array formula in the cells refuse the sort, saying so. An AutoFilter is applied again after the sort, so it shows the same rows.

**AutoFilter.** AutoFilter puts a filter on the same cells, its first row the header, each header cell with a button; again takes it off, showing every row. A column's button opens a list of its values as they're shown, each ticked, with (Empty), a search, Sort Ascending and Descending, and a condition (Filter Rows' comparisons: equals, contains, greater than…). The search looks through all the column's values, matching as the app's other searches do. A condition of greater or less than a number is passed by numbers only, as Calc's and Excel's are: a cell of text such as `n/a` never is.

Untick some, or give a condition, and OK hides the rows that don't match; the data stays as it is. Esc closes the list without changing anything (a search typed is cleared first), and the grid's keys do nothing while it's open. A filtered column's button is marked. Reset Filter shows every row, keeping the buttons.

The filter is **saved in the file**, as Excel and Calc save one (an XLSX's `autoFilter`, its rows hidden), so it's the same wherever the file is opened, and a node can set it. Each sort and filter is one undo step, as every change is.

## Bringing in a CSV

Sheet › Insert Sheet from CSV… picks a CSV (or TSV, or text) through the file dialog, then asks for the new sheet's name (the file's, by default), the **separator** (Find It, comma, semicolon, tab or bar) and the **encoding** (Find It, UTF-8, Windows-1252, UTF-16 or ISO-8859-1). The sheet is added last and shown.

- Find It reads the separator from the first lines, as CSV to String's Delimiter does ([nodes/data.md](../nodes/data.md#csv)), and the encoding from a byte-order mark, else UTF-8, else Windows-1252.
- A column whose values are all numbers is numbers, its first row aside, so a header doesn't decide; a number written with a leading zero (`007`) keeps the column text. ISO dates (`2026-11-15`) become dates.
- Text that starts as a formula would (`=`, `+`, `-`, `@`) stays text, so a downloaded file can't run `WEBSERVICE` or `HYPERLINK` once it's opened.

An XLSX, XLSM or ODS takes one. The Import CSV node can put one into a sheet the workbook has, from a cell.

## How it works

The engine reads the file and the editor holds the view. The selected cell, the sheet and the file are the area's. What's shown of the sheet comes from the engine a window at a time: `GET /api/spreadsheets/window` (the `spreadsheet_window` operation), 100 rows by 26 columns, asked for as the grid comes to them, a screen past the view ahead.

**Reading a sheet.** The first window reads the sheet whole: its values by calamine, as Read Spreadsheet reads them ([nodes/documents/spreadsheets.md](../nodes/documents/spreadsheets.md#reading-spreadsheets)), and its formulas, columns' widths, rows' heights and cells' styles from the file:

- an XLSX's or XLSM's sheet part, its shared formulas written out for each cell, and its `styles.xml`;
- an ODS's content, its OpenFormula shown in Excel's notation (`=SUM(A1:A3,Data!B2)`);
- for an XLSB or XLS, none of these, since calamine doesn't read them.

An XLSX or XLSM can be saved without its formulas' values, as openpyxl saves one. Those cells are worked out by `formualizer` from the whole workbook, in memory, the first time a sheet with them is read: the values it was saved with are kept, and the file is written only by a change. It adds about 0.7 s to opening a sheet of 100,000 formulas. An error a formula leaves is shown in its cell, `#SPILL!` and `#CALC!` among them ([nodes/documents/spreadsheets.md](../nodes/documents/spreadsheets.md#reading-spreadsheets)). Where the workbook can't be computed, the cells stay empty and the log says why. An ODS saved that way stays empty until it's computed elsewhere.

Each window brings its cells' styles and the text their number formats show. The sheet is kept, four workbooks at most, while its file's time and size hold, so the windows after the first read nothing from the file. A sheet of 100,000 rows of six cells opens in under two seconds, about one of them reading it (each cell styled too). Every window after takes a few milliseconds, and the grid draws the 600 or so cells in view.

**Following the file.** The file is followed as a Text Editor's is.

- A change to it that JIG announces (a node's, another area's, Set Cells') reads it again, and so does one the engine sees made outside JIG. The cells shown are kept until the new ones come, so the grid doesn't blink.
- A change announced for a folder it's in (one deleted or moved, or where a command ran) only asks whether the file's still there. So another file saved beside it reads nothing.
- A file deleted or moved away says it can't be read.

**Nodes and operations.** Viewing is reading, so it has no node of its own: Read Spreadsheet and Spreadsheet Info read what the editor shows. Every change the editor makes, a cell set, a row, column or sheet added or deleted, a sort, a filter or a CSV brought in, is an engine operation with a node ([nodes/documents/spreadsheets.md](../nodes/documents/spreadsheets.md#changing-spreadsheets)). Each has an endpoint (`POST /api/spreadsheets/cells`, `sheets`, `insert`, `delete`, `sort`, `filter` and `import`, `DELETE /api/spreadsheets/sheets`), so a workflow or agent can do what the editor does. The engine changes the file and computes its formulas (`formualizer`), and the editor reads it again as it reads any change. A change to a 100,000-row XLSX of formulas takes about 2 s, as the node's does. A filter column's list is `GET /api/spreadsheets/filter-values`, from the sheet kept: its first 10,000 values, or with `query` the first 10,000 it finds.

**At scale.** On 100,000 rows of six columns, sorting takes about 5 s, filtering about 3 s (half of it reading the sheet, kept after) and bringing in a CSV of as many rows about 4 s. The sheet's tabs say Working… meanwhile.

**How undo writes.** Undoing writes the bytes kept back through the File Browser's upload (`PUT /api/files/raw`), with `expect`: the hash the file must still have. That hash came with the bytes kept, in the one read (`GET /api/files/raw?sha256=true`), so the two are never different versions'.

## Departures from LibreOffice Calc

| Calc | JIG | Why |
|---|---|---|
| Black text and white fills drawn as they are | Left out, the cell in JIG's theme | A sheet reads in a dark theme too |
| Borders, merged cells and conditional formats | Not drawn | Values, fonts, colours and number formats first |
| Number formats in the locale's separators and month names | As the code is written (`.` and `,`), months in English | The engine works a format out without a locale |
| Text runs over into the empty cells beside it | Text is cut at its cell's edge | Each cell is drawn on its own, so only those in view are |
| Changes are kept in the document until it's saved | Each change is written to the file at once | Every change is an engine operation with a node, and a workflow or another area reads the file |
| Number formats read what's typed (`50%`, `1,5` in a comma locale, a date in the locale's order) | Numbers as `1.5`, dates in ISO | The editor sets values as Set Cells takes them; formats are later |
| Pasted text from elsewhere goes through Text Import, formulas computed | Text starting with = stays text | A page's or a model's text could run `WEBSERVICE` or `HYPERLINK` once the file is opened, as Formulas guards in the nodes |
| Copy gives a text cell's text as it is | Text starting with `=`, `+`, `-` or `@` is copied with `'` before it | Pasted into another spreadsheet, it would run as a formula there, as CSV to String's Formulas guards |
| Delete Rows, Delete Sheet and Paste over cells ask in some cases; Insert Cells and Delete Cells ask which way | Nothing asks; whole rows and columns only | Every change is undone exactly; the engine moves whole rows and columns |
| Sort Ascending without a selection takes the cells around the cursor | The sheet's cells in use from A1, or the selection | The engine knows the used area; an empty row in the data doesn't cut the sort short |
| AutoFilter's values matched as they are | As they're shown, ignoring case | The list shows what the cells show, as a filter written by Excel matches |
| Sort and filter an ODS | An XLSX's or XLSM's only | The engine changes an ODS's cells, not yet its rows' order or filter |
| Text Import asks for each column's type and where it goes | A new sheet, numbers decided per column, formulas kept as text | A downloaded CSV shouldn't run a formula; the node takes a sheet and cell |
| Letters type; the sidebar has no key | N toggles the sidebar only in a file JIG can't change | Typing must reach the cell; JIG's editors share N for the sidebar where nothing's typed |
