# Skills for documents, charts and data

> Status: Implemented (`engine/jig/defaults/skills/`).

These skills ship with JIG, in *Utilities*, and teach a model to work with the user's files and data: charts in a reply, documents and PDFs, spreadsheets, and the database.

## The Charts skill

Shipped with JIG (`engine/jig/defaults/skills/charts/`), in *Utilities*: it teaches a model to draw a chart in its reply as a `chart` fence of ECharts options, which JIG draws wherever it shows Markdown ([graph/charts.md](../../graph/charts.md#in-markdown)). It lends no tools, since the chart is the reply's own text. JIG's Assistant has it, and any agent can be given it.

- **When:** its description asks for it when numbers would read better as a picture (a trend, a comparison, shares of a whole, places) or the user asks for a chart; its instructions add not for one or two numbers, and a sentence saying what the chart shows.
- **How:** one JSON object per fence, the rows in a `dataset` read column by column, what JIG gives (colours, the tooltip, margins) left out, templates rather than functions, a few hundred points at most and nothing made up; then each kind's series, and a map's names as Natural Earth has them. Its examples are charts, which an engine test checks.
- **Beyond a reply:** the Chart node and a widget's Chart, read in the docs with the JIG Docs skill.

The Widgets skill's description sends a chart alone here. `npm run model-tools` asks for a chart of six months' sales.

## The Documents skill

Shipped with JIG (`engine/jig/defaults/skills/documents/`), in *Utilities*: it teaches a model to read, write, convert and make documents and PDFs ([nodes/documents/README.md](../../nodes/documents/README.md)), and lends Read Document, PDF Info, Read PDF, Render PDF Page, Write Document, Convert Document and Make PDF while it's loaded. JIG's Assistant has it, and any agent can be given it.

- **When:** its description asks for it whenever the user names a document or PDF to read or answer from, or wants a report, letter or notes saved as a file, a PDF made or a file in another format.
- **Reading:** paths as the user gave them, asked for rather than guessed; Read Document for any format; a long PDF a few pages at a time after PDF Info; answers from what was read, saying where. A password is secret, so a model can't give one: the reading tools lend it set empty, and the skill says to ask for a copy without one.
- **As pictures:** a page drawn with Render PDF Page and looked at when Read PDF finds little or no text (scanned) or when how it looks matters (a chart, a form, a signature, columns run together), one page at a time, and said when the model can't see.
- **Writing:** Write Document by the extension, Markdown as a reply's; Make PDF's page settings, a chart drawn where Chromium is installed, with a table beside it if unsure; a screenplay written in Fountain and made From Fountain, on Letter or A4; Convert Document's If Exists; and a workflow of the Document nodes for many files or the rest of what they do.
- **Changing a Word or LibreOffice document**, the round trip the Document Viewer's Edit as Markdown and the Text Editor's Save as Document make ([editors/document-viewer.md](../../editors/document-viewer.md#edit-as-markdown)): read with Read Document, what its Left Out names told to the user first; the Markdown changed; and written with Write Document, the document its Template, over it only when the user has said so, else as a copy. A Markdown whose front matter names a document is written back by Convert Document, Template, To Folder and Name the document's.

`npm run model-tools` asks it to answer from a DOCX, read a scanned invoice, convert the DOCX to ODT and make a PDF.

## The Spreadsheets skill

Shipped with JIG (`engine/jig/defaults/skills/spreadsheets/`), in *Utilities*: it teaches a model to read, write and change spreadsheets ([nodes/documents/spreadsheets.md](../../nodes/documents/spreadsheets.md#reading-spreadsheets)), and lends Spreadsheet Info, Read Spreadsheet, Write Spreadsheet, Set Cells, Insert Rows or Columns, Delete Rows or Columns, Add Sheet, Delete Sheet and Recalculate while it's loaded. It's a skill of its own, not the Documents skill's, so neither lends tools the other's job doesn't need. JIG's Assistant has it, and any agent can be given it.

- **When:** its description asks for it whenever the user names a spreadsheet or workbook to read, total or answer from, or wants figures or a list saved as one or a change made to one.
- **Reading:** Spreadsheet Info first for a file it doesn't know; a big sheet a range at a time; Recalculate when formulas read empty; answers from what was read, saying the sheet and cells, and a formula in the sheet rather than its own sums of many numbers.
- **Writing and changing:** numbers as numbers and dates as ISO text; If Exists before overwriting; each change saved at once, so read first and read again after; references moving with inserted and deleted rows.
- **Formulas:** in Excel's notation, with **Formulas** on only for formulas the model wrote for the user, never for text read from a page, a document or another tool, which could otherwise run when the file is opened. Set Cells is lent with Copied From set empty, the editor's alone.

`npm run model-tools` asks it which region sold the most, to add a Total row of formulas, to delete a row (the totals following it) and to write a new spreadsheet.

## The Database skill

Shipped with JIG (`engine/jig/defaults/skills/database/`), in *Utilities*: it teaches a model to keep, find and link records in the user database as a graph ([architecture/database/records.md](../../architecture/database/records.md#edges)), and lends List Tables, List Records, Get Record, Query, Search Records (By Text, since a model can't give a vector), Create Record, Get Related, Relate Records and Unrelate while it's loaded. JIG's Assistant has it, and any agent can be given it.

- **When:** its description asks for it whenever the user wants something kept or looked up in the database, records linked, or what's connected to what, even without saying "database".
- **Records:** ids used as a tool gave them, never made up; List Tables first; a person, place or topic looked for before it's added, so there aren't two; dates and links tagged so they stay typed.
- **Edges:** who wrote what is an edge, not a field, so a question about it follows edges; named for what they mean, read from From to To, and the user's own names reused; Get Related before relating the same two again; following them by Get Related or by Query's arrows.
- **Finding:** Query for what only reads, values as variables, few fields and a limit; Search Records where a field has a search index. Its queries are run by an engine test as written.
- **Memory and what it can't reach:** an agent's `memory` and its `about` and `follows` edges, read by Get Related, written by Remember; nothing in `system`, and nothing deleted but edges.

`npm run model-tools` asks it to link a person to a note it has to find, which notes they wrote, and to take one link out and keep the note.
