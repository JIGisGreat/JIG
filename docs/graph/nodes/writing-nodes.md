# Writing a node

> Status: **Implemented**. `engine/jig/nodes/`, `engine/jig/node.py`.

This page covers how a node is declared in Python: its class and sockets, the options `@node` takes, why every value a node takes is an input, the properties that change a node's sockets, and what a node can reach while it runs.

## Shape

Nodes are Python classes in `engine/jig/nodes/`. They subclass `Node`, as Blender's subclass `bpy.types.Node`, and are declared with `@node`. Sockets and properties are class attributes, kept in the order they're declared:

```python
from jig import Input, Node, Output, node

@node("math.math", label="Math", category="Math")
class Math(Node):
    operation = Input("enum", options=[("add", "Add"), ("subtract", "Subtract")])
    a = Input(float, default=0.5, name="Value")
    b = Input(float, default=0.5, name="Value")
    clamp = Input(bool)
    result = Output(float, name="Value")

    def run(self, operation: str, a: float, b: float, clamp: bool) -> dict:
        ...
        return {"result": value}
```

- **`Node`** declares `self.ctx` ([below](#run-context)) for type checkers. `@node` is what makes a class a node, so one that doesn't subclass `Node` still runs.
- **Socket types** are given as a Python type (`float`, `int`, `bool`, `str`), a type id (`"enum"`, `"colour"`, `"any"`, …), or `TypeFrom("<property>")` ([below](#socket-types-driven-by-a-property)).
- **Ids and names.** A socket's id is its attribute name unless `id=` is given. Inputs and outputs have separate id namespaces, so a Value node can have both an input and an output with id `value`. The display name defaults to the id in title case.
- **Widget hints** on `Input`: `default`, `min`, `max`, `soft_min`, `soft_max`, `step`, `multiline`, `options` (enum), `hide_value` (draw no widget, as for Preview's input), `placeholder` (a hint in an empty text field, never a value: Load File's File shows `notes.txt` and starts empty).
- **`secret=True`** on an `Input` or `Output` keeps its value out of the activity records (`•••`). It's for API keys, passwords and environment variable values ([architecture/logging.md](../../architecture/logging.md#values)). A value typed on such an input is also left out of exports for others ([library/sharing/exporting.md](../../library/sharing/exporting.md#secrets)).
- **`run`** receives every input and property as keyword arguments, already resolved (the linked value or the widget value) and converted to the socket's type. It returns a dict keyed by output id. It may be `async`, and AI and network calls are expected to be.
- **Special kinds** (`kind="group_input"`, `"group_output"`, `"group"`, `"preview"`, `"reroute"`, `"frame"`) mark nodes the editor and compiler treat specially ([../model.md](../model.md#special-nodes), [../execution/running.md](../execution/running.md#previews-are-observers)).
- **Validation** happens at registration. Duplicate ids, defaults that don't match their type or options, unknown types, `min > max` and a missing `run` are all rejected. So a broken node pack fails at startup rather than mid-run.
- The engine turns each class into a **JSON node descriptor** (`GET /api/nodes`). The editor draws nodes only from these descriptors.
- Each node definition has a `version`, so saved workflows can be migrated when a node's sockets change.
- **Nodes stay thin.** A node that does something the UI can also do (read a file, save a workflow, run a command) calls the engine module that does it. It never holds its own copy ([architecture/operations/README.md](../../architecture/operations/README.md)).

### Node options

Besides the node's id and `label`, `@node` takes these:

- **`category="Text"`** gives the node its header colour and icon, and names it for Tools from Category ([ai/tools/choosing-tools.md](../../ai/tools/choosing-tools.md)). Where it's listed in the Add menu is up to the menu layout (`engine/jig/nodes/menu.py`, [editors/node-editor/editing.md](../../editors/node-editor/editing.md#placing-nodes)), as Blender keeps its add menus apart from its nodes. A node the layout doesn't place is listed in its Other domain.
- **`icon="lucide:file-text"`** is the icon in the node's header (an Iconify name). Without one, the editor shows its category's ([editors/node-editor/nodes-and-links.md](../../editors/node-editor/nodes-and-links.md#nodes)).
- **`cache=False`** stops a node's results being reused ([../execution/caching-and-live-runs.md](../execution/caching-and-live-runs.md#caching)). Use it when a node's result depends on more than its inputs: Load File reads a file that can change. A node with side effects declares them instead (below), which also turns its cache off.
- **`search=("exists", "folder")`** gives other words that the Add menu's search, the toolbar's and link-drag search find the node by. They're for what people look for under another name: File Info has "exists", Extract "unzip", Move File or Folder "rename". They're `search` in the node's descriptor and aren't shown ([editors/node-editor/editing.md](../../editors/node-editor/editing.md#placing-nodes)).
- **`slow=True`** marks a node that usually takes seconds or more: model calls, commands, web requests. Chat, Run Command, Run Workflow and the Web nodes are slow. The run queue uses it to tell quick runs from slow ones before it has timings, and a run with a slow node is never light ([../execution/run-queue.md](../execution/run-queue.md#run-priority)). It's `slow` in the node's descriptor.
- **`live=False`** holds a node without side effects in [live runs](../execution/caching-and-live-runs.md#live-runs) (Play Sound, Notify). It's `live: false` in the descriptor.
- **`replies=True`** marks a node whose streamed text is a model's answer (Chat and Agent). The nearest such node upstream of a behaviour's Reply writes the reply in the chat as it streams. Other nodes' text goes in the turn's sidebar ([editors/chat/chat-editor.md](../../editors/chat/chat-editor.md#activity)).
- **`side_effects="…"`** marks a node that changes something outside the run: it writes or deletes a file, runs a command, or changes the library or settings. The text says what in a few words ("Writes a file"). It turns caching off, and appears in the node's descriptor and in its activity records. Such a node outputs what it acted on (a path, a folder, an id) so the next step can link from it, since links are the only order ([../execution/running.md](../execution/running.md#group-output-semantics)). **Planned:** a workflow has side effects if any node it can run does, through groups and links, and an agent asks before calling such a workflow as a tool, depending on its approval settings ([ai/tools/approving.md](../../ai/tools/approving.md)).

### Legacy nodes

`legacy=True` on `@node` keeps a node whose job another node now does (MaterialX's Add, which Math does, [nodes/materials.md](../../nodes/materials.md#merged-with-jigs-nodes)). What was made with it loads and runs, but it's left out of the Add menu, its search and agents' Find Node Types. Blender keeps its old nodes the same way, for files that have them.

## Every input is a socket

Every value a node takes is declared as an `Input`, so it can always be connected. Nodes have no separate class of "widget-only" parameters.

An input can name values it takes only when they're set on the node itself (`typed_only`). Given through a link, or through a group's or workflow's input, such a value gets the input's default instead. An approval's *Never Ask* is the one use, so nothing computed can let a tool go unasked ([ai/tools/approving.md](../../ai/tools/approving.md)).

An input whose content can hold approvals (Update Agent's Changes, Update Skill's, Save Workflow's Document, an automation's Inputs) declares `approvals_inside=True`. Passed in, every *Never Ask* inside it is *Default*; typed on the node, it's kept.

A node that reads something a model's call should ask about first, beyond the paths its `file_path` and `dir_path` inputs name, says so with a `reaches(**inputs)` method: Get Environment Variable gives `[{"kind": "secret", "name": …}]` for a secret ([ai/tools/asking-before-reading.md](../../ai/tools/asking-before-reading.md)). A node that brings in content from outside JIG says what with an `outside(values, outputs)` class method, run after it in any run (`outputs` None when it failed): Read Page gives `[{"kind": "page", "url": …}]`, Get Message the mail's sender and subject, so the chat's side effects ask from then on; an entry with `"check"` asks the engine to tell (Get Event's `"event"`, whether its calendar is subscribed) ([architecture/safeguards/untrusted-content.md](../../architecture/safeguards/untrusted-content.md#what-counts-as-outside)). A node that sends somewhere says where with an async `sends(values, ops)` class method, so a model's call is asked about them before it runs: Send Mail's recipients, HTTP Request's host ([architecture/safeguards/untrusted-content.md](../../architecture/safeguards/untrusted-content.md#new-places-ask)).

## Structural properties

Some settings change the **shape** of a node rather than a value: a "data type" dropdown that changes the socket types, or an "input count" that adds sockets. The socket layout has to be known before evaluation starts, so these can't be driven by a link.

**Decision:** copy Blender. A node can declare **`Property`** fields. They appear on the node body, above the sockets as in Blender. They change the node's socket layout and **cannot** be connected. Everything that is a value stays an `Input`. This is the one deliberate exception to graph principle 1 ([../../PHILOSOPHY.md](../../PHILOSOPHY.md#graph-principles)), so use `Property` only when a setting really changes the node's sockets.

## Socket types driven by a property

A socket declared with `TypeFrom("data_type")` takes its type from the current value of that property. The property's options must all be socket type ids. The Switch node uses this: its Type property sets the type of its False, True and Output sockets.

Such an input's default, if it has one, is a number, which fits every type as a link from a number would. Map Range's From Max is 1: 1.0 as a float, and a 1 in every component of a vector. Without a default, the default of its current type is used.

When the property changes, the editor clears the old-typed widget values of those inputs and removes links that no longer fit the type ([editors/node-editor/departures.md](../../editors/node-editor/departures.md#departures-from-blender)).

## Run context

`run` can reach the run through `self.ctx`:

| Member | Use |
|---|---|
| `ctx.stream(text)` | Append to the node's live text, shown on the node while it runs (LLM tokens) |
| `ctx.progress(fraction, message=None)` | Report progress for long work (the status bar's node progress) |
| `ctx.log(message, level="info")` | Add a line to the Info log ([editors/info.md](../../editors/info.md)): `info`, `warning` or `error` |
| `ctx.path(p)` | Resolve a user-given path: `~` is expanded and a relative path is taken from the `files` folder ([../../architecture/deployment/running.md](../../architecture/deployment/running.md#files-and-storage)) |
| `ctx.output_required(id)` | Whether anything in the run uses an output ([On-demand outputs](special-sockets.md#on-demand-outputs)) |
| `ctx.tmp` | This run's scratch folder, removed when the run ends |
| `ctx.settings` | Engine settings ([../../architecture/deployment/settings.md](../../architecture/deployment/settings.md#settings)) |
| `ctx.ops` | The engine's operations: everything the UI can do to the user's data ([architecture/operations/README.md](../../architecture/operations/README.md)). A node that does what the UI does calls these rather than its own copy |
| `ctx.cause` | This node in this run, to pass to operations that change data, so the log says which workflow and node did it ([architecture/logging.md](../../architecture/logging.md#activity-records)) |
| `ctx.run` | The run: its id, workflow and source |
| `ctx.agent` | The agent the node runs for (`agent:<id>`): the one whose turn it is, or the one asked when one agent asks another; `None` outside an agent's run ([ai/agents/agents.md](../../ai/agents/agents.md#tasks-for-agents)) |
| `ctx.chat` | The chat the run is a turn of (an agent asked from it is in it too); `None` outside a chat's turn ([ai/agents/chats.md](../../ai/agents/chats.md)) |
| `ctx.event(type, **fields)` | Add an event of this node's to the run's stream (the Agent node's `tool_call`, [editors/chat/chat-editor.md](../../editors/chat/chat-editor.md#activity)) |
| `ctx.run_nested(plan, inputs, prefix)` | Run a compiled plan inside this run, its nodes under `<this node>/<prefix>/`, as the Agent node runs tools ([ai/agents/behaviours.md](../../ai/agents/behaviours.md)) |
