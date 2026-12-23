# MCP

> Status: Implemented: the servers (`engine/jig/mcp/`, `operations/mcp.py`, `nodes/agents/mcp.py`, Preferences › Connections › MCP), Call MCP Tool (`mcp/calls.py`, `operations/mcp_calls.py`, `nodes/agents/mcp_tools.py`), MCP tools for agents (`agents/mcp_tools.py`, the tool picker's MCP section), signing in (`mcp/oauth.py`, `operations/mcp_sign_in.py`, `sealed.py`) and JIG as a server (`mcp/offer.py`, `operations/mcp_serving.py`, Use Tool, Preferences › Connections › MCP's MCP Server).

The Model Context Protocol (MCP) is how agents' tools are shared between programs. A server offers tools, and any client that speaks MCP can use them. JIG works both ways:

- **A client** of the user's servers, through the Python `mcp` SDK. So an agent can use a server's tools beside JIG's own nodes and workflows ([tools/README.md](../tools/README.md)).
- **A server** too, offering the tools the user picks to other clients ([JIG as a server](jig-as-a-server.md)).

Blender has nothing to follow here, so JIG follows Claude Code and Claude Desktop, MCP's own clients ([departures](#departures-from-claude-code)).

## Its pages

- [MCP servers](servers.md): a server's transport, a command or an address, its keys as variables, the card in Preferences, Test Server, Read Only tools, sessions and the nodes for servers.
- [Signing in](signing-in.md): MCP's own OAuth 2.1 for a hosted server, the callback, the tokens kept sealed and the user's own client.
- [Call MCP Tool](call-mcp-tool.md): the node that calls any tool of any server, List MCP Tools, and how a call is asked about.
- [MCP tools for agents](agent-tools.md): a server's tools as an agent's, what the model sees, the tool picker and Tools from MCP Server.
- [JIG as a server](jig-as-a-server.md): the tools JIG offers other MCP clients over `/mcp`, signed in by a token, and Use Tool.

## Departures from Claude Code

| Claude Code | JIG | Why |
|---|---|---|
| Servers in `.mcp.json` files, a project's shared in its repository | Servers in Preferences, in `settings.json` only | A command run on this machine shouldn't arrive in a shared file; a project overrides the variables a server names instead |
| `${VAR}` filled in from the process's environment | `${VAR}` filled in from JIG's variables, a project's over Preferences' | Keys are JIG's variables, sealed with the secrets |
| A server's tools trusted to say they change nothing | Every tool a side effect until the user marks it Read Only | A server's hints are its own word about itself |
| `claude mcp serve` offers Claude Code's own tools, all of them | JIG offers only the tools picked, and asks before one changes things | What another program's model may do in JIG is the user's choice, tool by tool |
| Signing in comes back to a port on `localhost` that Claude Code listens on for the while | Signing in comes back to JIG's own address, as the window has it | JIG is a server already, often on another machine than the browser |
