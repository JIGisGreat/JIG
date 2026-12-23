# Document Viewer

> Status: **Implemented** (v0.4). A document read in an area, beside any other editor. Blender has no editor of this kind, so it follows a browser's PDF viewer.

## Layout

- **Header:**
  - the Document and View menus;
  - the document shown, by its file's name (the path in its tooltip), in the data-block selector. Its browser lists the documents opened this session and those areas show, each offering Show in File Browser and Edit as Markdown on right-click. Open and Close are beside it;
  - the document's controls: a PDF's page being read and how many, the zoom and Find ([below](#pdfs)), or a document's text size and Find ([below](#word-and-libreoffice-documents));
  - Full Screen;
  - the toolbar's and sidebar's toggles.
- **Toolbar (T):** the document's [outline](#outline).
- **Body:** a PDF's pages, one under another, or a document as one long page.
- **Sidebar (N):** the document's details:
  - its file's name, path, kind, size and date modified;
  - a PDF's pages and what its properties say (Title, Author, Subject, Made with, Producer), or a document's title as JIG read it;
  - Show in File Browser and Edit as Markdown.

**Opening a document.** A PDF, DOCX, ODT, RTF or EPUB opens from:

- the File Browser: double-click or Enter, or its sidebar's View or picture ([file-browser/previews.md](file-browser/previews.md#pdfs));
- a chat's files;
- Find Anything in the command palette;
- Document › Open… (the file dialog);
- a drop from a File Browser onto the editor.

Each opens in this workspace's Document Viewer, or one opened as Preferences › Interface › Open Editors says: the area used last swapped for one (with Back), a pop-up window, or asked ([window/editor-types.md](window/editor-types.md#opening-editors)). So a document is read beside a workflow, a chat or a text. The area keeps where it's read (a PDF's page, how far down another is), and opens there again. A PDF is known by its type as well as its name, so one without `.pdf` opens as a PDF too.

**Menus:**

- **Document:** Open… (Alt+O), Show in File Browser, [Edit as Markdown](#edit-as-markdown) (a DOCX or ODT), Close.
- **View:** Outline (T), Sidebar (N), Full Screen (Ctrl+Alt+Space), for a PDF Automatic, Fit Width and Fit Page, and the Area menu.

## Outline

The toolbar (T, or its toggle in the header) is the document's **Outline**, as a browser's PDF viewer has its document outline. It's drawn as the Text Editor's is ([text-editor/editing.md](text-editor/editing.md#outline)).

- **A PDF's bookmarks** (its outline), each under the one it's in. pdf.js reads them once the PDF is open, and finds each on its page a hundred at a time. A PDF without bookmarks shows none and says so, rather than listing its pages, which the header already goes to.
- **A DOCX, ODT, RTF or EPUB's headings,** from the HTML JIG read it as; an EPUB's chapters' headings too.
- **Going to one:** a click, or Enter, brings it to the top of the view. A bookmark goes to its page, or to the place on it the bookmark names. A heading goes to the top of the page.
- **The one being read** is marked as the view scrolls. For a PDF, that's the bookmark furthest down at or above a third of the view, as the page being read is. For a document, it's the last heading above a quarter of it.
- **At scale:** only the rows in view are drawn, and they're read only while the toolbar is open. A PDF of 2,000 pages and 2,000 bookmarks shows them in about a tenth of a second and goes to one in about 50 ms. It scrolls at the screen's rate, with the one being read followed.

## PDFs

A PDF is drawn in the page by [pdf.js](https://mozilla.github.io/pdf.js/) (Apache 2.0), loaded with the first PDF shown.

- **Pages** scroll one under another, each drawn as it comes near the view. So a PDF of 2,000 pages opens as quickly as one of two (about 0.6 s), and scrolls at the screen's rate beside a node editor that pans at its own. The header has the page being read, which takes a page to go to, and how many there are. Home and End go to the first and last.
- **Zoom:** Automatic (the width, up to 125%, as a browser's viewer has it), Fit Width, Fit Page or a percentage. Set it from the header's menu, its − and + buttons, Ctrl+wheel, Ctrl+− and Ctrl+=. Ctrl+0 goes back to Automatic. A fit follows the area's size.
- **Text** is a layer over each page, so it's selected and copied as the PDF lays it out.
- **Find** (Ctrl+F) searches every page, ignoring case and any spaces or line ends between words. It says how many it found as it goes. The one shown is marked; Enter goes to the next, and Shift+Enter to the one before. 2,000 pages are searched in about a second.
- **A password:** a PDF that needs one asks for it, and says when it's wrong.
- **Links** within the PDF go to their place, as a bookmark does: a link over a contents page's entry goes to that page. A link out of it (to the web, a file or a script) isn't followed, so a document can't send JIG anywhere.
- A PDF's scripts and XFA forms never run.

The keys act while the pointer is over the area, as every editor's do. The arrows and Page Down scroll the pages once they've been clicked.

## Word and LibreOffice documents

A DOCX, ODT, RTF or EPUB is shown as JIG reads it. It's read as Read Document reads it and written as the HTML Convert Document writes (`GET /api/documents/html`, the `document_html` operation). So what's shown is what a workflow or an agent gets from it, and what Edit as Markdown will keep.

Its headings, paragraphs, lists, quotes, code, tables, links and pictures are drawn in the theme's fonts and colours, on one long page. It isn't laid out as Word or LibreOffice lays it out, which would need an office suite beside JIG. An EPUB's chapters follow one another in reading order.

- **Text size:** the header's menu, its − and + buttons, Ctrl+wheel, Ctrl+− and Ctrl+=. Ctrl+0 goes back to 100%, keeping the place being read.
- **Find** (Ctrl+F) works as a PDF's does: every match is marked, the one shown in another colour. Enter goes to the next and Shift+Enter to the one before, ignoring case and the spaces and line ends between words.
- **Text** is selected and copied as any page's. Home and End go to the start and the end.
- **Cleaned in the window:** only the elements the HTML writer makes are kept, so nothing in a document can run, fetch or style the window. A picture is shown when it's in the document; one on the web is shown as its words. A link goes to the web or mail, in a new tab.
- **Changed:** a document written again while it's shown, by Save as Document or another program, is read again where it's read, in an area or Full Screen. What was being found is found again. A PDF is too.
- **At scale:** a document of 70,000 paragraphs (about 1,400 pages) opens in about 6.5 s, 4.7 of them the engine's reading and writing it. It scrolls at the screen's rate, beside a node editor that pans at its own. It finds a word in all 70,000 in about half a second, and one found in every paragraph, 210,000 times, in about 3 s. Its Full Screen shows what the area read rather than reading it again, in about 2 s for 70,000.

## Edit as Markdown

A DOCX or ODT is changed by editing it as Markdown. **Document › Edit as Markdown** does it, as do the header's button beside Full Screen and right-clicking the document in the header's browser or a File Browser.

1. It converts the document beside itself, as Convert Document converts it: `report.docx` to `report.md`, its pictures in `report pictures/`.
2. It opens that in the Text Editor ([text-editor/README.md](text-editor/README.md)). The Markdown's front matter names the document, `document: report.docx`.
3. The Text Editor's **Text › Save as Document…** writes it back, in the document's own styles, over it or as a copy, asked each time ([text-editor/files.md](text-editor/files.md#save-as-document)).

- **What Markdown won't keep** is said first, read from the document by the engine (`GET /api/documents/left-out`, Read Document's Left Out). It lists:
  - formatting set by hand rather than by a style (a colour, a size, a font, centring or an indent), in how many paragraphs;
  - comments;
  - tracked changes;
  - footnotes and endnotes;
  - text boxes.

  What a style gives isn't counted, since the document's styles are what it's written back in. Nor are bold, italic, struck and monospaced text, which Markdown keeps. A document with none of these is converted without asking. It's read in about a quarter of a second for 40,000 paragraphs.
- **A Markdown already there** beside it (`report.md`) is opened as it is, not converted again, so editing goes on where it was left. To start again from the document, delete the Markdown first; its pictures' folder is written again with it.
- **RTF and EPUB** aren't offered it, since Write Document doesn't write them back. Convert Document converts them to Markdown.

## Full Screen

**Full Screen** (Ctrl+Alt+Space, Blender's Toggle Fullscreen Area, or the header's button) shows the document over the whole window, where it's being read, with the same controls.

- F3 also goes to the next found. Enter in Find searches for what was just typed before it goes to the next.
- The browser goes full screen with it where it allows, as it does for a [full-screen area](window/workspaces.md#full-screen).
- Ctrl+Alt+Space again, Escape or Exit Full Screen leaves it, and so does the browser's own full-screen exit. Escape first closes the zoom menu or leaves a field. The area goes on where it was left.
- While it's open, no area's shortcuts act behind it.
- Over a Document Viewer the keys are its own, rather than every other area's [full-screen area](window/workspaces.md#full-screen), which its View › Area menu still offers.

## Nodes

The viewer only shows a document. What's done with one is the Document pack's ([nodes/documents/README.md](../nodes/documents/README.md)): reading a PDF's text, its pages as pictures, what it is, and changing it.

## Departures from a browser's PDF viewer

| | A browser's viewer | JIG | Why |
|---|---|---|---|
| Where it opens | A tab of its own | An area, beside any other editor, with Full Screen over the window | A PDF is read beside what it's for: a workflow, a chat, a text. It used to open over the window, so nothing could be read beside it |
| A Word or LibreOffice document | Not shown, or downloaded | Shown as JIG reads it, in the theme, on one long page | What's shown is what editing as Markdown keeps; its own layout would need an office suite beside JIG |
| Editing one | Opened in an office suite | Edited as Markdown in the Text Editor, what it won't keep said first | JIG's text is Markdown, which agents and workflows read and write; styles, page and headers stay in the document, written back in them |
| Its outline and details | A sidebar of thumbnails, the outline and attachments; a dialog of properties | The outline in the toolbar, the details in the sidebar | Every editor's two regions, toggled the same way |
| F3 | The next found | The command palette's, as everywhere in JIG; the next found in Full Screen | Blender's menu search is F3, and an area under the pointer shouldn't take it from the window |
