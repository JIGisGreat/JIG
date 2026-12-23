# Documents

> Status: **Implemented**: reading documents as Markdown, writing and converting them, making PDFs, reading and changing PDFs, and reading, writing and changing spreadsheets. PDFs and Word and LibreOffice documents are seen in the Document Viewer ([editors/document-viewer.md](../../editors/document-viewer.md)), and spreadsheets are seen and edited in the Spreadsheet editor ([editors/spreadsheet.md](../../editors/spreadsheet.md)).

The Document pack's nodes read, write and change documents: Word and LibreOffice documents, PDFs and spreadsheets. They're in the Document menu (`nodes/documents/`, in the Document category). How a node is written is [graph/nodes/README.md](../../graph/nodes/README.md), and every pack is listed in [packs.md](../packs.md).

**A document is its file**, given by path, relative to the files folder as file nodes' paths are. Its text is a string, so the text nodes, prompts and agents take it as it is. There's no document socket type.

**Where the code is.** The nodes work over `engine/jig/documents/` and, in `engine/jig/`, `pdfs.py`, `pdf_edits.py`, `pdf_forms.py`, `spreadsheets.py`, `spreadsheet_writing.py` and `spreadsheet_editing.py`, with an operation for each node. Other parts of JIG use the same reading:

- the File Browser shows a PDF's first page and what it is ([editors/file-browser/previews.md](../../editors/file-browser/previews.md#pdfs));
- the Document Viewer shows a PDF whole, and a DOCX, ODT, RTF or EPUB as Convert Document writes it as HTML ([editors/document-viewer.md](../../editors/document-viewer.md#word-and-libreoffice-documents));
- charts in a PDF are drawn by the Layout Editor's renderer ([graph/charts.md](../../graph/charts.md#in-a-pdf)).

**Agents** read, write, convert and make documents with the Documents skill, and read, write and change spreadsheets with the Spreadsheets skill. Each skill lends them its nodes ([ai/skills/documents-and-data.md](../../ai/skills/documents-and-data.md#the-documents-skill), [the Spreadsheets skill](../../ai/skills/documents-and-data.md#the-spreadsheets-skill)).

## Its pages

- [Word and other documents](word-documents.md): Read Document, which reads DOCX, ODT, RTF, HTML, EPUB, PDF and text as Markdown; Write Document; and Convert Document.
- [PDFs](pdfs.md): making PDFs with Typst, from Markdown, Typst or a screenplay; reading their text, information and pages; and merging, splitting, rotating, filling and encrypting them.
- [Spreadsheets](spreadsheets.md): reading XLSX, ODS and other workbooks, writing a table as a sheet, and changing cells, sheets, rows and columns where they are.

## Departures from n8n

Blender has no documents, so these nodes follow n8n's, the workflow tool with the most of them.

| Behaviour | n8n | JIG | Why |
|---|---|---|---|
| A PDF as a value | Extract From File gives its text, and the file as a binary item | A path, its text as a string, and a page as an image | A document is its file, as every file node has it, and text and images are what models and the other nodes take |
| Reading text | PDF.js, a page's text items joined | PDFium's text in reading order, a page at a time | It's what Chrome reads PDFs with, and it runs in the engine without a JavaScript runtime |
| Changing PDFs | Not built in: a community node or a call to a service | A node a change, each writing a new file | Merging, splitting and filling forms are what people do with PDFs most, and they need no service |
| Reading a Word or LibreOffice document | Extract From File reads text from a few formats; others through a service | Read Document, every format to Markdown, its structure and pictures kept | Markdown is what models, chat and the Text Editor read, and a heading or table is lost in plain text |
| A document's pictures | Left out | Named in the Markdown, and given as images when asked for | A model that sees reads them, and Save Image keeps them beside the Markdown, so the node writes nothing |
| Writing a document | Convert to File writes a few formats from items; DOCX through a service | Write Document, Markdown to DOCX, ODT or HTML in a template's styles, and Convert Document between formats | Markdown is what models and people write, and a template keeps a house style |
| Making a PDF | Not built in: a service, or HTML printed by a browser | Make PDF, Markdown laid out by Typst on the page set, or Typst written by hand | Typst runs in the engine with nothing to install, and its markup is what to write for full control |
| A spreadsheet | Extract From File reads a sheet's rows, each an item; Convert to File writes them | Read Spreadsheet's rows, a list of objects as Parse CSV gives, a sheet and a range picked, and Write Spreadsheet's sheet, added to a workbook or a new one | Rows are a JSON value every list node and model takes, as CSV's are |
| Changing a spreadsheet | Not built in: a service, such as Google Sheets' or Microsoft 365's nodes | A node a change, the file changed where it is, its formulas computed and references moved | A workbook on disk is what a workflow and the Spreadsheet editor change, and needs no account |
| A formula in a cell | Written as text | Text, unless Formulas is on, and then computed so its value is saved | A table from a model or a web page mustn't run a formula when it's opened |
| A form's values | By a service's own field ids | By the fields' full names, as Read PDF Form gives them, a checkbox true or false | Read PDF Form's Values go back into Fill PDF Form as they are, and a model fills JSON it has seen |
