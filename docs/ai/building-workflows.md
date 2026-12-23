# Building workflows

> Status: Implemented (`workflow_writing.py`, `workflow_placing.py`, `Operations.write_workflow`, `check_workflow`, `find_node_types` and `describe_node_type`; Save Workflow, Check Workflow, Find Node Types and Describe Node Type; open workflows in `graph/workflow.svelte.ts`; the Building Workflows skill).

This page covers how agents and workflows make and change workflows by writing the whole document.

A user can describe a workflow and have an agent make it, or ask for one they have to be changed. The agent writes the workflow's document, the JSON the node editor saves ([graph/model.md](../graph/model.md#workflow-document)). Then it saves it with **Save Workflow**, as Ctrl+S saves one.

There's no operation per edit (add a node, link two sockets, make a group). What the editor does by hand, the agent writes in the document. So one format is learned once, and a change of any size is one save ([DECISIONS.md](../DECISIONS.md) 78).

To write one, an agent [looks up the node types](#looking-up-node-types) it needs, writes the document, [checks it](#checking) and saves it. The **Building Workflows** skill teaches this, with worked examples, and lends the nodes for it. JIG's Assistant has it ([skills/features.md](skills/features.md#the-building-workflows-skill)). To change a saved workflow, the agent reads it with Get Workflow, changes the document and saves it over the same id. Locked workflows are the safeguard: nothing saves over one until the user unlocks it ([graph/model.md](../graph/model.md#locked-workflows)).

## Saving

**Save Workflow** (`workflows.save`, Add › Resources › Workflows) takes two inputs:

- a **Document**, as Get Workflow gives one;
- a **Workflow** to save over. Left empty, it saves over the document's own id, or, with none, makes a new workflow.

It's a side effect, so an agent asks before using it, as for other side effects ([tools/approving.md](tools/approving.md)). It outputs the workflow's id, **Saved** and **Warnings**. Saved is false if the workflow was saved like this already, so nothing was written.

The node editor's documents are always whole. One written by hand often isn't, so what's left out is filled in first:

- the format and its version (a document without one is taken as the current version; an older one is migrated as any is, [graph/model.md](../graph/model.md#versions-and-migration)), its id, its name (the root group's, else Untitled) and its root (the only group but linked groups' entries, else `root`);
- each group's name (the root's is the workflow's, another's its id), interface sockets' names (their ids), and nodes' and links' ids, a link's also when two have the same;
- the `order` of links into a multi-input socket, in the order they're written, after any given;
- the position of each node written without one ([Placing](#placing));
- for each saved workflow's group it links (`lib:<workflow>:<group>`) with no entry in `groups`, the entry the editor keeps: the group's name and interface and where it's from ([graph/groups.md](../graph/groups.md#linked-workflows)).

Then the whole document is checked, every group and every node, not only what a run would reach:

- that it fits the format: a field missing, one the format doesn't have, a value of the wrong kind;
- in each group, two nodes with one id, a node type that doesn't exist (with the types named most like it), a group instance whose group isn't there, a `pair` or `parent` that isn't a node of the group;
- each link: that its nodes are there, that its sockets are theirs, and that an input other than a multi-input one has only one link.

If anything's wrong, nothing is saved. The node fails with every problem on a line of its own: where it is (the group, the node and the socket, by id), what's wrong, and what would fix it. So the agent can mend the document and save again.

```text
The workflow wasn't saved:
group “main”, node “j”: there's no node type 'text.jion'. Did you mean text.join, text.find or text.trim?
group “main”, node “b”, socket “text”: String has no output 'text'. Its outputs are string.
```

Two things no run or window can open are refused on every save, this one's and Ctrl+S's alike: an id said twice (two nodes in a group, two input sockets or two output sockets of its interface), and a group that would contain itself, directly, through other groups, or through a link back to the workflow's own saved file. Only cycles are refused: groups nest as deep as they like.

A value for an input the node doesn't have is a **warning**. The workflow is saved, the value is unused, and the warning is in the node's Warnings, each `{message, what, fix, group, node, socket, severity}`. What a run would refuse beyond this (a link between types that don't convert, an input that must be linked, a cycle) is for [Check Workflow](#checking) to find. A workflow saved with such a problem opens and is mended as any is.

Saving is `save_workflow`, the operation Ctrl+S's `PUT /api/workflows/{id}` uses ([architecture/operations/README.md](../architecture/operations/README.md)). So a locked workflow is refused, the save is listed in Info and the log under the run that made it, and a workflow open in a window is [kept safe](#open-workflows).

## Placing

A node written without a `position` is placed for it, so an agent needn't work out where each node goes. Positions given are kept, so a change to a workflow leaves what's there where it is. In each group, nodes are placed as a graph is built by hand:

- **Columns from what feeds them,** left to right: a node goes a column after the last of what feeds it, so each sits right of its inputs. A node nothing feeds (a String, a Group Input) goes just before the first node it feeds, not at the far left.
- **Beside what feeds it:** a node is placed level with the middle of what feeds it, and moved down until it's clear of every node in its column, placed already or given a position. Nothing is placed over anything.
- **Sizes as the editor draws them,** as near as the engine can tell: its width, a row per socket and property, a text area for a multi-line input nothing's linked into, a multi-input as tall as its links, a Preview's fold. Places are on a 20-unit grid, columns 260 apart.
- **A frame's nodes together:** a frame whose nodes, and its inner frames' nodes, are all written without positions is placed as one block. Its nodes are placed in columns among themselves, then the block, as big as the frame fitted round them, is placed as a node is, by what feeds them, so the frame covers nothing else. A frame fits around its nodes in the editor wherever it's put ([graph/model.md](../graph/model.md#node-display)), so its own position isn't kept. An empty frame is placed as a node is. A frame with some nodes given positions is left as it is, and the rest of its nodes are placed as any are.

A cycle, refused when run, is placed as if broken where it was first met. Placing 500 nodes takes about 30 ms.

## Open workflows

The user may have the workflow an agent is changing open in the node editor. Each window tells the engine which of its open workflows have unsaved changes, and forgets them as they're saved or closed. It does this on its `/api/events` socket, as it says what it shows to be watched.

- **Unsaved changes are never saved over by a run.** Save Workflow over one fails, saying to ask the user to save or close it first, then try again. Nothing is written, so neither the user's changes nor the agent's are lost. So does every other operation a run or an agent uses to change or delete a saved workflow: Move to New Workflow, Mark as Asset, Clear Asset and Set Asset Metadata, moving it to a catalogue, Restore Default, Lock Workflow and Delete Workflow. An import that would replace it leaves it, and lists it as skipped. A window says so as an edit starts, not once it settles. Ctrl+S in another tab isn't a run, and is warned about as before ([architecture/operations/how-it-works.md](../architecture/operations/how-it-works.md#keeping-views-current)).
- **An open workflow without unsaved changes follows the save** (Save Workflow's, Restore Default's) as one undo step. The step is named for who saved: the chat's agent, else the workflow that ran ("Undo Save by “Assistant”"). Undo brings back the version before, unsaved, to save again or not.

Locked workflows are refused as every change to one is, open or not. One a run locks while it's open without unsaved changes is reloaded, shown locked.

## Looking up node types

An agent doesn't know JIG's node types by heart. So it finds them as a person does in the Add menu, and reads each one's sockets as the node editor is given them. Both read the registry the engine serves at `/api/nodes` ([graph/nodes/README.md](../graph/nodes/README.md)).

- **Find Node Types** (`workflows.find_node_types`) takes a **Query** and a **Limit** (20). It finds node types as the Add menu's search does: each word in a type's label, its id, its category, the words it's also known by or its description, the closest first. It gives each one's `id` (a node's `type` in the document), `label`, `category` and the first sentence of its `description`. With no words it lists node types, up to the Limit.
- **Describe Node Type** (`workflows.describe_node_type`) takes a **Type**, its id, or its label when no id is, and gives the node type as `/api/nodes` gives it: its label and description, its properties, inputs and outputs with their ids (what a link and a node's `values` name), types, defaults and options, and its item lists, with the files folder named in its descriptions as a model is told it. A type that doesn't exist fails, naming the types most like it.

## Checking

**Check Workflow** (`workflows.check`) says what's wrong with a workflow without saving or running it. It takes a **Document**, as Save Workflow does, or, with none, a saved **Workflow**'s id. Then:

1. It fills it in and checks it as [Save Workflow](#saving) does. If that finds an error, it stops there, since compiling a document that doesn't fit the format would only say the same again.
2. It compiles it as a run does, its linked groups resolved, for what a run would refuse: a link between types that don't convert, an input that must be linked, a cycle, a missing Group Output, a zone that's wrong ([graph/execution/running.md](../graph/execution/running.md#pipeline)). As in a run, only what the Group Output needs is compiled.

It outputs **OK**, true when nothing would stop it, and **Problems**, each said once, as Save Workflow's are: `{message, what, fix, group, node, socket, path, severity}`, warnings too, where `path` is where a run would meet it inside group instances (`g/s`, node `s` of the group instance `g`). Compiling is `Operations.validate_workflow`, which the node editor's warnings use too (`POST /api/validate`).

Nothing's written and no node runs, so it isn't a side effect and needs no approval.

## At scale

Take a workflow of 500 nodes written without positions: 124 branches joined by one Join Strings with 124 links. Each of these is timed as an agent's tool call runs it:

- it's checked in about 60 ms;
- it's saved, every node placed, in about 45 ms;
- it's saved over with its positions kept in about 35 ms;
- Find Node Types answers in about 15 ms.

Opened in the node editor, it settles in about 1.4 s, as Big Graph does. `npm run perf -- building` times these, and an engine test checks that every node is clear of the rest and after what feeds it (`test_building_at_scale.py`).
