"""Node types as data, for agents that pick their own
(docs/ai/tools/nodes-as-tools.md#picking-nodes-in-a-workflow)."""

from typing import Any

from ... import agents, matching
from ...context import CALLING
from ...event_values import jsonable
from ...node import Input, Node, NodeSpec, Output, node
from ...operations.errors import Failed, Invalid
from ...passed import asking, passed_value
from ...settings import Settings
from ...suggest import suggestions

NODE = "A node type's id, such as tasks.create, from List Nodes"


@suggestions("node_types")
async def node_types(settings: Settings, ops: Any) -> list[dict[str, Any]]:
    return [
        # A node's name and category are the nodes' own text, translated as theirs are.
        {"value": s.id, "label": s.label, "detail": s.category, "node": True}
        for s in sorted(ops.registry.nodes.values(), key=lambda s: (s.category, s.label))
        if s.kind == "node"
    ]


@node("agents.list_nodes", label="List Nodes", category="Agents")
class ListNodes(Node):
    """The node types, filtered by category and by a search of their names and descriptions,
    the closest first: each one's id, name, category, description and what it changes, if
    anything."""

    category = Input(
        str,
        suggest="node_categories",
        description="An Add-menu category, such as Tasks; empty for every category",
    )
    query = Input(
        str, description="Words in the name or description, in any order; empty for every node"
    )
    nodes = Output("json")
    count = Output(int)

    def run(self, category: str, query: str) -> dict:
        registry = self.ctx.ops.registry
        assert registry is not None
        scored = []
        for spec in registry.nodes.values():
            if spec.kind != "node" or (category.strip() and spec.category != category.strip()):
                continue
            # As the Add menu's search finds them: the closest first.
            s = matching.score(query, spec.label, spec.description, *spec.search)
            if s > 0:
                scored.append((s, len(scored), spec))
        found = [
            {
                "id": spec.id,
                "name": spec.label,
                "category": spec.category,
                "description": registry.text(spec.description),
                **({"side_effects": spec.side_effects} if spec.side_effects else {}),
            }
            for _, _, spec in sorted(scored, key=lambda x: (-x[0], x[1]))
        ]
        return {"nodes": found, "count": len(found)}


@node("agents.describe_node", label="Describe Node", category="Agents")
class DescribeNode(Node):
    """One node type's inputs and outputs, as a tool's schema: what Run Node takes for it."""

    node_type = Input(str, id="node", name="Node", suggest="node_types", description=NODE)
    schema = Output("json")
    outputs = Output("json")

    def run(self, node: str) -> dict:
        registry = self.ctx.ops.registry
        assert registry is not None
        spec = registry.nodes.get(node.strip())
        if spec is None:
            raise Invalid("no node type {node}: List Nodes has their ids", node=repr(node))
        tool = agents.node_tool(spec, registry)
        return {
            "schema": tool.schema()["function"],
            "outputs": [{"name": name, "type": t} for _, name, t in tool.outputs],
        }


def passed_in(spec: NodeSpec, values: dict[str, Any]) -> dict[str, Any]:
    """Inputs a model gave Run Node, as passed in rather than set on the node: a tools value's
    Never Ask is Default, as is an approval's and every one inside content that holds them
    (docs/ai/tools/approving.md)."""
    out = dict(values)
    for inp in spec.inputs:
        if inp.id not in out:
            continue
        v = asking(out[inp.id]) if inp.type == "tools" else out[inp.id]
        out[inp.id] = passed_value(inp, v)
    return out


@node(
    "agents.run_node",
    label="Run Node",
    category="Agents",
    side_effects="Runs a node, which may change things",
)
class RunNode(Node):
    """Run a node type with its inputs given as JSON, by the names Describe Node gives (or by
    socket id). Outputs its outputs by name.

    When an agent's tool does this, the node it runs is asked about as if the agent had called
    it directly: with that node's approval setting in the agent's tools, or the default."""

    node_type = Input(str, id="node", name="Node", suggest="node_types", description=NODE)
    inputs = Input("json", default={}, description="The node's inputs, by name")
    outputs = Output("json")

    async def run(self, node: str, inputs: Any) -> dict:
        ops = self.ctx.ops
        assert ops.registry is not None
        spec = ops.registry.nodes.get(node.strip())
        if spec is None:
            raise Invalid("no node type {node}: List Nodes has their ids", node=repr(node))
        if not isinstance(inputs, dict):
            raise Invalid("Inputs must be an object of values by input name")
        tool = agents.node_tool(spec, ops.registry)
        if spec.kind != "node":
            raise Invalid(tool.why)
        by_name = {p.name: p.socket for p in tool.params}
        ids = {i.id for i in spec.inputs}
        values = {}
        for k, v in inputs.items():
            sid = k if k in ids else by_name.get(k) or by_name.get(agents.snake(k))
            if sid is None:
                raise Invalid("{label} has no input {k}", label=spec.label, k=repr(k))
            values[sid] = v
        tool.set = passed_in(spec, values)
        tool.params = []
        offered = agents.CURRENT_TOOLS.get()
        calling = None
        if offered is not None:
            mine = next((t for t in offered if t.key == tool.key), None)
            tool.approval = mine.approval if mine else "default"
            call = self.ctx.nested_id()
            # Its question names the new places the node sends to (untrusted_places.py).
            sends = await ops.call_places(spec, {**tool.set}, self.ctx)
            allowed, how = await ops.approve(tool, values, self.ctx, call, sends=sends)
            if not allowed:
                raise Failed(
                    "the user didn't allow it"
                    if how != "timeout"
                    else "nobody answered in time, so it didn't run"
                )
            # What the node reads is asked about as for the node called directly
            # (docs/ai/tools/asking-before-reading.md).
            calling = CALLING.set(
                agents.Calling(tool, values, how != "no side effects", self.ctx, call)
            )
        try:
            out = await ops.run_tool(tool, {}, self.ctx, self.ctx.nested_id())
        finally:
            if calling is not None:
                CALLING.reset(calling)
        return {"outputs": jsonable(out, None)}
