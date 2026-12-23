"""Tools: tool entries, and the tools they resolve to, each with the schema a model is sent; a node
tool runs as a workflow of one node (docs/ai/tools/nodes-as-tools.md)."""

from __future__ import annotations

import json
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Literal

from pydantic import BaseModel, Field, ValidationError

from ..document import AGENT_INPUT_IDS, AGENT_OUTPUT_IDS, Item, Workflow
from ..messages import Message, sent
from ..node import MISSING
from .params import Param, described, param_schema, params_from, snake

if TYPE_CHECKING:
    from ..node import NodeSpec
    from ..registry import Registry


# What a tool result may be, at most, as text for the model.
RESULT_LIMIT = 20_000

APPROVALS = ("default", "ask", "once", "never")


class ToolEntry(BaseModel):
    """One entry of a `tools` value (docs/ai/tools/choosing-tools.md)."""

    # node: a node type; workflow: a workflow asset (link key); agent: an agent (agent key);
    # category: every node in an Add-menu category; catalogue: every workflow asset in a catalogue;
    # mcp: an MCP server's tool, or every tool of a server (docs/ai/mcp/agent-tools.md).
    kind: Literal["node", "workflow", "agent", "category", "catalogue", "mcp"]
    # What it names: the node type id, asset key, agent key, category name, catalogue id, or an
    # MCP server's id, then its tool's name after a slash for one tool (`github/create_issue`).
    ref: str
    # A node's properties and item lists, chosen when it was picked (they change its sockets).
    properties: dict[str, str] = Field(default_factory=dict)
    items: dict[str, list[Item]] = Field(default_factory=dict)
    # Inputs the user set, by socket id: fixed, and left out of what the model sees.
    set: dict[str, Any] = Field(default_factory=dict)
    # Asked before a call with side effects: default (Preferences' setting), ask, once (per
    # chat), never.
    approval: Literal["default", "ask", "once", "never"] = "default"
    # A catalogue's sub-catalogues too.
    children: bool = True


def entries(value: Any) -> list[ToolEntry]:
    """A `tools` value's entries; anything that isn't one is skipped."""
    out = []
    for v in value or []:
        try:
            out.append(ToolEntry.model_validate(v))
        except ValidationError:
            continue
    return out


@dataclass
class Tool:
    """A tool resolved from an entry: what the model is told, and what runs."""

    # "node:<type>" | "workflow:<asset key>" | "agent:<id>" | "mcp:<server>/<tool>": the same
    # tool anywhere
    key: str
    kind: str  # node | workflow | agent | mcp
    ref: str
    label: str
    description: str = ""
    name: str = ""  # for the model, unique in its set
    params: list[Param] = field(default_factory=list)
    outputs: list[tuple[str, str, str]] = field(default_factory=list)  # (id, name, type)
    set: dict[str, Any] = field(default_factory=dict)
    approval: str = "default"
    # What its nodes change, in a few words each; empty for a tool that changes nothing.
    side_effects: list[str] = field(default_factory=list)
    available: bool = True
    why: Message | str | None = None  # why it isn't available
    entry: ToolEntry | None = None
    # Every input, set or not, for the picker: {socket, name, type, description, default,
    # options, secret}.
    inputs: list[dict[str, Any]] = field(default_factory=list)
    # the skill lending it for the turn (docs/ai/skills/how-skills-work.md#skills-as-helpers)
    lent_by: str = ""
    # An MCP tool's parameters, its server's input schema less what's set, in place of `params`.
    parameters: dict[str, Any] | None = None

    def schema(self) -> dict[str, Any]:
        """The function schema the model is sent."""
        parameters = self.parameters
        if parameters is None:
            props = {p.name: param_schema(p) for p in self.params}
            required = [p.name for p in self.params if not p.optional and p.default in (None, "")]
            parameters = {"type": "object", "properties": props, "required": required}
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description or self.label,
                "parameters": parameters,
            },
        }

    def info(self) -> dict[str, Any]:
        """For the tool picker: what it is, what the model sees and how big that is."""
        schema = self.schema()
        return {
            "key": self.key,
            "kind": self.kind,
            "ref": self.ref,
            "label": self.label,
            "name": self.name,
            "description": self.description,
            "available": self.available,
            **({"why": str(self.why), "why_said": sent(self.why)} if self.why else {}),
            "side_effects": self.side_effects,
            "approval": self.approval,
            "set": sorted(self.set),
            "parameters": schema["function"]["parameters"],
            "inputs": self.inputs,
            "size": len(json.dumps(schema)) if self.available else 0,
        }


