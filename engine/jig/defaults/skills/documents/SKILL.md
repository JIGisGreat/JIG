---
id: documents
name: Documents
description: "Read, write, convert and make documents and PDFs: a Word (DOCX), LibreOffice (ODT), RTF, HTML, EPUB, PDF, Markdown, Fountain or text file read as Markdown, a PDF's pages read or looked at as pictures, Markdown written as a DOCX, ODT or HTML file or laid out as a PDF, a screenplay in Fountain printed as a PDF, one format converted to another, and a Word or LibreOffice document changed in its own styles. Use whenever the user names a document or PDF to read, summarize, check or answer from, or asks for a report, letter or notes saved as a file, a PDF made, a script printed, a file in another format, or a Word or LibreOffice document changed, even if they don't say \"document\"."
author: JIG
license: CC0-1.0
catalogue: 2bf6b4d4-bf25-44b8-b577-79f93b084107
tools:
  - {"kind": "node", "ref": "document.read_document", "set": {"password": ""}}
  - {"kind": "node", "ref": "document.pdf_info", "set": {"password": ""}}
  - {"kind": "node", "ref": "document.read_pdf", "set": {"password": ""}}
  - {"kind": "node", "ref": "document.render_pdf_page", "set": {"password": ""}}
  - "node:document.write_document"
  - {"kind": "node", "ref": "document.convert_document", "set": {"password": ""}}
  - "node:document.make_pdf"
---

# Documents

JIG reads documents as Markdown and writes them from Markdown, so you read and write a document as you would a reply. Loading this skill lent you seven tools for it: Read Document, PDF Info, Read PDF and Render PDF Page to read, and Write Document, Convert Document and Make PDF to write.

## Paths

A document is a file, by its path. A relative path starts in the user's files folder (`reports/q3.docx`). Use the path the user gave, as they gave it; if they named a file without saying where, ask rather than guess. When you write a file, say its path, which the tool gives back.

## Reading

- **Read Document** reads anything: DOCX, ODT, RTF, HTML, EPUB, PDF, Markdown, Fountain or text, as Markdown with its headings, lists, tables and links. Its Pictures are the pictures in it, which you see if you can see pictures.
- **A PDF** has pages and no headings. For a long one, ask **PDF Info** how many pages it has, then **Read PDF** a few pages at a time with Pages (`1-5`, `6-10`), rather than all of it at once. A document locked with a password can't be read here: passwords are kept from models, so ask the user for a copy without one.
- Answer from what you read, and say where (the page, the heading). Don't fill a gap from what you'd expect the document to say.

## Reading a PDF as pictures

Read PDF gives a page's text, not how it looks. Draw the page with **Render PDF Page** and look at it when:

- Read PDF gives a page little or no text, or text that makes no sense: it's scanned, or its text is drawn as shapes.
- What matters is how it looks: a chart, a diagram, a photo, a form's boxes, a signature, a table whose columns the text runs together.

Draw one page at a time, those you need, at Resolution 150, or 300 for small print. Only a model that sees pictures can read one; if you can't, say so rather than guessing at the page.

## Writing

- **Write Document** writes Markdown as a DOCX, ODT or HTML file, chosen by File's extension: `.docx` for Word, `.odt` for LibreOffice, `.html` for a page. Write the Markdown as you would a reply: a `#` heading first (it's the title too), then paragraphs, lists and tables. A picture is `![what it shows](path)`, its path relative to Pictures From, or an image reference (`image:…`) from another tool.
- **Make PDF** lays Markdown out as a PDF, with Page Size (A4, or Letter when the user wants North America's), Margins, a Header on each page and Page Numbers. From is Markdown, unless the user gives Typst markup to make it from, or a screenplay. A `chart` fence, as you'd write one in a reply and not inside a list or a quote, is drawn as a chart where Chromium is installed (Preferences › System › Runtimes), and written as its code where it isn't; if you can't tell, put the numbers in a table beside it.
- **A screenplay** in Fountain (a `.fountain` file, or a script you write: scene headings like `INT. HOUSE - DAY`, characters' names in capitals over their lines) is made into a PDF by Make PDF From Fountain, laid out as scripts are printed, in Courier, on Script Page: Letter, or A4 when the user wants it. Its title comes from the script's `Title:`. Write the script itself, not Markdown.
- Both overwrite a file of that name. If the user may not want that, ask first, or give a new name.

## Changing a Word or LibreOffice document

A DOCX or ODT is changed by writing its Markdown back into it, so its styles, page, margins, headers and footers stay:

1. **Read Document** reads it. Its Left Out says what Markdown doesn't keep and so writing back loses: formatting set by hand rather than by a style, comments, tracked changes, notes and text boxes. If there's any, tell the user before writing over the document.
2. Change the Markdown as asked, and leave the rest as it was.
3. **Write Document** writes it, Template the document itself, so it's written in its styles. File is the document to replace it, which you do only when the user has said to, or a new name for a copy (`report (edited).docx`).

A Markdown file whose front matter names a document (`document: report.docx`, relative to the Markdown's folder) was made from it, by the Document Viewer's Edit as Markdown or by Convert Document. To write it back, Convert Document it To that document's format, its Template, To Folder and Name the document's, If Exists overwrite, again only when asked to replace it. The front matter isn't written into the document.

## Converting

**Convert Document** turns anything Read Document reads into DOCX, ODT, HTML, PDF or Markdown (To), a `.fountain` script into its printed pages on Letter as a PDF, beside the original unless To Folder says otherwise, and leaves the original as it is. By default it won't write over a file already there: say so, and offer another Name or to overwrite (If Exists).

## In a workflow

These tools do one document at a time, in this chat. To do the same to many files, or each time one arrives, build a workflow with the Document nodes, which also merge, split, rotate and encrypt PDFs and fill their forms. With the JIG Docs skill, read *Documents* before building one.
