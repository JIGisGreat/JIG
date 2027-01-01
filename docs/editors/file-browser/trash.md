# Trash

> Status: Implemented.

What's deleted in JIG goes into JIG's own trash, not the system's: the File Browser's Delete and the Delete File or Folder node move a file or folder there, with a record of where it came from and when. It's kept 30 days, where it can be restored, and then deleted for good. This page covers where the trash is kept, how things get into it and out of it, the File Browser's Trash, and the operations and nodes.

## Where it's kept

- **JIG's own folders.** The trash is the data folder's `trash/` (`Paths.trash`), and for the files folder's disk, when it isn't the data folder's, a hidden `.jig-trash/` at the top of the files folder (`Paths.files_trash`). In Docker the data folder and the files folder are separate mounts, which a rename can't cross, so what's deleted from `/files` goes to `/files/.jig-trash`. Both are listed together as one trash ([deployment/running.md](../../architecture/deployment/running.md#files-and-storage)).
- **Each item** is a folder named by its id holding the file or folder under its own name, beside its record, `<id>.json`: its name, the whole path it came from, when it was deleted, whether it's a file, a folder or a link, its size (a folder's, what's in it, counted as it goes in; none past 100,000 entries), and the projects' pointers into it. The record is written first and the item moved after it, so nothing is in the trash without one.
- **Kept 30 days.** A sweep at start-up and every ten minutes, with the cache's, deletes for good what's been in the trash longer, and what an engine stopped part way left, after a day. Empty Trash leaves those for the day too, as one may be a move into the trash still under way.
- **Records are checked.** The files folder's trash is where runs and other programs can write, so a record counts only if its id and name are each a single name, and its item really is inside its own folder; anything else isn't listed or restored, and is swept as a stray. Runs, agents and API tokens can read either trash, but not write, make, move, delete or extract into it with the file operations ([account.md](../../architecture/sign-in/account.md#operations)), and what they restore from the files folder's is held to the same rules as any file they reach.
- **Not the system's trash.** JIG runs on the engine's machine, often a container or a server, which may have no desktop trash at all, and its own trash is reached the same way by the File Browser, a node and an agent.

## Into the trash

- **A rename, whatever its size.** An item goes into the first of the two folders it can be renamed into, which is instant for a folder of any size: a folder of 3,000 files goes in, and comes back, in a few milliseconds (a folder's size is counted on the way in, for up to 100,000 entries).
- **Several at once** are one request (`delete_files`), logged and announced once. Each that can go does; what can't is said, or asked about if it can only be deleted for good. One inside another goes with it.
- **From another disk.** Something on a disk neither trash folder is on (a USB drive, a network share) is copied into the data folder's trash under a temporary name, listed once whole, and removed only once all of it's there. Up to 1 GB is copied; past that, it's refused rather than copied for minutes, saying it can only be deleted for good, and the File Browser asks whether to.
- **Only for good.** What's in the trash already (browsing into `trash/` and deleting there), and a folder that holds a trash folder (the files folder itself, the data folder or one above them), can only be deleted for good, and are refused the same way. Refused to a run or an agent, what can be deleted for good names Delete File or Folder's Permanently input; what's inside a trash folder, they can't delete at all.
- **Workflows made before the trash** delete into it too: Permanently is off unless set.
- **The home folder** is never moved into the trash while developing, as it's never deleted ([nodes.md](nodes.md#paths)).
- **Kept true.** Moving into the trash is announced for the folder it left, so browsers showing it list it again and the file watcher doesn't hear it as from outside JIG. The projects' and collections' pointers into it go, as a deletion's do, and are kept in its record ([library/projects.md](../../library/projects.md)).

## Out of the trash

- **Restore** stays in the Trash. Restoring one says where it went, with **Show** to open its folder. It puts an item back where it came from, making the folders it was in if they're gone. If something has its name there now, both are kept: the restored one is numbered beside it, as Save Text's Number names a file (`notes.txt` → `notes.001.txt`). Its projects' pointers come back, to where it went, in the projects and collections still there. Of several, those that can be restored are, and the error says how many and which couldn't be.
- **Delete Permanently** deletes an item from the trash for good, and **Empty Trash** everything in it. Neither can be undone.
- **Not undo steps.** Moving into the trash, restoring and deleting for good are file operations, which aren't undo steps ([departures.md](departures.md)); Restore is how a deletion is taken back.

## In the File Browser

- **Places** has Trash under System. Choosing it shows the trash in place of the folder: each item's name, its original folder (as the breadcrumb says it, such as Home › notes, with the full path in its tooltip), when it was deleted and its size, the latest deleted first, sorted by any column's heading and searched by name and original folder with the header's search. A bar above says how long items are kept, with **Restore** for what's selected and **Empty Trash**.
- **Right-click** an item for Restore, Show Original Folder and Delete Permanently, or empty space for Empty Trash. Delete or X asks, then deletes what's selected for good; Enter restores it; A and Alt+A select all and none; R lists it again. Back, or choosing a folder, leaves it. A trash of thousands lists at once, and only the rows in view are drawn.
- **From the keyboard** the list is one Tab stop: Up, Down, Home and End move the selection, and with Shift extend it, as in a folder. Restoring by Enter selects the next item.
- **Deleting a file.** X or Delete asks first, saying it goes to the trash for 30 days, and a toast says how many went; a slow one is said at the foot of the list until it's done. **Shift+Delete**, or **Delete Permanently** in the right-click menu, asks and deletes for good. What can only be deleted for good is asked about again, with the reason.
- The file dialog and a wall display have no Trash.

## Operations and nodes

| Operation | Endpoint | Node |
|---|---|---|
| `trash_file` (and `delete_file`, unless `permanently`) | `DELETE /api/files?path=&contents=`, giving `{path, trash}`, the item | Delete File or Folder, with Permanently off (its default); its Trash Item output is the item's id |
| `delete_file(permanently=True)` | `DELETE /api/files?…&permanently=true` | Delete File or Folder, with Permanently on |
| `delete_files` (either) | `POST /api/files/delete` `{paths, contents, permanently}`, giving `{deleted, items, for_good, failed}` | Delete File or Folder's More input |
| `list_trash` | `GET /api/files/trash`, `{items, kept_days}` | List Trash: Items (each `id`, `name`, `from`, `folder`, `deleted`, `kind`, `size`), Count |
| `restore_from_trash` | `POST /api/files/trash/restore` `{ids}`, giving `{paths}` | Restore from Trash: Item → Path |
| `delete_from_trash` | `POST /api/files/trash/delete` `{ids}` | Delete from Trash: Item |
| `empty_trash` | `DELETE /api/files/trash` | Empty Trash: Count |

What can only be deleted for good is refused with 409 and the code `confirm` ([architecture/api.md](../../architecture/api.md)), which the File Browser answers by asking. Each change is announced as `trash` and logged with its cause. The domain module is `engine/jig/files/trash.py`, its operations `engine/jig/operations/trash.py`.
