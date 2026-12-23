# Files, encodings and documents

> Status: **Implemented.**

A text in the Text Editor is always a file on disk. This page covers how open texts are kept and follow changes made elsewhere, how a file's encoding is read and kept, saving a Markdown as a Word or LibreOffice document, and the nodes that do the same.

## Open texts

Open texts behave like open workflows ([node-editor/header-and-sidebar.md](../node-editor/header-and-sidebar.md#several-workflows)):

- Several can be open, and areas showing the same text share it.
- Unsaved changes are kept until the text is saved or closed. Closing one with unsaved changes asks first, and so does leaving the page.
- An area remembers the file it shows and opens it again after a reload. A new text that was never saved doesn't survive one.

**Changed elsewhere.** A workflow's Save Text, another tab or a File Browser can change an open text's file. It's handled as for a workflow changed elsewhere ([architecture/operations/how-it-works.md](../../architecture/operations/how-it-works.md#keeping-views-current)):

- A text with no unsaved changes is reloaded, with a message saying who changed it.
- One with unsaved changes gets a banner, with Reload. Saving replaces the other version.
- A file another program made something other than text (a picture, say) is treated the same way, whether or not there are unsaved changes: the banner, and a warning saying it can't be read as text, rather than the old text shown as if it were the file.

**Deleted elsewhere.** A text whose file is deleted or moved away, on its own or with its folder, closes with a message. Areas showing it move to another open text, as Close does. One with unsaved changes stays open instead, with a banner (with Save), and saving writes the file again.

**How changes are heard.** Changes JIG makes are announced, so open texts follow them at once. Changes made by another program, or in the Terminal, are heard too, since the file a Text Editor shows is watched ([architecture/file-watching.md](../../architecture/file-watching.md#whats-watched)). And as in Blender, a Text Editor still looks at its text's file when the pointer comes into it, for what isn't heard, and treats what it finds the same way.

Saving writes atomically, through the same operation as Save Text ([file-browser/nodes.md](../file-browser/nodes.md#saving)), so it's logged and announced like any change.

## Encodings

A text is read in its file's encoding and saved in it again. So a file JIG didn't write comes back byte for byte as it was, its byte-order mark and line endings included. The header shows the encoding, and the sidebar its full name.

- **Detected on reading.**
  - A byte-order mark says UTF-8 or UTF-16 (LE or BE).
  - Without one, text that's valid UTF-8 is UTF-8.
  - Anything else is read as **Western (Windows-1252)**, the most common other encoding for English and French. It's read as ISO-8859-1 instead when it has one of the five bytes Windows-1252 doesn't define.
  - A NUL byte in the first 8 KB means the file isn't text, so UTF-16 without its mark is read only when asked for.

  JIG doesn't guess beyond that. Latin code pages can't be told apart by their bytes, and guessing other scripts from short texts was wrong as often as right.
- **Reopen with Encoding** reads the file again as another encoding, for a guess that's wrong (a Cyrillic file shown as Windows-1252). It drops unsaved changes, as Reload does. Detect goes back to detecting it. The encoding asked for is kept when the text reloads because its file changed.
- **Save with Encoding** saves the text in another encoding, at once (a text never saved asks where first). It's saved in that encoding from then on.
- **A character the encoding doesn't have** (an emoji in a Windows-1252 file) stops the save with a message saying which and on what line, rather than writing a `?` in its place. Save it with another encoding, such as UTF-8.
- **The list:** UTF-8, with or without a BOM; UTF-16 LE and BE, written with their BOM; and the Western, DOS, Central European, Cyrillic, Greek, Turkish, Hebrew, Arabic, Baltic, Vietnamese, Thai, Japanese, Chinese and Korean encodings that text editors usually offer (`files.ENCODINGS`).

New texts are UTF-8. Load File and Save Text take the same encodings ([file-browser/nodes.md](../file-browser/nodes.md)), so a workflow can read and save a file as the Text Editor does.

## Save as Document

**Text › Save as Document…** writes a Markdown text as a DOCX or ODT, as Convert Document writes it (`POST /api/documents/convert`). The text is saved first, then written with its pictures, found beside it, and without its front matter. It's offered for any Markdown file (`.md`), but not for a new text until it's saved as one.

- **Made from a document:** a Markdown made from a DOCX or ODT by the Document Viewer's [Edit as Markdown](../document-viewer.md#edit-as-markdown) names the document in its front matter (`document: report.docx`, from the Markdown's folder).
  - It's written back with the document as its Template. So the document's styles, page size, margins, headers and footers stay, and its text is the Markdown's.
  - It asks each time: replace the document (the default), or save a copy, named and placed in the file dialog as Save As does, in the same format and styles.
  - What Markdown left out of the document (said when it was edited) isn't kept by either.
  - A document no longer there is written where it was, in JIG's own styles.
- **Any other Markdown** asks for a **Template**: a DOCX, DOTX, ODT or OTT, typed or chosen in the file dialog, or none for JIG's own styles. Then it asks where, in the file dialog, starting beside the Markdown and named for it. Its extension, `.docx` or `.odt`, is the format.
- **Keep saving to this document** (and, for a copy, **Keep saving to the copy**) names what's written in the Markdown's front matter. From then on, Save as Document writes back to it, as to a document it was made from. It's off unless ticked, so writing a document never changes the Markdown by itself.
- A Document Viewer showing the document reads it again once it's written, keeping its place, as it does when another program changes it.
- **At scale:** a Markdown of 40,000 paragraphs (about 800 pages) is written in about 3 s.

## Nodes

- Files are read and written by the file nodes: Load File, Save Text and Save JSON ([file-browser/nodes.md](../file-browser/nodes.md)).
- Prompts are used as linked groups or through Fill Prompt ([ai/prompts.md](../../ai/prompts.md)).
- A Python text is run by Python Script, as Blender's Script node runs a text, and so is any `.py` file on disk ([nodes/python-script.md](../../nodes/python-script.md)).
