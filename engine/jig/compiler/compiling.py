"""Compiling a workflow: the walk from the Group Output or a viewer, then the order the nodes
run in, and the previews and watched outputs."""

from __future__ import annotations

from collections.abc import Sequence

from ..document import NodeInstance, Workflow
from ..messages import Message, quoted
from ..node import NodeSpec
from ..registry import Registry
from .fields import field_issues
from .plan import Issue, Plan, Probe, Source, _Scope
from .zones import _Zones


class _Compiler(_Zones):
    def run(self) -> Plan:
        self.find_recursive_groups()
        root = _Scope(self.wf.root, (), None, None)
        self._scopes[()] = root
        idx = self.index(self.wf.root)

        stack: list[tuple[_Scope, str]] = []
        upto: list[str] = []  # the zones around a viewer, innermost first
        if self.plan.viewer is not None:
            upto = self.root_viewer(root, self.plan.viewer, stack)
        elif idx.output_node is None and idx.agent_output is None:
            self.plan.no_output = True
            self.plan.issues.append(
                Issue(
                    Message("the workflow has no Output node, so nothing will run"),
                    severity="warning",
                    group=self.wf.root,
                )
            )
        else:
            for sock in idx.group.interface.outputs:
                go = idx.output_for(sock.id)
                if go is None:  # nothing gives it: its default
                    value = self.interface_default(sock)
                    self.plan.outputs[sock.id] = Source("const", (sock.type,), value=value)
                    continue
                src, src_scope = self.resolve(root, go, sock.id, sock.type)
                self.plan.outputs[sock.id] = src
                if src.kind == "ref" and src_scope:
                    stack.append((src_scope, src.node))

        roots = list(dict.fromkeys(path for _, path in stack))
        while stack:
            scope, path = stack.pop()
            if path in self.placed:
                continue
            node = self.index(scope.group_id).nodes[path.rsplit("/", 1)[-1]]
            self.place(scope, node, stack)

        self.finish_zones()
        holders = self.holders()
        for path in roots:  # a viewer's in a body, and each zone around it in the one around that
            plan = holders.get(path, self.plan)
            plan.roots += [path] if path not in plan.roots else []
        for path in upto:
            step = holders[path].nodes[path]
            assert step.zone is not None
            step.zone.upto = True
        for plan in (self.plan, *self.bodies.values()):
            self.order(plan)
        self.plan.issues += field_issues(self.plan)
        self.collect_previews(holders)
        self.collect_watched(root, holders)
        body = self.holding(self.plan.probes, holders)
        if self.plan.viewer is not None and body is not None and body is not self.plan:
            body.watched[self.plan.viewer] = self.plan.probes  # sent by the inspected pass
        self.share_passed(holders)
        return self.plan

    def holders(self) -> dict[str, Plan]:
        """The plan each node is in, the run's or a zone's body's; a zone Input's values are
        its body's, which each pass gives."""
        found: dict[str, Plan] = {}
        for plan in (self.plan, *self.bodies.values()):
            for path, node in plan.nodes.items():
                found[path] = plan
                if node.zone is not None:
                    found[node.zone.input] = node.zone.body
        return found

    def share_passed(self, holders: dict[str, Plan]) -> None:
        """What a node's value passes through is in the plan that runs it, so a body's reroutes
        and instances' outputs are skipped with their node in a pass (docs/graph/zones/README.md#
        inspecting-a-pass)."""
        for path, producer in list(self.plan.passed.items()):
            held = holders.get(producer, self.plan)
            if held is not self.plan:
                held.passed[path] = self.plan.passed.pop(path)

    @staticmethod
    def holding(probes: list[Probe], holders: dict[str, Plan]) -> Plan | None:
        """The one plan holding every node `probes` take from, or None."""
        plans = [holders.get(p.source.node) for p in probes if p.source.kind == "ref"]
        first = plans[0] if plans else None
        return first if first is not None and all(p is first for p in plans) else None

    def locate(self, root: _Scope, path: str) -> tuple[_Scope, NodeInstance, NodeSpec] | None:
        """The node at engine path `path`, its scope and spec, or None."""
        scope: _Scope | None = root
        *instances, node_id = path.split("/")
        for inst_id in instances:
            inst = self.index(scope.group_id).nodes.get(inst_id)
            spec = self.spec(inst) if inst else None
            scope = self.enter(scope, inst) if inst and spec and spec.kind == "group" else None
            if scope is None:
                return None
        node = self.index(scope.group_id).nodes.get(node_id)
        spec = self.spec(node) if node else None
        return (scope, node, spec) if node and spec else None

    def root_viewer(self, root: _Scope, path: str, stack: list) -> list[str]:
        """Evaluate up to the node at engine path `path`: a Preview's input, or every output of
        any other node that runs (Run to Here, docs/graph/execution/running.md#run-to-here). In a
        zone's body, the zones around it run up to their inspected passes
        (docs/graph/zones/README.md# inspecting-a-pass): their Outputs' paths, innermost first."""
        found = self.locate(root, path)
        if found is None:
            self.plan.issues.append(Issue(_no_node(path), path=path))
            return []
        scope, node, spec = found
        upto: list[str] = []
        zone = self.zone_of(scope, node.id)
        while zone is not None:  # each a root of the body around it, the outermost the run's
            around = self.locate(root, zone)
            assert around is not None
            upto.append(zone)
            stack.append((around[0], zone))
            zone = self.zone_of(around[0], around[1].id)
        if spec.kind in ("node", "group"):
            probes = self.probes(scope, node, spec)
            if not probes:
                self.issue(
                    Message("{node} has no outputs to show", node=spec.label), scope, node.id
                )
                return upto
            group = self.wf.groups.get(node.group or "") if spec.kind == "group" else None
            named = group.name if group and group.name else spec.label
            self.plan.viewer_label = node.ui.get("label") or named
            for probe, src_scope in probes:
                self.plan.probes.append(probe)
                if probe.source.kind == "ref":
                    stack.append((src_scope, probe.source.node))
            return upto
        if spec.kind != "preview" or not spec.inputs:
            self.plan.issues.append(Issue(_no_node(path), path=path))
            return upto
        inp = spec.inputs[0]
        src, src_scope = self.resolve(scope, node, inp.id, self.reg.socket_type(spec, inp, {}))
        self.plan.viewer_source = src
        if src.kind == "ref":
            stack.append((src_scope, src.node))
        return upto

    def probes(
        self, scope: _Scope, node: NodeInstance, spec: NodeSpec
    ) -> list[tuple[Probe, _Scope | None]]:
        """Every output of `node`, as if each were linked to a Preview, and the scope its
        source is in."""
        group = self.wf.groups.get(node.group or "") if spec.kind == "group" else None
        if spec.kind == "group":
            outputs = [(s.id, s.name, s.type) for s in group.interface.outputs] if group else []
        else:
            outputs = self.reg.outputs_of(spec, node.items, node.properties)
        found = []
        for oid, name, type_ in outputs:
            src, src_scope = self.resolve(scope, node, oid, "any", start=(node.id, oid))
            found.append((Probe(oid, name, src, type_), src_scope))
        return found

    def order(self, plan: Plan) -> None:
        """Topological order of a plan's nodes (Kahn), the run's or a zone's body's. Leftovers
        are a cycle."""
        deps = {
            p: {s.node for s in n.inputs.values() if s.kind == "ref" and s.node in plan.nodes}
            for p, n in plan.nodes.items()
        }
        dependents: dict[str, list[str]] = {p: [] for p in deps}
        for p, ds in deps.items():
            for d in ds:
                dependents[d].append(p)
        remaining = {p: len(ds) for p, ds in deps.items()}
        ready = sorted(p for p, c in remaining.items() if c == 0)
        while ready:
            p = ready.pop()
            plan.order.append(p)
            for q in dependents[p]:
                remaining[q] -= 1
                if remaining[q] == 0:
                    ready.append(q)
        for p in sorted(set(deps) - set(plan.order)):
            self.plan.issues.append(Issue(Message("node is part of a cycle"), path=p))

    def collect_previews(self, holders: dict[str, Plan]) -> None:
        """Previews observe values computed anyway; they never add nodes
        (docs/graph/execution/running.md#previews-are-observers). One in a zone's body is its
        body's, shown by the inspected pass."""
        for scope in list(self._scopes.values()):
            idx = self.index(scope.group_id)
            for node in idx.group.nodes:
                spec = self.spec(node)
                if not spec or spec.kind != "preview" or not spec.inputs or node.mute:
                    continue
                inp = spec.inputs[0]
                path = scope.flat(node.id)
                n_issues = len(self.plan.issues)
                src, _ = self.resolve(scope, node, inp.id, self.reg.socket_type(spec, inp, {}))
                del self.plan.issues[n_issues:]  # previews never fail a run
                held = holders.get(src.node) if src.kind == "ref" else self.plan
                if held is not None and held is not self.plan:
                    held.previews[path] = src
                self.plan.previews[path] = src if held is self.plan else None

    def collect_watched(self, root: _Scope, holders: dict[str, Plan]) -> None:
        """The watched nodes this run reaches, like previews never adding nodes or failing it;
        in a zone's body, sent by the inspected pass."""
        for path in self.watch:
            n_issues = len(self.plan.issues)
            found = self.locate(root, path) if path != self.plan.viewer else None
            runs = found is not None and found[2].kind in ("node", "group")
            probes = [p for p, _ in self.probes(*found)] if found and runs else []
            del self.plan.issues[n_issues:]
            plan = self.holding(probes, holders)
            if plan is not None:
                plan.watched[path] = probes


def compile_workflow(
    workflow: Workflow,
    registry: Registry,
    viewer: str | None = None,
    missing: dict[str, Message] | None = None,
    watch: Sequence[str] = (),
) -> Plan:
    """Compile `workflow`. With `viewer`, the engine path of a Preview node, evaluate only what
    that preview needs instead of the Group Output
    (docs/graph/execution/running.md#previews-are-observers). Linked groups must be resolved first
    (`Library.resolve_workflow`); `missing` names the ones that couldn't be, and is an error only
    where the required set needs them. `watch`: engine paths of nodes whose outputs the run sends
    too, where it reaches them (`Plan.watched`)."""
    return _Compiler(workflow, registry, viewer, missing, watch).run()


def _no_node(path: str) -> Message:
    return Message("there is no node that runs at {path}", path=quoted(path))
