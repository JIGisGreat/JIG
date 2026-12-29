---
id: building-workflows
name: Building Workflows
description: "Make or change a JIG workflow, the node graph JIG runs, by writing it as JSON: node types looked up, the workflow checked and saved. Use whenever the user asks for a workflow, a pipeline or steps for JIG to run (\"make a workflow that summarizes a text and saves it\", \"something that renames each file in a folder\"), or a change to one of their saved workflows (\"make Greeting also save the result\", \"add a step\"), even if they don't say \"workflow\"."
author: JIG
license: CC0-1.0
catalogue: 2bf6b4d4-bf25-44b8-b577-79f93b084107
tools:
  - "node:workflows.list"
  - "node:workflows.get"
  - "node:workflows.find_node_types"
  - "node:workflows.describe_node_type"
  - "node:workflows.check"
  - "node:workflows.save"
  - "node:docs.search"
  - {"kind": "node", "ref": "docs.read", "set": {"subsections": false}}
---

# Building Workflows

A JIG **workflow** is a graph of nodes, as in Blender's node editor: each node does one thing, links carry values from an output socket to an input socket, and a run pulls from the **Group Output**, running only what feeds it. It's saved as one JSON document. You make or change one by writing that document whole and saving it, as the node editor does. Loading this skill lent you eight tools: List Workflows and Get Workflow to read, Find Node Types and Describe Node Type to look up nodes, Check Workflow and Save Workflow, and Search Docs and Read Doc for JIG's documentation.

## The steps

1. **Find Node Types** with a few words for each step ("join text", "save text", "chat model"). It gives each type's `id`, label and what it does. Never write a type you haven't found: JIG's names aren't other apps'.
2. **Describe Node Type** for each type you'll use, for its inputs' and outputs' ids, types, options and defaults. Links and values name sockets by these ids, never by their labels.
3. **Write the document** (below), short: leave out what JIG fills in.
4. **Check Workflow** with the document. Mend every error it gives (each says where it is and what would fix it) and check again until OK is true. Warnings don't stop it, but read them.
5. **Save Workflow** with the document. It gives the workflow's id.
6. **Tell the user** its name and what it does, its inputs and outputs. They open it from the node editor's workflow browser, and run it there with Run (Ctrl+Enter). Don't say it works unless it ran; you can't run it yourself.

## The document

Write only this much; JIG fills in the format, version, id, names, link ids and every node's position:

- `name`: the workflow's name, as the user will see it.
- `groups`: one group, `main`, with its `interface`, `nodes` and `links`.
- `interface.inputs` and `interface.outputs`: the workflow's parameters and results, each `{"id": "si_1", "type": "string", "name": "Text"}`. Ids are yours (`si_1`, `si_2`…, `so_1`…); types are socket types: `string`, `int`, `float`, `bool`, `json`, `image`, `media`, `any`… An input can have a `default` and a `description`, and `"optional": true` where a model using the workflow as a tool may leave it out though its default is empty.
- `nodes`: each `{"id": "…", "type": "…", "values": {…}}`. The id is yours, short and unique in the group (`read`, `sum`, `out`). `values` sets inputs nothing links into, by input id; what's left out takes its default.
- `links`: each `{"from": [node id, output id], "to": [node id, input id]}`.

Every workflow has exactly one **Group Output** (`core.group_output`): its inputs are the interface's outputs, by their ids, and a run computes only what links toward it. **Group Input** (`core.group_input`) gives the interface's inputs, by their ids; leave it out when there are no parameters.

- An input takes one link. A **multi-input** (Describe Node Type says `multi`) takes many, joined in the order you write them.
- Linked types must convert: a number to text does, text to an image doesn't. Check Workflow says which don't.
- An input that must be linked (an image, a list) is an error unlinked.
- **Side effects run only when linked.** A node that saves, sends or changes something (Save Text, Send Mail) must have an output linked toward the Group Output, usually its path or id to an interface output, or it never runs.
- **Item lists:** some nodes have sockets you name, under `items` by list id. Format String's `{placeholders}` each need an item, `"items": {"items": [{"id": "name", "name": "name", "type": "string"}]}`, its value or link by the item's id.
- A node's `properties` (Describe Node Type lists them) are set as `"properties": {"id": "value"}`, not in `values`.

## Examples

A greeting from a name, the workflow's parameter:

