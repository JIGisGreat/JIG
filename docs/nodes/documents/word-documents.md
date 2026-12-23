# Word and other documents

> Status: Implemented.

This page covers reading documents as Markdown with Read Document, writing Markdown as a document with Write Document, and converting between formats with Convert Document. Markdown here is GitHub's: the Text Editor, chat and the other Markdown views draw it, and models read it well. Where these depart from n8n, and why, is in [Departures from n8n](README.md#departures-from-n8n).

## Reading documents

**Read Document** (Path, Password → Markdown, Title, Format, Pictures, Picture Names, Left Out) reads a document's text as Markdown. Format says what it was read as, which goes by the file's extension:

- **DOCX** (Word's) is read by `python-docx` (MIT).
- **ODT** (LibreOffice's) is read from its XML.
- **RTF** is read by JIG's own reader (`from_rtf.py`), as Word, WordPad, TextEdit and LibreOffice write it.
- **HTML** is read as a browser lays it out, with scripts and styles left out.
- **EPUB** is read by EbookLib (AGPL), its chapters in reading order as HTML.
- **PDF** gives its text, as Read PDF's Text does, with Password if it needs one. A PDF has no headings or lists to read, only lines.
- **Markdown**, **Fountain** (a screenplay's, [editors/text-editor/fountain.md](../../editors/text-editor/fountain.md)) and **text** files are read as they are.

Anything else (an old `.doc`) is an error naming what it reads.

**What's kept:** headings, paragraphs, bold, italic, struck and monospaced text, links, line breaks, bulleted and numbered lists within lists, quotes, code blocks and tables.

- A heading is found by its style (Heading 1 to 6, or a style's outline level).
- A quote or code is found by its style's name (Quote, Preformatted).
- A word processor's list is found by its numbering.
- A merged cell's text is in its first cell.
- Title is the document's metadata's title, else its first heading.
- Footnotes, comments, headers and footers are left out.

**Left Out** says what Markdown leaves out of a DOCX or ODT, read from the document (`documents/left_out.py`). Each kind comes with how many there are: `[{"what": "comments", "count": 3}]`. The kinds are:

- `formatting`: paragraphs with formatting set by hand rather than by a style (a colour, a size, a font, centring, an indent);
- `comments`;
- `changes`, tracked;
- `notes`, footnotes and endnotes;
- `boxes`, text boxes.

What a style gives isn't counted, nor what Markdown keeps, nor a font or size Word writes again as the run's style has it. A paragraph inserted or deleted with changes tracked is one change, as Word's Reviewing counts it. Left Out is empty for other formats, and read only when it's used. The Document Viewer's Edit as Markdown says it before converting ([editors/document-viewer.md](../../editors/document-viewer.md#edit-as-markdown)).

**Pictures.** A picture is `![its description](picture-1.png)` in the Markdown. Pictures are named in the order found, each once. **Pictures** gives them as [images](../../graph/images/README.md) in that order, named by Picture Names, and is read only when it's used.

- **To keep a document as Markdown with its pictures,** convert it with Convert Document ([below](#writing-documents)). Or save the Markdown with Save Text, and each picture with Save Image by its name in the same folder, where the Text Editor shows them.
- **An HTML page's pictures** are found in its folder, as a browser finds them. One on the web, or outside the page's folder, keeps its address and isn't read.
- **A picture JIG can't read** (an EMF drawing) is named in the Markdown but not in Pictures.

Read Document writes nothing, so it has no side effects, and an agent reads documents without asking. A 400-page DOCX is read in about a second, and ODT, RTF, HTML and EPUB in under half a second.

**Load File** reads a DOCX, ODT, RTF or EPUB's Contents as its Markdown too, as it reads a PDF's text.

## Writing documents

**Write Document** (Markdown, Folder, File, Template, Pictures From, Title → Path, Folder, File Name) writes Markdown as a **DOCX**, an **ODT** or an **HTML** page, by File's extension (`report.docx`). If Exists works as Save Text has it.

Markdown is parsed as GitHub has it, by `markdown-it-py` (MIT) with `mdit-py-plugins` for task boxes and front matter. It's written by `python-docx`, `odfpy` (Apache 2.0) and JIG's own HTML. It keeps headings, paragraphs, bold, italic, struck and inline code, links, line breaks, lists within lists (each starting at its own number), task boxes (☐ and ☑), quotes, code blocks, rules and tables, whose first row is a heading. HTML in the Markdown is read as an HTML page is, and a `chart` fence is written as its code.

- **Styles.** A DOCX is in Word's own styles: Heading 1 to 6, Quote, List Paragraph, Table Grid, and Code, made when it's missing. An ODT is in LibreOffice's: Heading 1 to 6, Text Body, Quotations, Preformatted Text, Table Heading and Contents. So changing a style in Word or LibreOffice changes every use of it, and Read Document reads them back as the same Markdown.
- **Template** is a document whose styles, page size, margins, headers and footers the new one is written in, its own text left out. It's a DOCX or DOTX for a DOCX, an ODT or OTT for an ODT, and for HTML a page whose `<style>`s and style sheets are taken in place of JIG's plain one. A style the template hasn't is added.
- **Pictures.** `![a description](chart.png)` is put in the document, fitted to the page's width, its description kept as the picture's alternative text. Its address is one of:
  - a path, relative to **Pictures From** (when empty, the folder it's written to);
  - an image reference (`image:<id>`, from Load Image or a model);
  - a `data:` address.

  A picture on the web isn't fetched: an HTML page keeps its address, and a DOCX or ODT has its description in its place. The same goes for a picture that isn't found or can't be read (an SVG). An HTML page has its pictures in it, so it's one file that stands alone.
- **Title**, in the document's properties (HTML's `<title>`), is Title, else the front matter's `title`, else the first heading. Front matter isn't written.

**Convert Document** (Path, To, To Folder, Name, Template, Password → Path) reads a document as Read Document does: DOCX, ODT, RTF, HTML, EPUB, PDF, Markdown, Fountain or text. It writes it as To says:

- **DOCX**, **ODT** or **HTML**;
- **PDF**, as [Make PDF](pdfs.md#making-pdfs) makes one, on A4 with page numbers. A Fountain script's is made as Make PDF makes one From Fountain, on Letter;
- **Markdown**.

It writes into To Folder (when empty, the document's own) as Name (when empty, its name with the new extension). If Exists is Error by default. A document can't be converted over itself.

- **Its pictures go with it.** Converted to Markdown, they're saved in a folder beside it named for it, `report pictures/picture-1.png`, and linked there, so the Text Editor shows them. With If Exists Error, nothing is written if a picture is there already.
- **A PDF's, a script's and a text file's text** is written as paragraphs, with nothing in it read as Markdown.
- **A DOCX or ODT converted to Markdown** is named in its front matter, from the Markdown's folder (`document: report.docx`), so what it was made from is known when it's written back. Write Document leaves front matter out.

Both nodes write a file, so they have side effects, and an agent asks before using them. A 1,400-page document (690,000 words) is written in about 1.9 s as a DOCX, 0.9 s as an ODT and 0.3 s as HTML.
