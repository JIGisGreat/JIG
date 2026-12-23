"""What compiling gives: the plan, its flattened nodes, their inputs' sources and the issues found
(docs/graph/execution/running.md#pipeline), and the scopes the walk goes through."""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from typing import Any, Literal

from ..document import Group, NodeInstance
from ..messages import Message
from ..node import NodeSpec

Severity = Literal["error", "warning"]


@dataclass(frozen=True)
class Issue:
    """What's wrong, as a message the editor translates
    (docs/architecture/i18n/engine.md#the-engines-messages): its English is ``message``, sent with
    ``said`` beside it."""

    said: Message
    severity: Severity = "error"
    group: str | None = None
    node: str | None = None  # node id within `group`
    path: str | None = None  # flattened path, when the issue is in the required set
    socket: str | None = None

    @property
    def message(self) -> str:
        return str(self.said)

    def to_dict(self) -> dict[str, Any]:
        where = {k: v for k, v in self.__dict__.items() if v is not None and k != "said"}
        return {"message": self.message, "said": self.said.said(), **where}


def errors_in(issues: Iterable[Issue | Mapping[str, Any]]) -> Message | str:
    """The errors among `issues`, as one message, "a; b", whether kept as issues or as the API
    sends them."""
    said = [
        i.said if isinstance(i, Issue) else Message.taken(i["message"], i.get("said"))
        for i in issues
        if (i.severity if isinstance(i, Issue) else i.get("severity")) == "error"
    ]
    if not said:
        return ""
    out = said[-1]
    for one in reversed(said[:-1]):
        out = Message("{error}; {more}", error=one, more=out)
    return out


@dataclass(frozen=True)
class Source:
    """Where an input's value comes from, and the types it passes through on the way.

    ``chain`` runs from the source's type to the consuming socket's type, including every
    interface socket crossed in between, so conversions happen at each boundary as they
    would in Blender."""

    kind: str  # "ref" (a node output) | "const" | "root_input"
    chain: tuple[str, ...]
    node: str = ""  # ref: flattened path of the producing node
    output: str = ""  # ref: output socket id
    socket: str = ""  # root_input: root interface input id
    value: Any = None  # const value; root_input default
    own: bool = False  # const: the value set on the consuming node itself, not passed to it


@dataclass
class FlatNode:
    path: str
    spec: NodeSpec
    properties: dict[str, str]
    inputs: dict[str, Source]  # socket id -> source, item sockets included
    outputs: dict[str, str]  # output id -> type id
    # Item lists (docs/graph/nodes/item-lists.md): list id -> [(socket id, item name)], in item
    # order.
    items: dict[str, list[tuple[str, str]]] = field(default_factory=dict)
    # Output item lists (docs/graph/nodes/item-lists.md#output-items): list id -> [(socket id, item
    # name, type id)], in item order.
    output_items: dict[str, list[tuple[str, str, str]]] = field(default_factory=dict)
    # What the editor calls the node: its label, else its type's name.
    label: str = ""
    # Multi-input sockets (docs/graph/nodes/special-sockets.md#multi-input-sockets): input id -> the
    # keys in `inputs` of its links' sources, in order.
    multi: dict[str, list[str]] = field(default_factory=dict)
    # A zone, whose step this is, at its Output's path: `inputs` are its Input's, then what its
    # body takes from outside it (`outside`).
    zone: Zone | None = None


@dataclass
class Zone:
    """A loop's body, run once per pass (docs/graph/zones/how-zones-run.md#running-a-zone).

    `body` is a plan of its own: its `outputs` are what the zone's Output takes in a pass, by
    socket id, and its nodes' sources name the zone's Input, whose outputs each pass gives, and
    nodes outside the body, whose values are the same in every pass."""

    input: str  # the zone Input's path
    body: Plan
    # The pass whose events and records are sent, as its nodes' (docs/graph/zones/README.md#
    # inspecting-a-pass): the Output's Inspection Index.
    inspect: int = 0
    # The run is up to a node in its body, or in a zone inside it (Run to Here): its passes
    # stop at the inspected one.
    upto: bool = False


def outside(node: str, output: str) -> str:
    """The key in a zone step's `inputs` of a value its body takes from outside it."""
    return f"@{node}:{output}"


@dataclass(frozen=True)
class _In:
    """An input socket of a node instance: declared, or from one of its item lists."""

    id: str
    name: str
    type: str
    default: Any
    options: list[dict[str, str]] | None = None
    multi: bool = False
    # A menu of the node's items, which takes an item's name as well as its id.
    menu: bool = False
    # Its node declares a default, None too, so it needn't be linked even with no widget
    # (Update Layout's Page, null for a layout that flows).
    declared: bool = False


def slot(socket: str, k: int) -> str:
    """The key of link `k` into a multi-input socket, as `incoming` and `FlatNode.inputs` hold
    it."""
    return f"{socket}#{k}"


def socket_of(key: str) -> str:
    """The socket a key names: the socket itself, or the multi-input socket of a slot."""
    return key.split("#", 1)[0]


