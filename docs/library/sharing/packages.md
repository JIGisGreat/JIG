# Packages

> Status: Implemented (`sharing/zips.py`, `sharing/entries.py`).

A package is the file every export writes and every import reads. This page covers what's inside one, how it's written so the same things give the same bytes, the limits an import holds it to, and the files it carries besides documents: image resources, the files of Python Scripts, and background pictures.

A package is a zip named `<name>.jig`, as a `.docx` is a zip. It holds a manifest, and each document and file it carries as it's kept in the data folder. So renamed to `.zip`, it can be unzipped and read with ordinary tools. It isn't named `.zip` because browsers and file managers treat a zip as a folder (Safari unpacks one it downloads), and a package unpacked or changed no longer imports. Inside:


```text
Starter Kit.jig
  manifest.json
  workflows/default-summarize.json
  prompts/summarize.md
  skills/notes/SKILL.md          skills/notes/scripts/go.sh
  agents/2b9e….json              agents/2b9e…/avatar-1a2b3c4d5e6f.png
  fonts/7c1d….json               fonts/7c1d…/Aileron-Bold.woff2
  widgets/welcome.json           dashboards/home.json
  workspaces/w_x1.json           catalogues.json
  automations/….json             (in a shared package, when chosen)
  (a backup only)
  tasks/inbox.json
  chats/folders.json             chats/<id>.json
  database.surql                 layout.json
  projects/<id>.json
  window/backgrounds/background-….jpg
  images/<id>.webp               images/<id>.json
  scripts/tools/main.py          scripts/tools/helper.py
```

```jsonc
// manifest.json
{
  "format": "jig.package",
  "version": 3,                          // 4 when it's signed (see Signing)
  "kind": "share",                       // "share", "backup", or "" (an export of some things)
  "jig": "0.9.0",                        // the version of JIG that made it
  "name": "Starter Kit",
  "description": "A note for **Home** and a summarizer.",   // Markdown, shown on import
  "updated": "2026-10-07T04:52:31Z",     // when what it carries last changed
  "items": ["widget:welcome", "lib:default-summarize:root"], // a shared package: what was chosen
                                         // (assets by key, automations as "automation:<id>")
  "package": { "id": "ada.starter-kit", "version": "1.2.0" },  // its author's (see Authors' versions)
  "database": { "tables": ["notes"] },   // a backup's
  "entries": { "workflows/default-summarize.json": { "size": 5120, "sha256": "…" }, "…": {} }
}
```

