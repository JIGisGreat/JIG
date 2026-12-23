# Assets

> Status: **Implemented** for workflow, agent, skill, prompt, dashboard, layout, theme, font and saved workspace assets, and [asset libraries](#asset-libraries). Everything is browsed in the Resource Manager ([editors/resource-manager.md](../editors/resource-manager.md)); linking is in [graph/groups.md](../graph/groups.md#linked-workflows).

Assets are Blender's asset system, for JIG's reusable pieces, and the one way anything is offered for reuse: the Add menu, agents' tools, a dashboard's widget list and every picker draw from the library, filtered by kind. A new reusable thing becomes an asset kind rather than getting its own list ([PHILOSOPHY.md](../PHILOSOPHY.md#modularity)).

## What assets are for

Being an asset is about **offering** something, not about being allowed to use it:

- **Menus and pickers stay short.** Only assets are offered in the Add menu, agents' tool pickers and the like, so they don't fill up with every workflow and widget ever made, or swamp agents. A dashboard's Add menu and toolbar are the exception: what's placed there is usually the user's own, so they list the assets first and then the other saved workflows and widgets, under Others.
- **It asks for what others need.** Marking something as an asset is a statement of intent. It asks for the details that let someone else (a person, or a model choosing a tool) use it: a description, its inputs described, an author and a licence. Sharing is built on assets for this reason ([sharing/exporting.md](sharing/exporting.md#backups-and-shared-packages)): a shared package documents itself.
- **Using something where it's made never needs it.** An agent chats and does tasks, a widget sits on the dashboard it was made for, a dashboard is shown in any Dashboard editor, and a workflow runs and is linked by dragging it in, all without being assets. Everything is listed in the Resource Manager and its editor's browser, and filed in catalogues, asset or not ([below](#catalogues)).

## Assets

- **Mark as Asset** makes something an asset; **Clear Asset** undoes it. A cleared thing is kept, with its catalogue, and links to a workflow asset keep working.
- **Both are in the same places for every kind that can be one** (workflows and the groups in them, behaviours, agents, dashboards and widgets):
  - in the Resource Manager: its Resource menu with it selected, its right-click and its sidebar ([editors/resource-manager.md](../editors/resource-manager.md));
  - in its own editor: the header menu (the node editor's Node menu, for the workflow or group shown, and right-clicking a group's instance), the sidebar's Asset section (the node editor's Workflow/Group tab), and right-clicking it where the editor lists them in folders (the Agents list).

  Skills and prompts are always assets, so they have neither. The items and the section are made once (`asset-target.ts`, `AssetSection.svelte`), so a new kind gets every place.
- **Its name** is the group's (the workflow's, for the root).
- **Its metadata** is Blender's: catalogue, description, tags, author, licence and copyright, and a [preview](#previews). It's stored with the group (`asset` in [graph/model.md](../graph/model.md#workflow-document)). Every kind has all of it ([below](#kinds)), and the author, licence and copyright can start from [defaults](#defaults).
- **Metadata is written with models in mind.** A model offered a workflow as a tool ([ai/tools/workflows-as-tools.md](../ai/tools/workflows-as-tools.md)) reads its description and its sockets' names, types and descriptions, so the sidebar shows an asset's interface.

## Kinds

Every asset has a `type`. Kinds share the metadata, catalogues and browser; each has its own format and uses.

| Kind | Status | Stored as | Used by |
|---|---|---|---|
| `workflow` | Implemented | A group in a saved workflow (`data/workflows/`) | The Add menu (as a linked or local group instance), agents as tools, automations, widgets' data sources and actions. A workflow's **usage** narrows where it's offered: a behaviour is offered where an agent's workflow is picked ([ai/agents/behaviours.md](../ai/agents/behaviours.md)) |
| `agent` | Implemented | `data/agents/<id>.json`, key `agent:<id>`: a behaviour by link key, its input values, an icon and greeting, its description and catalogue, and the rest of the metadata while it's an asset | Chats, task assignees and automations whether or not it's an asset; other agents' tools only as an asset ([ai/agents/agents.md](../ai/agents/agents.md)) |
| `prompt` | Implemented | `data/prompts/<id>.md`: the template, with its variables and the metadata in YAML front matter | A linked group in workflows (its variables as sockets), Fill Prompt, chats (planned); edited in the Prompts editor, [ai/prompts.md](../ai/prompts.md) |
| `skill` | Implemented | `data/skills/<id>/` in the Agent Skills layout (`SKILL.md` and resources), key `skill:<id>`; the metadata is in the front matter. Always an asset: being picked is all a skill is for | Agents ([ai/skills/README.md](../ai/skills/README.md)) |
| `layout` | Implemented | `data/layouts/<id>.json` (a widget, the one type made yet), key `layout:<id>`, like an agent: its description and catalogue itself, `asset` while it's an asset | Dashboards whether or not it's an asset (New Widget, a dashboard's Add menu and toolbar, under Assets or Others, dragging from the Resource Manager) ([editors/layout-editor/README.md](../editors/layout-editor/README.md)) |
| `theme` | Implemented | `data/themes/<id>.json`, key `theme:<id>`, like a skill always an asset, its metadata its own fields; the built-in ones read from the app, read only ([themes.md](themes.md#themes-as-assets)) | The window and Layouts |
| `font` | Implemented | `data/fonts/<id>.json`, key `font:<id>`, with its files in `data/fonts/<id>/`, always an asset, its metadata its own fields ([fonts.md](fonts.md)) | Themes, by its name |
| `dashboard` | Implemented | `data/dashboards/<id>.json`, key `dashboard:<id>`, the same way | Dashboard editors and Home whether or not it's an asset; offered for reuse and sharing as one ([editors/dashboard/README.md](../editors/dashboard/README.md)) |
| `workspace` | Implemented | `data/workspaces/<id>.json`, key `workspace:<id>`: a copy of one of the window's workspaces, its area tree or a canvas (`canvas` in the listing), without its content view state ([sharing/exporting.md](sharing/exporting.md#what-exports-leave-out)), its description and catalogue its own, `asset` while it's an asset; imported workspaces too. The templates are Essentials' | The window's +, asset or not; shared packages and asset libraries as an asset, with the workflows its node editors show ([editors/window/workspaces.md](../editors/window/workspaces.md#saved-workspaces)) |

Rules for kinds, which agents and skills follow:

- **An asset key is opaque** and starts with a prefix for its kind's addressing. Workflow assets use link keys (`lib:<workflow>:<group>`); a kind stored one per file would use `<kind>:<id>`.
- **The document carries the same `asset` metadata block** as a group. A skill keeps it in its `SKILL.md` front matter, so skills stay in the Agent Skills format; its licence is that format's own `license` field. An agent keeps its description and catalogue itself, since it has them asset or not, and `asset` holds the rest, or is `null` when it isn't one.
- **Kinds used by reference** (a node that uses a prompt, a dashboard that places a widget) follow linking's rules: they follow the saved version, can be made local, and survive a missing source.
- **Listing:** `GET /api/assets` lists every kind, with `type` (and a workflow's `usage`, and `shipped` on a workflow JIG ships, by its id); pickers filter and group by them. `GET /api/resources` lists everything, asset or not, for the Resource Manager.

## Defaults

Preferences › Save & Load › **Assets** sets an **Author**, **Licence** and **Copyright** for new assets ([editors/preferences/save-and-load.md](../editors/preferences/save-and-load.md)), so they needn't be typed each time. They're engine settings, the environment variables `JIG_ASSET_AUTHOR`, `JIG_ASSET_LICENCE` and `JIG_ASSET_COPYRIGHT` ([deployment/settings.md](../architecture/deployment/settings.md#settings)).

- **When they're used:** whenever something becomes an asset. That's Mark as Asset (in the node editor, the Resource Manager, or the Mark as Asset and Set Asset Metadata nodes), a new agent (an asset from the start), and a new prompt or skill (always assets). They fill in only what the mark doesn't give: Set Asset Metadata's Author is kept, and the defaults fill the rest.
- **They're only a start.** The fields can be changed or emptied like any other, and changing an asset never fills them in again.
- **What's given counts, not what's empty.** Undoing Clear Asset gives back every field, empty ones included, so the asset comes back as it was. A duplicate copies its source's, and an import or a default keeps its own.
- **Who fills them in:** the node editor, from the same variables, for an open workflow, where Mark as Asset is an edit of the document; the engine everywhere else (`Operations._asset_defaults`).

## Drafting a description

A description has two readers, people browsing the library and models choosing a tool, so JIG can draft one. **Draft Description**, the sparkle button in the corner of every asset's Description field (every sidebar's Asset section, the Agents, Skills and Prompts editors' bodies, a dashboard's and a widget's settings, Move to New Workflow's dialog), runs **Describe Asset** over the asset and puts what it writes in the field, as typing would: an edit undo takes back, saved as the field's other edits are.

- **Describe Asset is a default workflow** (`default-describe-asset`, in *AI › Agents*, [sharing/defaults.md](sharing/defaults.md)), not a hidden call, so its prompt and model can be changed. Its Model input is empty, the default chat model. Its inputs are the asset's Kind, Name, Description (the one it has, to improve on) and Content; its output is the Description. Without it (deleted, or an older install), the button's failure toast offers **Add Describe Asset**, which brings it back from the defaults.
- **Content** is the asset as text, made by the engine (`Operations.asset_content`, `describing.py`): a workflow's or group's inputs, outputs, nodes with their text values, links, and the groups it uses; an agent's behaviour, system prompt, tools and skills; a skill's instructions; a prompt's template and variables; a widget's parameters, data sources, components and text; a dashboard's placements. It's cut at 12,000 characters. The editor sends what isn't saved yet (an open workflow's document, a skill's or prompt's draft, a widget's edits), so the draft describes what's in front of the user.
- **The same for agents.** `POST /api/assets/describe` (key and draft) runs it and gives back the description without saving it. In a workflow, **Get Asset Content** gives the four inputs, then Describe Asset, then Set Asset Metadata to keep it.

## Previews

An asset of any kind can have a **preview**, a picture shown in place of its kind's icon, as Blender's assets have: on its tile in the Resource Manager's Thumbnails, beside its name in the List, and atop every sidebar's Asset section. An agent's is shown in place of its avatar.

- **Set Preview…** picks a picture from Files or Resources (the file dialog's pictures, `choosePicture`).
- **Generate Preview** draws one:
  - for a workflow or a group in a workflow that's open, its nodes and links: boxes in their header colours, frames behind them and links in their sockets' colours, with no text, in the theme shown (`graph/snapshot.ts`);
  - for a saved workspace, its layout: the area tree as boxes, or a canvas's windows (each its own tree) and its notes, texts, pictures and frames placed as they are. Each area is in its editor's colour (its group's: Build, AI, Organize, Data, Media, System, `editorColour`) with its icon (`app/workspace-snapshot.ts`).
- **Clear Preview** goes back to the icon.
- **Kept small:** a picture is kept as a WebP of at most 512 pixels a side, in `data/previews/`, named by its content (`preview-<id>.webp`), and the metadata names it (`preview`). So setting one is a metadata change like any other (an open workflow's edit, a draft's, or the asset's own), undone as it is. Ones nothing names are deleted at start-up, as the window's backgrounds are.
- **It travels with the asset:** a package carries the previews its documents name, under `library/previews/` ([sharing/exporting.md](sharing/exporting.md#backups-and-shared-packages)).
- **The same for agents:** `POST /api/previews` (a path or an image) and `POST /api/previews/upload` (a picture's bytes) keep one and give its name. **Set Asset Preview** does that and names it in the asset's metadata, or takes it away when its picture is empty (`operations/previews.py`).

## The library

The library is this install's saved workflows and its other kinds' folders, as Blender's current file is one library. [Asset libraries](#asset-libraries) are more.

- **Assets in an open workflow** show as they are there, unsaved changes included, with a dot until it's saved. Editing one changes that workflow, which is saved with it, as Blender's current-file assets are.
- **Assets in workflows that aren't open** are changed in their saved files directly (`PATCH`).
- **Other workflows always link the saved version**, so an asset in a never-saved workflow can't be linked yet.

## Asset libraries

An **asset library** is a folder of assets besides this install's, as Blender's are folders of .blend files, set in Preferences › Save & Load › **Asset Libraries** ([editors/preferences/save-and-load.md](../editors/preferences/save-and-load.md)). It's **read only**: its assets are browsed and used, never changed where they are.

- **What one is:** a folder laid out as JIG's data folder keeps things (`workflows/*.json`, `prompts/*.md`, `skills/<id>/SKILL.md`, `agents/`, `dashboards/`, `layouts/`, `workspaces/`, `catalogues.json`, previews in `previews/`), the shared packages (`.jig`) in it, or one package ([sharing/packages.md](sharing/packages.md)). A folder of exported packages is a library as it is. What's in it is read again when a file in it changes.
- **Essentials** is always the first: the defaults JIG ships ([sharing/defaults.md](sharing/defaults.md)), as they shipped. Seeding copies them in to be changed; Essentials keeps the originals to link or append.
- **Its own keys:** what's in one is named with the library's id after an `@`: `lib@<library>:<workflow>:<group>`, `prompt@<library>:<id>`, `skill@<library>:<id>` and so on. So nothing in it is mistaken for this install's. A library's id is made from its name when it's added, and kept when it's renamed or pointed at another folder, so links into it keep working.
- **Linking:** a workflow's group or a prompt is linked by its library key, from the Add menu (a menu per library, after this install's assets) or by dragging it from the Resource Manager. It's a linked group like any other ([graph/groups.md](../graph/groups.md#linked-workflows)): read only, Make Local copies it, and it's missing while its library or folder is. What it links inside is its library's own: a `lib:` key in a library's workflow is that library's workflow.
- **Appending** (Blender's Append), from the Resource Manager, copies an asset and what it uses in its library into this install, as an import with Keep Both does ([sharing/importing.md](sharing/importing.md)). What's here already, unchanged, is used; one whose id is taken here comes in under a new id and a `.001` name. Every kind can be appended. Like an import, it isn't an undo step.
- **In the Resource Manager**, the header's library menu shows **This Install** (the default), **All Libraries**, or one library ([editors/resource-manager.md](../editors/resource-manager.md)). A library's assets are filed under this install's catalogue with the same path, if there is one, and its sidebar says where they're filed there.
- **Only assets:** a library's workflows offer their groups marked as assets, and its other kinds those that are assets; its skills and prompts always are.
- **The same for agents:** `GET /api/asset-libraries` lists libraries and their assets; `POST`, `PATCH` and `DELETE` add, change and remove one (`settings.json`'s `libraries`), and `POST /api/asset-libraries/append` appends. The nodes are List Asset Libraries, Add, Change and Remove Asset Library, and Append Asset (`operations/asset_libraries.py`, `asset_libraries.py`). Add and Change refuse a path that isn't there, and one that's a library already. A library says why it has nothing: its folder or file isn't there, or JIG can't read it.
- **Signed packages:** a library's workflows run without an import, so a package in one is read only if a [trusted signer](sharing/signing.md#trusted-signers) signed it or the user allowed its [fingerprint](sharing/signing.md#fingerprints) ([checked](sharing/signing.md#checked-at-import) when it's added and whenever it's read).
- **Not carried:** a package doesn't carry what links into a library; whoever imports it needs that library, by the same id, or those links are missing.

## Catalogues

Catalogues sort the library into a tree of folders, named by path ("Text/Summaries"), kept in `data/catalogues.json` (Blender's `blender_assets.cats.txt`) and shared by every kind.

- **Anything can be filed, asset or not.** Being an asset is what offers a thing for reuse; a catalogue is only for finding it. Something that isn't an asset has just a catalogue, none of the other metadata. It's kept in one place at a time:
  - a workflow's in the document's `catalogue` while its root isn't an asset, and in the root asset's metadata while it is (Mark as Asset moves it in, Clear Asset moves it back out);
  - an agent's on the agent;
  - a group inside a workflow is filed only as an asset.
- **A resource names its catalogue by id**, so renaming or moving a catalogue never touches the workflows.
- **Move to Catalogue** (`PUT /api/resources/catalogue`, and the node) files any resource. **New Catalogue…** ends a Catalogue field's choices: it asks a name, makes the catalogue (a `/` in the name makes those it's inside too) and files the thing there, all one undo step, which removes every catalogue it made.
- **Making a catalogue makes its parents;** deleting one deletes those inside, their assets becoming Unassigned.
- **Catalogues and assets are edited through engine operations** (`library.py`), so the Resource Manager and the asset and catalogue nodes do the same thing ([architecture/operations/parity.md](../architecture/operations/parity.md)).

## Folders

The Agents, Prompts and Skills editors file their own kind in folders in their lists (T), drawn as the Chats list draws its folders ([editors/chat/chats-list.md](../editors/chat/chats-list.md)). So organizing them doesn't mean opening the Resource Manager. **A folder is a catalogue**: there's no second kind of folder. A prompt filed here is in that catalogue in the Resource Manager, and the other way round. The editor is `FolderTree.svelte`, with the rows from `folders.ts`.

- **Which folders show:** those holding something of that kind, those holding nothing at all (one just made), and their parents. A folder holding only other kinds (a workflow's) is left out, so each list stays its own. **Show All Folders** (the View menu, or right-click the list) shows every catalogue, to file into one that another kind made. **Move to Folder** on an item's menu always lists every catalogue.
- **Opening:** a click opens a folder: its folders, then its items. Items in no folder come after the folders. A folder shows how many of that kind it holds, with those in the folders inside it. Searching shows the matches as one list.
- **Selecting several** is as the File Browser's ([editors/window/area-header.md](../editors/window/area-header.md#selecting-many)); right-click, the editor's menu and X take every one selected, with the Resource Manager's actions (Move to Folder, Mark and Clear Asset, Share, Delete), each one undo step. Deleting several prompts or skills asks first; agents, which undo brings back, don't.
- **Filing by dragging:**
  - an item onto a folder (or onto an item in it) files it there, with the others selected if it's one of them; onto the space around the rows takes it out of any;
  - a folder onto another moves it inside; onto that space, to the top. A folder can't go inside itself;
  - items and folders dragged from here can be dropped on the Resource Manager's catalogues too, and the other way round.
- **New Folder** (the button beside search, the editor's menu, or a folder's New Folder Inside) makes one inside the selected folder and names it in place. **New** makes the agent, prompt or skill in the selected folder.
- **Renaming and deleting:** double-click or F2 renames a folder. X or Delete deletes it, with the folders inside it (Blender's catalogue delete); what they held stays, in no folder. Every folder change and every filing is an undo step, the catalogues' own ([catalogues](#catalogues)).
- **Unsaved changes:** a prompt or skill with unsaved changes is shown where its draft puts it, and filing it changes the draft, as its other fields do ([editors/window/saving-and-undo.md](../editors/window/saving-and-undo.md#saving)).

## In the node editor

Assets are offered in the Add menu and the toolbar by catalogue, as Blender 4 lists node-group assets in its Add menu:

- **A catalogue whose path names a menu** joins it below a line, as deep as the path matches (`AI/Agents` in AI › Agents), with the rest of the path shown beside each asset.
- **One naming only a domain** (`AI/Text`) is a heading in it.
- **One that is the domain** (`Utilities`) is under an Assets heading of its own (in Resources, whose Assets heading is nodes, a Resources heading).
- **Any other** is a heading, after a line, in the domain the engine lists the asset's kind in, found there by name too (an agent's `Agents` in AI › Agents), with sub-catalogues shown beside each asset.
- **Assets in no catalogue** are under that domain's Unassigned. They're also listed in the heading for their kind, which the engine names (`PLACES` in `engine/jig/nodes/menu.py`). So a prompt is under Resources › Prompts without a catalogue named Prompts, an agent or a behaviour under AI › Agents, a workflow under Utilities › Group.

**How each is added:** assets from other workflows as links ([graph/groups.md](../graph/groups.md#linked-workflows)); this workflow's own as local instances; an agent as a **Send to Agent** node with it picked, as it is when dragged from the Resource Manager ([editors/resource-manager.md](../editors/resource-manager.md)). Assets that would make a group contain itself aren't offered.

## Departures from Blender

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| Asset libraries | Folders of .blend files set in Preferences, plus the current file and Essentials | This install, Essentials and folders set in Preferences, each a folder laid out as the data folder or shared packages; linked by keys of their own, never changed in place | A library is shared work, read by more than one install, and JIG's data is a folder of documents, not one file ([asset libraries](#asset-libraries)) |
| The library shown | The Asset Browser starts on All | The Resource Manager starts on This Install; the Add menu puts each library in a menu of its own | The Resource Manager is where this install's things are changed, and Essentials holds a copy of every default, so mixing them would show each twice |
| Append | Link, Append or Append (Reuse Data), chosen per library | Workflows and prompts linked from the Add menu or by dragging; anything appended from the Resource Manager, reusing what's here as it is | Both are always there, so there's nothing to choose ahead |
| Editing another file's asset | Open that file first | Edit its metadata in place from the Resource Manager | The engine owns the files, so there's no reason to make the user open one |
| Catalogues in the Add menu | Nested submenus, one per catalogue level | Into the menus their path names, as deep as it matches; otherwise a heading per top-level catalogue in the domain of the asset's kind, with each asset's sub-catalogue beside it | Keeps the Add menu short, a domain and its headings deep; search finds everything |
| Assets in no catalogue | Only under Unassigned | Under Unassigned, in their kind's domain, and in the heading for their kind (Resources › Prompts, AI › Agents, Utilities › Group) | Filing a prompt in a catalogue named Prompts just to find it there is busywork, found in testing |
| What assets are | Data-blocks of a few types (objects, materials, node groups…) | Workflows, agents, skills, prompts, dashboards and widgets | JIG's reusable pieces are different, but they share Blender's metadata, catalogues and browser |
| Catalogues | Hold assets only | Hold anything; only assets have the rest of the metadata | Organizing shouldn't force offering something for reuse |
| Catalogues where one kind is edited | The Asset Browser shows every catalogue, whatever it's filtered to | The Agents, Prompts and Skills lists show the catalogues holding their kind or nothing, as folders; Show All Folders shows the rest ([folders](#folders)) | Each of those editors is for one kind, and workflow catalogues would crowd it |
| Deleting a folder | Deletes the catalogue and those inside it | The same, unlike the Chats list's folders, whose contents move up a level ([editors/chat/chats-list.md](../editors/chat/chats-list.md)) | A folder here is a catalogue, so it behaves as one everywhere |
| Previews | Rendered for objects, materials and worlds, or loaded from a picture or a screenshot; a node group has none until given one | Picked from Files or Resources, or drawn from the group's nodes and links, for every kind; none until given one | A workflow can't be rendered as a scene can, but its graph is its look; the rest are picked ([previews](#previews)) |
| Default metadata | A new asset's author, licence and copyright are empty | Preferences sets what new assets get ([defaults](#defaults)) | Sharing asks for an author and a licence, so they'd be typed for every asset |
| Names | A data-block is known by its name, kept unique with `.001` | Each is known by an id (a prompt's and a skill's in their front matter), which links use; the name is what people see, and a prompt's or a skill's is kept unique with `.001` as Blender's ([ai/prompts.md](../ai/prompts.md)) | Things are linked across workflows and installs, so renaming one mustn't break what uses it |

## Not yet

- Asset libraries' agents, skills, dashboards and widgets used without appending them first (an agent's tools, a dashboard's Add menu).
