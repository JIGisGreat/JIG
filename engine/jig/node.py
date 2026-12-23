"""Node authoring API.

A node is a class decorated with ``@node``. Its sockets and properties are class
attributes, in declaration order::

    @node("math.math", label="Math", category="Math")
    class Math(Node):
        operation = Input("enum", options=["add", "subtract"], default="add")
        a = Input(float)
        b = Input(float)
        result = Output(float)

        def run(self, operation, a, b):
            ...

Every value a node takes is an ``Input`` and can be linked (docs/PHILOSOPHY.md#graph-principles,
principle 1). ``Property`` is reserved for settings that change the node's socket layout and cannot
be linked (docs/graph/nodes/writing-nodes.md#structural-properties). ``Items`` declares a
user-edited list of input sockets (docs/graph/nodes/item-lists.md). While ``run`` executes,
``self.ctx`` is the run context (docs/graph/nodes/writing-nodes.md#run-context), which ``Node``
declares. The field declarations are in ``node_fields.py``, re-exported here.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from .node_fields import MISSING, Input, Items, Output, Panel, Property, TypeFrom

if TYPE_CHECKING:
    from .context import NodeContext

__all__ = [
    "MISSING",
    "NODE_KINDS",
    "Input",
    "Items",
    "Node",
    "NodeKind",
    "NodeSpec",
    "Output",
    "Panel",
    "Property",
    "TypeFrom",
    "node",
    "spec_of",
]


NodeKind = str  # see NODE_KINDS
# "reroute" and "frame" are layout nodes: a reroute passes its input through and a frame
# draws a box around other nodes. Neither runs (docs/graph/model.md#special-nodes). A zone's Input
# and Output are a pair with a loop's body between them, which runs as one step
# (docs/graph/zones/README.md).
NODE_KINDS = (
    "node",
    "group_input",
    "group_output",
    "group",
    "preview",
    "reroute",
    "frame",
    "zone_input",
    "zone_output",
)


class Node:
    """What a node class subclasses, as in Blender's ``bpy.types.Node``. It only declares what the
    executor gives each instance, for type checkers: ``@node`` is what makes a class a node."""

    ctx: NodeContext
    # Whether `needs()` is asked again as what it pulled arrives, until it asks for nothing new;
    # otherwise what it didn't ask for the first time is skipped at once
    # (docs/graph/nodes/special-sockets.md#lazy-inputs).
    needs_again: bool = False
    # While `needs()` runs, the lazy inputs pulled so far, as it names them: a value pulled may
    # be None too.
    pulled: frozenset = frozenset()

    @classmethod
    def cached_with(cls, ops: Any, values: dict[str, Any]) -> Any:
        """What else its result depends on that its values only name, added to its cache key:
        Chat's profile's options, so a reply made with a profile changed since isn't reused
        (docs/graph/execution/caching-and-live-runs.md#caching). None for nothing."""
        return None

    @classmethod
    def outside(
        cls, values: dict[str, Any], outputs: dict[str, Any] | None
    ) -> list[dict[str, str]]:
        """What it read from outside JIG, once it has run (`outputs` None when it failed): Read
        Page's `{"kind": "page", "url"}`, Get Message's `{"kind": "mail", "from", "subject"}`
        (docs/architecture/safeguards/untrusted-content.md). An entry with a `check` is worked
        out by the engine, which knows where it came from: `chat` (its reads carried), `table`
        and `query` (a site's submissions), `event`, `contact` and `task` (from a server), and
        `made` (the reads of the chat or run that last wrote the things named by `keys`,
        `automation:<id>` or `task:<id>`). Files given to its path inputs are found without it."""
        return []

    @classmethod
    async def sends(cls, values: dict[str, Any], ops: Any) -> list[dict[str, str]] | None:
        """The places it would send to, worked out before an agent's call of it is asked about
        so the question names them: email addresses and web hosts (`agents.address_place`,
        `host_place`; docs/architecture/safeguards/untrusted-content.md#new-places-ask). None
        or [] when it sends nowhere or can't tell; it asks as it sends."""
        return None


@dataclass
class NodeSpec:
    id: str
    label: str
    category: str
    description: str | None
    version: int
    kind: NodeKind
    cls: type
    properties: list[Property]
    inputs: list[Input]
    outputs: list[Output]
    items: list[Items] = field(default_factory=list)
    # Whether results may be reused when the inputs are the same
    # (docs/graph/execution/caching-and-live-runs.md#caching).
    cache: bool = True
    # What the node changes outside the run, in a few words ("Writes a file"), or None.
    side_effects: str | None = None
    # The icon in the node's header ("lucide:file-text"); None uses its category's.
    icon: str | None = None
    # Usually takes seconds or more (a model call, a download): the run queue treats runs that
    # use it as slow, and never as light (docs/graph/execution/run-queue.md#run-priority).
    slow: bool = False
    # False holds it in live runs though it changes nothing outside the run: it's seen or heard
    # as it runs (a sound, a notification), so not on each edit
    # (docs/graph/execution/caching-and-live-runs.md#live-runs).
    live: bool = True
    # Other words the Add menu's search finds it by ("exists", "delete folder").
    search: tuple[str, ...] = ()
    # A zone node's other node type: an Input's Output, an Output's Input
    # (docs/graph/zones/README.md).
    pair: str | None = None
    # A zone Input's name for the zone, which the Add menu places as a pair ("Repeat Zone").
    zone: str | None = None
    # A zone Output whose state is kept between runs: its sidebar shows and resets each key's.
    keeps: bool = False
    # Its streamed text is a model's answer, a chat's reply when nearest (docs/ai/agents/chats.md).
    replies: bool = False
    # Kept so what was made with it runs, but out of the Add menu, search and agents' list, as
    # Blender keeps its old nodes: what another node now does
    # (docs/graph/nodes/writing-nodes.md#legacy-nodes).
    legacy: bool = False
    # Folds of its inputs, as Blender's panels, in the order drawn
    # (docs/graph/nodes/menus-and-panels.md#panels).
    panels: list[Panel] = field(default_factory=list)
    # Its label's context for translation, where the same English means another thing elsewhere
    # in the nodes: MaterialX's In, Porter-Duff's, beside an input's In
    # (docs/architecture/i18n/keys.md#keys).
    label_context: str | None = None


def node(
    id: str,
    *,
    label: str | None = None,
    category: str = "Misc",
    description: str | None = None,
    version: int = 1,
    kind: NodeKind = "node",
    cache: bool = True,
    side_effects: str | None = None,
    icon: str | None = None,
    slow: bool = False,
    live: bool = True,
    search: tuple[str, ...] = (),
    pair: str | None = None,
    zone: str | None = None,
    keeps: bool = False,
    replies: bool = False,
    legacy: bool = False,
    panels: tuple[Panel, ...] | list[Panel] = (),
    label_context: str | None = None,
):
    """Class decorator that declares a node type. Validation happens at registration.

    Results are cached by input values (docs/graph/execution/caching-and-live-runs.md#caching). Pass
    ``cache=False`` for a node whose result depends on more than its inputs (it reads a file, say).
    A node that changes something outside the run (writes a file, changes the library) says what
    with ``side_effects="Writes a file"``, which also turns caching off
    (docs/graph/nodes/writing-nodes.md#shape). ``icon`` is an Iconify name for the node's header
    ("lucide:file-text"); by default the editor shows its category's. ``slow=True`` marks a node
    that usually takes seconds or more (a model call, a download), for the run queue
    (docs/graph/execution/run-queue.md#run-priority). ``live=False`` holds a node in live runs that
    has no side effects but is seen or heard as it runs (Play Sound, Notify), as a side-effect node
    is (docs/graph/execution/caching-and-live-runs.md#live-runs). ``search`` gives other words the
    Add menu's search finds it by, for what people may look for under another name
    (docs/graph/nodes/writing-nodes.md#shape). A zone node (``kind="zone_input"`` or
    ``"zone_output"``) names its other node's type in ``pair``, and an Input the zone's name in
    ``zone``, which the Add menu lists it as, placing both, and an Output ``keeps=True`` when its
    zone's state is kept between runs, for the sidebar to show
    (docs/graph/zones/inspecting-and-editing.md#in-the-node-editor). ``legacy=True`` keeps a node
    another now does running, out of the Add menu, search and agents' list. ``panels`` fold its
    inputs as Blender's panels do, each input naming its own in ``panel``
    (docs/graph/nodes/menus-and-panels.md#panels). ``label_context`` is its label's context for
    translation, where the same English means another thing elsewhere in the nodes, as a socket's
    ``context`` is (docs/architecture/i18n/keys.md#keys)."""
    if kind not in NODE_KINDS:
        raise ValueError(f"unknown node kind {kind!r}")

    def wrap(cls: type) -> type:
        members = list(vars(cls).values())
        cls.__jig_spec__ = NodeSpec(
            id=id,
            label=label or cls.__name__,
            category=category,
            description=description if description is not None else (cls.__doc__ or None),
            version=version,
            kind=kind,
            cls=cls,
            properties=[m for m in members if isinstance(m, Property)],
            inputs=[m for m in members if isinstance(m, Input)],
            outputs=[m for m in members if isinstance(m, Output)],
            items=[m for m in members if isinstance(m, Items)],
            cache=cache and not side_effects,
            side_effects=side_effects or None,
            icon=icon or None,
            slow=slow,
            live=live,
            search=tuple(search),
            pair=pair,
            zone=zone,
            keeps=keeps,
            replies=replies,
            legacy=legacy,
            panels=list(panels),
            label_context=label_context,
        )
        return cls

    return wrap


def spec_of(cls: type) -> NodeSpec | None:
    return getattr(cls, "__jig_spec__", None)
