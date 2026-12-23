"""MCP servers (docs/ai/mcp/servers.md#nodes), through the same operations as Preferences ›
Connections › MCP."""

from typing import Any

from ...mcp import TRANSPORTS
from ...node import Input, Items, Node, Output, node
from ...settings import Settings
from ...suggest import suggestions
from ..common import FIELDS, changes_with

SERVER = "An MCP server's id, from List MCP Servers"
REFERENCES = (
    "; write ${NAME} for a variable's value, such as a key, set in Preferences › Environment or "
    "with Set Variable"
)


@suggestions("mcp_servers")
async def mcp_server_ids(settings: Settings, ops: Any) -> list[dict[str, Any]]:
    return [
        {"value": s["id"], "label": s["name"], "detail": s["command"] or s["url"]}
        for s in ops.list_mcp_servers()
    ]


@node("agents.list_mcp_servers", label="List MCP Servers", category="Agents", cache=False)
class ListMcpServers(Node):
    """The MCP servers agents reach tools through: each one's id, name, transport (stdio, a
    command run on this machine, or http, an address), its command, arguments and environment
    or its address and headers (as written, with ${NAME} where a variable's value goes), the
    tools marked Read Only (read_only), the variables it names and whether each is set, whether
    it's signed in (signed_in), and status, what it still needs (no_command, no_address,
    no_variables, needs_sign_in, or null). Variables'
    values are never given."""

    servers = Output("json")
    ids = Output("json")

    def run(self) -> dict:
        found = self.ctx.ops.list_mcp_servers()
        return {"servers": found, "ids": [s["id"] for s in found]}


@node(
    "agents.add_mcp_server",
    label="Add MCP Server",
    category="Agents",
    side_effects="Adds an MCP server",
)
class AddMcpServer(Node):
    """A new MCP server: a command run on this machine, such as uvx mcp-server-fetch, or a
    Streamable HTTP address. Nothing is started until it's tested or used. Outputs its id."""

    server_name = Input(str, id="name", name="Name", description="Its name; empty names it")
    transport = Input(
        "enum",
        options=[(k, v) for k, v in TRANSPORTS.items()],
        default="stdio",
        description="stdio for a command run on this machine, http for a Streamable HTTP address",
    )
    command = Input(str, description="stdio's program, such as uvx" + REFERENCES)
    args = Input(
        "json",
        name="Arguments",
        default=[],
        description='stdio\'s arguments, a list of text, such as ["mcp-server-fetch"]' + REFERENCES,
    )
    url = Input(str, name="URL", description="http's address, such as https://mcp.example.com/mcp")
    server = Output(str)

    def run(self, name: str, transport: str, command: str, args: Any, url: str) -> dict:
        made = self.ctx.ops.add_mcp_server(
            name, transport.strip(), command, _texts(args), url.strip(), self.ctx.cause
        )
        return {"server": made["id"]}


def _texts(value: Any) -> list[str]:
    if value in (None, ""):
        return []
    if isinstance(value, str):
        return [value]
    return value if isinstance(value, list) else [value]


@node(
    "agents.change_mcp_server",
    label="Change MCP Server",
    category="Agents",
    side_effects="Changes an MCP server; a change to its program, its variables or headers turns "
    "Trusted off and clears Read Only",
)
class ChangeMcpServer(Node):
    """Change an MCP server: the fields picked as sockets, and Changes, what to set (name;
    transport, stdio or http; command, args, a list of text, and env, an object of variables,
    for stdio; url and headers, an object, for http, and client_id and client_secret, a variable,
    for the user's own OAuth client; read_only, the names of its tools that
    change nothing, which agents may then use without asking). ${NAME} in a value is a
    variable's, filled in as the server starts. Its session closes, to open again with them.
    A change to what it runs or what it's given (transport, command, args, env, url, headers,
    client_id) turns Trusted off and clears read_only, as it's now another program. Outputs its
    id."""

    server = Input(str, suggest="mcp_servers", description=SERVER)
    changes = Input(
        "json",
        default={},
        description="An object of the fields to set, as the node's description lists them",
    )
    fields = Items(
        fields=[
            Input(str, id="name", default="", description="The server's name"),
            Input(str, id="transport", default="stdio", description="stdio or http"),
            Input(str, id="command", default="", description="stdio's program" + REFERENCES),
            Input(
                "json",
                id="args",
                name="Arguments",
                default=[],
                description="stdio's arguments, a list of text" + REFERENCES,
            ),
            Input(
                "json",
                id="env",
                name="Environment",
                default={},
                description="stdio's variables besides PATH and HOME, an object" + REFERENCES,
            ),
            Input(str, id="url", name="URL", default="", description="http's address"),
            Input(
                "json",
                id="headers",
                default={},
                description="http's headers, an object, such as "
                '{"Authorization": "Bearer ${GITHUB_TOKEN}"}',
            ),
            Input(
                "json",
                id="read_only",
                name="Read Only",
                default=[],
                description="The names of its tools that change nothing",
            ),
            Input(
                str,
                id="client_id",
                name="Client ID",
                default="",
                description="http's own OAuth client, for a server that doesn't register JIG",
            ),
            Input(
                str,
                id="client_secret",
                default="",
                description="That client's secret, as a variable, such as ${MCP_CLIENT_SECRET}",
            ),
        ],
        description=FIELDS,
    )
    out = Output(str, id="server", name="Server")

    async def run(self, server: str, changes: Any, fields: dict[str, Any]) -> dict:
        done = await self.ctx.ops.change_mcp_server(
            server.strip(), changes_with(changes, fields), self.ctx.cause
        )
        return {"server": done["id"]}