```json
{
  "name": "Greeting",
  "groups": {
    "main": {
      "interface": {
        "inputs": [{"id": "si_1", "type": "string", "name": "Name", "default": "Ada"}],
        "outputs": [{"id": "so_1", "type": "string", "name": "Greeting"}]
      },
      "nodes": [
        {"id": "in", "type": "core.group_input"},
        {"id": "fmt", "type": "text.format", "values": {"format": "Hello {name}!"},
         "items": {"items": [{"id": "name", "name": "name", "type": "string"}]}},
        {"id": "out", "type": "core.group_output"}
      ],
      "links": [
        {"from": ["in", "si_1"], "to": ["fmt", "name"]},
        {"from": ["fmt", "string"], "to": ["out", "so_1"]}
      ]
    }
  }
}
```

A text summarized by the default chat model (Model left empty) and saved, the file's path the result, so Save Text runs:

```json
{
  "name": "Summarize and Save",
  "groups": {
    "main": {
      "interface": {
        "inputs": [{"id": "si_1", "type": "string", "name": "Text"}],
        "outputs": [{"id": "so_1", "type": "string", "name": "Path"}]
      },
      "nodes": [
        {"id": "in", "type": "core.group_input"},
        {"id": "ask", "type": "ai.chat",
         "values": {"system": "Summarize the user's text in three sentences."}},
        {"id": "save", "type": "file.save_text",
         "values": {"folder": "Summaries", "file": "summary.md", "if_exists": "number"}},
        {"id": "out", "type": "core.group_output"}
      ],
      "links": [
        {"from": ["in", "si_1"], "to": ["ask", "prompt"]},
        {"from": ["ask", "response"], "to": ["save", "text"]},
        {"from": ["save", "path"], "to": ["out", "so_1"]}
      ]
    }
  }
}
```

Each item of a list done the same way, in a **For Each** zone: the Input names its Output by `pair`, the Output's result items each gather a list, and the body links from the Input's `element`:

```json
{
  "name": "Shout Each",
  "groups": {
    "main": {
      "interface": {
        "inputs": [{"id": "si_1", "type": "json", "name": "Names", "default": ["Ada", "Tim"]}],
        "outputs": [{"id": "so_1", "type": "json", "name": "Shouted"}]
      },
      "nodes": [
        {"id": "in", "type": "core.group_input"},
        {"id": "each", "type": "logic.for_each_input", "pair": "done"},
        {"id": "up", "type": "text.case", "values": {"case": "upper"}},
        {"id": "done", "type": "logic.for_each_output",
         "items": {"results": [{"id": "r_1", "name": "Shouted", "type": "string"}]}},
        {"id": "out", "type": "core.group_output"}
      ],
      "links": [
        {"from": ["in", "si_1"], "to": ["each", "list"]},
        {"from": ["each", "element"], "to": ["up", "string"]},
        {"from": ["up", "string"], "to": ["done", "r_1"]},
        {"from": ["done", "r_1"], "to": ["out", "so_1"]}
      ]
    }
  }
}
```

Zones (Repeat, For Each, State), switches and groups are in the docs: Search Docs for `zones`, `switch` or `linked workflows` before using one.

## Changing a workflow

1. **List Workflows** to find it by name, if you don't have its id; **Get Workflow** for its document.
2. Change only what was asked, in that document: add nodes and links, change values, take out what's replaced. Keep everything else as it is, ids and positions too, so the user's layout stays; a node you add, write without a position and it's placed beside what feeds it.
3. **Check Workflow**, then **Save Workflow** with the whole document. It saves over the same workflow, by the id in it.
4. Say what you changed. The user can undo it in the node editor if they have it open.

If Save Workflow says the workflow is **locked**, only the user can unlock it: say so, and don't save it as a new one unless they ask. If it says the user has it **open with unsaved changes**, ask them to save or close it, then save again; don't work around it.

## Using a saved workflow inside another

A node `{"id": "tr", "type": "core.group", "group": "lib:<workflow id>:<its root>"}` runs a saved workflow as a step: `<its root>` is the `root` Get Workflow gives for it (`main` for one made as the examples are), and its sockets are the interface's ids. JIG adds its entry under `groups` itself. Don't copy a workflow's nodes into another; link it.

## When you aren't sure

Search Docs and Read Doc, as the JIG Docs skill says: `workflow document` for the format, a node's name for what it does, `execution` for how a run goes. Read only what you need.
