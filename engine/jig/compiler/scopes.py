"""The compiler's state and what the walk asks of it: each group's index, the scopes it enters, a
node's sockets, and the constants of unlinked inputs."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from ..document import Group, Interface, InterfaceSocket, Item, NodeInstance, Workflow
from ..messages import Message, msg, quoted
from ..node import MISSING, NodeSpec
from ..registry import Registry
from .plan import (
    Issue,
    Plan,
    Severity,
    Source,
    _GroupIndex,
    _In,
    _Scope,
    fixed_sockets,
    slot,
    socket_of,
)


class _Scopes:
    def __init__(
        self,
        workflow: Workflow,
        registry: Registry,
        viewer: str | None = None,
        missing: dict[str, Message] | None = None,
        watch: Sequence[str] = (),
    ):
        self.watch = watch
        self.wf = workflow
        self.reg = registry
        self.missing = missing or {}
        self.plan = Plan(viewer=viewer)
        self._index: dict[str, _GroupIndex] = {}
        self._scopes: dict[tuple[str, ...], _Scope] = {}
        self._recursive: set[str] = set()
        # Each node's input sockets by id, made once: a node with many items (an Index Switch)
        # would otherwise make them again for each one.
        self._inputs: dict[int, dict[str, _In]] = {}
        # And its output sockets' types by id, for the same reason (a Python Script's outputs).
        self._outputs: dict[int, dict[str, str]] = {}
        # Each zone Input's Output, by the Input's identity, whose items it shows.
        self._paired: dict[int, NodeInstance] = {}

    # ── Helpers ──────────────────────────────────────────────────────────────

    def issue(
        self,
        message: Message,
        scope: _Scope | None = None,
        node: str | None = None,
        socket: str | None = None,
        severity: Severity = "error",
        path: str | None = None,
    ) -> None:
        self.plan.issues.append(
            Issue(
                message,
                severity=severity,
                group=scope.group_id if scope else None,
                node=node,
                path=path or (scope.flat(node) if scope and node else None),
                socket=socket_of(socket) if socket else None,
            )
        )

    def spec(self, node: NodeInstance) -> NodeSpec | None:
        return self.reg.nodes.get(node.type)

    def index(self, group_id: str) -> _GroupIndex:
        if group_id in self._index:
            return self._index[group_id]
        group = self.wf.groups[group_id]
        nodes = {n.id: n for n in group.nodes}
        for n in group.nodes:
            if n.pair is not None and n.pair in nodes:
                self._paired[id(n)] = nodes[n.pair]
        incoming: dict[tuple[str, str], tuple[str, str]] = {}
        # Links into multi-input sockets are kept by slot, in order: (node, "socket#k").
        multi: dict[tuple[str, str], list[tuple[int, int, tuple[str, str]]]] = {}
        for i, link in enumerate(group.links):
            to = nodes.get(link.to[0])
            spec = to and self.spec(to)
            if spec and any(d.id == link.to[1] and d.multi for d in spec.inputs):
                order = link.order if link.order is not None else len(group.links)
                multi.setdefault(link.to, []).append((order, i, link.from_))
                continue
            if link.to in incoming:
                self.plan.issues.append(
                    Issue(
                        Message("input has more than one link"),
                        group=group_id,
                        node=link.to[0],
                        socket=link.to[1],
                    )
                )
            incoming[link.to] = link.from_
        for (nid, sid), found in multi.items():
            for k, (_, _, src) in enumerate(sorted(found)):
                incoming[(nid, slot(sid, k))] = src
        outputs = [n for n in group.nodes if (s := self.spec(n)) and s.kind == "group_output"]
        agent_output: NodeInstance | None = None
        if group.usage == "behaviour" or any(fixed_sockets(self.spec(n)) for n in group.nodes):
            outputs, agent_output = self.check_usage(group_id, group, outputs)
        if len(outputs) > 1:
            # At the top level the Group Output is called Output
            # (docs/graph/model.md#special-nodes).
            what = Message(
                "a workflow can only have one Output"
                if group_id == self.wf.root
                else "a group can only have one Group Output"
            )
            self.plan.issues.append(Issue(what, group=group_id, node=outputs[1].id))
        idx = _GroupIndex(group, nodes, incoming, outputs[0] if outputs else None)
        if agent_output is not None and (spec := self.spec(agent_output)) is not None:
            idx.agent_output = agent_output
            idx.agent_ids = frozenset(i.id for i in spec.inputs)
        self._index[group_id] = idx
        return idx

    def check_usage(
        self, group_id: str, group: Group, outputs: list[NodeInstance]
    ) -> tuple[list[NodeInstance], NodeInstance | None]:
        """A behaviour (docs/ai/agents/behaviours.md) has an Agent Input and exactly one
        Agent Output, with the Group Output beside it giving the rest; the agent nodes work
        only there. Returns the Group Outputs and the Agent Output."""
        agent = group.usage == "behaviour"
        fixed = {n.id: s for n in group.nodes if (s := self.spec(n)) and fixed_sockets(s)}
        if not agent:
            for nid, s in fixed.items():
                self.plan.issues.append(
                    Issue(
                        Message(
                            "{node} only works in a behaviour: set the workflow's usage to "
                            "Behaviour in the sidebar's Workflow tab",
                            node=s.label,
                        ),
                        group=group_id,
                        node=nid,
                    )
                )
            return [n for n in outputs if n.id not in fixed], None
        agent_outputs = [n for n in outputs if n.id in fixed]
        for n in agent_outputs[1:]:
            self.plan.issues.append(
                Issue(
                    Message("a behaviour can only have one Agent Output"), group=group_id, node=n.id
                )
            )
        kinds = {s.kind for s in fixed.values()}
        needs = (
            (
                "group_input",
                msg("a behaviour needs an Agent Input: add one from Add › Utilities › Group"),
            ),
            (
                "group_output",
                msg("a behaviour needs an Agent Output: add one from Add › Utilities › Group"),
            ),
        )
        for kind, needed in needs:
            if kind not in kinds:
                self.plan.issues.append(Issue(Message(needed), group=group_id))
        plain = [n for n in outputs if n.id not in fixed]
        return plain, agent_outputs[0] if agent_outputs else None

    def enter(self, scope: _Scope, instance: NodeInstance) -> _Scope | None:
        """The scope of a group instance inside `scope`, or None if it can't be entered."""
        path = (*scope.path, instance.id)
        if path in self._scopes:
            return self._scopes[path]
        gid = instance.group
        if gid is None or gid not in self.wf.groups:
            self.issue(
                Message("group {group} does not exist", group=quoted(gid)), scope, instance.id
            )
            return None
        if gid in self.missing:
            name = self.wf.groups[gid].name or gid
            why = self.missing[gid]
            missing = Message("linked group “{name}” is missing: {why}", name=name, why=why)
            self.issue(missing, scope, instance.id)
            return None
        if gid in self._recursive:
            self.issue(
                Message("group {group} contains itself", group=self._named(gid)), scope, instance.id
            )
            return None
        child = _Scope(gid, path, instance, scope)
        self._scopes[path] = child
        self.plan.instances["/".join(path)] = gid
        return child

    def find_recursive_groups(self) -> None:
        """Groups that contain themselves, directly or indirectly. Iterative DFS."""
        refs = {
            gid: {n.group for n in g.nodes if n.group is not None and n.group in self.wf.groups}
            for gid, g in self.wf.groups.items()
        }
        state: dict[str, int] = {}  # 1 = on stack, 2 = done
        for start in refs:
            if start in state:
                continue
            stack = [(start, iter(refs[start]))]
            state[start] = 1
            while stack:
                gid, children = stack[-1]
                child = next(children, None)
                if child is None:
                    state[gid] = 2
                    stack.pop()
                elif state.get(child) == 1:
                    # Everything on the stack from `child` upwards is in the cycle.
                    on_stack = [g for g, _ in stack]
                    self._recursive.update(on_stack[on_stack.index(child) :])
                elif child not in state:
                    state[child] = 1
                    stack.append((child, iter(refs[child])))
        for gid in sorted(self._recursive):
            self.plan.issues.append(
                Issue(Message("group {group} contains itself", group=self._named(gid)), group=gid)
            )

    def _named(self, gid: str) -> str:
        """A group as errors name it: by its name, never its key (`lib:<workflow>:<group>`)."""
        group = self.wf.groups.get(gid)
        return f"“{group.name}”" if group and group.name else quoted(gid)

    def inputs_of(self, spec: NodeSpec, node: NodeInstance) -> list[_In]:
        """Every input socket of `node`: its declared inputs, then its items' sockets."""
        return list(self._inputs_by_id(spec, node).values())

    def _inputs_by_id(self, spec: NodeSpec, node: NodeInstance) -> dict[str, _In]:
        known = self._inputs.get(id(node))
        if known is None:
            known = self._inputs[id(node)] = {i.id: i for i in self._make_inputs(spec, node)}
        return known

    def items_of(self, spec: NodeSpec, node: NodeInstance) -> dict[str, list[Item]]:
        """A node's items, by list id: a zone Input's are its Output's
        (docs/graph/zones/kinds.md#repeat)."""
        pair = self._paired.get(id(node))
        if pair is None or not any(lst.paired for lst in spec.items):
            return node.items
        paired = {lst.id: pair.items.get(lst.id, []) for lst in spec.items if lst.paired}
        return {**node.items, **paired}

    def _make_inputs(self, spec: NodeSpec, node: NodeInstance) -> list[_In]:
        out = []
        items = self.items_of(spec, node)
        for i in spec.inputs:
            options = i.options
            default = self.reg.input_default(spec, i, node.properties)
            lst = self.reg.menu_list(spec, i.id)
            if lst is not None:
                # A menu of the node's items: their ids, named, the first by default.
                its = node.items.get(lst.id, [])
                options = [{"value": it.id, "label": it.name} for it in its]
                default = its[0].id if its else ""
            t_id = self.reg.socket_type(spec, i, node.properties)
            menu, declared = lst is not None, i.default is not MISSING
            out.append(_In(i.id, i.name, t_id, default, options, i.multi, menu, declared))
        for lst in spec.items:
            if lst.output:
                continue
            for it in items.get(lst.id, []):
                f = self.reg.field(lst, it.id)
                if f is not None:
                    t_id = self.reg.socket_type(spec, f, node.properties)
                    default = self.reg.input_default(spec, f, node.properties)
                    given = f.default is not MISSING
                    out.append(_In(f.id, f.name, t_id, default, f.options, declared=given))
                    continue
                t_id = self.reg.item_type(spec, lst, it.type, node.properties)
                t = self.reg.types.get(t_id)
                out.append(_In(it.id, it.name, t_id, t.default if t else None))
        return out

    def check_items(self, scope: _Scope, node: NodeInstance, spec: NodeSpec) -> None:
        for lst in spec.items:
            if lst.paired:  # checked on the zone's Output, which keeps them
                continue
            outputs, inputs = {o.id for o in spec.outputs}, {i.id for i in spec.inputs}
            declared = outputs if lst.output else inputs
            if lst.carries or lst.gathers:  # an input and an output each
                declared = inputs | outputs
            allowed = self.reg.item_types(lst)
            names: set[str] = set()
            for it in node.items.get(lst.id, []):
                if lst.fields:
                    if self.reg.field(lst, it.id) is None:
                        no = Message(
                            "{node} has no field {field}", node=spec.label, field=quoted(it.id)
                        )
                        self.issue(no, scope, node.id, it.id)
                    if it.id in names:
                        twice = Message("{name} is picked twice", name=it.name)
                        self.issue(twice, scope, node.id, it.id)
                    names.add(it.id)
                    continue
                if lst.type_from is None and it.type not in allowed:
                    no = Message(
                        "{name}: type {type} is not allowed", name=it.name, type=quoted(it.type)
                    )
                    self.issue(no, scope, node.id, it.id)
                if it.name in names and not lst.numbered:
                    two = Message("two items are named {name}", name=quoted(it.name))
                    self.issue(two, scope, node.id, it.id)
                if it.id in declared:
                    clash = (
                        msg("item id {id} clashes with an input")
                        if it.id in inputs and not lst.output
                        else msg("item id {id} clashes with an output")
                    )
                    self.issue(Message(clash, id=quoted(it.id)), scope, node.id, it.id)
                names.add(it.name)
        unknown = set(node.items) - {lst.id for lst in spec.items}
        for lid in sorted(unknown):
            no = Message("{node} has no item list {list}", node=spec.label, list=quoted(lid))
            self.issue(no, scope, node.id, severity="warning")

    def interface_socket(self, iface: Interface, side: str, sid: str):
        return next((s for s in getattr(iface, side) if s.id == sid), None)

    # ── Constants ────────────────────────────────────────────────────────────

    def constant(self, scope: _Scope, node: NodeInstance, socket: str, spec: NodeSpec) -> Source:
        """Value of an unlinked input on `node`."""
        if spec.kind == "group":
            iface = self.wf.groups[node.group].interface if node.group in self.wf.groups else None
            sock = iface and self.interface_socket(iface, "inputs", socket)
            t = sock.type if sock else "any"
            value = node.values.get(socket)
            if value is None:
                value = self.interface_default(sock) if sock else self.default_of(t)
            return Source("const", (t,), value=value)
        if spec.kind == "group_output":
            sock = self.interface_socket(
                self.index(scope.group_id).group.interface, "outputs", socket
            )
            t = sock.type if sock else "any"
            return Source("const", (t,), value=self.interface_default(sock) if sock else None)
        inp = self._inputs_by_id(spec, node)[socket]
        value = node.values.get(socket, inp.default)
        return Source("const", (inp.type,), value=value)

    def default_of(self, type_id: str) -> Any:
        t = self.reg.types.get(type_id)
        return t.default if t else None

    def interface_default(self, sock: InterfaceSocket) -> Any:
        """What an interface socket gives when nothing sets it: its default, or its type's when
        it has none, so a String socket gives a string, as a Blender socket always has a value
        of its type (Agent Input's sockets have no defaults of their own)."""
        return sock.default if sock.default is not None else self.default_of(sock.type)

    def output_type(self, node: NodeInstance, spec: NodeSpec, out: str) -> str | None:
        if spec.kind == "group":
            iface = self.wf.groups[node.group].interface if node.group in self.wf.groups else None
            sock = iface and self.interface_socket(iface, "outputs", out)
            return sock.type if sock else None
        return self._outputs_by_id(spec, node).get(out)

    def _outputs_by_id(self, spec: NodeSpec, node: NodeInstance) -> dict[str, str]:
        known = self._outputs.get(id(node))
        if known is None:
            outputs = self.reg.outputs_of(spec, self.items_of(spec, node), node.properties)
            known = self._outputs[id(node)] = {oid: t for oid, _, t in outputs}
        return known