@node(
    "agents.remove_mcp_server",
    label="Remove MCP Server",
    category="Agents",
    side_effects="Removes an MCP server",
)
class RemoveMcpServer(Node):
    """Remove an MCP server, its session closed. The variables it names stay. Outputs its id."""

    server = Input(str, suggest="mcp_servers", description=SERVER)
    out = Output(str, id="server", name="Server")

    async def run(self, server: str) -> dict:
        gone = await self.ctx.ops.remove_mcp_server(server.strip(), self.ctx.cause)
        return {"server": gone["id"]}


@node(
    "agents.test_mcp_server",
    label="Test MCP Server",
    category="Agents",
    icon="lucide:plug-zap",
    side_effects="Starts the server's command, or sends its headers to its address",
    slow=True,
)
class TestMcpServer(Node):
    """Whether an MCP server starts or answers: OK, Message, how many tools it has or what went
    wrong, and Tools, each one's name, title, description, the hints its server gives (shown,
    never trusted) and whether it's marked Read Only. It runs a stdio server's command."""

    server = Input(str, suggest="mcp_servers", description=SERVER)
    out = Output(str, id="server", name="Server")
    ok = Output(bool, name="OK")
    message = Output(str)
    tools = Output("json")

    async def run(self, server: str) -> dict:
        got = await self.ctx.ops.test_mcp_server(server.strip())
        return {
            "server": server.strip(),
            "ok": got["ok"],
            "message": got["message"],
            "tools": got["tools"],
        }


@node(
    "agents.sign_in_mcp_server",
    label="Sign In to MCP Server",
    category="Agents",
    icon="lucide:log-in",
    side_effects="Registers JIG as a client of the server's sign-in, when it asks",
    slow=True,
)
class SignInToMcpServer(Node):
    """The sign-in page of an MCP server at an address, for the user to open in a browser and
    agree to: the server is signed in once they have. Only the user can agree, so give them the
    address rather than opening it. URL is empty, with a Message, when the server lets JIG in
    without signing in."""

    server = Input(str, suggest="mcp_servers", description=SERVER)
    address = Input(
        str,
        description="JIG's address in the browser the user agrees in, which the server sends "
        "them back to, such as http://localhost:8730",
    )
    url = Output(str, name="URL")
    message = Output(str)

    async def run(self, server: str, address: str) -> dict:
        got = await self.ctx.ops.sign_in_mcp_server(server.strip(), address)
        return {"url": got["url"] or "", "message": got.get("message", "")}


@node(
    "agents.sign_out_mcp_server",
    label="Sign Out of MCP Server",
    category="Agents",
    icon="lucide:log-out",
    side_effects="Forgets an MCP server's sign-in",
)
class SignOutOfMcpServer(Node):
    """Forget an MCP server's sign-in, its session closed: its tools can't be used until the
    user signs in again. Outputs its id."""

    server = Input(str, suggest="mcp_servers", description=SERVER)
    out = Output(str, id="server", name="Server")

    async def run(self, server: str) -> dict:
        done = await self.ctx.ops.sign_out_mcp_server(server.strip(), self.ctx.cause)
        return {"server": done["id"]}
