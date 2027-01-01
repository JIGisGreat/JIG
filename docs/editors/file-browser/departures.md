# Departures

> Status: Implemented.

The File Browser copies Blender's. This table lists where it departs on purpose, and why. What each behaviour is, is on [Browsing files](browsing.md), [PDFs, videos, 3D files and voice notes](previews.md), [File dialog](file-dialog.md), [File nodes](nodes.md) and [Trash](trash.md).

## Departures from Blender

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| Places' names | *Home* is the user's home folder | *Home* is the files folder, the user's home folder is named for them, and *App* is JIG's own | The files folder is where the user's work goes; in Docker the user's home is JIG's own folder, which isn't theirs to work in. Asked for in review |
| The list's columns | Name, Date Modified and Size, always, at widths of their own | A Type column too, the columns shown chosen at a heading, and their widths set at their edges, as the Database's are | The type is worth seeing and sorting at a glance; whoever doesn't want it hides it, and a long type or date is widened to read. Asked for in review |
| A tree of folders | None: a folder is gone into to see inside it | A Tree display beside List and Thumbnails | Looking through nested folders without going into each one; asked for in review |
| Thumbnail size | Thumbnail Size in the header's View popover, any size from 16 to 256, a tile at every size | A slider in the header beside the display buttons while thumbnails show, in powers of 2 from 16 to 256, a row with the icon beside the name at 32 or less; in a header too narrow for it, a button that opens it in a popover | Sized in one move without opening a popover, in steps that each make a difference, with names that still read when small; asked for in review. The Resource Manager's too |
| Picking a picture | Files only; an image already loaded is chosen from its data-block menu instead | The file dialog has Files and Resources, a switch at the top, the one last used opening next | A picture is picked the same way wherever it's asked for, from a file or an image kept as a resource ([graph/images/image-values.md](../../graph/images/image-values.md#images-as-resources)) |
| Asset browsing | A File Browser mode | A separate Resource Manager ([resource-manager.md](../resource-manager.md)) | It lists what the engine keeps, not files |
| Copy, cut and paste | Not in the File Browser | Ctrl+C, Ctrl+X, Ctrl+V | JIG's browser is where files are managed, not only picked |
| Uploading | None | Files dropped from the computer are uploaded | The engine can be on another machine or in a container |
| The home folder, while developing | Can be deleted like any folder the user may write | Never deleted, moved or replaced, nor any folder above it, when `JIG_PROTECT_HOME` is set (development and scratch engines, the engine's tests); otherwise as Blender | Code being written deletes files too, and an empty or mistyped path must not reach the developer's `~`. Recorded after a home folder was lost while developing JIG |
| Deleting | Deletes for good, after asking | Moves into JIG's own trash after asking, kept 30 days and restored from Places › Trash; Shift+Delete deletes for good ([trash.md](trash.md)) | A deletion can be taken back, by the user or a workflow. JIG's own trash rather than the system's, as the engine may run in a container or on a server without one, and a node reaches it as the browser does. Decided in planning |
| File operations and undo | Not undoable | Not steps either; Delete asks first, and Restore takes a deletion back | The same as Blender. Recorded in the log with their cause |
| File dialog | A temporary window, or the area maximized | A dialog over the window | The browser can't open native windows; a dialog keeps the workspace as it was |
| Numbering a save | Copies are numbered `Name.001`, and any number after the last dot is counted on | A Delimiter other than `.` can be picked, and a number counts on only when it has Padding digits | Files often end in a date or a version (`report_2026`, `v2`) that numbering mustn't eat; asked for in review. Assets, catalogues and imports keep Blender's rule |
| Archives and encryption | The File Browser has neither | Compress, Extract, Encrypt and Decrypt nodes and right-click items; encryption in age's format, with a passphrase | Asked for in review. age's files open in other tools, and its format is small, current and has test files to check against |
| Voice notes | None | Recorded into the folder shown, with their words beside them | Something said is kept where the user's work is, and found by its words; asked for |
| PDFs | Not shown | Opened in a Document Viewer, searched and its text selected, as a browser's viewer has them ([document-viewer.md](../document-viewer.md)) | A PDF is read more than any other file people keep, and opening it elsewhere means leaving JIG, or downloading what's already on the engine's machine |
| A file picked for a node with Folder and File | Blender's file path fields are one path | Fills both inputs: the folder and the name | JIG's file nodes split the path so the folder can be linked on its own ([graph/nodes/input-widgets.md](../../graph/nodes/input-widgets.md#paths)) |
