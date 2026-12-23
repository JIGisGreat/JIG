# MCP tools for agents

> Status: Implemented: `agents/mcp_tools.py`, the tool picker's MCP section.

How a server's tools become an agent's, beside its nodes and workflows.

## MCP tools for agents

A server's tools are an agent's beside its nodes and workflows ([tools/choosing-tools.md](../tools/choosing-tools.md)). An `mcp` entry in the `tools` value names either **one tool**, `<server>/<tool>`, or **every tool of a server**, by its id, those it adds later too, as a category does for nodes. One tool's own entry wins over its server's, as a node's does over its category's.

- **What the model sees.** A tool's name is the server's then the tool's, in snake case (`github_create_issue`), so two servers' tools never clash, as Claude Code's `mcp__github__create_issue` don't. Its description is the server's: a server over HTTP that isn't trusted has its tools' descriptions counted as read from outside once they're offered, so an agent's side effects ask from then on ([architecture/safeguards/untrusted-content.md](../../architecture/safeguards/untrusted-content.md#what-counts-as-outside)). Its parameters are the server's own input schema, less the arguments the user [set](../tools/nodes-as-tools.md#set-inputs). Set inputs are the schema's properties, drawn by their types (text, numbers, a switch, a menu of an enum, JSON for the rest).
- **It runs as Call MCP Tool**, in a workflow of that one node, as a node tool does. It's given the server, the tool, and the set arguments with the model's (a null one left out). Its arguments are checked against the schema there, and its approval asked there ([above](call-mcp-tool.md)). The model is given its **result** and, when it gave them, its **images** (shown to a model that sees) and **audio**. Its text isn't repeated, as the result has it.
- **Servers are listed as a turn starts.** The Agent node lists the servers named by its tools and its skills' that haven't been listed since they last changed, side by side. It resolves their tools from those lists, so a turn doesn't wait on a server it has listed. A server that can't be reached, or is gone, is **left out and said**, as any tool that can't be used is ([tools/workflows-as-tools.md](../tools/workflows-as-tools.md)). Its tools aren't sent, and Info warns with why (*“GitHub” can't be reached: The server answered 401 Unauthorized*). Count Tokens and an agent's size count what was last listed.
- **The tool picker** has an MCP section. Add MCP Tool lists every server's tools, each server started or reached as the menu opens, side by side. The whole server comes first, and *changes things* is shown beside a tool that isn't Read Only. A server that can't be reached says why. Each entry has its approval setting, and one tool's entry can set inputs. `POST /api/tools` reaches the servers its entries name; `GET /api/mcp/servers/{id}/tools` is List MCP Tools.
- **Tools from MCP Server** makes the entry in a workflow: a Server, a Tool (empty for every one) and an Approval, whose Never Ask counts only when set on the node, as Tools from Category's.

A server of 300 tools resolves in the picker in under a second once it's listed, and all 300 are sent in a call. An agent given a server's every tool pays for every schema, so the picker's total says how many tokens they cost.
