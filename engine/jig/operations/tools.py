"""Agents' tools: resolving them and running a call (docs/ai/tools/choosing-tools.md)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .. import agents
from ..compiler import compile_workflow, errors_in
from ..context import ASKED_AGENT, CALLING
from ..document import AGENT_OUTPUT_IDS
from ..library import parse_key
from ..messages import Message, message_of

if TYPE_CHECKING:
    from ..context import NodeContext

from .base import (
    MAX_AGENT_DEPTH,
    Invalid,
    NotFound,
    OperationsBase,
)


class ToolOps(OperationsBase):
    # ── Tools (docs/ai/tools/choosing-tools.md) ──────────────────────────────

    def resolve_tools(self, value: Any) -> list[agents.Tool]:
        """A `tools` value's tools, each once, named uniquely for the model. Entries that name
        one tool come first, so a tool's own entry wins over a category or catalogue that also
        has it. Tools that can't be used are included, with why; categories and catalogues only
        bring in tools that can."""
        assert self.registry is not None
        found: dict[str, agents.Tool] = {}
        es = agents.entries(value)
        # An `mcp` entry names one tool (`<server>/<tool>`) or every tool of a server.
        many = [
            e
            for e in es
            if e.kind in ("category", "catalogue") or e.kind == "mcp" and "/" not in e.ref
        ]
        single = [e for e in es if e not in many]
        for e in single:
            tool = self._tool(e)
            found.setdefault(tool.key, tool)
        for e in many:
            for tool in self._expand(e):
                # A whole server that can't be reached is said, as one tool would be.
                if tool.available or e.kind == "mcp":
                    found.setdefault(tool.key, tool)
        taken: set[str] = {agents.LOAD_SKILL}
        for tool in found.values():
            # An MCP tool's is after its server (`mcp_tools.model_name`), a node's its label.
            tool.name = agents.unique(tool.name or agents.snake(tool.label), taken)
        return list(found.values())

    def tools_info(self, value: Any) -> list[dict[str, Any]]:
        """For the tool picker: each tool, what the model sees and how big it is."""
        return [t.info() for t in self.resolve_tools(value)]

    def _tool(self, e: agents.ToolEntry) -> agents.Tool:
        assert self.registry is not None
        if e.kind == "node":
            spec = self.registry.nodes.get(e.ref)
            if spec is None:
                return agents.Tool(
                    f"node:{e.ref}",
                    "node",
                    e.ref,
                    e.ref,
                    available=False,
                    why=Message("there's no such node type"),
                    entry=e,
                )
            return agents.node_tool(spec, self.registry, e)
        if e.kind == "agent":
            return self._agent_tool(e)
        if e.kind == "mcp":
            return self.mcp_entry_tools(e)[0]
        return self._workflow_tool(e)

    def _expand(self, e: agents.ToolEntry) -> list[agents.Tool]:
        """The tools a category or catalogue entry brings in."""
        assert self.registry is not None
        if e.kind == "mcp":
            return self.mcp_entry_tools(e)
        if e.kind == "category":
            return [
                agents.node_tool(
                    spec,
                    self.registry,
                    agents.ToolEntry(kind="node", ref=spec.id, approval=e.approval),
                )
                for spec in self.registry.nodes.values()
                if spec.category == e.ref and spec.kind == "node" and not spec.legacy
            ]
        ids = self.library.catalogue_ids(e.ref, e.children)
        return [
            self._workflow_tool(
                agents.ToolEntry(kind="workflow", ref=a["key"], approval=e.approval)
            )
            for a in self.library.assets()
            if a.get("catalogue") in ids
        ]

    def _workflow_tool(self, e: agents.ToolEntry) -> agents.Tool:
        assert self.registry is not None
        tool = agents.Tool(
            f"workflow:{e.ref}",
            "workflow",
            e.ref,
            e.ref,
            set=dict(e.set),
            approval=e.approval,
            entry=e,
        )
        try:
            wf = self.runnable(e.ref)
        except (NotFound, Invalid) as err:
            # Named by its workflow's id, the name it had being gone with it.
            tool.label = (parse_key(e.ref) or (e.ref,))[0]
            tool.available, tool.why = False, Message.taken(str(err), message_of(err))
            return tool
        tool.label = wf.name
        meta = self.asset_meta(e.ref)
        tool.description = meta.description if meta else ""
        resolved, missing = self.library.resolve_workflow(wf)
        plan = compile_workflow(resolved, self.registry, None, missing)
        if not plan.ok:
            first = next(i for i in plan.issues if i.severity == "error")
            tool.available, tool.why = False, Message("it can't run: {issue}", issue=first.said)
            return tool
        tool.side_effects = sorted(
            {
                n.spec.side_effects
                for n in plan.every_node()
                if n.spec.side_effects and not agents.self_approving(n.spec)
            }
        )
        root = wf.groups[wf.root]
        tool.params, tool.why = agents.interface_params(root.interface.inputs, e.set)
        tool.inputs = agents.interface_inputs(root.interface.inputs)
        tool.available = not tool.why
        tool.outputs = [(s.id, s.name, s.type) for s in root.interface.outputs]
        return tool

    def _agent_tool(self, e: agents.ToolEntry) -> agents.Tool:
        tool = agents.Tool(
            f"agent:{agents.agent_id(e.ref)}", "agent", e.ref, e.ref, approval=e.approval, entry=e
        )
        a = self.agents.get(e.ref)
        if a is None:
            tool.available, tool.why = False, Message("the agent is missing")
            return tool
        tool.label = a.name
        tool.description = a.description or f"Ask {a.name}, another agent, to do something"
        try:
            wf, _ = self.agent_inputs(a)
        except Invalid as err:
            tool.available, tool.why = False, Message.taken(str(err), message_of(err))
            return tool
        tool.params = list(agents.AGENT_PARAMS)
        # Its reply, and its behaviour's own outputs by name (docs/ai/agents/behaviours.md).
        own = [s for s in wf.groups[wf.root].interface.outputs if s.id not in AGENT_OUTPUT_IDS]
        tool.outputs = [("agent_reply", "reply", "string"), *((s.id, s.name, s.type) for s in own)]
        return tool

    async def run_tool(
        self, tool: agents.Tool, args: dict[str, Any], ctx: NodeContext, prefix: str
    ) -> dict[str, Any]:
        """Run a tool inside the calling node's run (docs/ai/agents/behaviours.md): its
        workflow, compiled with its linked groups, given the set inputs and the model's
        arguments. Returns its outputs by name."""
        assert self.registry is not None
        if tool.kind == "mcp":
            return await self.run_mcp_tool(tool, args, ctx, prefix)
        values = dict(tool.set)
        for p in tool.params:
            if args.get(p.name) is not None:  # null is how a model leaves one out too
                values[p.socket] = agents.argument(p, args[p.name])
                if p.type == "media":
                    values[p.socket] = self.media_from_references(values[p.socket], ctx.chat)
                elif p.type == "image" and str(values[p.socket]).strip():
                    # A path outside the files folder is asked about before it's read
                    # (docs/ai/tools/asking-before-reading.md).
                    await self.ask_to_read(values[p.socket], ctx)
                    # The chat's pictures too, put back in the cache for the nodes it reaches.
                    also = self.chat_images(ctx.chat)
                    values[p.socket] = await self.image_reference(
                        str(values[p.socket]), also, cause=ctx.cause
                    )
        if tool.kind == "node":
            wf = agents.node_workflow(tool)
        elif tool.kind == "agent":
            if ctx.node.count("/call") >= MAX_AGENT_DEPTH:
                raise Invalid(
                    "agents can only ask each other {max_agent_depth} deep",
                    max_agent_depth=MAX_AGENT_DEPTH,
                )
            wf, agent_values = self.agent_inputs(self._agent(tool.ref))
            values = {
                **agent_values,
                "agent_message": str(args.get("message") or ""),
                "agent_temporary": True,
            }
        else:
            wf = self.runnable(tool.ref)
        resolved, missing = self.library.resolve_workflow(wf)
        plan = compile_workflow(resolved, self.registry, None, missing)
        plan.zones = self.zones_apart(wf)
        if not plan.ok:
            errors = errors_in(plan.issues)
            raise Invalid("“{label}” can't run: {errors}", label=tool.label, errors=errors)
        # An agent asked is "this agent" to its own tools while its turn runs, and its turn isn't
        # the asking call: its own calls are asked about as they're made.
        asked = (
            (
                ASKED_AGENT.set(agents.AGENT_PREFIX + agents.agent_id(tool.ref)),
                CALLING.set(None),
            )
            if tool.kind == "agent"
            else None
        )
        try:
            outputs = await ctx.run_nested(plan, values, prefix, wf.id)
        finally:
            if asked is not None:
                CALLING.reset(asked[1])
                ASKED_AGENT.reset(asked[0])
        sockets = resolved.groups[resolved.root].interface.outputs
        if tool.kind == "agent":
            own = agents.own_outputs(outputs, [{"id": s.id, "name": s.name} for s in sockets])
            return {**agents.by_name(own), "reply": outputs.get("agent_reply", "")}
        names = {s.id: s.name for s in sockets}
        return {names.get(k, k): v for k, v in outputs.items()}
