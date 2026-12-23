# JIG as a server

> Status: Implemented: `mcp/offer.py`, `operations/mcp_serving.py`, Use Tool, Preferences › Connections › MCP's MCP Server.

JIG offering its own tools to other MCP clients.

## JIG as a server

JIG offers its own tools to other MCP clients, such as Claude Code, over Streamable HTTP at `/mcp` on its own address (`mcp/offer.py`, through the SDK's low-level server). It's **off until turned on**, and offers **only what's picked**. Preferences › Connections › MCP's **MCP Server** has a switch, **Offer Tools over MCP**, and the tool picker ([tools/choosing-tools.md](../tools/choosing-tools.md)). So what's offered is a `tools` value, as an agent's tools are: nodes, workflows, agents and other servers' tools alike, each entry with its approval setting. It's saved in `settings.json` under `mcp_offer`.

- **Signed in by an API token** ([architecture/sign-in/sessions.md](../../architecture/sign-in/sessions.md#api-tokens)), sent as `Authorization: Bearer`. `/mcp` answers a request without one `401`, a browser's session too, and the token's name is who's calling. With sign-in off it needs none, and Preferences says so. The page gives:
  - the address, as the window has JIG's;
  - **Make Token**;
  - the settings to copy for Claude Code (`claude mcp add --transport http jig …`) and the JSON most other clients take, with the token made filled in.
- **What a client sees.** The tools the value resolves to that can be used, named and described as a model is given them (`create_task`), with the same schemas. A tool that changes nothing is hinted read-only. What's offered is read at each request, so a change shows at the client's next list.
- **Each call is made as an agent's is**, by **Use Tool** in a run of its own whose source is the client. It's queued, asked about when it changes things and its setting says so, and logged as a tool call ([tools/approving.md](../tools/approving.md)). The question is in Notifications, *Claude Code wants to use Create Task through MCP*, with a warning in the log, while the client's request waits. It offers Allow Once and Deny, since there's no agent to remember Always Allow for. Only the signed-in user answers it: the client's token can't, or it could approve its own calls. Deny, or an hour unanswered, gives the client an error saying so, as a tool that fails does. Its text is what a model is told, its pictures images.
- **What's offered is the account's to choose**, as the account's operations are. `GET` and `PATCH /api/account/mcp-server` take only a session, so a client can't use its token to offer itself more, and there's no node for it. A token still reaches the rest of JIG's API ([architecture/sign-in/sessions.md](../../architecture/sign-in/sessions.md#api-tokens)). The offer narrows what a client's model is given, and asks before it changes things, but it isn't a wall around a token.

The endpoint is stateless. Each request is a session of its own, so nothing is kept between calls. A call waiting for an answer holds only its own request. A call the client gives up on is cancelled and its question withdrawn, so it can't run after the client has gone. The SDK's session manager starts with the first request and stops with the engine.

**Use Tool** (Tools, Tool, Arguments → Result, Text, Images) is a node like any other, for a workflow that calls a tool by name as an agent would. Unlike a workflow the user runs, its call is asked about.
