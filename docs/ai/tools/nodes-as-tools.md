# Nodes as tools

> Status: Implemented (`agents/tools.py`, `arguments.py`, `nodes/agents/tools.py` and `nodes.py`).

How a single node is given to an agent as a tool, the inputs a user can set, and how an agent picks nodes itself with List Nodes, Describe Node and Run Node.

A node can be given to an agent as it is, so using one node doesn't need a workflow that only passes values through to it.

- **A node tool runs as a workflow of one node** (`agents.node_workflow`): a Group Input, the node with its properties, item lists and set inputs, and a Group Output, with a socket for each parameter and output. It runs as a workflow tool does, through the same compiler, log, approvals and nested runs. There is no second way of running tools.
- **Its schema comes from the node's descriptor**: its label, description, inputs (names, types, descriptions, defaults, a menu's options as an `enum`) and outputs. So every node has a description, and so does every input a model fills (`test_every_node_and_every_input_a_model_fills_is_described` fails for one without).
- **What a description says.**
  - An optional input's says what leaving it empty does.
  - An input that names something by id or key says where the id comes from (`List Tasks`, `List Assets`), since a model doesn't see the suggestions the editor offers.
  - A Changes object's fields are in its node's description.
  - A path input's says where relative paths start, with the files folder's path filled in ([graph/nodes/input-widgets.md](../../graph/nodes/input-widgets.md#paths)).
  - A Media input's type is an object, a string or a list, so a model passes on the Media object a step gave rather than only a file's path.
  - An Update node's Fields ([graph/nodes/item-lists.md](../../graph/nodes/item-lists.md#field-lists)) are for people. A tool has only those picked when it was chosen, each required, and a model fills Changes.

  `npm run model-tools` asks a real model to do common jobs through them and records its calls (`scripts/model-tools/`). Each release keeps its score, the jobs passed with one model, for the next release's to be compared with ([the release score](../../../scripts/model-tools/README.md#the-release-score)).
- **Inputs the node gives a default are optional**, even an empty one (Create Task's Parent). Only an input with no default of its own (Get Task's ID) is required. For any tool, an argument of `null` counts as left out, so the input keeps its default. An argument one "s" off an input the tool takes is read as that input (`trigger` for `triggers`, `tag` for `tags`), unless that input is given too, since models write the one for the other even after being told (`agents.plural_arguments`).

  Any other argument the tool doesn't take fails the call before anything runs or is asked about. The failure names the arguments it does take, and the nearest when one is close (`Did you mean 'types' for 'type'?`, `agents.unknown_arguments`). Why fail? Dropping the argument would do something other than what the model meant, and tell it that had worked. One that's null or empty asks for nothing, so it's ignored.
- **Arguments must be an object.** A call whose arguments aren't JSON (cut off, or not JSON at all), or are a list or a single value, fails before anything runs or is asked about, and the model is told why (`agents.broken_arguments`). Read as no arguments, it would be asked about with nothing shown and run with its defaults, which isn't what the model meant.
- **JSON written as text is read as JSON.** An object or a list given as JSON text to a JSON input (HTTP Request's Headers, Run Command's Arguments, a Python Script's JSON item) is read as one, as models often write them that way (`agents.argument`). Text that isn't JSON stays text.
- **Arguments are made the input's type** where that's unambiguous, as models often write a number as text (`agents.typed_arguments`): `"3"` or `3.0` for an integer, `"2.5"` for a number, `"true"` or `"false"` for a boolean, a number for text, and numbers written as text in a vector. Any other value of the wrong type (`"lots"` for an integer, `1` for a boolean) fails the call before anything runs or is asked about, naming the argument and what it takes (`'count' takes a whole number, not 'lots'.`), rather than the node failing on it deep inside. An MCP tool's arguments are left to its server's schema.
- **Some nodes can't be tools:**
  - those with an input a model can't fill, or a secret one, unless it's set;
  - those with a multi-input socket;
  - layout, group and interface nodes.

  The picker greys them out with the reason.
- **Approvals come from the node.** A node that declares side effects is a tool with side effects. Unlocking has no node, so no agent can unlock a workflow ([graph/model.md](../../graph/model.md#locked-workflows)).

## Set inputs

For node tools and workflow tools alike, the user can **set** some of a tool's inputs in the picker. A set input has a fixed value, and is left out of the schema the model sees. For example: a Run Command that always works in one folder, a Save Text that always writes under `notes/`, a Search Records fixed to one table. Inputs marked `secret` (API keys) can only be set.

## Picking nodes in a workflow

An agent can also choose nodes itself, given tools built on three nodes:

- **List Nodes**: the node types, filtered by category and text.
- **Describe Node**: one node type's inputs and outputs, as a tool schema.
- **Run Node**: runs a node type with inputs given as JSON, by name or socket id.

**Approval follows the node that actually runs.** When an agent's tool runs Run Node, it asks according to the side effects of the node it was given. It uses that node's setting in the agent's tools, or the default. Run Node itself is never asked about as a whole, so it can't be used to get round approvals. Call MCP Tool is the same for the server's tool it calls ([mcp/call-mcp-tool.md](../mcp/call-mcp-tool.md)), and Use Tool for the tool it uses.

What a model gives Run Node counts as passed in, not set on the node. So a tools value's *Never Ask* is Default, as is an approval's, and the model can't hand a node a tool that goes unasked.
