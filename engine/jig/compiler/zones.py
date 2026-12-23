"""Compiling zones (docs/graph/zones/how-zones-run.md#running-a-zone): each is one step of the plan
around it, at its Output's path, and its body a plan of its own, pruned from what the Output takes
as a run's is from the Group Output."""

from __future__ import annotations

from ..document import NodeInstance
from ..messages import Message, msg
from .plan import FlatNode, Plan, Source, Zone, _Scope, outside
from .walk import _Walk

STATE_OUTPUT = "logic.state_output"


class _Zones(_Walk):
    def place(self, scope: _Scope, node: NodeInstance, stack: list) -> None:
        """Put a node the walk reached in its plan: a zone's pair as the zone's step."""
        spec = self.spec(node)
        kind = spec.kind if spec else None
        if kind == "zone_output":
            self.materialize_zone(scope, node, stack)
        elif kind == "zone_input":  # its outputs are each pass's: its zone is the step
            self.placed.add(scope.flat(node.id))
            self.zone_errors(scope, node.id)
            if (output := self.members(scope.group_id).outputs.get(node.id)) is not None:
                stack.append((scope, scope.flat(output)))
        else:
            self.materialize(scope, node, stack)

    def materialize_zone(self, scope: _Scope, output: NodeInstance, stack: list) -> None:
        path = scope.flat(output.id)
        self.placed.add(path)
        self.zone_errors(scope, output.id)
        idx = self.index(scope.group_id)
        inp = idx.nodes.get(self.members(scope.group_id).inputs.get(output.id, ""))
        spec, in_spec = self.spec(output), inp and self.spec(inp)
        if inp is None or spec is None or not in_spec:  # said by `zone_errors`
            return
        self.placed.add(scope.flat(inp.id))
        self.zone_errors(scope, inp.id)
        self.check_items(scope, output, spec)
        body = self.bodies.setdefault(path, Plan())
        # The Output's inputs are what a pass gives; the Input's, what the zone starts from.
        inputs: dict[str, Source] = {}
        for node, node_spec, into in ((output, spec, body.outputs), (inp, in_spec, inputs)):
            for sock in self.inputs_of(node_spec, node):
                src, src_scope = self.resolve(scope, node, sock.id, sock.type)
                self.check_required(scope, node, sock, src, sock.type)
                into[sock.id] = src
                if src.kind == "ref":
                    stack.append((src_scope, src.node))
        self.zone_around[path] = self.zone_of(scope, output.id)
        if spec.id == STATE_OUTPUT and self.zone_around[path] is not None:
            # Each pass would save over the last
            # (docs/graph/zones/how-zones-run.md#groups-and-nesting).
            inside = msg(
                "a State zone can't be in another zone: each pass would save over the last"
            )
            self.say(Message(inside), scope, output.id)
        self.plan_for(self.zone_around[path]).nodes[path] = FlatNode(
            path=path,
            spec=spec,
            properties={p.id: output.properties.get(p.id, p.default) for p in spec.properties},
            inputs=inputs,
            outputs=dict(self._outputs_by_id(spec, output)),
            items={
                lst.id: [(it.id, it.name) for it in output.items.get(lst.id, [])]
                for lst in spec.items
            },
            label=output.ui.get("label") or spec.label,
            zone=Zone(scope.flat(inp.id), body, _index(output.ui.get("inspect"))),
        )

    def finish_zones(self) -> None:
        """Each body's roots, and what it takes from outside, which its step waits for: the
        innermost first, so a zone inside another passes on what it takes."""

        def depth(path: str) -> int:
            n, around = 0, self.zone_around.get(path)
            while around is not None:
                n, around = n + 1, self.zone_around.get(around)
            return n

        for path in sorted(self.zone_around, key=depth, reverse=True):
            step = self.plan_for(self.zone_around[path]).nodes[path]
            assert step.zone is not None
            body = step.zone.body
            refs = [s for s in body.outputs.values() if s.kind == "ref"]
            body.roots = list(dict.fromkeys(s.node for s in refs if s.node in body.nodes))
            refs += [s for n in body.nodes.values() for s in n.inputs.values() if s.kind == "ref"]
            for s in refs:
                if s.node not in body.nodes and s.node != step.zone.input:
                    step.inputs[outside(s.node, s.output)] = Source("ref", (), s.node, s.output)


def _index(value: object) -> int:
    """An Inspection Index as saved: a whole number from 0, else 0."""
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else 0
