# Graph model

> Status: **Implemented**. The workflow document, sockets and types, the special nodes, and node display options. Editing them is in [editors/node-editor/README.md](../editors/node-editor/README.md).

This page describes what a workflow is made of: the document it's saved as, the sockets and the types of value they carry, the special nodes every workflow has, how nodes are drawn, locked workflows, and how older documents are brought up to date.

## Workflow document

A workflow is stored as one JSON document. A sketch:

```jsonc
{
  "format": "jig.workflow",
  "version": 4,             // the format's version: older documents are migrated as they're read
  "id": "6f1c…",            // stable id; the file name in the store, and what links name
  "name": "My Workflow",
  "root": "grp_root",
  // Only while the root isn't an asset: the catalogue it's filed in (an asset keeps its own,
  // docs/library/assets.md#catalogues). Left out when there's none.
  // "catalogue": "1d0b…",
  "groups": {
    "grp_root": {
      "name": "My Workflow",
      "interface": {
        "inputs":  [ { "id": "si_1", "name": "Prompt", "type": "string", "default": "",
                       "description": "What to summarize" } ],
        "outputs": [ { "id": "so_1", "name": "Result", "type": "string" } ]
      },
      "asset": { "catalogue": "1d0b…", "description": "Summarizes text.", "tags": ["text"],
                 "author": "", "licence": "", "copyright": "", "preview": "" },
      "nodes": [
        { "id": "n_1", "type": "core.group_input",  "position": [0, 0] },
        { "id": "n_2", "type": "llm.chat",          "position": [300, 0],
          "values": { "temperature": 0.7 } },
        { "id": "n_3", "type": "core.group_output", "position": [600, 0] },
        { "id": "n_4", "type": "core.group", "group": "grp_summarize", "position": [300, 200],
          "ui": { "hide_unused": true } },
        { "id": "n_5", "type": "core.group", "group": "lib:9a2e…:root", "position": [300, 400] }
      ],
      "links": [
        { "id": "l_1", "from": ["n_1", "si_1"], "to": ["n_2", "prompt"] },
        { "id": "l_2", "from": ["n_2", "text"], "to": ["n_3", "so_1"] },
        // Into a multi-input socket: its place in that socket's order.
        { "id": "l_3", "from": ["n_2", "text"], "to": ["n_6", "strings"], "order": 0 }
      ]
    },
    "grp_summarize": { "name": "Summarize", "interface": { "...": "..." }, "nodes": [], "links": [] },
    // A linked definition: another saved workflow's group, by link key. Saved with no
    // nodes or links, and the name and interface last seen.
    "lib:9a2e…:root": { "name": "Translate", "interface": { "...": "..." }, "nodes": [], "links": [],
                        "link": { "workflow": "9a2e…", "group": "root" } }
  }
}
```

Rules:

