# Groups

> Status: **Implemented**. Group definitions and instances, editing them, their interface as one tree with its panels, linking groups from other saved workflows, and moving a group into a workflow of its own.

A **group** is a set of nodes packed into one node that can be placed many times. This page covers how groups are defined and placed, how they're edited, their interface and its panels, groups linked from other workflows, and moving a group into a workflow of its own.

## Definitions and instances

- **A group definition is a workflow.** It holds an interface (input and output sockets), nodes and links. It is stored once in the `groups` table of the workflow where it was made ([model.md](model.md#workflow-document)), or linked from another saved workflow ([below](#linked-workflows)).
- A **group instance** is a node that references a definition. Changing the definition changes every instance.
- Instances look like a **stack of nodes** with a header colour of their own, and show their group's **icon**, in its colour, which the sidebar's Group Icon sets for the definition, so every instance shows it ([editors/node-editor/nodes-and-links.md](../editors/node-editor/nodes-and-links.md#nodes)).
- Instances show their **user count** in the header when more than one instance shares the definition, as Blender does for data blocks. Clicking the count makes that instance unique.
- **Make Unique** copies the definition (a new workflow) under a new id, points this instance at the copy, and leaves the other instances unchanged. For a linked instance it is **Make Local** ([below](#linked-workflows)).
- Each instance has its own **input values** (the widgets on the instance node), so instances share logic but can use different parameters. An unset value falls back to the interface socket's default, edited in the sidebar's Group tab. When the socket has no default, it falls back to its type's default (`""`, `0`, false, an empty list). So a socket always gives a value of its type, as in Blender. The root's Group Input does the same for workflow parameters a run doesn't set, as Agent Input does for an agent's empty fields.
- Definitions that no instance uses any more are dropped when the workflow is saved, as Blender drops zero-user data blocks.
- Groups can be nested to **any depth**: a group can hold an instance of a group that holds an instance of another, and so on. The engine and editor set no depth limit, so flattening and the other tree walks use an explicit stack instead of deep recursion.
- The only limit is **cycles**: a group can't hold an instance of itself, directly or through others. The Add menu only offers groups that can't make a cycle, and the engine checks again when it validates.
- If a definition's interface changes, every instance updates. Links to a removed socket are dropped, and links to a renamed socket are kept because sockets are linked by id (as in Blender).

Definitions and instances are a pattern to reuse. Anything else defined once and placed many times with its own settings (widgets on dashboards, [editors/layout-editor/README.md](../editors/layout-editor/README.md)) should work the same way.

## Editing groups

| Action | Shortcut | Behaviour |
|---|---|---|
| Make group | `Ctrl+G` | Moves the selected nodes (except Group Input/Output) into a new definition named `NodeGroup`, `NodeGroup.001`, …. Each distinct outside socket feeding the selection becomes one interface input, and each distinct inside socket feeding the outside becomes one interface output, named and typed after the inside socket. The selection is replaced by an instance, and the editor enters the new group, as Blender does. |
| Ungroup | `Ctrl+Alt+G` | Replaces the instance with a copy of the definition's contents. Links are reconnected through the interface. An unlinked instance input's value is copied onto the inner sockets it fed. |
| Enter / exit group | `Tab`, `Ctrl+Tab` | Edits the definition behind the selected instance, with a breadcrumb over the canvas leading back out. Previews and run status inside show the values from the instance it was entered through, since each instance runs separately (engine path `instance/node`). The path is the area's own, as in Blender: one area can be inside a group while another shows the whole workflow, and edits show in both. An area remembers its path in each workflow, saved with the layout, and leaves the group if another area deletes or ungroups its instance. |
| Make unique | click the user count | See above. |
| Move to New Workflow… | right-click an instance | Makes its group a saved workflow of its own and links it ([below](#move-to-new-workflow)). |
| Add an existing group | `Shift+A` › Group | Adds another instance of a definition. |

A group instance node shows the combined run status of everything inside it: running while anything inside runs, the summed time when done, and the first error inside it.

## The interface

A second socket of a side with a name already there is named as Blender names duplicates, `String.001`, `String.002`, so the tree and Info never list identical rows.

The sidebar's **Group** tab (**Workflow** at the top level) edits the interface of the group on the canvas as Blender 4's Group sidebar does: one tree of its sockets and panels, one item selected, its settings below.

- **The tree** lists what's outside any panel first, its outputs above its inputs, then each panel, folded by its arrow, with its own outputs and inputs: the order the group's nodes draw them in. An output's name sits at the line's end, by its socket, as on a node; a behaviour's fixed sockets show a lock ([ai/agents/behaviours.md](../ai/agents/behaviours.md)).
- **+** offers Input, Output or Panel. A socket goes into the selected panel, or just after the selected socket, in its panel; a panel goes after the selected one, or the selected socket's. **−** removes the selected item; Delete does too. The new item is selected.
- **Dragging** an item onto another's top or bottom puts it before or after it, and a socket onto a panel's middle puts it inside. Outputs stay above inputs: an output dropped among inputs goes last of the outputs there. A socket dropped just before a panel goes last in what's above it, which is how one leaves a panel.
- **Right-click** offers Duplicate (a copy just after it, with a new id and no links; a panel's copy has copies of its sockets) and Delete. Double-click or F2 renames in place; ↑ and ↓ move the selection.
- **The settings** below: a socket's Name, Type, Description (its tooltip), Panel and, for an input, its default and, at the top level, **Optional**, an input a model using the workflow as a tool may leave out, which then keeps its default ([ai/tools/workflows-as-tools.md](../ai/tools/workflows-as-tools.md)), saved as `optional` only when on (an input whose default isn't empty may be left out already, so its box is ticked and can't be changed); a panel's Name, Description and Toggle. A fixed socket shows its name and type, and only its default changes.
- **Each id once.** A group's input sockets have ids of their own, and so do its outputs, and saving refuses a workflow that has one twice (the same goes for node ids), as one that would contain itself. A file that has one twice anyway opens with the first kept.
- The selection and folds are the area's own, not saved. Every edit is an undo step, and a drag is one. Sockets keep their ids wherever they move, so renaming or reordering keeps every link, inside the group and on its instances. The interface's lists are saved in the tree's order, so lists of a workflow's inputs elsewhere follow it.

## Panels

A group's interface can fold its sockets in **panels**, as Blender 4's node group interface does, and its instances, Group Input and Group Output draw them as any node's panels are drawn ([nodes/menus-and-panels.md](nodes/menus-and-panels.md#panels)): folded until opened, kept open per node. Their names and descriptions are the user's, drawn as typed in any language, as the interface's socket names are; a node type's panels are the engine's, translated.

- **In the Group tab,** they're folders in the interface's tree ([above](#the-interface)): + › Panel adds one, and a socket is dragged into or out of one, or put in one with its Panel menu; a panel's outputs are drawn above its inputs, as Blender's are.
- **A toggle** is a Boolean input in the panel, drawn in its header, as Blender's panel toggle, the panel greyed while it's off. Moving it out of the panel, or retyping it, leaves the panel without one.
- **Removing a panel** keeps its sockets, outside any panel, as Blender does.
- **Saved** in the interface as `panels` (`{id, name, description, toggle}`, ids `pa_*`), and each socket's `panel` ([model.md](model.md#workflow-document)); layout only, never run, so editing them doesn't start a [Live](execution/caching-and-live-runs.md#live-runs) run again. A socket naming a panel the interface doesn't have is drawn outside them.

## Linked workflows

A group definition can live in the workflow where it was made (its `groups` table), or be **linked** from another saved workflow, like Blender's linked data-blocks. What other workflows can use is what has been marked as an **asset** ([library/assets.md](../library/assets.md)): Blender's Mark as Asset, on the workflow itself (its root group) or on a group inside it. Adding an asset from another workflow, from the Add menu, the toolbar or by dragging it from the Asset Browser, adds a **linked instance**.

- **Identity.** A link names its source by the workflow's id (its file name in the store, which never changes) and the group's id in it: the key `lib:<workflow>:<group>`. Instances reference the key like any local group, and the `groups` table holds a **link entry** under it: the `link` (`{workflow, group}`), plus the name and interface last seen. Linking needs the source saved; it doesn't need it to stay an asset (Clear Asset only stops it being offered).
- **Contents come from the source, as saved.** The engine fills link entries in before it compiles (`library.py`), and the editor asks it for them (`POST /api/links`) to draw and enter them. Groups nested inside a linked group come along under link keys of their own (the source's local group `g` becomes `lib:<source>:g`), so ids from different files never collide; a key that points back into the workflow being resolved is that workflow's own local group. Walks use explicit stacks: linking depth is unlimited, like nesting.
- **Updates.** When a workflow is saved, linked instances of its groups in every open workflow update. Unsaved changes in the source aren't seen elsewhere until it's saved. Links on instances to sockets the source no longer has are dropped when the instances update.
- **Read-only.** A linked group can be entered (Tab) and looked at, with run status and previews from the instance it was entered through, but not changed: nodes can be selected but not moved, linked, edited or deleted, and the sidebar's fields are disabled (its text can still be selected, and a linked input's link button still selects the node feeding it). A banner says where it comes from, with **Open** (show the source in this editor, to edit it there) and **Make Local**. A linked instance shows a link icon in its header instead of a user count.
- **Make Local** (Blender's): copies the linked definition into this workflow as a local group that can be edited; the instance points to the copy and no longer follows the source. Other linked instances stay linked, and so do linked groups nested inside the copy. Click the instance's link icon, or use the banner from inside it. Ungrouping a linked instance (`Ctrl+Alt+G`) copies its contents in the same way.
- **Missing sources.** If the source workflow is deleted, or no longer has the group, the instance keeps its last known sockets and links, its header turns red and says Missing, and the reason is in its tooltip. A run that needs it fails with a compile error naming it; a run that doesn't isn't blocked. If the source comes back, the link works again.
- **Cycles.** A workflow can't contain itself through links. The Add menu and the Resource Manager don't offer an asset that links back to the workflow (the asset index lists the workflows each asset uses, directly or not), and the engine rejects a cycle when it compiles, like any group that contains itself.

A **prompt** asset is linked the same way, under its own key `prompt:<id>` and with `"link": {"prompt": "<id>"}`: its definition is built from the saved prompt (Group Input → Format String → Group Output), so its variables are the instance's sockets ([ai/prompts.md](../ai/prompts.md)). Its banner's Open shows the prompt in the Prompts editor ([editors/prompts.md](../editors/prompts.md)), or its file in a Text Editor when the workspace has none.

An **asset library**'s workflow group or prompt is linked the same way, under the library's own key (`lib@<library>:<workflow>:<group>`, `prompt@<library>:<id>`, with `library` in its `link`); what it links inside comes from the same library, and its banner has no Open, since a library is read only ([library/assets.md](../library/assets.md#asset-libraries)).

The format keeps group references opaque, so a link key sits alongside local ids without changing the instance node, and every group definition has the same shape as a whole workflow. Other things that run workflows (automations, widgets, agents and their tools) name them the same way, by link key.

## Move to New Workflow

Right-clicking a local group's instance offers **Move to New Workflow…**, for a group that has grown useful beyond the workflow it was made in. A dialog asks for the new workflow's name (the group's to start with) and its asset metadata (the group's, if it's an asset, with Preferences' defaults for the rest, [library/assets.md](../library/assets.md#defaults)). Then:

- The group becomes the root of a new saved workflow, marked as an asset, and the groups nested in it come too: local ones copied in, linked ones still linked. A nested group the workflow still uses elsewhere stays there as well, and its copy isn't an asset, so the library doesn't offer it twice.
- In the workflow it came from, every instance of it, nested ones too, becomes a linked instance of the new workflow, keeping its values and links, since sockets keep their ids. Groups nothing uses any more there are dropped.
- The engine moves it on the saved workflow, so one with unsaved changes, or never saved, is saved first, as Lock does. It's one undo step: undoing brings back the local group, unsaved, and leaves the new workflow, which Delete removes.
- It's refused for the root (the whole workflow: save a copy instead), a linked group (Make Local first), a locked workflow, and when something else links a group that would leave the workflow, naming what does, since those links would go missing.

The Move to New Workflow node does the same to a saved workflow's group, named by its id or its name, and outputs the new workflow's asset key; Set Asset Metadata then describes it (`POST /api/workflows/{id}/groups/{group}/move`, [architecture/operations/README.md](../architecture/operations/README.md)).

## Departures from Blender

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| Putting a socket in a panel | Dragging it into the panel in the interface's tree | Dragging it, or the socket's Panel menu | A menu reaches it without a drag, on a phone too |
| The interface's + and − | Beside the tree, + a menu of Input, Output and Panel | Above the tree, the same menu | The sidebar is narrow, and the tree gets its whole width |
| Panels inside panels | Allowed | One level | MaterialX's panels are one level, and so far nothing has asked for more |
| A panel's toggle | Add Panel Toggle makes a Boolean socket that is one | The Toggle menu picks one of the panel's Boolean inputs | The socket is made and named as any other is, then chosen |
| An input's Optional | None: a group's inputs are a modifier's or a node's, always there | A check box on a workflow's input | A workflow is also a tool, whose model has to be told which inputs it may leave out; an empty default alone can't say, since Prompt's is empty too |
| Moving a node group into a file of its own | None: a group is appended or linked from a file it's already in | Move to New Workflow makes it a saved workflow and links it where it was | A workflow is one file and its groups grow into tools of their own; the user asked for it |

## Open questions

- None for now. Exporting a workflow that links others is [Include It or Make Local](../library/sharing/exporting.md#links-and-dependencies).
