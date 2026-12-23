"""A node's sockets as the compiler sees them, for checking a whole document without compiling
it, every node and not only what the Group Output needs (Save Workflow,
docs/ai/building-workflows.md#saving)."""

from __future__ import annotations

from ..document import NodeInstance
from .plan import fixed_sockets
from .scopes import _Scopes


class NodeSockets(_Scopes):
    def of(self, group_id: str, node: NodeInstance) -> tuple[set[str], set[str]] | None:
        """`node`'s input and output socket ids in group `group_id`, or None when they can't be
        known: an unknown type, or a group instance of a group that isn't there."""
        spec = self.spec(node)
        if spec is None:
            return None
        self.index(group_id)  # pairs zone Inputs with their Outputs, whose items they show
        iface = self.wf.groups[group_id].interface
        if spec.kind == "group":
            g = self.wf.groups.get(node.group or "")
            if g is None:
                return None
            return {s.id for s in g.interface.inputs}, {s.id for s in g.interface.outputs}
        if spec.kind == "group_input" and not fixed_sockets(spec):
            return set(), {s.id for s in iface.inputs}
        if spec.kind == "group_output" and not fixed_sockets(spec):
            return {s.id for s in iface.outputs}, set()
        return set(self._inputs_by_id(spec, node)), set(self._outputs_by_id(spec, node))
