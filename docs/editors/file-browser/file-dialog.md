# File dialog

> Status: Implemented.

The file dialog is Blender's file browser as a dialog: the File Browser over the window, picking a file to open or naming one to save, on the engine's filesystem (`src/lib/editors/files/file-dialog.svelte.ts`, `FileDialog.svelte`). File › Import… and the exports use it, instead of the browser's own file picker and downloads, so they work with the files workflows see. This page covers how it works, then how it works on a phone.

## How it works

- **The same browser:** places, the folder shown, filters, sorting, keys and file operations all work as in an area. It has no editor-type menu or area options. Its state lasts the session, so the next dialog opens in the folder the last one used.
- **File name bar** at the bottom, with Cancel and the action (Import, Export). Clicking a file puts its name there; double-click or Enter picks it. Typing a folder's name and pressing Enter goes into it.
- **Only files the action can use** are listed: Import and Export show `.json`, and the Text Editor's Open shows text files. Folders always are.
- **Where it opens:** in the folder of what's being picked when there's one (a path input's value, the text shown), and otherwise in the folder the last dialog used.
- **Picking a folder** (a folder input on a node, [graph/nodes/input-widgets.md](../../graph/nodes/input-widgets.md#paths)) lists only folders. Clicking one puts its name in the bar. Accept picks it, or with no name the folder shown. Double-click goes into a folder, as always.
- **Saving** starts with a name (`Main.jig`), and adds the extension when the name has none. A name that's taken turns red, and picking it replaces the file, as in Blender.
- **Options** for the action are in the sidebar, as Blender's importers and exporters show theirs:
  - Export Workflow's choice about what it uses ([library/sharing/exporting.md](../../library/sharing/exporting.md#links-and-dependencies));
  - what Export Backup leaves out ([library/sharing/exporting.md](../../library/sharing/exporting.md#backups-and-shared-packages));
  - a Preview's Save As's Format and Quality ([graph/images/image-values.md](../../graph/images/image-values.md#preview)), where a format picked gives the name its extension, as Blender's does.

  Without options, the sidebar shows the selected file's details.
- **Pictures** (an agent's avatar, a background, a chat's picture) are picked from the files or from the images kept as resources, by a switch at the top. The one last used opens next ([graph/images/image-values.md](../../graph/images/image-values.md#images-as-resources)).
- **Keys** go to the dialog while it's open. Escape cancels.

## On a phone

A phone shows no File Browser area, but the file dialog is how everything picks a file there (Chat's Attach, a task's Link a File, File Changed's folder).

- **It opens** with Places and the sidebar closed, so the list has the screen.
- **Places** slides in over the dialog as a phone's toolbar does ([window/phone.md](../window/phone.md)), with Close and a swipe. Picking a place goes there and closes it.
- **The sidebar**, its options or the file's details, takes the list's place while it's open.
- **Both are the dialog's own** on a phone, so the desktop's dialog still opens as it was left.
