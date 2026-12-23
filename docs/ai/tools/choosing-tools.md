# Choosing tools

> Status: Implemented (`agents/tools.py`, `nodes/agents/tools.py`).

How an agent is given its tools: the `tools` socket type, the tool picker, and the nodes that build sets of tools.

An agent should get the tools its job needs and no more, because every tool's schema is sent with every call.

- The **`tools`** socket type is one list of entries, each `{kind, ref, properties?, items?, set?, approval, children?}`. The kind is one of:
  - `node`, by type id;
  - `workflow`, an asset, by link key;
  - `agent`, by key;
  - `category`, a node category: every node in it a model can use, now and later;
  - `catalogue`: every workflow asset in it, with its sub-catalogues unless `children` is false;
  - `mcp`: an MCP server's tool (`<server>/<tool>`), or every tool of a server (its id), now and as it adds them ([mcp/agent-tools.md](../mcp/agent-tools.md)).

  One type means Join Tools, approvals and the schema size work the same for every kind.
- **A tool in two entries is sent once.** Entries naming one tool come first, so a tool's own entry (and its settings) win over a category, catalogue or server that also has it.
- **Its widget is the tool picker**, in three sections.
  - **Nodes:** Add Node offers every node type by category, greyed out where a model can't use it, and each category as a whole.
  - **Workflows:** Add Workflow offers the saved workflow assets by catalogue, whole catalogues, and other agents that are assets.
  - **MCP:** Add MCP Tool offers each server's tools and the server as a whole ([mcp/agent-tools.md](../mcp/agent-tools.md)).

  Each entry has its approval setting, and can expand to set inputs. The total says how many tools there are and roughly how many tokens their schemas cost a call (`POST /api/tools` describes a value). On a node the widget is a button that opens the picker. The Agents editor shows it in place.
- **Nodes** for building sets in a workflow: **Tools** (the picker, as a node), **Tools from Catalogue**, **Tools from Category**, **Tools from MCP Server**, **Agent Tool** (an agent, with a Message in and its Reply out, with its behaviour's other outputs by name; agents can ask each other four deep), and **Join Tools** (a multi-input that combines sets in order, [graph/nodes/special-sockets.md](../../graph/nodes/special-sockets.md#multi-input-sockets)). Switch can choose between sets.
- Skills work the same way, with the `skills` type (`{kind: "skill" | "catalogue", ref, children?}`), the skill picker, **Skills**, **Skills from Catalogue** and **Join Skills**.

## Nodes

| Node | Does |
|---|---|
| Tools, Tools from Catalogue, Tools from Category, Agent Tool, Join Tools | Build a set of tools from nodes, workflow assets and agents ([choosing tools](#choosing-tools)); Tools from MCP Server, a server's ([mcp/agent-tools.md](../mcp/agent-tools.md)) |
| Use Tool | Calls one of a set of tools by its name, as an agent's call is made: asked about, run and logged ([mcp/jig-as-a-server.md](../mcp/jig-as-a-server.md)) |
| List Nodes, Describe Node, Run Node | Node types as data, and running one by name ([picking nodes](nodes-as-tools.md#picking-nodes-in-a-workflow)) |
