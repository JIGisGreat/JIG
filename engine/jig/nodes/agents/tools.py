"""Sets of tools for the Agent node (docs/ai/tools/choosing-tools.md), and Use Tool, which calls one
as an agent would."""

from typing import Any

from ... import agents
from ...node import Input, Node, Output, node
from ...operations.errors import Failed, Invalid
from ...settings import Settings
from ...suggest import suggestions
from ..common import AGENT

APPROVAL = [
    ("default", "Default"),
    ("ask", "Always Ask"),
    ("once", "Ask Once per Chat"),
    ("never", "Never Ask"),
]
# Never Ask counts only when set on the node: linked in, it's Default
# (docs/ai/tools/approving.md).
NEVER = ("never",)
ASK = (
    "Whether to ask the user before a tool changes things. Default follows the agent's Tool "
    "Approval, or Preferences'"
)


@suggestions("node_categories")
async def node_categories(settings: Settings, ops: Any) -> list[dict[str, Any]]:
    cats = sorted({s.category for s in ops.registry.nodes.values() if s.kind == "node"})
    # A category is the nodes' own text, translated as theirs are.
    return [{"value": c, "label": c, "node": True} for c in cats]


@node("agents.tools", label="Tools", category="Agents", icon="lucide:wrench")
class Tools(Node):
    """Tools picked from the node types and the workflow assets, each with the inputs you set
    and whether to ask before it changes things (docs/ai/tools/choosing-tools.md)."""

    picked = Input("tools", id="tools", name="Tools")
    out = Output("tools", id="tools", name="Tools")

    def run(self, tools: list[Any]) -> dict:
        return {"tools": [e.model_dump(mode="json") for e in agents.entries(tools)]}


@node("agents.tools_from_catalogue", label="Tools from Catalogue", category="Agents", cache=False)
class ToolsFromCatalogue(Node):
    """Every workflow asset in a catalogue as a tool, now and as assets are added to it."""

    catalogue = Input(
        str, suggest="catalogues", description="A catalogue's path or id, from List Catalogues"
    )
    sub_catalogues = Input(bool, default=True, description="Include the catalogues inside it too")
    approval = Input("enum", options=APPROVAL, default="default", description=ASK, typed_only=NEVER)
    tools = Output("tools")

    def run(self, catalogue: str, sub_catalogues: bool, approval: str) -> dict:
        try:
            cat = self.ctx.ops.library.catalogue(catalogue.strip())
        except LookupError as e:
            raise Invalid("no catalogue {catalogue}", catalogue=repr(catalogue)) from e
        entry = {"kind": "catalogue", "ref": cat["id"], "children": sub_catalogues}
        return {"tools": [{**entry, "approval": approval}]}


@node("agents.tools_from_category", label="Tools from Category", category="Agents")
class ToolsFromCategory(Node):
    """Every node in an Add-menu category as a tool, except those a model can't use."""

    category = Input(
        str, suggest="node_categories", description="An Add-menu category, such as Tasks"
    )
    approval = Input("enum", options=APPROVAL, default="default", description=ASK, typed_only=NEVER)
    tools = Output("tools")

    def run(self, category: str, approval: str) -> dict:
        return {"tools": [{"kind": "category", "ref": category.strip(), "approval": approval}]}


@node("agents.agent_tool", label="Agent Tool", category="Agents", icon="lucide:bot")
class AgentTool(Node):
    """Another agent as a tool: the model sends it a message and gets its reply."""

    agent = Input(str, suggest="agents", description=AGENT)
    approval = Input("enum", options=APPROVAL, default="default", description=ASK, typed_only=NEVER)
    tools = Output("tools")

    def run(self, agent: str, approval: str) -> dict:
        return {"tools": [{"kind": "agent", "ref": agent.strip(), "approval": approval}]}


@node("agents.join_tools", label="Join Tools", category="Agents")
class JoinTools(Node):
    """Sets of tools combined in order. A tool in two of them is sent once, with the settings of
    the first that names it."""

    sets = Input("tools", multi=True)
    tools = Output("tools")

    def run(self, sets: list[list[Any]]) -> dict:
        return {"tools": [e for s in sets for e in (s or [])]}


@node(
    "agents.use_tool",
    label="Use Tool",
    category="Agents",
    icon="lucide:hammer",
    side_effects="Uses a tool, which may change things",
    slow=True,
)
class UseTool(Node):
    """Call one of a set of tools by its name, as an agent's tool call is made: asked about first
    when it changes things and its setting says so, run, and logged. Outputs Result, the tool's
    outputs by name; Text, what a model is told of them; and Images, the pictures it gave. A call
    that fails, or that the user doesn't allow, fails the node. JIG's MCP server makes each call
    a client sends with it (docs/ai/mcp/jig-as-a-server.md)."""

    picked = Input("tools", id="tools", name="Tools")
    tool = Input(str, description="The tool's name as a model is given it, such as create_task")
    arguments = Input("json", default={}, description="An object of the tool's arguments, by name")
    result = Output("json")
    text = Output(str)
    images = Output("image", description="Each picture it gave, as an image reference")

    async def run(self, tools: list[Any], tool: str, arguments: Any) -> dict:
        ops = self.ctx.ops
        await ops.reach_mcp(tools)
        given = {} if arguments is None else arguments
        done = await ops.use_tool(ops.resolve_tools(tools), tool.strip(), given, self.ctx)
        if not done["ok"]:
            raise Failed("{error}", error=done["error"])
        return {
            "result": done.get("result") or {},
            "text": done.get("content") or "",
            "images": done.get("images") or [],
        }
