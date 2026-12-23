"""Which zone each node of a group is in, worked out from links alone, as Blender does
(docs/graph/zones/how-zones-run.md#whats-in-a-zone).

A node is in a zone's body when it's linked, directly or through other nodes, from the zone's
Input; the zone's Output gives its values to the zone around it. So a node depends on the zones
whose Inputs it's linked from and whose Outputs it isn't past, and it's in the innermost of
them. A zone is inside another when its pair depends on it. Everything is one pass over the
group's links in order, with loops and sets, never recursion.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from ..document import Group
from ..messages import Message, msg
from ..node import NodeSpec
from .plan import Plan, _Scope
from .scopes import _Scopes


@dataclass
class Membership:
    """A group's zones, by the ids of their Outputs."""

    # Each zone Output's Input, for the pairs that are sound.
    inputs: dict[str, str] = field(default_factory=dict)
    # The zone each node is in, innermost, for nodes in one: a zone's pair is in the zone
    # around it.
    zone: dict[str, str] = field(default_factory=dict)
    # Each zone's zones around it.
    around: dict[str, frozenset[str]] = field(default_factory=dict)
    # What's wrong, by node id.
    errors: dict[str, list[Message]] = field(default_factory=dict)
    # Each zone Input's Output.
    outputs: dict[str, str] = field(default_factory=dict)

    def inside(self, zone: str | None, outer: str | None) -> bool:
        """Whether `zone` is `outer` or inside it; every zone is inside no zone."""
        return outer is None or zone == outer or outer in self.around.get(zone or "", ())

    def gives(self, node: str) -> str | None:
        """The zone a node's values are in: a zone Input's are its zone's."""
        return self.outputs.get(node) or self.zone.get(node)

    def takes(self, node: str) -> str | None:
        """The zone a node's inputs are in: a zone Output's are its zone's."""
        return node if node in self.inputs else self.zone.get(node)

    def error(self, node: str, message: Message) -> None:
        self.errors.setdefault(node, []).append(message)


def membership(group: Group, spec_of: Callable[[str], NodeSpec | None]) -> Membership:
    found = Membership()
    specs = {n.id: spec_of(n.type) for n in group.nodes}
    kinds = {nid: s.kind for nid, s in specs.items() if s is not None}
    if not any(k in ("zone_input", "zone_output") for k in kinds.values()):
        return found
    labels = {nid: s.label for nid, s in specs.items() if s is not None}
    _pair(group, specs, found)
    zones = found.inputs  # output -> input
    outputs = found.outputs = {i: o for o, i in zones.items()}

    # Each node's links out, and the pair's own: an Output depends on what its Input does.
    out: dict[str, list[str]] = {nid: [] for nid in specs}
    into = dict.fromkeys(specs, 0)
    for link in group.links:
        if link.from_[0] in out and link.to[0] in into:
            out[link.from_[0]].append(link.to[0])
            into[link.to[0]] += 1
    for o, i in zones.items():
        out[i].append(o)
        into[o] += 1

    # The zones each node depends on, in link order (Kahn).
    depends: dict[str, frozenset[str]] = dict.fromkeys(specs, frozenset())
    ready = [nid for nid, n in into.items() if n == 0]
    seen = 0
    while ready:
        nid = ready.pop()
        seen += 1
        gives = depends[nid]
        if nid in outputs:
            gives = gives | {outputs[nid]}
        elif nid in zones:
            gives = gives - {nid}
        for to in out[nid]:
            depends[to] = depends[to] | gives
            into[to] -= 1
            if into[to] == 0:
                ready.append(to)
    if seen < len(specs):
        for o, i in zones.items():
            if into[o] or into[i]:
                found.error(
                    i, Message("a link goes back into the zone from its body or its Output")
                )

    # The zones around each zone, closed: those around a zone around it are too.
    around = _closed({o: set(depends[o]) - {o} for o in zones})
    for o in [o for o, outer in around.items() if o in outer]:
        label = labels.get(o) or Message("The zone")
        crossed = msg("{node}'s zone and another are each partly inside the other")
        found.error(o, Message(crossed, node=label))
    for o, outer in around.items():
        if o in outer:
            outer.clear()
    found.around = {o: frozenset(outer) for o, outer in around.items()}

    for nid, kind in kinds.items():
        if nid in zones:
            ds: frozenset[str] = frozenset(around[nid])
        elif nid in outputs:
            ds = frozenset(around[outputs[nid]])
        elif kind == "group_output":  # never in a zone: a link from a body into it is invalid
            continue
        else:
            ds = depends[nid]
        if not ds:
            continue
        inner = max(ds, key=lambda z: len(around[z]))  # the one inside the most
        if not ds <= {inner} | around[inner]:
            label = labels.get(nid) or Message("The node")
            overlap = Message("{node} is in two zones, neither inside the other", node=label)
            found.error(nid, overlap)
            continue
        found.zone[nid] = inner
    return found


