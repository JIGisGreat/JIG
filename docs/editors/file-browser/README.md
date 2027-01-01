# File Browser

> Status: Implemented; Planned: binary files in workflows (Read / Save Binary; images have Load and Save Image, [graph/images/README.md](../../graph/images/README.md)).

The File Browser is Blender's File Browser, for the files JIG's workflows work with. In it the user browses, opens, renames, moves, copies and deletes files (into JIG's own trash, where they can be restored), sees PDFs, videos and 3D files as thumbnails, and records voice notes. The file nodes do the same things through the same engine module (`engine/jig/files/`), so a workflow or an agent can do what the user does.

The browser shows the **engine's** filesystem, not the browser's: what workflows see. In Docker that's the container's mounts. Nothing is sandboxed: JIG reaches what the user running the engine can ([architecture/deployment/running.md](../../architecture/deployment/running.md#files-and-storage)).

## Its pages

- [Browsing files](browsing.md): the header, Places, the list, tree and thumbnails, the sidebar, opening and changing files, drag and drop, and the keys.
- [PDFs, videos, 3D files and voice notes](previews.md): how each is shown in the browser and where it opens, and recording a voice note.
- [File dialog](file-dialog.md): the File Browser as a dialog, for picking a file to open or naming one to save, on a computer and on a phone.
- [File nodes](nodes.md): the nodes that load, save, copy, move and delete files and folders, how paths are read, saving, and archives and encryption.
- [Trash](trash.md): JIG's trash, where what's deleted is kept 30 days, restored or deleted for good, in the File Browser and by nodes.
- [API](api.md): the endpoints the browser and its previews use.
- [Departures](departures.md): where the File Browser departs from Blender's, and why.
