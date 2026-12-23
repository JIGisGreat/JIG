# PDFs

> Status: Implemented.

This page covers PDFs: making them with Make PDF, reading their text, information and pages, and changing them by merging, splitting, rotating, filling forms and encrypting. Where these depart from n8n, and why, is in [Departures from n8n](README.md#departures-from-n8n).

## Making PDFs

**Make PDF** (Text, From, Folder, File, Page Size, Script Page, Number Scenes, Margins, Header, Page Numbers, Font, Files From, Title → Path, Folder, File Name) makes a PDF through [Typst](https://typst.app/). It uses the `typst` wheel (Apache 2.0), which has the compiler in it, so it needs nothing installed. If Exists works as Save Text has it.

**From** says what Text is: Markdown, Typst or Fountain.

From **Markdown**, the text is parsed as Write Document parses it and written as Typst's markup. Its headings, lists, quotes, code, tables, links and pictures are kept. Anything Typst would read as markup (`#`, `$`, `*`, `//`) is kept as text.

- **The page.** Page Size is A4 (the default), Letter, Legal, A5 or A3. Margins is each margin's width in millimetres, 25 by default. **Header** is text at the top of each page. **Page Numbers** puts each page's number at its foot: alone (`3`, the default), of how many (`3 of 9`), or none. These, Font, and Fountain's Script Page and Number Scenes are folded in its **Page** panel ([panels](../../graph/nodes/menus-and-panels.md#panels)), which shows only what From uses.
- **Fonts.** The theme's: Tahoma for the text, Courier New for code and Garamond for quotes. Where the computer hasn't one, the nearest it has is used, and failing that one Typst has in it, so there's always one. **Font** names another for the text.
- **Pictures** and **Title** are found as Write Document finds them ([word-documents.md](word-documents.md#writing-documents)). A picture's relative path is from **Files From** (when empty, the folder it's written to), and it's fitted to the page's width.
- **Charts.** A `chart` fence at the top level is drawn as the chart, as wide as the text, by headless Chromium where it's installed. Where it isn't, or can't draw it, it's written as its code ([graph/charts.md](../../graph/charts.md#in-a-pdf)). In a `.typ` source it's an SVG in the pictures' folder, `chart-1.svg`.

**A .typ File** writes the **Typst source** instead, to change by hand. The page is set at its top, and its pictures are in a folder beside it named for it (`report pictures/picture-1.png`). With If Exists Error, nothing is written if a picture is there already, as with Convert Document's Markdown.

From **Typst**, Text is Typst's own markup, for full control. The page's inputs are hidden, as the source sets them.

- **Files.** It reads files only in Files From (when empty, the folder it's written to, which needn't be there yet). So `#image("chart.png")` is found there, and `../` can't leave it.
- **Packages.** A package (`#import "@preview/…"`) is downloaded from Typst's site into JIG's cache the first time, and read from there after, offline too. One that can't be downloaded fails, naming it and why.
- **Errors** say what Typst said and the line it's on.

From **Fountain**, Text is a screenplay ([editors/text-editor/fountain.md](../../editors/text-editor/fountain.md)). It's made into its [pages as printed](../../editors/text-editor/fountain.md#pages), the same pages the Text Editor's Reading shows (`fountain_pdf.py`):

- the title page comes first, then each page with its lines placed by column;
- scene headings are bold, and from the second page each page's number is at the top right;
- it's set in Courier Prime (the editor's own copy, its licence the SIL OFL, in `static/fonts/courier-prime/`), else the computer's Courier.

**Script Page** is **Letter** (the default), as scripts are in North America, or **A4**. The margins are in inches, as screenwriting programs keep them, so A4's extra height holds 59 lines to Letter's 55, and its narrower width comes off the right margin. **Title**, in its properties, is Title, else the title page's. Page Size, Margins, Header, Page Numbers, Font and Files From are hidden, and only a .pdf is written. A 150-page script is made in about 0.2 s.

**Number Scenes** (off by default) numbers a script's scenes in both margins, as the Text Editor's Reading does with View › Number Scenes. A number written on a heading is kept, and the rest are counted on from it ([editors/text-editor/fountain.md](../../editors/text-editor/fountain.md#scene-numbers)).

Make PDF writes a file, so it has side effects, and an agent asks before using it. A 32-page report is made in about 0.25 s, and 1,440 pages (a million words) in 11 s, most of it Typst laying them out.

## Reading PDFs

PDFs are read by [PDFium](https://pdfium.googlesource.com/pdfium/) (`pypdfium2`, Apache 2.0), the library Chrome reads them with. So what JIG reads of a PDF is what a browser shows. These nodes write nothing, so they have no side effects, and an agent uses them without asking. They aren't cached, since the file can change.

- **PDF Info** (Path, Password → Pages, Width, Height, Title, Author, Encrypted, Has Form, Metadata) says what a PDF is.
  - Width and Height are the first page's, in points of 1/72 of an inch (595 × 842 is A4, 612 × 792 Letter).
  - Metadata has every field: `title`, `author`, `subject`, `keywords`, `creator`, `producer`, `created` and `modified`, `version` (`1.7`), `encrypted` and `form`. Dates are ISO 8601 (`2024-03-01T09:30:00-05:00`), from PDF's own `D:20240301093000-05'00'`.
- **Read PDF** (Path, Pages, Password → Text, Page Texts, Page Numbers, Page Count) gives the text of a PDF's pages in reading order, as PDFium finds it.
  - Pages picks which, as a print dialog takes them: `1-3, 5, 8-` (8 to the end), in the order given. Empty is every page. A page past the end is an error saying how many there are.
  - Text is the pages' text, with a blank line between pages. Page Texts is a string for each page, for working a page at a time with For Each.
  - A scanned page has no text: draw it with Render PDF Page and give the picture to a model that sees.
- **Render PDF Page** (Path, Page, Resolution, Password → Image, Width, Height) draws a page as an [Image](../../graph/images/README.md): a PNG on white, as a viewer shows it, with its annotations and its form's fields as filled in.
  - Resolution is pixels an inch, 150 by default (A4 is 1240 × 1754), up to 600. A page that would be more pixels than Pillow's limit is refused before it's drawn, with a message to lower Resolution.
  - It's how a model reads a page's layout, pictures or scanned text ([ai/models/replies-and-embeddings.md](../../ai/models/replies-and-embeddings.md#images-in-messages)), and how a page is saved as a picture (Save Image).
- **Load File** reads a PDF's Contents as its text too: every page, as Read PDF's Text, with UTF-8 as its Encoding. So a PDF is read like any text file ([editors/file-browser/nodes.md](../../editors/file-browser/nodes.md)), as Load File reads a DOCX, ODT, RTF or EPUB as its Markdown ([Word and other documents](word-documents.md#reading-documents)). Read PDF is for a password, or for some of the pages.

**Passwords.** A PDF encrypted so that it needs a password to open is read with its Password, a secret input kept out of the log. Without one, the node fails saying the file needs a password; with a wrong one, it says so. A PDF encrypted only against changes or printing (an owner password) opens without one, and PDF Info's Encrypted says it's encrypted.

## Changing PDFs

PDFs are changed by [pypdf](https://pypdf.readthedocs.io/) (BSD). Each change is written into a new PDF, so these nodes have side effects: an agent asks before it uses one ([ai/tools/README.md](../../ai/tools/README.md)). Each outputs the new file's path, to link on. The original is left as it is.

They write as Compress and Encrypt do:

- **To Folder**: when empty, the PDF's own.
- **Name**: `.pdf` is added if it hasn't it. When empty, it's the PDF's name and a word (`report rotated.pdf`).
- **If Exists**: Error by default; Overwrite to change a PDF in place (Name its own); or Number.

The nodes:

- **Merge PDFs** (Paths, To Folder, Name, Password → Path) puts PDFs' pages one after another, in Paths' order (a list, as List Folder gives), with their bookmarks and forms. It writes into the first PDF's folder, as `report merged.pdf`.
- **Split PDF** (Path, Pages Per File, To Folder, Password → Paths, Count) cuts a PDF into PDFs of that many pages, the last with what's left. They go into a folder beside it named for it, each named for its pages, `report 01.pdf` or `report 01-03.pdf`, the numbers as wide as the last so they sort. With If Exists Error, none is written if any is there.
- **Extract Pages** (Path, Pages, …) keeps the pages picked, as Read PDF picks them, in the order given. So it takes pages out, reorders them and repeats them: `3, 1-2` is page 3, then 1 and 2, written as `report pages 3,1-2.pdf`.
- **Rotate Pages** (Path, Angle, Pages, …) turns pages 90° clockwise, 180° or 90° counter-clockwise, as a viewer turns them. Empty Pages is every page.
- **Set PDF Metadata** (Path, Changes, Fields, …) sets the metadata PDF Info reads: title, author, subject, keywords, creator, producer, created and modified. They're set by the fields picked as sockets, or by Changes, as an Update node's are ([graph/nodes/item-lists.md](../../graph/nodes/item-lists.md#field-lists)). An empty or null one is removed. Dates are ISO 8601 (`2024-03-01T09:30:00-05:00`).

**Passwords.** A change opens a PDF with its Password, as the reading nodes do: either its password or its owner password. An encrypted PDF is written encrypted as it was. The same passwords open it, each with the rights it had, so a change never leaves it open, nor locks out whoever was given its password. Encrypt PDF changes them. Merge PDFs takes one Password for every PDF, and is encrypted as the first encrypted PDF was.

### Forms

- **Read PDF Form** (Path, Password → Values, Fields) reads a PDF's form.
  - Values has the fields' values by their full names (`address.city`).
  - Fields has each field's name, type (`text`, `checkbox`, `radio`, `choice`, `button` or `signature`), value and options.
  - A checkbox's value is true or false. A radio group's is the name of the button that's on (empty for none). A list that takes several is a list, and the rest are text.
  - It's empty when the PDF has no form. It changes nothing, so it isn't cached and has no side effects.
- **Fill PDF Form** (Path, Values, Flatten, … → Path) sets the fields Values names and leaves the rest as they were. Values is as Read PDF Form gives them, so its Values can be changed and given back. A field it hasn't, or a radio group's button it hasn't, is an error naming what there is. **Flatten** draws every field into its page as it shows, by PDFium, as a viewer draws it, and drops the form, so nothing can be changed: for a PDF to send.

### Encryption

**Encrypt PDF** (Path, New Password, Owner Password, Allow Printing, Allow Copying, Allow Changes, To Folder, Name, Current Password → Path) encrypts a PDF with AES-256, which every current viewer opens. The three Allows are folded in its **Permissions** [panel](../../graph/nodes/menus-and-panels.md#panels).

- **New Password** opens it with the rights allowed. **Owner Password** opens it with every right.
- **Without an Owner Password,** one is made up when a right is taken away, so New Password can't give it back.
- **Without either password,** it opens without one but keeps its rights.
- **With neither and every right,** it's written unencrypted: a password taken off (`report decrypted.pdf`).

A viewer keeps to the rights; a program need not, so they aren't protection.
