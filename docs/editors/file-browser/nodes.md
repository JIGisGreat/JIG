# File nodes

> Status: Implemented; Planned: binary files in workflows (Read / Save Binary; images have Load and Save Image, [graph/images/README.md](../../graph/images/README.md)).

The file nodes load, save, copy, move and delete files and folders, restore them from JIG's trash, and compress, extract, encrypt and decrypt them. This page covers how they read paths, each node's inputs and outputs, how saving works, and archives and encryption.

## Paths

The browser, the Text Editor and the nodes go through the same operations (`Operations`, over `files/`). So they resolve paths the same way (`ctx.path()`), and every change is logged with its cause and announced to the editors ([architecture/operations/README.md](../../architecture/operations/README.md)). All the nodes are in the **File** category.

- **Absolute or relative.** Paths can be absolute, or relative, taken from the files folder. `~` is home.
- **Folder and File.** Nodes that take a **Folder** and a **File** join them: either can be empty, and File can be a whole path.
- **The home folder is protected while developing.** **While developing JIG, the home folder and every folder above it are never deleted, moved or replaced** (`files.protected`), by the browser, a node or anything else, and saying so is the error. It's on when `JIG_PROTECT_HOME` is set, as `npm run dev:engine`, scratch engines and the engine's tests set it. One wrong path in code being written, `~` on its own, mustn't cost the developer everything. What's inside home is still theirs to delete, and so is a link to it, which is only the link. A user's own JIG deletes what they ask and confirm, as Blender does.

## The nodes