@dataclass
class Probe:
    """One output of a node whose outputs a run sends (Run to Here's, or one watched), and
    where its value comes from."""

    id: str
    name: str
    source: Source
    # The output's socket type, so Info shows a value as its type does (a chart, a picture).
    type: str = "any"


@dataclass
class Plan:
    nodes: dict[str, FlatNode] = field(default_factory=dict)
    order: list[str] = field(default_factory=list)  # topological
    outputs: dict[str, Source] = field(default_factory=dict)  # root interface output id -> source
    previews: dict[str, Source | None] = field(default_factory=dict)  # preview path -> source
    # The reroutes the walk passed through, by path, and the outputs of group instances and
    # muted nodes, as `path:output`, with the node whose value they pass on.
    passed: dict[str, str] = field(default_factory=dict)
    issues: list[Issue] = field(default_factory=list)
    # A viewer run (docs/graph/execution/running.md#previews-are-observers) evaluates up to this
    # node instead of the Group Output: a Preview, or any node (Run to Here), whose outputs are then
    # `probes`.
    viewer: str | None = None
    probes: list[Probe] = field(default_factory=list)
    # What that node is called, for messages (a group instance has no plan node of its own).
    viewer_label: str | None = None
    # The workflow has no Output node at all, so a run gives nothing (said so in Info).
    no_output: bool = False
    # A Preview or Viewer's source: its producing node's output gives the type Info shows the
    # value by.
    viewer_source: Source | None = None
    # Nodes still showing what Run to Here gave them, by engine path: their outputs are sent
    # too, where the run reaches them (docs/graph/execution/running.md#run-to-here).
    watched: dict[str, list[Probe]] = field(default_factory=dict)
    # Where the walk back started: the nodes the Group Output, or the viewer, takes from. A run
    # starts from them and pulls the rest (docs/graph/execution/running.md#lazy-inputs).
    roots: list[str] = field(default_factory=list)
    # Each group instance entered, by path, with the group it's an instance of: a chat's turn
    # hides what JIG's own naming call does (docs/ai/agents/chats.md).
    instances: dict[str, str] = field(default_factory=dict)
    # A group run on its own rather than as its workflow's root (an asset `lib:<wf>:<group>`):
    # `<group>>`, before its State zones' paths, so they keep states of their own, apart from
    # the root's zones' and each instance's (docs/graph/zones/kinds.md#the-state-kept).
    zones: str = ""

    @property
    def ok(self) -> bool:
        return not any(i.severity == "error" for i in self.issues)

    @property
    def slow(self) -> bool:
        """Whether a node it runs is marked slow (a model call): the run is never light
        (docs/graph/execution/run-queue.md#run-priority). The plan is flat, so groups and linked
        workflows are included."""
        return any(n.spec.slow for n in self.every_node())

    @property
    def side_effects(self) -> bool:
        """Whether a node it runs changes something outside the run (writes a file): the run is
        never light, so side effects never overlap
        (docs/graph/execution/run-queue.md#run-priority)."""
        return any(n.spec.side_effects for n in self.every_node())

    def every_node(self) -> Iterator[FlatNode]:
        """Its nodes and its zones' bodies' (docs/graph/zones/how-zones-run.md#running-a-zone)."""
        stack: list[Plan] = [self]
        while stack:
            plan = stack.pop()
            for n in plan.nodes.values():
                yield n
                if n.zone is not None:
                    stack.append(n.zone.body)


def fixed_sockets(spec: NodeSpec | None) -> bool:
    """Whether a Group Input or Group Output kind of node declares its own sockets: Agent Input
    and Agent Output, which stand for a behaviour's fixed interface
    (docs/ai/agents/behaviours.md) rather than the whole of it."""
    if spec is None:
        return False
    return (spec.kind == "group_input" and bool(spec.outputs)) or (
        spec.kind == "group_output" and bool(spec.inputs)
    )


# ── Scopes ───────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class _Scope:
    """One group being evaluated: the root, or a group instance (possibly nested)."""

    group_id: str
    path: tuple[str, ...]
    instance: NodeInstance | None  # the instance node, in the parent scope
    parent: _Scope | None

    def flat(self, node_id: str) -> str:
        return "/".join((*self.path, node_id))


@dataclass
class _GroupIndex:
    group: Group
    nodes: dict[str, NodeInstance]
    incoming: dict[tuple[str, str], tuple[str, str]]  # (node, input) -> (node, output)
    output_node: NodeInstance | None
    # A behaviour's Agent Output, which has the fixed output sockets (`agent_ids`); the Group
    # Output beside it has the rest (docs/ai/agents/behaviours.md).
    agent_output: NodeInstance | None = None
    agent_ids: frozenset[str] = frozenset()

    def output_for(self, socket: str) -> NodeInstance | None:
        """The output node that gives interface output `socket`."""
        if self.agent_output is not None and socket in self.agent_ids:
            return self.agent_output
        return self.output_node