def _closed(around: dict[str, set[str]]) -> dict[str, set[str]]:
    """`around` with the zones around each zone around a zone added, depth first on an explicit
    stack. A zone around itself keeps itself, for the caller to report."""
    done: set[str] = set()
    for start in around:
        if start in done:
            continue
        stack = [(start, iter(list(around[start])))]
        on_stack = {start}
        while stack:
            zone, todo = stack[-1]
            nxt = next(todo, None)
            if nxt is None:
                stack.pop()
                on_stack.discard(zone)
                done.add(zone)
                # Sound zones nest in a chain, so the innermost one around it has the rest
                # around it; zones that don't are reported where they meet.
                known = around[zone] & around.keys()
                inner = max(known, key=lambda z: len(around[z]), default=None)
                if inner is not None:
                    around[zone] |= around[inner]
            elif nxt in on_stack:
                around[zone].add(zone)  # round in a circle: overlapping
            elif nxt not in done and nxt in around:
                on_stack.add(nxt)
                stack.append((nxt, iter(list(around[nxt]))))
    return around


def _pair(group: Group, specs: dict[str, NodeSpec | None], found: Membership) -> None:
    """Each Input with the Output it names, one Input to an Output."""
    for n in group.nodes:
        spec = specs[n.id]
        if spec is None or spec.kind != "zone_input":
            continue
        other = specs.get(n.pair) if n.pair is not None else None
        if n.pair is None or other is None or other.id != spec.pair:
            no = msg("{node} has no {pair} to pair with")
            found.error(n.id, Message(no, node=spec.label, pair=_label(spec.pair, specs)))
        elif n.pair in found.inputs:
            has = Message("{node} already has a {pair}", node=other.label, pair=spec.label)
            found.error(n.id, has)
        else:
            found.inputs[n.pair] = n.id
    for n in group.nodes:
        spec = specs[n.id]
        if spec is not None and spec.kind == "zone_output" and n.id not in found.inputs:
            no = msg("{node} has no {pair} paired with it")
            found.error(n.id, Message(no, node=spec.label, pair=_label(spec.pair, specs)))


def _label(type_id: str | None, specs: dict[str, NodeSpec | None]) -> str:
    """A node type's name for messages, from the group's nodes or its id."""
    label = next((s.label for s in specs.values() if s and s.id == type_id), None)
    return label or (type_id or "pair").rsplit(".", 1)[-1].replace("_", " ").title()


class _Members(_Scopes):
    """The zone each node of the flattened graph is in, by its Output's path: a node in no zone
    of its own group is in the zone its group instance is in."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._members: dict[str, Membership] = {}
        self._scope_zone: dict[tuple[str, ...], str | None] = {(): None}
        # Each zone's body, by its Output's path; the zone around it, if any.
        self.bodies: dict[str, Plan] = {}
        self.zone_around: dict[str, str | None] = {}
        self._said: set[tuple] = set()
        # The paths of the nodes put in a plan, in any zone's.
        self.placed: set[str] = set()

    def members(self, group_id: str) -> Membership:
        found = self._members.get(group_id)
        if found is None:
            group = self.index(group_id).group
            found = self._members[group_id] = membership(group, self.reg.nodes.get)
        return found

    def zone_of(self, scope: _Scope, node_id: str) -> str | None:
        """The zone node `node_id` of `scope` is in, or None; a zone's pair is in the one
        around it."""
        local = self.members(scope.group_id).zone.get(node_id)
        return scope.flat(local) if local is not None else self.scope_zone(scope)

    def scope_zone(self, scope: _Scope) -> str | None:
        """The zone a group instance's contents are in: its own. A loop up the scopes."""
        chain: list[_Scope] = []
        s = scope
        while s.path not in self._scope_zone and s.parent is not None and s.instance is not None:
            chain.append(s)
            s = s.parent
        found = self._scope_zone.get(s.path)
        for s in reversed(chain):
            assert s.parent is not None and s.instance is not None
            local = self.members(s.parent.group_id).zone.get(s.instance.id)
            found = s.parent.flat(local) if local is not None else found
            self._scope_zone[s.path] = found
        return found

    def plan_for(self, zone: str | None) -> Plan:
        """The plan a node in `zone` goes in: the run's, or the zone's body."""
        return self.plan if zone is None else self.bodies.setdefault(zone, Plan())

    def zone_errors(self, scope: _Scope, node_id: str) -> None:
        """What's wrong with a node's place in the zones, said once."""
        for message in self.members(scope.group_id).errors.get(node_id, ()):
            self.say(message, scope, node_id)

    def check_link(self, scope: _Scope, source: str, node: str, socket: str) -> None:
        """A link out of a zone's body, but into its Output, is invalid
        (docs/graph/zones/how-zones-run.md#whats-in-a-zone)."""
        m = self.members(scope.group_id)
        if not m.inside(m.takes(node), m.gives(source)):
            leaves = msg("a link leaves a zone's body: values leave a zone only through its Output")
            self.say(Message(leaves), scope, node, socket)

    def say(self, message: Message, scope: _Scope, node: str, socket: str | None = None) -> None:
        key = (message, scope.path, node, socket)
        if key not in self._said:
            self._said.add(key)
            self.issue(message, scope, node, socket)