| Node | Inputs | Outputs |
|---|---|---|
| **Load Folder** | Folder; Show (All, Files, Folders); Types (extensions to keep, such as `md, txt` or `*.md`, and `*.tar.gz` is `gz`; empty, `all`, `any`, `*` or `.*` keeps every type, even among extensions; folders aren't filtered by type); Exclude Types (leave the listed types out instead; with every type named it's an error rather than an empty listing, unless Show is Folders, which lists only folders and filters none by type); Hidden; Recursive (everything below too; links to folders aren't followed); Limit (the most listed, the first in order, 1,000 unless set; 0 lists them all) | Path, Contents (full paths, folders first), Names (paths from the folder), Entries (each entry's metadata, on demand), Count (how many are listed), Total (how many there are in all), Truncated (whether Limit left some out), Metadata (the folder's) |
| **Load File** | Folder, File, Encoding | Path, File Name (`notes.md`), Extension (`md`, without the dot), Contents (the text, on demand; a PDF's text, a DOCX, ODT, RTF or EPUB's as Markdown, [nodes/documents/word-documents.md](../../nodes/documents/word-documents.md#reading-documents), and a spreadsheet's first sheet as CSV, [the same](../../nodes/documents/spreadsheets.md#reading-spreadsheets)), Encoding (what Contents was read as, on demand), Metadata |
| **File Info** | Path | Exists (a file or folder there), Is Folder, Metadata. Nothing there isn't an error, so Exists can go to a Switch to handle a missing file rather than fail. Searching "exists" finds it |
| **Hash File** | Algorithm, Path | Hash: the file's hash in hex (SHA-256 by default), read a piece at a time ([library/sharing/signing.md](../../library/sharing/signing.md#fingerprints)) |
| **Save Text** | Text, Folder, File, If Exists, Delimiter, Padding, Separator, Encoding | Text (passed through), Path, Folder, File Name. For text, Markdown and anything plain, in UTF-8 unless Encoding says otherwise |
| **Save JSON** | Value, Folder, File, Indent, If Exists, Delimiter, Padding | Value (passed through), Path, Folder, File Name |
| **Copy File or Folder**, **Move File or Folder** | Path, To Folder (empty: the same folder), Name (empty: the same name), Overwrite | Path of the copy, or the new path. Move renames too. Folders are copied or moved with what's in them |
| **Delete File or Folder** | Path, Folder Contents (needed to delete a folder that isn't empty), More (more paths, a list, deleted with it; what can't be stops the run once the rest are), Permanently (off: into JIG's trash, [trash.md](trash.md); on: for good) | Path, Trash Item (its id in the trash; empty when deleted for good), the first's when More is given |
| **List Trash**, **Restore from Trash**, **Delete from Trash**, **Empty Trash** | JIG's trash: none; an Item's id; an Item's id; none ([trash.md](trash.md#operations-and-nodes)) | Items and Count; the Path restored to; the Item; Count |
| **Make Folder** | Path | Path. One that's there already is fine |

- **File starts empty.** Load File's File and Save Text's File are empty, with `notes.txt` and `output.txt` shown as hints, so typing never appends to a name that looked like a hint. Run with it empty, they stop saying to name the file. One saved before at the old default keeps it, in a workflow or a layout's data source ([graph/model.md](../../graph/model.md#versions-and-migration), version 17).
- **Any file can be loaded.** Load File reads its metadata, not its contents, unless something uses the Contents output ([graph/nodes/special-sockets.md](../../graph/nodes/special-sockets.md#on-demand-outputs)), so a workflow that renames or moves files works on any kind of file. Only when Contents is used does the file have to be text; otherwise the node fails saying what the file looks like ("photo.png isn't text (it looks like image/png)").
- **Encodings** are the Text Editor's ([text-editor/files.md](../text-editor/files.md#encodings)). Load File's Encoding is Detect, which detects it as the Text Editor does, or one to read Contents as; its Encoding output says which it was, so linking it to Save Text's Encoding saves a file in the encoding it came in. Save Text's Encoding is UTF-8 unless set, and a character the encoding doesn't have stops the save with an error. Append and Prepend add to a file in its own encoding, so Encoding is shown only for the others.
- **Metadata** is JSON: `path`, `name`, `folder`, `stem`, `extension`, `kind` (`file`, `folder` or `other`), `size` (bytes; none for folders), `modified`, `created`, `accessed` (ISO 8601, local time), `hidden`, `link` (and `target`), `readonly`, `mime` (for an extension no table knows, `text/plain` when the file's first kilobyte is text, which Metadata reads and Load Folder's listing leaves empty), and for folders `items`.
- **Folder** is relative to the files folder, and empty is the files folder itself. A relative path that starts with the files folder's own name (`files/notes`, as a model writes the files folder) is an error saying to leave it off. It isn't taken as a folder made inside the files folder with its name, unless the files folder really has a folder of that name. Every path a node or the File Browser is given is read this way, in one place (`files.resolve`), so Compress with To Folder `files/backups` is the error too.
- Read Text File (`file.read_text`) became Load File in workflow version 3, and Save Text's Path became Folder and File. In version 5 Overwrite became If Exists (on: Overwrite; off: Error). Saved workflows are migrated ([graph/model.md](../../graph/model.md#versions-and-migration)).
- A Recursive listing stops at 50,000 entries rather than reading a whole disk. A folder's own entries are listed however many there are, up to Limit: Load Folder lists the first 1,000 unless its Limit says otherwise, and Total says how many there are, so a model given a folder of 200,000 isn't given them all unasked. A folder's names are in the File Browser's order, folders first, then names as people read them (`file2` before `file10`).
- Copy File or Folder, Move File or Folder and Delete File or Folder were Copy File, Move File and Delete File before. They always took folders too, which their names hid. Their ids (`file.copy`, `file.move`, `file.delete`) are the same, so nothing saved changes.

Lists of files have no loop to go through them one by one yet; Filter by Regex keeps the items of a list that match ([nodes/data.md](../../nodes/data.md#regular-expressions)), and Get JSON Value picks one.

## Saving

This covers Save Text and Save JSON, and the nodes that change files.

- Saving writes atomically (to a temporary file renamed over the target) and makes folders as needed. Deleting moves into JIG's own trash, not the system's, unless Permanently is on ([trash.md](trash.md)).
- **If Exists** says what a save does when its file is there:
  - **Overwrite** it (the default);
  - save under the next free **Number**ed name;
  - **Append** to its end, or **Prepend** to its start;
  - stop with an **Error**.

  Numbers are Blender's for a copy, `notes.txt` → `notes.001.txt`, `notes.001.txt` → `notes.002.txt`, with **Padding** digits (3) after the **Delimiter** (`.`; `_`, `-` or a space give `notes_001.txt`). A number at the end of the name counts on only when it has Padding digits. Any other number is part of the name, so a date stays: `report_2026.txt` → `report_2026_001.txt`. While If Exists isn't linked, Delimiter and Padding are shown only for Number, and Separator only for Append and Prepend ([graph/nodes/menus-and-panels.md](../../graph/nodes/menus-and-panels.md#inputs-a-menu-uses)). Export Database takes Overwrite, Number and Error.
- **Appending and prepending:** Save Text's **Separator** goes between the old text and the new on a line of its own, with a blank line either side; left empty, the new text starts on a line of its own (as Shortcuts' Append to Text File does by default), with no blank line. Save JSON has none: with Indent 0, each value appended is a line (JSON Lines). Adding to a file that isn't there makes it.
- **Saves sit in a chain.** Save Text and Save JSON pass what they saved straight through, so a workflow can save a draft and keep working on it: linking Text (or Value) onward runs the save as linking Path does, since the node is upstream of the Group Output either way ([PHILOSOPHY.md](../../PHILOSOPHY.md#graph-principles), principle 4). Path, Folder and File Name are the file written, which Number may have renamed.
- The nodes that change files declare their side effects and output the path they changed, so they run when linked toward the Group Output; reading nodes aren't cached ([graph/execution/caching-and-live-runs.md](../../graph/execution/caching-and-live-runs.md#caching)).

## Archives and encryption

Four more nodes, in the Add menu's Documents › Archive, compress and extract archives, and encrypt and decrypt files and folders with a passphrase. They go through operations as the other file nodes do (`Operations.compress`, `extract`, `encrypt_file`, `decrypt_file`, over `archives.py` and `age.py`), so their changes are logged and announced. The File Browser has them in its right-click menu ([below](#in-the-file-browser)).

| Node | Inputs | Outputs |
|---|---|---|
| **Compress** | Path (a file or folder), More (a list of more paths to put in the same archive, `[]` for none), Format (.zip, .tar.gz, .tar.xz, .tar), To Folder (empty: the same folder), Name (empty: the file's or folder's with the format's extension; with More, *Archive* with it), If Exists | Path of the archive |
| **Extract** | Path (a .zip, .tar, .tar.gz, .tar.xz or .tar.bz2, told by its contents rather than its name), To Folder, Overwrite | Path (where the contents went), Contents (full paths of what was at the archive's top) |
| **Encrypt** | Path (a file or folder), Passphrase, To Folder, Name (empty: `notes.txt.age`, or `photos.tar.age` for a folder), If Exists | Path of the encrypted file. The original is left as it is |
| **Decrypt** | Path, Passphrase, To Folder, Name (empty: the name without `.age`, a folder's without `.tar.age`; a file without `.age` needs one), If Exists | Path of what was decrypted |

- **A folder is compressed with itself at the top**, as the system's own Compress does, so `photos` becomes `photos.zip` holding `photos/`. Several are each at the top of one archive, which two of the same name can't share, told apart without case (`Notes.md` and `notes.md` couldn't both be extracted on Windows or macOS): that's an error before anything is written. One given inside another given (a folder and a file in it) is left to the folder, and one given twice is put in once.
- **Extract without a To Folder** puts what's in an archive beside it, as macOS's Archive Utility does. The one file or folder at its top comes out as it is, so `photos.zip` gives `photos` back. Several things come out in a folder named for the archive (`notes.zip` → `notes/`). So nothing spills out, and no folder lands inside one of its own name. With a To Folder, they go into it, made if it isn't there, as `unzip -d` does.
- **Overwrite and If Exists.** Extract's Overwrite off fails on any name already there before it writes anything; on, files are replaced and folders merged, so what else is in them stays. Compress, Encrypt and Decrypt write one thing, and their If Exists is Download File's: Overwrite replaces it as Copy does, Number saves under the next free name, and Error (the default) stops. It was Overwrite until workflow version 8, which turns on into Overwrite and off into Error. The right-click items ask before replacing, as Copy does.
- **Not into the trash.** For a run or an agent, an archive holding a `.jig-trash` that would go into the files folder is refused ([trash.md](trash.md#where-its-kept)).
- **Nothing lands outside the folder.** An archive with a name that leads out (`../`, an absolute path, a link pointing out) is refused before anything is written. A zip's links are followed as each member is written, so links that each look inside but lead out one after another are refused too; a tar goes through Python's `data` filter, which also takes the `/` off an absolute name and leaves out devices. Extract and Decrypt write to a temporary folder first, and Compress and Encrypt to a temporary file, so a failure leaves nothing half done and no folders made for it.
- **Encryption is age's** ([age-encryption.org](https://age-encryption.org/v1)) with a passphrase: scrypt, at age's work factor of 18 (about a second and 256 MiB a try), makes the key that wraps a random one, and the contents are sealed in 64 KiB chunks with ChaCha20-Poly1305. So a wrong passphrase, or a file changed or cut short, fails and writes nothing. JIG's files open with `age -d` and `rage -d`, and theirs open here, armoured ones (`age -a`) too; one encrypted for a key rather than a passphrase can't be, and says so. A file asking for a work factor over 22 is refused, as age refuses it. It's tested against age's own test files (C2SP CCTV) and rage.
- **A folder is encrypted as a tar of it**, itself at the top, named `.tar.age`, and Decrypt gives the folder back. Outside JIG, `age -d photos.tar.age | tar x` does the same.
- **The passphrase** is a secret input, kept out of the activity records. Typed on the node, it's saved in the workflow as it is: link Get Environment Variable to keep it in a variable instead.
- **Not too big.** An archive that would unpack to more than 64 GB, or to far more than it takes (a member more than 200 times its size in a zip, past its first MB; a tar's members together more than 200 times the archive's size), is refused before anything is written, as a package is ([library/sharing/packages.md](../../library/sharing/packages.md)). A few hundred KB can otherwise hold gigabytes of repeated bytes (a zip bomb). A zip's sizes are what it says, and reading a member stops there; a tar's headers are read in turn, stopping at the first past the limit.
- **Speed.** 5,000 small files in 100 folders compress to a .zip in 0.4 s and extract in 0.45 s (.tar.gz 0.6 s and 0.9 s, .tar.xz 1.2 s and 0.9 s). 200 MiB encrypts and decrypts in 0.8 s each, about a second of it scrypt; a folder of the 5,000 files in 1.1 s and 1.5 s. All four are `slow` for the run queue.

### In the File Browser

Right-clicking a file or folder offers them, as the system's file manager does, each writing beside it with the nodes' defaults and selecting what it made:

- **Compress**, a submenu of the formats, for what's selected and shown (the file right-clicked when nothing is): one file or folder into an archive of its name, several into one archive, *Archive.zip* (or the format's extension) beside them. Its label counts what it compresses (*Compress 2 Items*), leaving out anything inside a folder also selected, as the engine does (`compressing.ts`).
- **Extract**, for archives (by their names), every one selected.
- **Encrypt…** for one file or folder, and **Decrypt…** for a `.age` file, ask for the passphrase in a dialog: Encrypt asks for it twice. A wrong one says so in the dialog, to try again. The passphrase goes to the engine in the request's body, never its URL, and isn't kept.
- **A name already taken** asks whether to replace it, saying what replacing does (Extract replaces files and merges folders), then runs with Overwrite.
- **From the engine:** the formats and the names Extract is offered for come from `GET /api/files/archives`, and a taken name and a wrong passphrase are told apart by the error's code ([architecture/api.md](../../architecture/api.md)), so the browser keeps no copy of either.
