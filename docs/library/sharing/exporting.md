# Exporting

> Status: Implemented.

This page covers what JIG exports and how: the kinds of thing that can be exported, how an export follows what a thing uses, what it leaves out on purpose (a workspace's view, and secrets), a prompt exported on its own, and the two reasons to export, a backup and a shared package, which can bring automations. The file an export writes is described in [Packages](packages.md).

## What can be exported

| Thing | Format | Notes |
|---|---|---|
| A workflow | `jig.workflow` (the saved document as is, [graph/model.md](../../graph/model.md#workflow-document)) | Carried in packages, and imported on its own as JSON (a single workflow exports as a package of one) |
| A workspace | `jig.workspace`: one workspace (its id, name, icon and the icon's colour, and area tree, or a canvas's windows, notes, annotations and view and its own area, with its view options and background, [editors/window/canvases.md](../../editors/window/canvases.md), with each area's editor state, its content's view state left out, [below](#what-exports-leave-out)) | Exported in a package, with the workflows its node editors show; a saved workspace ([assets.md](../assets.md#kinds)) is shared as an asset with them too |
| A package | `jig.package`: a `.jig` file, a zip of a manifest and the documents and files it carries ([Packages](packages.md); earlier versions wrote one JSON document) | Anything: Export Workflow (alone or with what it uses), Export Workspace, a shared package, a backup |
| A prompt | Its own Markdown file, named after it ([below](#a-single-prompt)) | Export… in the Prompts editor or the Resource Manager, and the Export Prompt node |

A single agent, layout or dashboard document (`jig.agent`, `jig.layout`, `jig.dashboard`) imports too, and so does an older widget's `jig.widget`, though JIG exports them in packages.

**Exports are files on the engine's filesystem**, not downloads. You pick where in the file dialog ([editors/file-browser/file-dialog.md](../../editors/file-browser/file-dialog.md)), so the file lands where workflows can read it.

- **Every export is a package**, `<name>.jig`, even a single workflow, so there's one kind of JIG file.
- **The engine ends the name in `.jig`**, whatever the name you picked ends in, and says where the file went.
- **Older JSON files** (`.jig.json`, `.sunday.json`) still import.

## Links and dependencies

Things use other things by key:

- a workflow links workflows (`lib:<workflow>:<group>`) and prompts (`prompt:<id>`);
- an agent names its behaviour and its tools and skills;
- a widget names its data sources' workflows, and a dashboard the workflows and widgets it places;
- a skill names the tools it lends;
- a theme names its [fonts](../fonts.md#shared) by their names.

An export follows those keys, wherever they are in a document. It carries what they name, and what that uses, so everything works after importing. Something a document names that's gone is left out; it shows as missing there, as it does here.

**Export Workflow…** opens the file dialog with the choice in its sidebar, as Blender's exporters show their options:

- **Include It** (the default): a package with what the workflow uses, directly or not (the workflows and prompts it links, an agent a node names…), and the catalogues they're in.
- **Make Local**: one workflow with every linked group and prompt copied in (Blender's *Make Local All*), so it stands alone. The copies get local group ids (`local_<hash>`, the same each time it's exported).

The saved version is exported. The dialog says so when the workflow has unsaved changes, and a workflow that was never saved has to be saved first.

**Export Workspace…** exports the active workspace in a package, with the saved workflows its node editors show and what they use. Its file dialog's sidebar has Include tools' catalogues, Background pictures and [Sign With](signing.md#sign-with), but no Version: a workspace isn't a release.

**Tools' catalogues.** An agent's or a skill's tool entry can name a whole catalogue of workflows ([ai/tools/choosing-tools.md](../../ai/tools/choosing-tools.md)).

- **Not followed by default.** A catalogue like *AI* could carry far more than you meant. So the entry stays, and finds what's filed there on the install it lands on.
- **Include tools' catalogues**, off by default, follows them. It's for an agent whose tools are a catalogue of its own workflows. It carries every workflow asset filed there (and under it, unless the entry says not) and what each uses.
- **What it follows:** the tool entries of whatever goes (an agent's, an Agent node's, a skill's), not a skills entry naming a catalogue.
- **Where it is:** a tick in Export Workflow…'s and Export Workspace…'s sidebars and in Share Assets (not with Make Local, which carries one workflow), `tool_catalogues` on `/api/export`, and an input of the Export Workflow and Share Assets nodes. A shared package lists these workflows with what the assets use, so they need no details of their own.

## What exports leave out

**A workspace's content view state.** A workspace is its layout and how each editor is presented: headers and sidebars shown or hidden, a list's filters and sort, an editor's settings. It isn't where its content is. So an exported workspace leaves out:

- **Where it is:** the node editor's zoom and paths into groups (the workflow shown stays, and goes in the package); a list's selection and the folders or groups opened in it; the Database editor's table, page and query; the Tasks editor's list and a Task editor's task.
- **What's the user's own:** what was typed in a search, a chat's draft and its pictures, the chat or terminal shown, a Text editor's file, the File Browser's folder and where it has been, the values given a Widget area's and a Dashboard area's parameters, and each area's Back.

What stays is how each editor is presented: sidebars and tabs, filters and sorts, columns, the dashboard, widget or agent shown, and Editor Settings. The workspace opens on the importer's install with each editor at its start. A backup keeps the layout whole: it's the user's own window, put back as it was.

Each editor type names its content keys in one place in the engine (`sharing/views.py`, `CONTENT`). The engine's tests fail on an editor type it doesn't name, so a new editor has to say what it leaves out.

### Secrets

**What's typed on a node's secret inputs** is left out. Those are a Git node's Token; HTTP Request's, Read Page's and Download File's Secret Headers; Run Command's Environment; Encrypt's and Decrypt's Passphrase; Set Environment Variable's Value; and any input a node marks `secret` ([graph/nodes/writing-nodes.md](../../graph/nodes/writing-nodes.md#shape)).

- **Where:** an export of a workflow or a workspace, and a shared package, leave the values out wherever they're typed: on a workflow's nodes at any depth, and on the node tool entries of agents, skills and Agent nodes that set them (`sharing/secret_inputs.py`). The saved documents aren't touched.
- **Links stay.** A key kept in a variable and read with Get Environment Variable travels as the link, and the receiver sets the variable.

**Typed, and linked to one.** A secret input's links are followed back, and what's typed where they start is left out too (`sharing/secret_links.py`).

- **Followed:** past reroutes; past a constant whose own input is linked; into and out of groups; and through link keys into the package's other workflows.
- **Left out where they start:** a constant node's value (String, Value, any Input node that outputs what's typed on it); a workflow's or group's input default; the value typed on a group instance's input; and the value a widget's data source types for the workflow's input.
- **Listed** with the input it feeds, *“Deploy”: Git Push › Token (from String)*, and the workflow it was in when that's another one, *(from String in “Keeper”)*. The links stay.

**What JIG marks, not a scan.** The walk stops at any other node. What a Format String, or any node, makes from its inputs goes as it is. So does a key typed somewhere that isn't linked to a secret input. JIG can't tell a key from any other text, so it doesn't guess by name or pattern. Keep keys in variables, set in Preferences › Environment, and link Get Environment Variable to the input: the variable never leaves this install.

**What the walk doesn't follow.** These go as they are, and are yours to check before sharing, as a key typed anywhere else is:

- **A muted node.** It passes a value through as it runs ([graph/model.md](../../graph/model.md#node-display)), but the walk stops there as at any other node. So a String linked through a muted Format String to a Token goes.
- **A value typed in an automation's or task's input binding** ([automation/automations.md](../../automation/automations.md#inputs)), in a shared package's automation too, though it may set a workflow input that feeds a secret one.
- **A widget parameter's default** that a data source's binding passes on.

**The export says what it left out**, each as *“Deploy”: Git Push › Token*:

- the Exported dialog lists them, and a workflow's or workspace's export says so in its message;
- the result has `left_out`, which is Export Workflow's and Share Assets' *Left Out* output;
- the manifest lists them (`secrets_left_out`), and the Import dialog shows them as *Secrets left out*, for the receiver to type their own.

A backup keeps secrets: it's the user's own, to put back as it was.

### A single prompt

A prompt's file is named by its id (`data/prompts/<id>.md`, [ai/prompts.md](../../ai/prompts.md)). An id means nothing to someone receiving it, so **Export…** (in the Prompts editor's menus and the Resource Manager's) writes the file under the prompt's name instead, `Summarize.md`, picked in the file dialog.

- **It's the prompt's file as last saved.** Its front matter holds its id, so importing it finds the same prompt whatever the file is called. Workflows that link it, here or on another install, keep working.
- **In packages and backups**, where nobody sees the files, prompts stay under their ids.

Importing a `.md` file reads it as a prompt:

- **No id in its front matter** (written by hand, or from elsewhere): it gets one made from its content, so importing it twice finds the first copy. Its name is the file's when its front matter has none.
- **Keep Both** writes the copy's new id into its front matter.
- **A name taken:** a prompt or skill whose name one here has, under another id, gets `.001`, since their names are unique.

Skills have no single export: a skill is a folder, so it goes in a package (Share…).

## Backups and shared packages

There are two reasons to export, kept apart because they need different things ([assets.md](../assets.md#what-assets-are-for)).

**A backup** keeps the user's own work: everything, asset or not, with no details asked for.

- **File › Export Backup…** opens the file dialog with what can be left out in its sidebar: chats, the database, and the window's layout with the Preferences kept in it.
- **Always in it:** the workflows, prompts, skills, agents, widgets, dashboards, automations, task lists, catalogues, saved workspaces, and projects and collections.
- **Never in a backup:** environment variables (they can hold keys; Preferences shows which are set), the files folder (the user's files, kept by their own means), the log and the cache.
- **The data folder is a backup too**, for those who manage files themselves, but nobody should have to.

**A shared package** is for someone else: assets only, each with its description, author and licence, and what they use.

- **Share Assets…** (the File menu, or Share… on an asset in the Resource Manager) lists the assets and marks those missing details, what it was opened with first and ticked. A chosen one missing any has a field for each under its row that its kind keeps, filled in there and saved to the asset as its sidebar in the Resource Manager would, an undo step. A detail counts as filled only once the engine has saved it: the asset is read again after the change, so one refused, or held as an open workflow's or a draft's unsaved change, is still asked for (saving it where it's open saves the detail). It won't export until the chosen ones have them. The package gets a name and a Markdown description.
- **Importing one** shows those details first, like a readme.
- **What the assets use goes with them** whether or not it's an asset itself (a widget's workflow), since they don't work without it. The Import dialog lists those apart.
- **Automations can be chosen too**, though they aren't assets: they need no details, and bring what they run ([below](#automations-in-a-shared-package)).
- **Never shared:** task lists, chats, the database and the layout.
- **A saved workspace** shared as an asset carries the saved workflows its node editors show, as Export Workspace does. Those need no details of their own.

### Automations in a shared package

A package can bring the automation that runs its workflow, such as one that reads a morning brief each weekday. An automation isn't an asset, so it has no description, author or licence of its own to ask for.

- **Where it's chosen:** Share Assets lists the automations after the assets; Share… in the Automations editor's Automation menu and right-click opens it with them chosen; and the Share Assets node and `/api/export` take `automation:<id>` among the keys (the manifest's `items` has it too).
- **What it brings:** the workflow or agent it runs, and what that uses, as an asset's uses go with it. Its name, description, triggers, overlap, notify and input bindings go as they are, a value typed in a binding too ([Secrets](#secrets)). Nothing else names an automation by key, so only one chosen goes.
- **What names this install's things is left out**, so it never points at the sender's:

  | Trigger or field | What goes |
  |---|---|
  | Schedule, start-up | As it is; a time zone left as the system's is the receiver's system's |
  | Calendar event | Its calendars left out; its title, time and offset go |
  | Mail received | Its accounts left out; its folder, senders and subject go |
  | Form submitted | Its sites left out; the form's name goes |
  | File changed | Its folder, when it's in the files folder, as a path from it, so it names the same place in the receiver's; one outside it (absolute, `~`, or up out of it) is left out, *a folder not chosen yet*, which never fires |
  | Its project | Left out: projects go only in backups |

- **A trigger left without its calendars, accounts or sites takes any of the receiver's**, and one whose folder was left out takes none: the Import dialog says so beside its trigger, *Takes mail in any of your accounts*, and the user chooses theirs in the Automations editor. **An automation whose trigger reads the receiver's data** (Calendar event, Mail received, Form submitted, File changed) **arrives off even when the user keeps automations**, from a backup too ([importing.md](importing.md#trust-at-import)); only a schedule's and start-up's follow the Keep tick. The import holds to this itself, from what the file's triggers are, as a file needn't have been made by JIG: one that names accounts by hand arrives off as one that takes any does. The project is kept only when it's here or the file brings it (a backup's), never because the file calls itself a backup.
- **The sender is told what each left behind** (its accounts, calendars, sites, folder or project): in the Exported dialog, the export's `left_behind` and Share Assets' *Left Behind* output.
- **The saved automation isn't touched**, only the copy that goes. An export that isn't a backup leaves the same out wherever an automation is in it.

Assets' **previews** go with whatever names them, under `library/previews/`, in every kind of package ([assets.md](../assets.md#previews)); only a preview's name is written from one.

Both are the same package format with a `kind`. Nothing stops anyone passing a backup around, but a shared package carries what's needed to use it, which should make it the kind people look for. Export Workflow and Export Workspace make neither: they export some things as they are, for the user's own use.
