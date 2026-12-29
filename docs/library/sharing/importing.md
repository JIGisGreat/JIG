# Importing

> Status: Implemented (`ImportTrust.svelte`, `ImportsPage.svelte`).

This page covers bringing a file into JIG: where an import starts, what the Import dialog shows first, how clashes with what's here are settled, what only a backup carries, how JIG guards what in a file can act, and the Imports list, where an import is reset or removed later.

- **Where:** File › Import… (a `.jig`, a `.json` file from before, or a prompt's `.md`, picked in the file dialog, [editors/file-browser/file-dialog.md](../../editors/file-browser/file-dialog.md)); dropping one from the computer onto the window; and the Import File node ([signed](signing.md#checked-at-import) only).
  - **A dropped file** is sent to the engine as it is, and kept in the cache's `uploads/` until it's imported or the dialog is closed, or for a day. Old ones are swept at start-up and every ten minutes, and Delete Everything empties the folder.
  - **A file named by its path** is read once, into a copy there that's hashed as it's copied. That copy is what's inspected, imported and kept with the import's record, and it's removed when done. So a file changed while it's open changes nothing ([fingerprints](signing.md#fingerprints)).
  - **What a file is** comes from what's in it, not its name: a zip, else JSON, or a prompt when its name ends in `.md`.
- **It shows what the file holds first.** Nothing is added until the user presses Import (`POST /api/import/inspect`, and the Inspect Package node). The Import dialog shows:
  - what kind of file it is, which JIG made it and when;
  - its name and description (Markdown, like a readme);
  - for a shared package, each asset chosen with its description, author and licence, then what they use; otherwise everything in it;
  - a backup's chats, database tables, layout and files;
  - its [fingerprint](signing.md#fingerprints), with a field to paste the one the sender gave; who [signed](signing.md#in-the-import-dialog) it; and an [update](versions.md#updating);
  - [what in it can act](#trust-at-import), with the Keep ticks;
  - what's here already, unchanged or a clash.
- **Ids are kept** when they're free, so references between imported things still work, and an imported default is still recognized as one.

## Clashes and what arrives

- **What's here already, unchanged, isn't a clash** (review Q4). Something with an id that's here and the same content is already here. It's listed as such, not written, and needs no rule.
  - Content is compared as [defaults](defaults.md) are, by their fingerprints. So the format version and a lock don't count, nor what [trust at import](#trust-at-import) changes (whether an automation is on, and *Never Ask*). Its files must match too.
  - So two packages that both carry a third author's workflow leave one copy of it, and Keep Both makes no `.001` of it. Only a different version under the same id is a clash.
- **What's here already** is settled once for the whole file:
  - *Keep Both*: the imported ones get new ids and `.001` names, and references inside the package are rewritten to match, so a copied dashboard places the copied widget.
  - *Replace*: the imported version wins. A locked workflow is left alone and listed as skipped.
  - *Skip*.

  The Import File node takes the rule as an input (Keep Both by default) and never asks. A task list that's here is a clash even when it's empty, the Inbox too, since Remove would otherwise delete it. A copied task list gets new task ids, its subtasks following, and so does a task whose id another list here has (ids are unique across lists).
- **A backup's chats and database** ([only a backup's](#what-only-a-backup-carries)) follow the same rule. Chats that are here are replaced, copied with new ids, or skipped. The database clashes when tables it fills have records here:
  - Replace empties those tables first.
  - Keep Both adds only the records that aren't here (`INSERT IGNORE`), since a table can't be kept twice.
  - Whatever the rule, a table here keeps its own definitions: the backup's fields for it, and anything else of its definitions that acts on later writes, are left out, and its other definitions are added only where there's none of that name (`IF NOT EXISTS`). Each statement is read as the check reads it, so how the file is laid out changes nothing.
  - Skip leaves the database alone.
- **The window's layout** in a backup is put back only when the user ticks it in the Import dialog. Then every window loads again with it, as after Delete Everything. The Import File node never puts it back: the window is the user's.
- **Background pictures** it carries are taken unless the user unticks them in the Import dialog ([Background pictures](packages.md#background-pictures)).
- **Catalogues** are matched by id, then by path. One that's missing is added with its id. What was filed in one that matched by path is moved to the one that's here.
- **Workspaces** become [saved workspaces](../assets.md#kinds), offered by the window's **+**. File › Import also adds them to the window. A name that's taken gets `.001`. Each gets an id of its own (`ws_…`), never a window tab's, which Show's `workspace:` names. Appending one from an asset library does the same. JIG's own shipped workspaces are the exception: they keep their ids (`ws-chat`), which the start-up tabs made from them share, so Show's `workspace:ws-chat` names the tab.
- **A newer format** than this version of JIG understands is refused with a message. An older one is migrated as it's read. A file with strange paths, too many entries, too much to unpack or too little room for it is refused ([Packages](packages.md)).
- **Automations arrive off and *Never Ask* approvals are reset** unless the user keeps them ([below](#trust-at-import)), from a shared package as from a backup.
- **Everything is read before anything is written**, so a document that can't be read stops the import, saying why, and what its catalogues add and its files' names are checked first too. So is every file a zip carries, against the hash its manifest gives: one that doesn't match stops the import before anything is written. One that fails afterwards, a file that can't be written for want of room, say, leaves what was written listed in the Imports list, to Remove. A workflow whose groups aren't tables, a catalogue with no name or an id JIG doesn't give, and a file name with a control character or a part past 255 bytes are refused as unreadable.
- **Imported things are ordinary saved documents**, at once in their editors and the Resource Manager. File › Import shows the workflow in the node editor used last when that's all the file held, and otherwise says what was imported.

### What only a backup carries

Chats, a database, the window's layout, projects and collections, calendars and address books. Any other file that has one is refused, whether a shared package or an export. A database's SurrealQL runs with every right over the user's database, and chats, a layout, projects, calendars and contacts are the user's own.

**Projects and collections** ([projects.md](../projects.md)) go as their records, a file each under `projects/`, with their pointers as they are and their default models. Their variables stay behind, as Preferences' do: a backup's are left out as it's written, and any found in one as it's read are dropped, with the names marked secret. The Import dialog counts them. Ones here already are one clash, unless they're here as they are (a backup restored where it was made leaves them alone, as it does the other kinds):

- Replace puts the backup's record over the one here, keeping the variables set here.
- Keep Both makes them again under new ids, the collections in a copy following it.
- Skip leaves them.

**Calendars** ([communication/calendar.md](../../communication/calendar.md)) go a file each under `calendars/`: the calendar's settings and its events' records, each with its iCalendar, links, who made it and its history. Events are records in `system`, which the database's export doesn't carry, so they go here. The Import dialog counts them and their events. Ones here already are one clash:

- Replace puts the backup's calendar and events over the one here.
- Keep Both makes them again under a new id.
- Skip leaves them.

An event whose id is another calendar's event's here gets one of its own, its UID kept, as Import Calendar does. Each is read again from its iCalendar, so one that doesn't read stops the import.

**Address books** ([communication/contacts.md](../../communication/contacts.md)) go the same way, a file each under `contacts/`: the address book's settings and its contacts' records, each with its vCard, who made it, its history and where it is on its server. The Import dialog counts them and their contacts, and a clash is resolved as calendars' are.

**A backup's database is checked before it runs** (`sharing/surql.py`), its tables', fields' and indexes' definitions too. Its SurrealQL may only be what JIG's export writes: `OPTION IMPORT`; tables, fields, indexes, analyzers and params defined; records inserted. Anything else refuses the whole file:

- a function, an event, a user or an access (each acts afterwards, on every change or sign-in);
- a definition that replaces one (`OVERWRITE`), which JIG's export never writes;
- what acts on every later write to a table the backup doesn't define itself (with `DEFINE TABLE`): a field's `VALUE`, `ASSERT`, `DEFAULT`, `COMPUTED`, `TYPE`, `READONLY`, `REFERENCE` or `PERMISSIONS` with a condition, and a `UNIQUE`, `HNSW` or `MTREE` index (a duplicate or a vector of another size is refused). The field named in a field's or index's definition is read whole (`a.on`, `` `on` ``, `tags[*]`) before the table that follows its `ON`. On the backup's own tables they're kept, as JIG's export writes them;
- any other statement, or one inside a value (SurrealDB runs `[1, DELETE notes]`);
- a call to the user's own `fn::` functions, or a script (`function() { … }`).

It reads strings, comments, quoted names and regular expressions (`/…/`) as SurrealDB does, so a quote or a comment's start inside one hides nothing after it. A `/` after a word, which SurrealDB may read as either a regular expression or a division, is read as code, and refused if it would hide a quote or a comment.

The tables it fills, for clashes and Replace, are the ones it names, not the manifest's. So a backup leaves out the database's functions and events ([architecture/database/records.md](../../architecture/database/records.md#operations)). One made under SurrealDB 2 is read as 3 reads it, then checked again ([architecture/database/server.md](../../architecture/database/server.md#data-from-surrealdb-2)).

## Trust at import

Importing someone's work is trusting them with the user's computer. A workflow can run a command or write anywhere the user can. An automation runs one with nobody watching. A tool set to *Never Ask* lets a model call it unasked. The engine handles all of this, and the Import dialog shows it (`ImportTrust.svelte`), review Q25.

- **What can act is listed** in the Import dialog, by thing, before anything is added:
  - each workflow's side-effect nodes by name and how many (*Save Text ×2, Run Command*, [graph/nodes/writing-nodes.md](../../graph/nodes/writing-nodes.md#shape)), including its linked workflows', in the file or here;
  - each Run Command's command, and each Python Script's code or file ([nodes/python-script.md](../../nodes/python-script.md)), when typed on the node (one from links says so);
  - each skill's scripts (its files under `scripts/`);
  - each automation's trigger and the workflow it runs, and whether it takes any of the user's calendars, accounts or sites;
  - a backup's database, by the tables it adds records to;
  - every *Never Ask*, at any depth: Tool Approvals, nodes' Approvals and tool entries ([ai/tools/approving.md](../../ai/tools/approving.md)).

  With none, it says nothing in it can act. It lists what JIG marks; it isn't a scan, and a workflow without side effects can still send what it reads to a web address.
- **What runs when shown is listed** too: each dashboard placement and widget data source that runs its workflow, or its node ([editors/layout-editor/layout-document.md](../../editors/layout-editor/layout-document.md#a-node-as-a-data-source)), when shown or on a timer ([editors/dashboard/placements.md](../../editors/dashboard/placements.md#workflow-forms)), with the workflow or node it runs (the user's own included) and how often.
  - **A dashboard that places a widget here** lists that widget's, as *your widget, left as it is*. It's the user's, and runs as they set it wherever it's shown. So the package's wires after it would start its workflows unasked: unless kept, they're removed. What they'd send stays, as it runs nothing.
  - **A dashboard's wires that run something after those** are listed too, each naming the placement whose event leads to it. So a form run when shown whose Finished runs another shows both ([editors/dashboard/apps.md](../../editors/dashboard/apps.md#sharing-an-app)).
  - **A workspace's node editors with Live on**, and those in a dashboard's or widget's areas, are listed with the workflow each would run, since Live runs it as soon as it's shown ([graph/execution/caching-and-live-runs.md](../../graph/execution/caching-and-live-runs.md#live-runs)), and an imported workspace joins the window and is shown at once. An area showing another editor counts too, as its node editor keeps Live for when it's shown again.
- **What's changed as it arrives:**
  - automations come in off, and one whose trigger takes any of the user's calendars, accounts or sites, or no folder or one outside the files folder, even when kept, from a backup too ([why](exporting.md#automations-in-a-shared-package));
  - the package's placements and data sources that run when shown run only when asked;
  - its dashboards' wires that run something after a widget here are removed;
  - its workspaces' node editors arrive with Live off, and so do the window's layout's, when a backup's is put back;
  - every *Never Ask* becomes *Default*, so the agent's own setting or Preferences › AI (*Always Ask* to start) decides.

  Nothing else is touched; the other approvals are already asks.
- **What here runs it** is listed and changed too, which the package can't show: the enabled automation that runs a workflow it replaces, or an agent that calls one unasked, by name or by a catalogue it's filed in.
  - Everything here that names what's written, or takes it in by a catalogue entry, directly or through workflows, agents and skills, is found (`sharing/onto.py`).
  - An enabled automation is turned off, a *Never Ask* reset, and a dashboard's placement or a widget's data source that runs it when shown or on a timer is made to run only when asked.
  - An agent whose behaviour runs it is listed and left, as it runs with every message; so is a locked workflow.
  - The dialog lists what the conflict rule chosen reaches (Keep Both reaches only what takes in its copies), and the import's result lists it as `here`.
- **Keeping them:** under the list, **Keep automations and runs when shown** and **Keep approvals**, unticked, shown when there's something for them. Ticked, those arrive as they were. They're the API's `keep_automations` (placements and data sources too, the package's and here, and Live) and `keep_approvals`. The Import File node has neither and never keeps, so a workflow can't import something and turn it on.
- **Backups too.** A backup might be someone else's, and the file itself says whether it is one. Restoring one's own, the user ticks both; an automation that takes any of theirs, or has no folder or one outside the files folder, still arrives off, to turn on again. Outside a backup, which carries its projects, an automation's project is cleared.
- **Afterwards** File › Import says what was turned off and reset, and where to turn each back on (the Automations editor, the agent's Tools). The import's result lists them (`turned_off`, `reset`, `manual`; a workspace's node editors whose Live was turned off are in `manual` as `workspace`, and the window's layout's as `window`).

## The Imports list

An import isn't an undo step ([editors/window/saving-and-undo.md](../../editors/window/saving-and-undo.md#undo)), review Q24. Instead, it's undone, or its things put back as they came, from the Imports list. The list is in the engine and its nodes, and in **Preferences › Imports** (`ImportsPage.svelte`), where each import shows its things with their states, and Reset (one or all), Remove… and Forget….

- **Every import but a backup is recorded** in `data/imports/<id>/` (`operations/import_list.py`):
  - the file as imported (`original.jig`, or `.json` or `.md`);
  - what it wrote as it arrived (`arrived.jig`, after Keep Both's renames and trust at import);
  - what Replace overwrote, as it was (`replaced.jig`);
  - and `import.json`: when, the file's name and fingerprint, the rule and Keep ticks, each thing it added or replaced (its id here and in the file), the catalogues it added, and, for [updates](versions.md#updating), its author's [`package`](versions.md) and who signed it (`signer`).

  Things already here or skipped aren't recorded, and an import that wrote nothing isn't listed.
- **The list** shows each import, newest first, with its size (the copies too) and its things with their states. States are worked out against the arrived copies, as [duplicates](#clashes-and-what-arrives) are: *unchanged*, *changed* since, or *removed*. Whether an automation is on and *Never Ask* don't count, as for duplicates. One import alone also names, for each thing, what else here uses it (`used_by`), which Remove would leave with something missing.
- **Reset** brings things back as they arrived: one, some (by `<kind>/<id>`) or all. It goes through the same import with *Replace* and the import's own Keep ticks: automations off, approvals reset and [what here runs them](#trust-at-import) changed again, unless the import kept them. One removed since comes back. A locked workflow is left, and listed as skipped. The dialog asks first when that loses changes.
- **Remove** deletes what the import added, changes since too, so the dialog asks first, naming what's changed and what uses it. It puts back what the import replaced, then deletes the catalogues it added that have nothing filed in them, and the record. A locked workflow it added is kept, and listed with why, as is anything else that can't be deleted (the Inbox). Reset lists what it left the same way.
- **Forget** drops the record and its copies and leaves the things, as ordinary saved documents. Preferences asks first, since the import can't be reset or removed afterwards.
- **Backups aren't listed.** A backup puts the user's own work back, and keeping a copy of each would double them. Delete Everything empties the list, and backups don't carry it.