- **Sockets are addressed by stable ids, not display names.** Renaming a socket must not break links. For built-in nodes the id is the parameter name in Python. For group interfaces it is a generated id (`si_*`, `so_*`).
- An **input socket accepts at most one link**, except a multi-input socket, whose links each save their `order`. An **output socket can have any number of links**.
- `values` holds the widget values of unconnected inputs. If a value is missing, the socket's default from the node definition is used.
- Every group used anywhere in the file is listed in the `groups` table, keyed by id, including nested groups. Each entry has the same shape as a whole workflow, so any group can be linked into another workflow unchanged ([groups.md](groups.md#linked-workflows)).
- `ui` holds per-node display state that has no effect on evaluation ([Node display](#node-display)): collapse, hidden sockets, the panels open, a label, a colour (a frame's background, another node's header), a frame's size, which Preview is the viewer.
- `panels` on an interface fold its sockets on the group's nodes, each `{ id, name, description, toggle? }`, a socket naming its own in `panel`; layout only, saved only when there are any ([groups.md](groups.md#panels)).
- `usage` on a group is what it's for (saved only when it isn't `workflow`): `behaviour` makes the workflow a behaviour ([ai/agents/behaviours.md](../ai/agents/behaviours.md)), whose interface always starts with the fixed agent sockets.
- `icon` on a group is the icon its instances show in their headers (an Iconify name, `"lucide:bot"`); saved only when set.
- `annotations` on a group are the marks drawn over its nodes with the Annotate tool ([editors/annotations.md](../editors/annotations.md#in-the-node-editor)), each `{ id, points, colour?, thickness? }` with its points as `[x0, y0, x1, y1, …]` in the group's units; layout only, never run, and saved only when there are any.
- `mute` makes a node pass its inputs through instead of running. `parent` names the frame a node sits in (layout only).
- `pair` on a zone's Input names its Output, as Blender pairs them; the zone's items are kept on the Output ([zones/kinds.md](zones/kinds.md#zones)).
- `asset` marks a group as an **asset** and holds its metadata ([library/assets.md](../library/assets.md)); at the root it makes the whole workflow one. An interface socket's `description` is its tooltip, and what a model reads about a tool's parameter, and an input's `optional`, saved only when true, lets that model leave it out ([ai/tools/workflows-as-tools.md](../ai/tools/workflows-as-tools.md)).
- `link` makes an entry a **linked definition**, keyed `lib:<workflow id>:<group id>` ([groups.md](groups.md#linked-workflows)).
- `locked: true` (saved only when set) makes the workflow read-only until the user unlocks it ([below](#locked-workflows)).

## Names

Names that people and agents give are kept to one rule, in `engine/jig/names.py`, whatever the kind of thing named.

- **Names are clean and short.** A name a person or an agent sets, as it's created, renamed or updated, is cleaned by its operation (`names.py`'s `clean_name`): control characters (tab and newline among them), line and paragraph separators, bidi embeddings, overrides and isolates, zero-width spaces, the word joiner and the byte order mark are taken out, its ends trimmed, and it's cut to 256 characters, between graphemes, so a flag or an accented letter is kept whole or not at all. What scripts and emoji need stays: ZWJ and ZWNJ, LRM, RLM and ALM, emoji tags, combining marks, variation selectors, soft hyphens and Arabic's number signs.
- **Which names.** The rule covers workflows (their name, *Untitled* if left empty, and their groups', interface sockets' and panels', and node and frame labels, on each save, `workflow_names.py`), agents, automations, dashboards, layouts, themes, sites (at most 100 characters, refused past that), prompts, saved workspaces, tasks and task lists, chats and chat folders, catalogues, asset libraries and projects.
- **Names read are left as they are.** A saved or synced name (a task from a calendar server, a file written by an older JIG, a package) is never cleaned or cut as it's read, and saving a workflow again keeps a name it read unchanged. A name that's a key, an item's (Make Object's keys, a table's headers, a menu's options), is never cleaned at all.

## Sockets and types

Each socket has a **type**. Types have a colour (as in Blender), an optional inline widget, and rules for which other types they can connect to.

| Type | Widget | Notes |
|---|---|---|
| `float` | number field, or a slider for a `factor` or `percentage` ([nodes/input-widgets.md](nodes/input-widgets.md#factors)) | `min`, `max`, `step`, `soft_min/max` |
| `int` | number field | |
| `bool` | toggle (switch) | Blender uses a checkbox; JIG uses the design system's Switch. Text values `true`/`on`/`yes`/`1` count as true, any other text as false. |
| `string` | text field / text area | `multiline` hint |
| `enum` (Menu) | dropdown | The value is a string. The options come from the definition. It can still be driven by a connection ([nodes/writing-nodes.md](nodes/writing-nodes.md#structural-properties)). A Menu socket on a group interface has no options of its own: as in Blender, it takes them from the menu it's linked to inside the group, following nested groups. A value that isn't one of the options is an error, at compile time for widget values and at run time for linked ones. |
| `colour` | colour picker | |
| `vector2`, `vector3`, `vector4` (Vector 2D, 3D, 4D) | a number field per component | A list of 2, 3 or 4 numbers (x, y, z, w), as Blender's vector sockets of each dimension, in one colour. Converts as Blender's do ([nodes/math.md](../nodes/math.md#vectors)) |
| `curve` (Curve) | curve widget | Blender's curve mapping, a curve for each channel of the input's kind (RGB Curves' C, R, G and B), edited on the node in Blender's widget ([nodes/input-widgets.md](nodes/input-widgets.md#curves)). Converts to and from JSON |
| `image` | — | Has no widget, so it must be connected or is reported as missing. Converts to JSON (its reference, or a list of them), as Images to Video takes pictures |
| `media` (Media) | — | Video or sound and what to do to it: a recipe, `{source, steps}`, that only Save Media encodes ([nodes/media/README.md](../nodes/media/README.md)). A string converts to Media with no steps, read as a path |
| `geometry` (Geometry) | — | A mesh and its instances, as Blender's Geometry socket carries them: a reference to the cache's file and its counts ([nodes/geometry/README.md](../nodes/geometry/README.md)). A string converts to it, read as a 3D file's path |
| `json` / `any` | — | Escape hatch for structured data |
| `list` (List) | list editor | A list set by hand: an item added, removed and moved up or down in a list as Blender's UI lists are, the selected item's fields edited under it. Each item is text, or a record of named fields where a layout's [List parameter](../editors/layout-editor/interface-and-bindings.md#list-parameters) names them. JSON converts to it, a JSON list as it is, and so does text, a JSON list in it or else its lines; it converts to JSON, and to text as JSON, except into a multi-input socket of text, where it's its items ([nodes/special-sockets.md](nodes/special-sockets.md#multi-input-sockets)) |
| `chart` | — | A chart: an Apache ECharts option, an object, drawn where it's shown ([charts.md](charts.md)). JSON converts to it (an object, or JSON text of one) and it converts to JSON |
| `messages` | — | A chat history: a list of `{role, content}` messages (assistant messages may carry `tool_calls`, tool results a `tool_name`). A string converts to a one-message history (a user message) |
| `tools` | tool picker | What an agent can use: a list of entries naming node types, workflow assets, agents, node categories or catalogues, each with set inputs and its approval setting ([ai/tools/choosing-tools.md](../ai/tools/choosing-tools.md)) |
| `skills` | skill picker | Skills an agent can load: skill assets or catalogues of them ([ai/skills/README.md](../ai/skills/README.md)) |
| `model` | model picker | A model, as its connection's id and its name (`ollama:qwen3:8b`), a bare name, or empty for the default of its kind; the input's subtype is the kind its picker offers ([ai/models/connections.md](../ai/models/connections.md#the-model-value)). Converts to and from a string |
| More types | — | Added as nodes need them ([ai/models/README.md](../ai/models/README.md)). New types also serve widgets and operations, so define them once here |

**Multi-input sockets** take any number of links, kept in order, drawn as a pill that grows with each link, as Blender's Join Geometry input is ([nodes/special-sockets.md](nodes/special-sockets.md#multi-input-sockets)). A link into one saves its place: `{ "id": "l_3", "from": ["n_2", "string"], "to": ["n_4", "strings"], "order": 1 }`, numbered from 0 with no gaps. Links into other sockets have no `order`.

Implicit conversions (for example `int → float`, `any → string`) are defined in the engine. A link whose types can't be converted is refused in the editor and rejected again by the engine at validation time.

## Special nodes

| Node | Count per group | Behaviour |
|---|---|---|
| **Group Output** (`core.group_output`) | **Exactly one** | Its sockets *are* the group's output interface. Execution is rooted here. Multiple outputs are supported, one socket per output. |
| **Group Input** (`core.group_input`) | Zero or more | Its sockets *are* the group's input interface. It is optional. Several copies may exist so long links can be avoided, and all copies show the same interface (as in Blender). |
| **Group instance** (`core.group`) | Any | References a group definition by id. Its sockets come from that definition's interface. |
| **Preview / Viewer** | Any | An *observer*: it never causes evaluation ([execution/running.md](execution/running.md#previews-are-observers)). The Preview that Ctrl+Shift+click links to is the group's **Viewer**. |
| **Reroute** (`core.reroute`) | Any | A dot on a link, with no logic: the compiler follows its link straight through. It takes the type of what's linked into it (through other reroutes), as in Blender, and an unlinked one gives the default of whatever it feeds. Added from Add › Utilities › Layout or by Shift+right-dragging across links. |
| **Frame** (`core.frame`) | Any | A labelled box behind nodes ([Node display](#node-display)). Never evaluated. |
| **Zone Input and Output** (`logic.repeat_input` and `logic.repeat_output`, `logic.for_each_input` and `logic.for_each_output`, `logic.state_input` and `logic.state_output`) | Any, in pairs | A loop, or state kept between runs: the nodes between them run once per pass, and the pair runs as one step ([zones/README.md](zones/README.md)). Their kinds are `zone_input` and `zone_output`. |

A **behaviour** (usage Behaviour) has an **Agent Input** (`agent.input`, one or more) and an **Agent Output** (`agent.output`, exactly one) beside the Group Output, with a fixed set of sockets the Chat editor relies on ([ai/agents/behaviours.md](../ai/agents/behaviours.md)). They are Group Input and Group Output kinds that declare their own sockets: the interface sockets with those ids, which the group always has first. The Group Input and Group Output beside them show only the rest, and a run pulls from both outputs. They only work in behaviours; anything else is a compile error.

At the top level, Group Input and Group Output are labelled **Input** and **Output** (in the header, the Add menu and messages), because there they are the workflow's parameters and results rather than a group's interface. Inside a group they keep their Blender names. They are the same node types either way.

Like Blender, the Group Input and Group Output nodes show an empty **virtual socket**. Dragging a link onto it creates a new interface socket whose type and name are inferred from the link. A new input also takes the linked socket's current value as its default. Interface sockets can also be added, edited (renamed, retyped, given defaults and descriptions), reordered, put in panels, duplicated and removed in the sidebar's Group tab, a tree of the interface ([groups.md](groups.md#the-interface)).

An interface input's **widget** follows what it's linked to inside the group, so exposing an input doesn't lose its editor. A Menu takes the linked menu's options (as in Blender). A String takes the linked input's suggestion source ([nodes/input-widgets.md](nodes/input-widgets.md#suggested-values)), so an exposed Ollama model still offers the installed models, and becomes multi-line if any linked input is. If the links disagree, the first linked input to offer each hint wins. The hints are worked out in the editor from the group's links and follow nested groups; they aren't stored, so they update when the links change.

Where a workflow's inputs are set outside a graph (a dashboard's form, a layout's data source, an agent's settings), the engine works out the same hints without a run, and gives them with what the workflow takes (`hints` in `GET /api/targets/<key>`, `agents.input_hints`). Blender has no suggestion sources; the rest matches how it exposes menus.

## Node display

These are display options stored in the node's `ui` field. They follow Blender and never affect evaluation.

| Option | Blender shortcut | Behaviour |
|---|---|---|
| **Hide unused sockets** | `Ctrl+H` | Hides every socket on the node that has no link. Works on any node, including group instances, Group Input and Group Output. Hidden inputs keep their widget values. |
| **Collapse** | `H` | Shrinks the node to its header. Links stay attached to the collapsed node. |
| **Preview** | `Shift+H` | Opens or folds what the node shows of its output (`preview`; unset, a Preview node's is open and every other's folded, [editors/node-editor/nodes-and-links.md](../editors/node-editor/nodes-and-links.md#output-previews)). |
| **Panels** | click a panel's header | Opens or folds one of the node's panels (`panels`, the open ones by id: `{"coat": true}`; the rest folded, [nodes/menus-and-panels.md](nodes/menus-and-panels.md#panels)). |
| **Label** | `F2`, sidebar (N) | Shown in the header instead of the node type's name. |
| **Colour** | sidebar (N), right-click › Colour | The header's colour instead of the category's (Blender tints the whole node). A frame's colour is its background. |
| **Hide socket values** *(planned)* | — | Keeps the sockets but hides their inline widgets. |

**Mute** (`M`, stored as the node's `mute` flag, as Blender's mute) makes a node pass its inputs through instead of running. Each linked output takes the value of one input, chosen as Blender chooses a muted node's *internal links*: inputs whose type converts to the output's are candidates, a better type match wins (same type, then a conversion, then through Any), and a linked input beats an unlinked one of no better match. An output with no candidate gives its type's default. The editor greys the node out and draws the internal links in red; the compiler makes the same choice, so a muted node never runs and its own problems (a missing link, an invalid menu value) don't block a run. Group instances can be muted; Group Input/Output, reroutes and frames can't. A muted Preview shows nothing. Blender's mute *is* a bypass, so JIG has no separate bypass mode.

**Frames** (`core.frame`) group nodes visually, as in Blender. A node's `parent` names its frame; frames can be nested. A frame with nodes in it always fits around them (Blender's Shrink, which JIG doesn't let you turn off) and moving the frame moves them; an empty frame keeps its size and can be resized. Ctrl+J puts the selected nodes in a new frame, dropping a node inside a frame adds it to the frame, and Alt+P takes the selected nodes out. A frame has a label and an optional colour, set in the sidebar. Deleting a frame leaves its nodes where they are. Ctrl+G takes frames along when they're selected; a node whose frame stays behind leaves it. Frames never affect evaluation.

## Locked workflows

A workflow can be **locked** (`"locked": true` on the document) so nothing changes it until the user unlocks it. It's the safeguard for workflows and agents that build and change other workflows ([ai/building-workflows.md](../ai/building-workflows.md)): the user can put the workflows they rely on out of reach.

- **Locked means read-only for everyone**, the user included. The node editor shows it read-only, as it shows a linked group (`editor.readonly`), with a *Locked: read-only* banner and Unlock; the name can't be edited and Save becomes a lock button that unlocks. The engine refuses (HTTP 423) every operation that would change it: saving over it, renaming, deleting, asset metadata, Revert to Default, and an import that would replace it.
- **Lock** is in the node editor's Node menu (*Lock Workflow*), and in the Lock Workflow node. A workflow with unsaved changes is saved first, since the lock is on the saved file; saving a document marked `locked` also locks it.
- **It still works normally otherwise:** it can be run, opened, linked into other workflows and exported. Exported copies go out unlocked: the lock is the user's, on their install.
- **Only the user can unlock**, from the banner, the lock button in the header, the Node menu (*Unlock Workflow…*) or the Resource Manager's sidebar, each after a confirmation. Unlocking has no node, and it isn't a method of `Operations`, so nodes can't reach it through `ctx.ops`; its endpoint (`POST /api/workflows/{id}/unlock`) takes only a request with the editor's client header and `"confirm": true` ([architecture/operations/how-it-works.md](../architecture/operations/how-it-works.md#the-exceptions)).
- **What it protects against** is JIG's own operations, used by workflows and agents. It isn't a security boundary against everything: nodes aren't sandboxed ([architecture/deployment/running.md](../architecture/deployment/running.md#files-and-storage)), so a node that runs commands or writes files could still change the file on disk, and anything that can make HTTP requests to the engine could imitate the editor. Agents with such tools are governed by approvals ([ai/tools/approving.md](../ai/tools/approving.md)).
- Locking and unlocking aren't undo steps ([editors/window/saving-and-undo.md](../editors/window/saving-and-undo.md#undo)): undo would get round the confirmation.
- Other documents (agents, automations) could get the same lock later, by the same rule.

## Versions and migration

A document's `version` is the version of the format it was written in. When the format changes, the engine brings older documents up to date as it reads them (`engine/jig/migrate.py`): the `Workflow` model migrates before it validates, so a saved file, a run request, an import and a linked source are all read the same way, and `GET /api/workflows/{id}` returns the migrated document, so the editor only ever sees the current version. The editor saves and runs a document in that version, which `/api/nodes` names (`workflow_version`), so what it sends isn't migrated again. The file on disk changes the next time the workflow is saved.

- Each step turns version *n* into *n* + 1 and knows only those two, working on plain JSON. A new step is added to `STEPS` along with raising `VERSION`.
- A step stays as it was written: it never reads node definitions or socket ids as they are now, since a later change to them would change what an old document becomes. One that needs a table of the nodes it moves keeps it as data beside it, as version 14 does (`migrate_materials.json`), and a test pins an old document's migrated form.
- A document from a newer version of JIG is refused with a message rather than guessed at.
- A node's `version` (in its descriptor) says which shape of its sockets the current document version expects; a step that changes a node's sockets bumps both.

| Version | Change |
|---|---|
| 2 | Join Strings' two String inputs (`a`, `b`) became one multi-input socket, `strings` ([nodes/special-sockets.md](nodes/special-sockets.md#multi-input-sockets)). Their links become its first two, in order; a value typed into one that wasn't linked becomes a String node linked in its place, so the result is the same; an empty one is dropped. |
| 3 | The file nodes take a Folder and a File ([editors/file-browser/nodes.md](../editors/file-browser/nodes.md)). Read Text File (`file.read_text`) became Load File (`file.load`): its Path value or link moves to File, and links from its Text output come from Contents. Save Text's Path input became File. |
| 4 | Agent workflows became **behaviours** ([ai/agents/behaviours.md](../ai/agents/behaviours.md)): usage `agent` became `behaviour`, Create Agent's Workflow input became Behaviour (its value or link moves), and link keys to the shipped `default-agent` go to `default-behaviour`. |
| 5 | Save Text's and Save JSON's Overwrite became **If Exists** ([editors/file-browser/nodes.md](../editors/file-browser/nodes.md#saving)): on is Overwrite, off is Error, and a link into it is dropped, leaving Overwrite. Export Database's and Import Database's Path became File, beside a new Folder; its value or link moves. |
| 6 | Agent Input gained **Max Steps**, **Thinking**, **Temperature** and **Context Length** ([ai/agents/behaviours.md](../ai/agents/behaviours.md)). In a behaviour, each Agent node that Agent Input's Message feeds gets them linked where they weren't already; a value set on the node becomes the behaviour's input default, so it runs as it did. |
| 7 | Get List Item's, List Length's and Parse List's **Format** became an input instead of a property ([nodes/data.md](../nodes/data.md#lists)), so it can be linked and a model using the node as a tool can set it: a format picked moves from the node's properties to its values. |
| 8 | Compress's, Encrypt's and Decrypt's **Overwrite** became **If Exists** ([editors/file-browser/nodes.md](../editors/file-browser/nodes.md#archives-and-encryption)): on is Overwrite, off is Error, and a link into it is dropped. Run Command's **Fail on Error** became on by default, as HTTP Request's is, so a Run Command node that had it at the old default is given off. |
| 9 | Embed's **Model** became a model value ([ai/models/connections.md](../ai/models/connections.md#the-model-value)), empty for the default embedding model, where it was `nomic-embed-text`: an Embed node left at that default is given it. |
| 10 | The Ollama nodes became the AI nodes, for any connection (`ollama.chat` → `ai.chat`, and Agent, Embed, List Models, Loaded Models and Model Info; [ai/models/nodes.md](../ai/models/nodes.md)). Chat's and Agent's Temperature, Max Tokens and Context Length became [options](../ai/models/nodes.md#options), picked where linked or set (a number at 0 wasn't sent, so it isn't picked), and List Models' and Loaded Models' Names became Values. |
| 11 | Rename Task List (`tasks.rename_list`) became **Update Task List** (`tasks.update_list`, [automation/tasks.md](../automation/tasks.md#operations-and-nodes)), whose fields are picked: Name is picked, so it renames as it did, and one left at the old default, List, is given it. |
| 12 | The Widget nodes became the Layout nodes (`widgets.*` → `layouts.*`, [editors/layout-editor/the-editor.md](../editors/layout-editor/the-editor.md#nodes)), their Widget sockets Layout, and a widget's key in a node's values a layout's. |
| 13 | Attribute Statistic's **Name** became **Attribute**, a [field](fields.md#nodes-that-take-a-field): a Name typed or linked becomes a Named Attribute node of the statistic's Data Type, reading that name, linked into Attribute; an empty one leaves Attribute unlinked, 0 as before. |
| 14 | MaterialX's value sockets became JIG's own (`mx_float` a Float, `mx_colour3` a Colour…), and its math, conditional, channel and compositing nodes JIG's where they do the same, their values and links moved, an If a Compare deciding a Switch and a linked Convert its link ([materials.md](../nodes/materials.md#merged-with-jigs-nodes)); the rest stay as they were. |
| 15 | Agent Input gained **Profile**, and Chat and the Agent node a Profile input ([ai/models/nodes.md](../ai/models/nodes.md#model-profiles)). In a behaviour, each Agent node that Agent Input's Message feeds gets Profile linked, where it isn't linked already, so an agent's profile reaches it without the behaviour being edited (`migrate_agents.py`). |
| 16 | Soft Edge and Scribble lost their **Model** input, HED now their only model ([ai/models/controlnets.md](../ai/models/controlnets.md#preprocessing)): a value chosen, PiDiNet's included, and a link into it are dropped, so the node runs as HED. An agent's node tool or a layout's node source that still sets it is not migrated: a value for an input a node no longer has is ignored. |
| 17 | Load File's and Save Text's **File** became empty by default, where it was `notes.txt` and `output.txt` ([editors/file-browser/nodes.md](../editors/file-browser/nodes.md)). A document stores only the values that were set, so one left at the old default, with nothing linked into File, is given it and reads or writes the file it did (`migrate_fields.py`). A layout's data source running one of them is given it too, as a layout's version 9 ([editors/layout-editor/layout-document.md](../editors/layout-editor/layout-document.md#a-node-as-a-data-source)). An agent's node tool is left as it is: a File the user didn't set is a parameter the model fills. |
| 18 | Append to Chat's **Role** lost System ([ai/agents/chats.md](../ai/agents/chats.md)), which mid-history its agent would take as an instruction: a node set to it is set to User (`migrate_fields.py`), and its version became 2. An agent's node tool or a layout's node source that still sets it is not migrated, and is refused as it runs. |
