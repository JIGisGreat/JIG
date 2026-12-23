"""The walk upstream from an input to what feeds it, through groups, reroutes and muted nodes,
materializing the nodes it reaches (docs/graph/execution/running.md#pipeline)."""

from __future__ import annotations

from dataclasses import replace

from ..document import NodeInstance
from ..messages import Message, quoted
from ..node import Items, NodeSpec
from ..types import can_convert, internal_link_priority
from .membership import _Members
from .plan import FlatNode, Source, _In, _Scope, slot, socket_of


class _Walk(_Members):
    # ── The walk ─────────────────────────────────────────────────────────────

    def resolve(
        self,
        scope: _Scope,
        node: NodeInstance,
        socket: str,
        target_type: str,
        start: tuple[str, str] | None = None,
    ) -> tuple[Source, _Scope | None]:
        """Follow links upstream from input `socket` on `node` to a real source. With `start`, a
        (node, output) in `scope`, follow from that output instead, as if it were linked in.

        Returns the source and, for a node output, the scope that node lives in."""
        types = [target_type]  # built backwards: target, boundaries…, source
        first = (scope, node.id, socket)
        seen: set[tuple] = set()  # reroutes and muted nodes could otherwise loop forever
        passed: list[str] = []  # reroutes, and instances' and muted nodes' outputs
        while True:
            here = (scope.path, node.id, socket)
            if here in seen:
                self.issue(Message("links form a cycle"), first[0], first[1], first[2])
                return Source("const", (target_type,)), None
            seen.add(here)
            idx = self.index(scope.group_id)
            linked = start is None
            src = start or idx.incoming.get((node.id, socket))
            start = None
            spec = self.spec(node)
            if spec is None:  # callers pass nodes of known types, and every step after checks
                self.issue(_unknown(node), scope, node.id, socket)
                return Source("const", (target_type,)), None
            if src is None:
                if spec.kind == "reroute":  # an unlinked reroute gives the default
                    t = types[-1]
                    c = Source("const", (t,), value=self.default_of(t))
                else:
                    c = self.constant(scope, node, socket, spec)
                    c = replace(c, own=len(seen) == 1 and linked)
                return self.finish(c, types, first), None

            src_node = idx.nodes.get(src[0])
            src_spec = src_node and self.spec(src_node)
            if src_node is None or src_spec is None:
                what = (
                    Message("linked from a missing node")
                    if src_node is None
                    else Message("linked from unknown node type {type}", type=quoted(src_node.type))
                )
                self.issue(what, scope, node.id, socket)
                return Source("const", (target_type,)), None
            out = src[1]
            if linked:
                self.check_link(scope, src_node.id, node.id, socket)

            if src_spec.kind == "reroute":  # no conversion: it has its input's type
                passed.append(scope.flat(src_node.id))
                node, socket = src_node, src_spec.inputs[0].id
                continue

            if src_node.mute and src_spec.kind in ("node", "group"):
                out_type = self.output_type(src_node, src_spec, out)
                if out_type is None:
                    self.issue(_no_output(src_spec, out), scope, src_node.id, out)
                    return Source("const", (target_type,)), None
                types.append(out_type)
                passed.append(f"{scope.flat(src_node.id)}:{out}")
                through = self.internal_input(scope, src_node, src_spec, out_type)
                if through is None:  # nothing to pass through: the output's default
                    c = Source("const", (out_type,), value=self.default_of(out_type))
                    return self.finish(c, types[:-1], first), None
                node, socket = src_node, through
                continue

            if src_spec.kind == "zone_output" and self.muted_zone(scope, src_node):
                # What no pass gives: a Repeat's starting values, empty lists for a For Each
                # (docs/graph/zones/how-zones-run.md#groups-and-nesting).
                out_type = self.output_type(src_node, src_spec, out) or "any"
                types.append(out_type)
                passed.append(f"{scope.flat(src_node.id)}:{out}")
                lst = next((x for x in src_spec.items if out in self.item_ids(src_node, x)), None)
                inp = idx.nodes.get(self.members(scope.group_id).inputs.get(src_node.id, ""))
                if inp is not None and lst is not None and lst.carries:
                    node, socket = inp, out
                    continue
                value = [] if lst is not None and lst.gathers else self.default_of(out_type)
                c = Source("const", (out_type,), value=value)
                return self.finish(c, types[:-1], first), None

            if src_spec.kind == "group_input":
                sock = self.interface_socket(idx.group.interface, "inputs", out)
                if sock is None:
                    no = Message("Group Input has no socket {socket}", socket=quoted(out))
                    self.issue(no, scope, src_node.id, out)
                    return Source("const", (target_type,)), None
                types.append(sock.type)
                if scope.instance is None or scope.parent is None:  # root: a workflow parameter
                    rs = Source("root_input", (), socket=out, value=self.interface_default(sock))
                    return self.finish(rs, types[:-1], first, source_type=sock.type), None
                node, socket, scope = scope.instance, out, scope.parent
                continue

            if src_spec.kind == "group":
                child = self.enter(scope, src_node)
                if child is None:
                    return Source("const", (target_type,)), None
                child_iface = self.wf.groups[child.group_id].interface
                sock = self.interface_socket(child_iface, "outputs", out)
                if sock is None:
                    no = Message("group has no output {output}", output=quoted(out))
                    self.issue(no, scope, src_node.id, out)
                    return Source("const", (target_type,)), None
                types.append(sock.type)
                passed.append(f"{scope.flat(src_node.id)}:{out}")
                go = self.index(child.group_id).output_for(out)
                if go is None:
                    c = Source("const", (sock.type,), value=self.interface_default(sock))
                    return self.finish(c, types[:-1], first), None
                node, socket, scope = go, out, child
                continue

            if src_spec.kind in ("group_output", "preview"):
                self.issue(Message("linked from a node with no outputs"), scope, node.id, socket)
                return Source("const", (target_type,)), None

            t = self.output_type(src_node, src_spec, out)
            if t is None:
                self.issue(_no_output(src_spec, out), scope, src_node.id, out)
                return Source("const", (target_type,)), None
            ref = Source("ref", (), node=scope.flat(src_node.id), output=out)
            self.plan.passed.update(dict.fromkeys(passed, ref.node))
            return self.finish(ref, types, first, source_type=t), scope

    def internal_input(
        self, scope: _Scope, node: NodeInstance, spec: NodeSpec, out_type: str
    ) -> str | None:
        """The input a muted node passes through to an output of type `out_type`, chosen as
        Blender does: the best type match, and a linked input over an unlinked one."""
        if spec.kind == "group":
            iface = self.wf.groups[node.group].interface if node.group in self.wf.groups else None
            inputs = [(s.id, s.type) for s in iface.inputs] if iface else []
        else:
            # A multi-input socket passes its first link through, as in Blender.
            inputs = [
                (slot(i.id, 0) if i.multi else i.id, i.type) for i in self.inputs_of(spec, node)
            ]
        incoming = self.index(scope.group_id).incoming
        best, best_priority, best_linked = None, -1, False
        for sid, t in inputs:
            priority = internal_link_priority(t, out_type)
            if priority < 0:
                continue
            linked = (node.id, sid) in incoming
            if priority > best_priority or (linked and not best_linked):
                best, best_priority, best_linked = sid, priority, linked
        return best

    def finish(
        self, src: Source, types_back: list[str], first: tuple, source_type: str | None = None
    ) -> Source:
        """Attach the conversion chain and check every hop converts."""
        start = source_type if source_type is not None else src.chain[0]
        chain = (start, *reversed(types_back))
        for a, b in zip(chain, chain[1:], strict=False):
            if not can_convert(a, b):
                scope, node_id, socket = first
                self.issue(Message("cannot convert {a} to {b}", a=a, b=b), scope, node_id, socket)
                break
        return replace(src, chain=chain)

    def item_ids(self, node: NodeInstance, lst: Items) -> set[str]:
        return {it.id for it in node.items.get(lst.id, [])}

    def muted_zone(self, scope: _Scope, output: NodeInstance) -> bool:
        """Whether either node of a zone's pair is muted, which mutes the zone."""
        inp = self.members(scope.group_id).inputs.get(output.id)
        found = self.index(scope.group_id).nodes.get(inp) if inp else None
        return output.mute or (found is not None and found.mute)

    def materialize(self, scope: _Scope, node: NodeInstance, stack: list) -> None:
        spec = self.spec(node)
        path = scope.flat(node.id)
        self.placed.add(path)
        if spec is None:
            self.issue(_unknown(node), scope, node.id)
            return
        self.zone_errors(scope, node.id)
        idx = self.index(scope.group_id)
        sockets = self.inputs_of(spec, node)
        declared = {i.id for i in sockets}
        for nid, sid in idx.incoming:
            if nid == node.id and socket_of(sid) not in declared:
                no = Message("{node} has no input {input}", node=spec.label, input=quoted(sid))
                self.issue(no, scope, node.id, sid)
        self.check_items(scope, node, spec)

        inputs: dict[str, Source] = {}
        multi: dict[str, list[str]] = {}
        for inp in sockets:
            keys = [inp.id]
            if inp.multi:
                keys = []
                while (node.id, slot(inp.id, len(keys))) in idx.incoming:
                    keys.append(slot(inp.id, len(keys)))
                multi[inp.id] = keys
            for key in keys:
                src, src_scope = self.resolve(scope, node, key, inp.type)
                inputs[key] = src
                if not inp.multi and not self.unused(spec, node, idx.incoming, inp.id):
                    self.check_required(scope, node, inp, src, inp.type)
                if src.kind == "ref":
                    stack.append((src_scope, src.node))
        self.plan_for(self.zone_of(scope, node.id)).nodes[path] = FlatNode(
            path=path,
            spec=spec,
            properties={p.id: node.properties.get(p.id, p.default) for p in spec.properties},
            inputs=inputs,
            outputs=dict(self._outputs_by_id(spec, node)),
            # A field list's run gets its fields by id (the keys a Changes object has), and a
            # numbered list's its items by place.
            items={
                lst.id: [
                    (it.id, it.id if lst.fields else str(n) if lst.numbered else it.name)
                    for n, it in enumerate(node.items.get(lst.id, []))
                ]
                for lst in spec.items
                if not lst.output
            },
            output_items={
                lst.id: [
                    (it.id, it.name, self.reg.item_type(spec, lst, it.type, node.properties))
                    for it in node.items.get(lst.id, [])
                ]
                for lst in spec.items
                if lst.output
            },
            label=node.ui.get("label") or spec.label,
            multi=multi,
        )

    def unused(self, spec: NodeSpec, node: NodeInstance, incoming: dict, socket: str) -> bool:
        """Whether a menu leaves `socket` unused
        (docs/graph/nodes/menus-and-panels.md#inputs-a-menu-uses), so it needn't be linked: a
        property's value, or an unlinked menu input's, that isn't one it's used for. A linked menu
        could give any, so it isn't."""
        declared = next((i for i in spec.inputs if i.id == socket), None)
        if declared is None or declared.usage_by_menu is None:
            return False
        menu, values = declared.usage_by_menu
        prop = next((p for p in spec.properties if p.id == menu), None)
        if prop is not None:
            return node.properties.get(menu, prop.default) not in values
        given = next((i for i in spec.inputs if i.id == menu), None)
        if given is None or (node.id, menu) in incoming:
            return False
        return (
            node.values.get(menu, self.reg.input_default(spec, given, node.properties))
            not in values
        )

    def check_required(self, scope, node, inp: _In, src: Source, t: str) -> None:
        if src.kind != "const":
            return
        if src.value is None and not inp.declared and not self.reg.has_widget(t):
            self.issue(
                Message("input {name} must be linked", name=quoted(inp.name)),
                scope,
                node.id,
                inp.id,
            )
        elif inp.options and src.value not in {
            o[k] for o in inp.options for k in (("value", "label") if inp.menu else ("value",))
        }:
            no = Message(
                "{name}: {value} is not one of its options", name=inp.name, value=quoted(src.value)
            )
            self.issue(no, scope, node.id, inp.id)


def _unknown(node: NodeInstance) -> Message:
    return Message("unknown node type {type}", type=quoted(node.type))


def _no_output(spec: NodeSpec, out: str) -> Message:
    return Message("{node} has no output {output}", node=spec.label, output=quoted(out))