def node_tool(spec: NodeSpec, registry: Registry, entry: ToolEntry | None = None) -> Tool:
    """A node type as a tool (docs/ai/tools/nodes-as-tools.md)."""
    entry = entry or ToolEntry(kind="node", ref=spec.id)
    tool = Tool(
        key=f"node:{spec.id}",
        kind="node",
        ref=spec.id,
        label=spec.label,
        description=registry.text(spec.description),
        set=dict(entry.set),
        approval=entry.approval,
        side_effects=[spec.side_effects] if spec.side_effects and not self_approving(spec) else [],
        entry=entry,
    )
    if spec.kind != "node":
        tool.available = False
        tool.why = Message("layout, group and interface nodes can't be tools")
        return tool
    multi = next((i for i in spec.inputs if i.multi and i.id not in entry.set), None)
    if multi is not None:
        tool.available = False
        tool.why = Message("its input “{name}” takes any number of links", name=multi.name)
        return tool
    sockets = []
    for i in spec.inputs:
        if i.multi:
            continue
        t = registry.socket_type(spec, i, entry.properties)
        options = [o["value"] for o in i.options] if i.options else None
        default = registry.input_default(spec, i, entry.properties)
        if (lst := registry.menu_list(spec, i.id)) is not None:
            # A model is offered the items' names, which the run takes as well as their ids
            # (docs/graph/nodes/item-lists.md#items-as-a-menu).
            options = [it.name for it in entry.items.get(lst.id, [])] or None
            default = options[0] if options else ""
        sockets.append((i.id, i.name, t, registry.text(i.description), default, options, i.secret))
    for lst in spec.items:
        if lst.output:
            continue
        for it in entry.items.get(lst.id, []):
            f = registry.field(lst, it.id)
            if f is not None:
                # A field picked as the tool was chosen: described as an input, and required,
                # since its default would change the field
                # (docs/graph/nodes/item-lists.md#field-lists).
                t_id = registry.socket_type(spec, f, entry.properties)
                options = [o["value"] for o in f.options] if f.options else None
                sockets.append(
                    (f.id, f.name, t_id, registry.text(f.description), None, options, False)
                )
                continue
            t_id = registry.item_type(spec, lst, it.type, entry.properties)
            t = registry.types.get(t_id)
            sockets.append((it.id, it.name, t_id, "", t.default if t else None, None, lst.secret))
    tool.params, tool.why = params_from(sockets, entry.set)
    # An input the node gives a default can be left out, even an empty one; one with no default
    # of its own (Get Task's ID) has to be given.
    given = {
        i.id
        for i in spec.inputs
        if i.options or i.default not in (MISSING, None) or registry.menu_list(spec, i.id)
    }
    for p in tool.params:
        p.optional = p.socket in given
    # An Update node's Changes, an object, is all a call changes when no field was picked as it
    # was chosen, so it's required: left out, the call did nothing and said it was done.
    if any(lst.fields for lst in spec.items):
        picked = any(entry.items.get(lst.id) for lst in spec.items if lst.fields)
        for p in tool.params:
            if p.socket == "changes":
                p.object, p.optional = True, picked
                if not picked:
                    p.default = None
    tool.inputs = described(sockets)
    tool.available = not tool.why
    tool.outputs = registry.outputs_of(spec, entry.items, entry.properties)
    return tool


# Nodes that ask for approval themselves, for the node they run (Run Node,
# docs/ai/tools/nodes-as-tools.md#picking-nodes-in-a-workflow), the MCP tool they call (Call
# MCP Tool, docs/ai/mcp/call-mcp-tool.md) or the tool they use (Use Tool), so a tool built on
# them isn't asked about as a whole.
SELF_APPROVING = frozenset({"agents.run_node", "agents.call_mcp_tool", "agents.use_tool"})


def self_approving(spec: NodeSpec) -> bool:
    return spec.id in SELF_APPROVING


def node_workflow(tool: Tool) -> Workflow:
    """A node tool as a workflow of one node: Group Input, the node, Group Output, with a socket
    for each parameter and output. It runs like any workflow tool."""
    entry = tool.entry or ToolEntry(kind="node", ref=tool.ref)
    nodes = [
        {"id": "in", "type": "core.group_input"},
        {
            "id": "node",
            "type": tool.ref,
            "values": dict(tool.set),
            "properties": dict(entry.properties),
            "items": {k: [i.model_dump() for i in v] for k, v in entry.items.items()},
        },
        {"id": "out", "type": "core.group_output"},
    ]
    links = [
        {"id": f"i_{p.socket}", "from": ["in", p.socket], "to": ["node", p.socket]}
        for p in tool.params
    ]
    links += [
        {"id": f"o_{oid}", "from": ["node", oid], "to": ["out", oid]} for oid, _, _ in tool.outputs
    ]
    iface = {
        "inputs": [
            {"id": p.socket, "name": p.name, "type": p.type, "default": p.default}
            for p in tool.params
        ],
        "outputs": [{"id": oid, "name": name, "type": t} for oid, name, t in tool.outputs],
    }
    return Workflow.model_validate(
        {
            "id": f"tool-{snake(tool.ref, 'node')}"[:64].replace("_", "-"),
            "name": tool.label,
            "root": "root",
            "groups": {
                "root": {"name": tool.label, "interface": iface, "nodes": nodes, "links": links}
            },
        }
    )


# The tools offered to the agent whose tool is running, so Run Node inside it can be asked about
# as the node it runs (docs/ai/tools/nodes-as-tools.md#picking-nodes-in-a-workflow).
CURRENT_TOOLS: ContextVar[list[Tool] | None] = ContextVar("current_tools", default=None)

AGENT_PARAMS = [Param("message", "agent_message", "string", "What to ask the agent")]
# An agent as a tool takes a message and gives its reply; its own settings are its values.
AGENT_SKIP = AGENT_INPUT_IDS


def own_outputs(
    outputs: dict[str, Any] | None, sockets: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """A behaviour's own outputs from a turn's results, besides the Reply and History
    (docs/ai/agents/behaviours.md): each Group Output socket's id, name, type and value. `sockets`
    are the root's interface outputs, as a run keeps them."""
    got = outputs or {}
    return [
        {**s, "value": got.get(s["id"])}
        for s in sockets
        if s["id"] not in AGENT_OUTPUT_IDS and s["id"] in got
    ]


def by_name(own: list[dict[str, Any]]) -> dict[str, Any]:
    """Own outputs as an object by name, for nodes and models."""
    return {s["name"]: s["value"] for s in own}


def result_text(outputs: dict[str, Any]) -> str:
    """A tool's result as text for the model."""
    text = json.dumps(outputs, ensure_ascii=False, default=str)
    return text if len(text) <= RESULT_LIMIT else text[:RESULT_LIMIT] + "…"
