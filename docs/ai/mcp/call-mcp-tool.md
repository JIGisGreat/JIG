# Call MCP Tool

> Status: Implemented: `mcp/calls.py`, `operations/mcp_calls.py`, `nodes/agents/mcp_tools.py`.

The node that calls any tool of any server, and the node that lists a server's tools.

## Call MCP Tool

One node calls any tool of any server: **Call MCP Tool**, given the **Server**, the **Tool**'s name and its **Arguments**, an object. It's one node rather than a node per tool, so a saved workflow opens and reads the same whether its server is up or not, as Run Node does for node types. **List MCP Tools** gives a server's tools with each one's input schema (the arguments it takes) and output schema. Its Fresh reads the list again rather than the session's copy. The Tool input suggests the tools of the servers listed since they last changed, by server, without starting one.

- **Arguments are checked first**, against the tool's input schema with `jsonschema` (Draft 2020-12 unless the schema names another), as a node tool's are against its inputs. A wrong one is the node's error, naming the argument and what the schema wants (*add's argument a doesn't fit: 'two' is not of type 'integer'*), and the server isn't called. A tool that isn't there is said, with the nearest name. The list is read again once first, in case the server added it. Arguments may be JSON text, as a model writes them.
- **What it gives** is four outputs. **Result** is the tool's structured content, or, from a tool that gives none, every item it gave as a list (`{"type": "text", "text": …}`, an image's reference, audio's Media, a resource's address and text). **Text** is its text joined. **Images** are its pictures, kept in the cache as references as any node's are ([graph/images/image-values.md](../../graph/images/image-values.md#references)). **Audio** is its sound as Media ([nodes/media/README.md](../../nodes/media/README.md)), each clip a file in the cache's `mcp-audio/`, several joined end to end. A clip is swept, as images are, an hour after nothing names it.
- **A tool that fails** fails the node with what it said (*fail failed: it failed, as it always does*). A server that can't be reached is said as Test Server says it. Each request has two minutes, and a call that hasn't answered in ten (`CALL` in `mcp/sessions.py`) is stopped and fails the node, so a tool that never returns can't hold a turn; stopping the run stops the call.

Call MCP Tool is a side effect, so it never caches. When an agent's tool runs it (an [MCP tool](agent-tools.md), or Call MCP Tool given as a node tool), the user is asked about **that server's tool**, as Run Node asks about the node it runs ([tools/approving.md](../tools/approving.md)). That is:

- it isn't asked about if it's marked Read Only;
- it uses the approval setting of its entry in the agent's tools, else Call MCP Tool's;
- Allow for This Chat is held per tool;
- Always Allow gives the tool an entry of its own set to Never Ask, as for a node.
