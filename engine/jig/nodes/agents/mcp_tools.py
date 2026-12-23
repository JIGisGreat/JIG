"""MCP tools (docs/ai/mcp/call-mcp-tool.md): any tool of any server listed and called by one node,
so a saved workflow doesn't depend on a server being up to be opened."""

from typing import Any

from ...node import Input, Node, Output, node
from ...operations.errors import Invalid
from ...settings import Settings
from ...suggest import suggestions
from .mcp import SERVER
from .tools import APPROVAL, ASK, NEVER


@suggestions("mcp_tools")
async def mcp_tool_names(settings: Settings, ops: Any) -> list[dict[str, Any]]:
    return ops.mcp_tool_suggestions()


@node("agents.list_mcp_tools", label="List MCP Tools", category="Agents", cache=False, slow=True)
class ListMcpTools(Node):
    """An MCP server's tools, its session opened (a stdio server's command run) if it isn't:
    each one's name, title, description, the hints its server gives (shown, never trusted),
    whether it's marked Read Only, and its input schema, the arguments Call MCP Tool takes, and
    output schema. Fresh reads the list again rather than the session's copy."""

    server = Input(str, suggest="mcp_servers", description=SERVER)
    fresh = Input(bool, default=False, description="Read the list again from the server")
    tools = Output("json")
    names = Output("json")

    async def run(self, server: str, fresh: bool) -> dict:
        found = await self.ctx.ops.list_mcp_tools(server.strip(), fresh)
        return {"tools": found, "names": [t["name"] for t in found]}


@node(
    "agents.call_mcp_tool",
    label="Call MCP Tool",
    category="Agents",
    icon="lucide:plug",
    side_effects="Calls a tool on an MCP server, which may change things",
    slow=True,
)
class CallMcpTool(Node):
    """Call a tool on an MCP server, its session opened if it isn't. Arguments, an object, are
    checked against the tool's input schema (List MCP Tools gives it) before it's sent. Outputs
    Result, its structured content, else every item it gave (text, images, audio, resources);
    Text, its text; Images, its pictures; and Audio, its sound as Media, several clips joined.
    A tool that fails fails the node. When an agent's tool calls it, the user is asked about
    that server's tool, unless it's marked Read Only on its server."""

    server = Input(str, suggest="mcp_servers", description=SERVER)
    tool = Input(str, suggest="mcp_tools", description="The tool's name, from List MCP Tools")
    arguments = Input("json", default={}, description="An object of the tool's arguments, by name")
    result = Output("json")
    text = Output(str)
    images = Output("image", description="Each picture it gave, as an image reference")
    audio = Output("media", description="Its sound; several clips are joined end to end")

    async def run(self, server: str, tool: str, arguments: Any) -> dict:
        return await self.ctx.ops.call_mcp_tool(server.strip(), tool, arguments, self.ctx)


@node("agents.tools_from_mcp_server", label="Tools from MCP Server", category="Agents", cache=False)
class ToolsFromMcpServer(Node):
    """An MCP server's tools as an agent's, run through Call MCP Tool: every one it has, now and
    as it adds them, or the one named. Each is asked about before it's used unless it's marked
    Read Only on its server (docs/ai/mcp/agent-tools.md)."""

    server = Input(str, suggest="mcp_servers", description=SERVER)
    tool = Input(
        str,
        default="",
        suggest="mcp_tools",
        description="One tool's name, from List MCP Tools; empty for every tool of the server",
    )
    approval = Input("enum", options=APPROVAL, default="default", description=ASK, typed_only=NEVER)
    tools = Output("tools")

    def run(self, server: str, tool: str, approval: str) -> dict:
        try:
            s = self.ctx.ops.mcp_servers.get(server.strip())
        except LookupError as e:
            raise Invalid("no MCP server {server}", server=repr(server)) from e
        name = tool.strip()
        ref = f"{s.id}/{name}" if name else s.id
        return {"tools": [{"kind": "mcp", "ref": ref, "approval": approval}]}
