# Browsing files

> Status: Implemented.

This page covers the File Browser as an editor: its header, the Places list, the list, tree and thumbnails of the folder shown, and the sidebar. Then it covers opening and changing files, dragging and dropping, keeping the list current, and the keys.

## Layout

- **Header:**
  - The **View menu**: list, tree or thumbnails; sort by name, date modified, size or type, reversed; Columns; Hidden Files; Places; Sidebar; Refresh. Display, thumbnail size, sort, reverse and hidden files are [view options](../window/toolbar-and-sidebar.md#view-options), following Preferences unless the area sets its own.
  - New Folder, then back, forward, parent folder and refresh.
  - The folder, as a breadcrumb in a sunken box as wide as the path, as the field it becomes. Inside the files folder it starts at **Home**, as Places names it, rather than the whole path to it; elsewhere it starts at the root. Click a crumb to go there. Click beside it, or the pencil, to type a path: relative paths start in the files folder, and `~` is the user's home.
  - The [search and filter](../window/area-header.md#search-and-filter): it searches names in the folder, and filters to everything, files or folders, with Hidden Files.
  - List, Tree and Thumbnails as icon buttons, as Blender's header shows its display modes. While thumbnails show, a slider left of them sets their size; while the header is too narrow for it, the slider folds into a button that opens it.
  - Record a [voice note](previews.md#voice-notes).
  - The Places and Sidebar toggles.
- **Places (T, left):** Blender's lists. First come the window's project's folders and files, under its name, as bookmarks ([library/projects.md](../../library/projects.md#being-in-a-project)): a folder opens, a file opens its folder, and one that's gone is greyed. Then:
  - *System*:
    - **Home**, the files folder, where the user's work goes ([deployment/running.md](../../architecture/deployment/running.md#files-and-storage));
    - **App**, where JIG keeps itself: `JIG_HOME` when config, data, cache and logs share it, as in Docker, and otherwise the data folder;
    - the user's own home, named for them (by its path when its name is home, so it isn't a second Home), unless it's one of those (in Docker it's App);
    - the computer's root (each drive on Windows);
    - **Trash**.
  - *Bookmarks*: folders the user marked. The heading's button bookmarks the folder shown; a row's × removes it.
  - *Recent*: the last ten folders shown.

  Bookmarks and recent folders belong to the window. They're saved with the layout in `config/layout.json`, as Blender keeps them in its user config, so every File Browser shares them.
- **Files (middle):** name, type (Folder, the extension, or File for a file without one), size and date modified. Folders come first, then the rest by the chosen sort.
  - Click a heading to sort by its column, and again to reverse, as in Blender's list.
  - A heading's right-click, or View › Columns, chooses which columns show, as the Database's does. The name always shows.
  - Drag the edge on a column's left to set its width. The name takes what's left, so the edges are on the left. Double-click an edge to fit the column to its longest value, or fit them all with Fit Column Widths in the Columns menu.
  - The columns shown and their widths are kept in the area.
- **Hidden files** (names starting with `.`, and hidden files on Windows) are shown only when asked, dimmed.
- **Thumbnails:** files with images are shown as their images, a PDF as its first page ([PDFs](previews.md#pdfs)), a video as one of its frames ([Videos](previews.md#videos)) and a 3D file as the 3D Viewer draws it ([3D files](previews.md#3d-files)). Sizes are 16, 32, 64, 128 (the default) or 256 pixels, set by the header's slider and kept in the area. At 32 or less each is a row, its icon beside its name, in columns a name fits.
- **Tree:** the list, with an arrow on each folder that opens it in place, what it holds indented below it, as the Outliner opens what's inside an object.
  - Right opens the selected folder, and then goes into it. Left goes back to the folder holding it, and then closes it.
  - Columns, sorting, the filter, selecting, dragging onto a folder and the right-click menu are the list's. Double-click still goes into a folder.
  - The search keeps the open folders holding a match.
  - The folders open are kept in the area, and listed again when a change touches them.
- **Sidebar (N, right):** the selected file's details (path, kind, size, dates, link target, read-only), the same metadata Load File outputs. It previews:
  - text files: the first few thousand characters, of files up to 256 KB;
  - images, or No preview: too large to decode, damaged, or a kind browsers skip (EXR, TIFF, HDR, PSD, TGA), saying so, and for an EXR or TIFF that View opens it in the Image Viewer (not on a wall);
  - a PDF: its first page, its pages, title and author ([PDFs](previews.md#pdfs));
  - a 3D file: its thumbnail, which opens it.

  With nothing selected, it shows the folder's details.

### Working with files

- **Opening:** double-click (or Enter) enters a folder, or opens a file in the editor for its kind:

  | File | Opens in |
  |---|---|
  | A text file | A Text Editor of the workspace: the one used last, else the first ([text-editor/README.md](../text-editor/README.md)) |
  | A spreadsheet (XLSX, XLSM, XLSB, XLS or ODS) | A Spreadsheet editor ([spreadsheet.md](../spreadsheet.md)) |
  | A PDF | A Document Viewer ([PDFs](previews.md#pdfs)) |
  | A DOCX, ODT, RTF or EPUB | A Document Viewer, shown as JIG reads it ([document-viewer.md](../document-viewer.md#word-and-libreoffice-documents)) |
  | A picture the engine reads (PNG, JPEG, WebP, GIF, BMP, TIFF or EXR) | An Image Viewer ([image-viewer.md](../image-viewer.md)), as Preferences › Open Editors says; another image is shown in the sidebar |
  | A 3D file (glTF, GLB, OBJ or USD) | A 3D Viewer ([3D files](previews.md#3d-files)) |

  Other files say JIG can't show them yet. Workflows can still load, copy and move them.
- **Changing files:**
  - F2 renames in place, with the name before the extension selected.
  - X or Delete trashes it after asking, saying what a folder holds; Shift+Delete, for good ([trash.md](trash.md)).
  - Ctrl+C / Ctrl+X and Ctrl+V copy or move into the folder shown. A copy into its own folder is named `notes copy.md`.
  - I makes a folder and starts renaming it.
  - The right-click menu has all of these, plus Copy Path, Add Bookmark, **Compress** (into a format chosen from it), **Extract** on archives, **Encrypt…** and, on an encrypted file, **Decrypt…** ([nodes.md](nodes.md#archives-and-encryption)), **Add to** the window's project or one of its collections (and Remove from them, [library/projects.md](../../library/projects.md#collections)), **Open Terminal Here**, and on a DOCX or ODT **Edit as Markdown** ([document-viewer.md](../document-viewer.md#edit-as-markdown)). Open Terminal Here works on a folder, or on empty space for the folder shown: it starts a new session in the workspace's Terminal ([terminal.md](../terminal.md#sessions)).
- **Drag and drop:**
  - Dragging files onto a folder moves them there; Ctrl copies.
  - A file dragged onto a node editor adds a **Load File** node with its folder and name set, as Blender adds an Image node for a dropped image. A folder adds **Load Folder**.
  - Files dropped in from the computer are uploaded to the folder shown, or onto the folder they're dropped on. Those whose names are taken are asked about together, after the rest, and replaced on Replace.
- **Keeping current:** the browser lists again whenever a change touches the folder it shows, whoever made it: another browser, a workflow's Save Text, another tab ([architecture/operations/how-it-works.md](../../architecture/operations/how-it-works.md#keeping-views-current)). Changes made outside JIG (another program, a download, a sync client) show as they happen too: the folder shown, and those open in the tree, are watched while the browser shows them ([architecture/file-watching.md](../../architecture/file-watching.md#whats-watched)). Refresh (R) stays, for what isn't heard, as on some network shares.
- **On a wall display** it only browses. Opening, Copy, Copy Path and bookmarks work, and nothing that changes a file is offered, by a key, a menu or a drop ([dashboard](../dashboard/wall-display.md#editors-on-a-wall)).

### Big folders

A folder of any size opens as quickly as a small one.

- **The first page at once.** The File Browser asks the engine for the first 1,000 entries, in the engine's order (folders first, then names as people read them, `file2` before `file10`), and shows them. The rest is read after it, 10,000 at a time, and joined in every second or so; *Listed 1,000 of 200,000…* shows below the list meanwhile. Sorting, the search, Show, the selection and the keys work on everything read, and on the whole folder once it's read (`folder-pages.ts`).
- **Read again, kept as it was.** When the folder changes, or on Refresh, what's shown stays until the folder is read whole again, so the rows and the scroll don't jump. Changes heard while it's read are read once more after it, together, so thousands of files saved into it ask for a few readings rather than one each. A folder that changes while it's read is read again, three times at most. A folder opened in the Tree display is read whole before it shows.
- **Only what's in view is drawn.** The List and Tree draw the rows in view and a margin past them (the design system's `ListView` with `items`), so 200,000 rows scroll as ten do; the keys bring a row into view by its place. Thumbnails draw a page of cards at a time as the grid is scrolled (`Paging`), the one the keys moved to always among them. A box dragged from empty space selects what's drawn.
- **The engine keeps the order.** It puts a folder's names in order once and keeps that while the folder is unchanged (its modification time), describing only the page asked for, so each page after the first is quick and in the same order ([api.md](api.md)).

## Keys

Shortcuts go to the File Browser under the pointer when no text field has focus. Clicking the list takes focus from a Text Editor.

| Key | Does |
|---|---|
| Double-click, Enter | Enter a folder, open a file |
| Backspace, Alt+Up | Parent folder |
| Alt+Left, Alt+Right | Back, forward |
| Click, Ctrl+click, Shift+click; Up, Down, Home, End (with Shift) | Select; add to the selection; select a range; move the selection (extend it) |
| Right, Left | In the tree: open the selected folder, then go into it; go to the folder holding it, then close it |
| A, Alt+A | Select all, none |
| Drag from empty space; with Shift, Ctrl | Select what a box touches; add it; take it away ([window/area-header.md](../window/area-header.md#selecting-many)) |
| F2 | Rename |
| X, Delete | Delete into the trash (asks first) |
| Shift+Delete | Delete permanently (asks first) |
| Ctrl+C, Ctrl+X, Ctrl+V | Copy, cut, paste into the folder shown |
| I | New Folder |
| H | Show or hide hidden files |
| R | Refresh |
| T, N | Places, sidebar |
