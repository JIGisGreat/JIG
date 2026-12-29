# Workflows as tools

> Status: Implemented (`agents/tools.py`, `operations/tools.py`).

How a workflow asset becomes a tool an agent's model can call: its schema, its side effects and what happens to one that can't be used.

A workflow asset becomes a tool by being given to an Agent node:

- **The tool's schema comes from the asset.**
  - Name: the asset's name, in snake case (`summarize_text`), made unique in the set.
  - Description: the asset's description.
  - Parameters: the workflow's inputs, by name in snake case, each with its type in JSON Schema, description and default.
  - Which are required: an input with an empty default (`""` or none) is, unless it's marked **Optional** in Sidebar › Workflow ([graph/groups.md](../../graph/groups.md#the-interface)), as Generate Image's three model files are, empty for the default image model's, and Generate Video's Image, empty From Text. An input with a default that isn't empty never is. An argument left out, or `null`, keeps the input's default, as a [node tool](nodes-as-tools.md)'s does.
  - A call that leaves out a required input, or gives it `null`, is refused: the model is told the input it needs, as a tool error it can try again after, and nothing runs or is asked. Empty text it gives is a value. An MCP client's call is refused the same way.
  - Result: the workflow's outputs, as a JSON object by output name.
- A workflow with an input a model can't fill (`tools`, `skills`, `messages`) can't be a tool unless that input is [set](nodes-as-tools.md#set-inputs). The picker says why. A workflow that doesn't compile can't be a tool either.
- Its **side effects** are those of the nodes its compiled plan runs, linked workflows included.
- **A tool that can't be used is left out, and said.** The Agent node sends the model only the tools it can use. For each of the others it puts a warning in Info, naming the tool and why: "“default-remember” can't be used as a tool: the workflow it runs is missing". A missing workflow's tool is named by its id. So the agent still answers, and the user can see what it was missing.