- **Each document is exactly as saved** (a prompt or a skill as its file's text), so importing is the same as saving it. Each keeps its own `format` and `version` for migration ([graph/model.md](../../graph/model.md#versions-and-migration)). Pictures and a skill's other files are themselves, not base64. A backup's chats are a file each, its database the SurrealQL its export writes, and its layout the window's, with the pictures it shows behind editors under `window/backgrounds/`.
- **The same bytes each time.** Entries are written in path order, the manifest first, each dated 1980-01-01 with the same permissions and compression. `updated` is the newest change to what the package carries, not the time of exporting. So exporting the same things twice gives the same file and the same [fingerprint](signing.md#fingerprints), and an author's published fingerprint stays right until they change something.
  - `updated` comes from the times of the files the package carries and its chats'. A workspace from the window has none, and a backup's database, as its export writes it, has no dates, so changing only the database leaves `updated` as it was.
  - A backup is named for that day too (*Backup 2026-10-07*).
  - Pictures and other files already compressed are stored as they are.
- **Written entry by entry**, to a temporary file renamed into place. The documents are gathered (following what each uses needs them), and each picture or other file is copied from its own file, so the files are never held in memory. A backup of 3,000 workflows and 512 MB of files writes in about two seconds, at the memory the engine had before.
- **Read by its manifest.** Every entry is listed with its size and hash. Import refuses a zip that:
  - has entries that aren't in the manifest or don't match it;
  - has strange paths (absolute, `..`, backslashes, hidden or duplicated names, links), which [archives](../../editors/file-browser/nodes.md#archives-and-encryption) refuse too;
  - has too many entries (100,000, beside the manifest and a [signed](signing.md#signing) package's two signature entries), or unpacks to too much (64 GB).

  These are checked before anything is unpacked and again while reading, so a zip that lies about its sizes stops there. Export refuses what import would (too many entries, too much, or a manifest too big, 64 MB, which long paths reach first) before writing anything, so what JIG writes it reads back.
- **Catalogues** are the ones what it carries is filed in, with their parents. A backup has them all.
- **Exported workflows go out unlocked**: a lock is the user's, on their install ([graph/model.md](../../graph/model.md#locked-workflows)).
- **JSON packages still import:** version 2, one JSON document with the same contents under `contents` and the files as base64 under `files` (the earlier form), and version 1 (workflows, workspaces and catalogues only).
- **Older still:** what was exported before JIG's ids and keys were in Canadian English, or before it was called JIG, isn't read since v0.2. Import it into v0.1 and export it again.

## What a package can't do

**Exceed its sizes.** These keep a small file from making Inspect or Import run out of memory, time or room:

- **Compression:** an entry that would unpack to more than 200 times what it takes in the zip is refused. Export stores such an entry uncompressed instead.
- **Documents** are read whole, so each is at most 64 MB, and all of them 256 MB. A backup's database is at most 1 GB, and a JSON file 256 MB.
- **Files** are each checked against their hash before anything is written, then copied to disk a piece at a time, checked again, and compared with what's here by hash. An import whose files need more room than the data folder has (with 256 MB to spare) is refused before anything is written.
- **A prompt's front matter** that uses YAML aliases (a few hundred bytes can stand for a billion values), or runs past 64 KB, is refused.

**Overwrite silently.**

- **Ids:** every id in a package must be one JIG gives: letters, digits, `_` and `-`, up to 64, the whole id. So none is saved under another's file name (`ws.abc` as `ws_abc`).
- **Skills:** a skill is never written over a folder that holds something else, such as a skill renamed by hand whose `SKILL.md` names another id. It goes into a free folder beside it, and Remove deletes only the skill it added.
- **Background pictures and previews:** the window's backgrounds are written only under a background's name (`background-<hash>.png`, and the other picture types), and none with Background pictures off; assets' previews only under a preview's (`preview-<hash>.webp`). Each is named by its content, so one is kept only when its bytes hash to its name and are a picture of the type its name says, and never over one that's here, the sign-in screen's background included: a picture of that name here is the same picture already. A camera's JPEG with more than one picture in it (Pillow's MPO) is a JPEG for a `.jpg` or `.jpeg` name. A picture refused is listed among what the import skipped, by its name; one that's here already isn't.

## Image resources

Image resources ([graph/images/image-values.md](../../graph/images/image-values.md#images-as-resources)) go with whatever names them, in every kind of package: a canvas's picture, a workflow's Image input, a prompt that names one. A backup carries every one. Each is its WebP and its record (name, description, catalogue) under `images/`, and its catalogue goes with it. An image only in the cache, a run's, doesn't go.

**Importing** keeps each under its id, which is its content's, so two can't clash (`operations/image_packages.py`).

- **One here already** is left as it is, its name too.
- **One that isn't kept:** its bytes aren't what its id says, or it isn't a picture as JIG keeps one (a WebP no larger than 2,048 on its longer side, not animated, with no metadata).
- **Its catalogue** is merged as the package's others are.
- **The Import dialog counts them**, and the Imports list's Remove leaves them, as something else may use them.

## Scripts carried

A Python Script in File mode ([nodes/python-script.md](../../nodes/python-script.md)) runs a `.py` file, which may import modules beside it. So a workflow that runs one goes with its files, in Export Workflow, Export Workspace and Share Assets (`sharing/carried_scripts.py`, `operations/script_packages.py`).

The script and the local modules it imports go under `scripts/<folder>/`, laid out as they are beside it. The folder is named after the script's own (`tools.001` after another folder of that name). The node's Script names that place, `scripts/tools/main.py`, a path in the files folder.

- **What it imports** is read with Python's `ast`, never run: `import a.b`, `from a import b`, relative imports, and `importlib.import_module` or `__import__` given a constant name.
  - It's followed through each module that's carried, every module read once, so a cycle ends.
  - A name is looked for as Python's path finder looks, with the script's folder first on `sys.path`: a package's `__init__.py`, a module, a namespace package.
  - Only files in the script's folder and the folders under it go. Never one a link leads out of, nor the standard library or installed packages, which the Python that runs it has.
  - A module that doesn't parse goes as it is.
- **What can't go is said.** A Script given by links isn't known until it runs, and a file that isn't there can't go. The export lists each, *“Clean”: Python Script › Script, from links*, in its result (`not_carried`), its manifest (`scripts_not_carried`) and the Import dialog, as [secrets left out](exporting.md#secrets) are listed.
- **Importing** puts each folder in the files folder's `scripts/`:
  - under its name when nothing's there, or when the same files are, as an import of it before left them;
  - otherwise in the first of `tools.001`, `tools.002`… that's free or holds them, and the node's Script follows.

  A file here is never written over, and importing the same package again finds its copy, so the workflow is here already. Only the scripts of the workflows taken go. The Imports list's Remove leaves them, as it leaves image resources, since they're the user's files now.
- **Signed and listed.** They're entries of the package, so `SHA256SUMS` covers them, and a script changed after signing breaks the signature. What can act lists, under each Python Script's file, the files it carries (`carried`).
- **Backups don't carry them.** A backup puts the workflows back as they were, pointing where they did, and the files folder is the user's own to keep ([Backups and shared packages](exporting.md#backups-and-shared-packages)).

Finding them is quick: a script that imports 300 modules beside it, each importing the next, exported with them in 0.08 s.

## Background pictures

Pictures shown behind things ([editors/window/backgrounds.md](../../editors/window/backgrounds.md)) are the user's choice of look, often large, and sometimes personal. So both ends choose whether they travel.

They're the files named `background-<hash>.<ext>`, wherever they're kept: an agent's chat background, a dashboard's picture, a chat's own, and the window's (`window/backgrounds/`). They go with whatever names them: a backup's layout, an exported workspace's areas, a dashboard's area widgets. An avatar isn't one.

- **Exporting:** Export Workflow…, Export Workspace…, Export Backup… and Share Assets… have **Background pictures**, ticked by default. So do the Export Workflow, Export Backup and Share Assets nodes.
- **Importing:** when the file carries any, the Import dialog shows **Background pictures (N)**, ticked. So does the Import File node.
- **Left out**, at either end, the pictures aren't written and nothing in the package names one any more. An area's or Preferences' picture setting is dropped, so it follows the level under it ([editors/window/backgrounds.md](../../editors/window/backgrounds.md)). An agent's, dashboard's or chat's picture is none. Dim, blur and the effects stay.
