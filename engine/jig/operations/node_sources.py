"""A node as a layout's data source
(docs/editors/layout-editor/layout-document.md#a-node-as-a-data-source): the node wrapped in a
workflow of one node, Group Input, the node, Group Output, a socket for each of its inputs and
outputs, and run through the same path as a workflow source, so it gives the same results, errors
and refreshes."""

from __future__ import annotations

from typing import Any

from .. import agents, layouts
from ..document import Workflow
from ..messages import Message, why_missing
from .base import Invalid, NotFound, OperationsBase

# A data source's node, as a target's key says it (`GET /api/targets/node:<type>`).
NODE_KEY = "node:"


class NodeSourceOps(OperationsBase):
    def node_source(self, node: str) -> Workflow:
        """The workflow of one node a data source naming `node` runs. Only a node that changes
        nothing outside the run can be one, since a layout runs its sources when shown and on
        timers: one with side effects is a workflow's to run, where it's linked to the Group
        Output on purpose. Raises NotFound or Invalid, as `runnable` does."""
        if self.registry is None:
            raise RuntimeError("node sources need the JIG engine")
        spec = self.registry.nodes.get(node)
        if spec is None:
            raise NotFound("there's no node {node}", node=repr(node))
        if spec.kind != "node" or spec.legacy:
            raise Invalid("“{name}” can't be a data source", name=spec.label)
        if spec.side_effects:
            raise Invalid(
                "“{name}” changes things ({effects}), so only a workflow can run it",
                name=spec.label,
                effects=self.registry.text(spec.side_effects),
            )
        reg = self.registry
        ins = [
            {
                "id": i.id,
                "name": i.name,
                "type": reg.socket_type(spec, i, {}),
                "default": reg.input_default(spec, i, {}),
                "description": reg.text(i.description),
            }
            for i in spec.inputs
            if not i.multi
        ]
        outs = [{"id": o, "name": n, "type": t} for o, n, t in reg.outputs_of(spec, {}, {})]
        nodes = [
            {"id": "in", "type": "core.group_input"},
            {"id": "node", "type": spec.id},
            {"id": "out", "type": "core.group_output"},
        ]
        links = [
            {"id": f"i_{s['id']}", "from": ["in", s["id"]], "to": ["node", s["id"]]} for s in ins
        ]
        links += [
            {"id": f"o_{s['id']}", "from": ["node", s["id"]], "to": ["out", s["id"]]} for s in outs
        ]
        root = {
            "name": spec.label,
            "interface": {"inputs": ins, "outputs": outs},
            "nodes": nodes,
            "links": links,
        }
        return Workflow.model_validate(
            {
                "id": f"node-{spec.id}"[:64].replace("_", "-").replace(".", "-"),
                "name": spec.label,
                "root": "root",
                "groups": {"root": root},
            }
        )

    def source_workflow(self, s: layouts.DataSource) -> Workflow:
        """What a data source runs: its node's workflow of one node, else its saved workflow."""
        if s.node:
            return self.node_source(s.node)
        return self.runnable(s.workflow)

    def source_target(self, key: str) -> dict[str, Any]:
        """What a data source's key runs, for the Layout Editor: a workflow's, as `target_info`
        says, or a node's (`node:<type>`), in the same shape."""
        if not key.startswith(NODE_KEY):
            return self.target_info(key)
        node = key[len(NODE_KEY) :]
        try:
            wf = self.node_source(node)
        except (NotFound, Invalid) as e:
            return {"key": key, **why_missing(e)}
        group = wf.groups[wf.root]
        return {
            "key": key,
            "name": wf.name,
            "node": node,
            "inputs": [x.model_dump(mode="json") for x in group.interface.inputs],
            "outputs": [x.model_dump(mode="json") for x in group.interface.outputs],
            "usage": group.usage,
            # Its inputs' menus, suggestions and limits, as on the node.
            "hints": agents.input_hints(wf, self.registry) if self.registry else {},
        }

    def data_source_target(self, s: dict[str, Any]) -> dict[str, Any]:
        """A data source's target as Get Layout gives it: what it runs, or why it can't."""
        if s.get("node"):
            return self.source_target(NODE_KEY + s["node"])
        if s.get("workflow"):
            return self.target_info(s["workflow"])
        return {"key": "", **why_missing(Message("no workflow or node is chosen"))}

    def source_options(self, w: layouts.Layout, source: str, input: str) -> list[dict[str, Any]]:
        """The options of a data source's menu input, as its target's hints give them, without
        a run (docs/editors/layout-editor/interface-and-bindings.md#bindings): a node's own, or
        those of the menu a workflow's Group Input reaches inside. Empty for an input that isn't a
        menu."""
        s = w.source(source)
        if s is None or not s.chosen:
            return []
        hints = self.data_source_target(s.model_dump(mode="json")).get("hints") or {}
        return list((hints.get(input) or {}).get("options") or [])
