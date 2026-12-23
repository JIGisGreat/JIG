# MCP servers

> Status: Implemented: `engine/jig/mcp/`, `operations/mcp.py`, `nodes/agents/mcp.py`, Preferences › Connections › MCP.

How JIG reaches the user's MCP servers: a command or an address, their keys as variables, the card in Preferences, Read Only tools, sessions and the nodes that do what Preferences does.

## Servers

A server is reached one of two ways, its **transport**:

- **Command** (stdio): a program run on the engine's machine, which talks over its standard input and output, such as `uvx mcp-server-fetch`.
  - It's given **arguments**, one per line, so one with a space needs no quoting.
  - It's given an **environment**: `PATH`, `HOME` and the few others any program needs, from the engine's, then its own variables.
  - It runs in the files folder, so a relative path among its arguments is one there.

  The image has `uvx`, which runs a server published as a Python package, and Node with `npx`, which runs one published on npm (`npx -y @modelcontextprotocol/server-everything`). Their downloads are kept under `/jig` (`/jig/.cache/uv`, `/jig/.npm`).
- **Address** (Streamable HTTP): a server at a URL, such as `https://mcp.example.com/mcp`. It's sent **headers** with every request, and signed in to with OAuth when it asks ([below](signing-in.md)). Its requests carry the mark of a node's, so a server at JIG's own address is refused, as for the Web nodes ([architecture/deployment/access.md](../../architecture/deployment/access.md#access)). MCP's old HTTP with SSE isn't spoken, since its servers have moved to Streamable HTTP.

Each server has a **name** and an **id**. The id is made from its first name and kept through renames, as an account's is. Servers are **saved** in `settings.json` under `mcp_servers`, beside the connections and accounts. They aren't assets, because a command run on this machine doesn't belong in a file that's shared. Delete Everything removes them.

### Keys are variables

Keep a key in a variable, never typed into a server. What's typed in is saved as written in `settings.json`. It's also shown as written by Preferences and by List MCP Servers, which agents can use. Only the client secret has to be a variable, but any of a server's arguments, environment values, address or headers can name one instead: `${GITHUB_TOKEN}`. It's filled in from the variables as the server starts.

A variable can be a secret, sealed until the password opens it ([architecture/sign-in/secrets.md](../../architecture/sign-in/secrets.md#secrets)). A project can override it ([library/projects.md](../../library/projects.md#settings)), so the same server reaches the project's account in a project's runs. A server that names a variable that isn't set, or is still sealed, doesn't start, and says which. A variable's value is never logged, shown or returned, only its name and whether it's set.

## Preferences › Connections › MCP

MCP has a page of its own in Preferences, with a card for each server, as Accounts has ([editors/preferences/README.md](../../editors/preferences/README.md)). A card's header shows the name, what it runs or its address, and its state: *Connected* or *Failed* after a test, or what it still needs (*No command*, *No address*, *Variables not set*, *Needs Sign-in*). Opened, the card has:

- the name and the transport;
- the command, arguments and environment, or the address, headers and a client of the user's own ([below](signing-in.md));
- a line naming the variables that aren't set;
- **Test Server**;
- an address's **Sign In** (*Sign In Again* and **Sign Out** once signed in);
- **Trusted**, off by default: its results don't count as read from outside, the user's alone to set ([architecture/safeguards/untrusted-content.md](../../architecture/safeguards/untrusted-content.md#trusted-mcp-servers));
- **Remove**.

**Add Server** makes a command's or an address's and opens on its first field.

**Test Server** starts the server, or reaches it, and lists its tools: *Connected: 12 tools.* Or it says what went wrong, with the last lines a command wrote to its standard error on its way out (*Can't run uvx: No such file or directory*, *The server answered 401 Unauthorized*). Each tool is listed with its description and a **Read Only** switch ([below](#read-only-tools)). Past eight tools there's a search over them. The list is drawn only where it's in view, so a server of 300 tools lists as quickly as one of three.

### Read-only tools

Every MCP tool is a **side effect** unless the user switches it to **Read Only** on its server's card. So an agent is asked before it uses one, as for any node that changes something ([tools/approving.md](../tools/approving.md)). A server's own hints (that a tool changes nothing, or may delete) are shown beside it, but never trusted: a server says what it likes about itself. Marks are saved by name, so a tool added later is a side effect until marked.

The marks are cleared, and Trusted is turned off, when what the server is changes (its command, arguments, variables, transport, address, headers or OAuth client, the variables they name counted at their values: one changed in Preferences or a project that changes what runs clears them when the server is next used or listed, and says so in the log), as another program may then answer under the same names. Whatever a tool gives is the server's, and counts as read from outside ([architecture/safeguards/untrusted-content.md](../../architecture/safeguards/untrusted-content.md)). Only the user marks them: Change MCP Server refuses a run's or an agent's `read_only`, so a model can't mark tools to be left unasked.

## Sessions

A server's session is opened when it's first needed (Test Server, List MCP Tools, a tool's call), and kept while it's used. It's closed when it has been idle for five minutes, when its settings change, when it's removed and when the engine stops. A command's server runs only while its session is open. Each session lives in a task of its own (`mcp/sessions.py`).

A session is opened with its variables filled in. So a session asked for after a variable changed, or from a project that overrides one, opens again with the new values. A call still using the old session finishes first. A new name or Read Only leaves the session open.

## Nodes

As for accounts, everything Preferences does is a node, in Add › AI › MCP beside [Call MCP Tool and List MCP Tools](call-mcp-tool.md): **List MCP Servers** (each one's settings, its variables and whether each is set, and what it still needs), **Add MCP Server**, **Change MCP Server** (the fields picked as sockets, and Changes), **Remove MCP Server**, **Test MCP Server** (OK, Message and Tools), and [Sign In to and Sign Out of MCP Server](signing-in.md). Their endpoints are `/api/mcp/servers`. Adding, changing and testing a server are side effects, so an agent is asked before it runs a command this way.
