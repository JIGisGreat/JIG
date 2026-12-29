"""Workflow document (docs/graph/model.md#workflow-document). A workflow is a set of group
definitions; `root` is the one opened at the top level. Every group has the same shape as a whole
workflow. A group can be marked as an asset (`asset`), and a workflow can link groups from other
saved workflows: a *link entry* (`link`) stands in for the definition, whose contents come from the
source when the workflow is compiled or shown (docs/graph/groups.md#linked-workflows, `library.py`).
"""

from __future__ import annotations

from functools import cache
from typing import Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_serializer,
    model_validator,
)

from .migrate import migrate

FORMAT = "jig.workflow"
# Raised with each migration step (`migrate.py`): a workflow is always this version once
# migrated, and `Workflow` accepts no other.
Version = Literal[18]
VERSION: Version = 18

# A colour that goes into a style: a theme colour's name or a hex colour (an icon's, an effect's).
THEME_COLOUR = r"^(primary|accent|#[0-9a-fA-F]{6})$"


class _Model(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid")


class InterfaceSocket(_Model):
    id: str
    name: str
    type: str
    default: Any = None
    # Shown as the socket's tooltip; later what a model reads about a tool's parameters.
    description: str = ""
    # The interface's panel it's drawn in on the group's nodes (docs/graph/groups.md#panels).
    # Saved only when set.
    panel: str | None = None
    # An input a model using the workflow as a tool needn't fill, though its default is empty
    # (docs/ai/tools/workflows-as-tools.md); left out, it keeps its default. Saved only when set.
    optional: bool = False


class InterfacePanel(_Model):
    """A fold of a group's sockets, as Blender 4's interface panels (docs/graph/groups.md#panels):
    its sockets name it in `panel`, and `toggle` is a Boolean input of them drawn in its header.
    Layout only: the compiler never reads it."""

    id: str
    name: str
    description: str = ""
    toggle: str | None = None


class Interface(_Model):
    inputs: list[InterfaceSocket] = Field(default_factory=list)
    outputs: list[InterfaceSocket] = Field(default_factory=list)
    # Saved only when there are any.
    panels: list[InterfacePanel] = Field(default_factory=list)


class Item(_Model):
    """One entry of a node's item list (docs/graph/nodes/item-lists.md). Its input socket id is
    `id`."""

    id: str
    name: str
    type: str


class NodeInstance(_Model):
    id: str
    type: str
    position: tuple[float, float] = (0.0, 0.0)
    values: dict[str, Any] = Field(default_factory=dict)
    properties: dict[str, str] = Field(default_factory=dict)
    ui: dict[str, Any] = Field(default_factory=dict)
    # Item lists, by list id (docs/graph/nodes/item-lists.md).
    items: dict[str, list[Item]] = Field(default_factory=dict)
    # Muted nodes pass their inputs through instead of running (docs/graph/model.md#node-display).
    mute: bool = False
    # The frame this node sits in, if any. Layout only.
    parent: str | None = None
    # Group instances only: the referenced definition, a local group id or a link key
    # (`lib:<workflow>:<group>`, docs/graph/groups.md#linked-workflows). Opaque to everything but
    # `library.py`.
    group: str | None = None
    # A zone's Input only: the id of its Output, as Blender pairs them (docs/graph/zones/README.md).
    pair: str | None = None


class Link(_Model):
    id: str
    from_: tuple[str, str] = Field(alias="from")  # (node id, output socket id)
    to: tuple[str, str]  # (node id, input socket id)
    # Place among the links into a multi-input socket, from 0
    # (docs/graph/nodes/special-sockets.md#multi-input-sockets). Saved only on those links.
    order: int | None = None


class Asset(_Model):
    """What marks a group as an asset (Blender's Mark as Asset), and its metadata. The
    asset's name is the group's (the workflow's, for the root)."""

    # Catalogue id (`catalogues.json`); unknown or None means Unassigned.
    catalogue: str | None = None
    description: str = ""
    author: str = ""
    licence: str = ""
    copyright: str = ""
    tags: list[str] = Field(default_factory=list)
    # Its preview picture's file name in `data/previews/` (docs/library/assets.md#previews);
    # empty shows its kind's icon.
    preview: str = ""


class LinkRef(_Model):
    """Where a linked definition comes from: a group of another saved workflow, or a prompt
    asset (`prompt`, docs/ai/prompts.md)."""

    workflow: str = ""
    group: str = ""
    prompt: str | None = None
    # The asset library it's in (docs/library/assets.md#asset-libraries); "" for this install.
    library: str = ""

    @model_serializer(mode="wrap")
    def _set_fields(self, handler: Any) -> dict[str, Any]:
        # Only what names the source: a workflow's group, or a prompt.
        return {k: v for k, v in handler(self).items() if v}


# A behaviour's fixed interface (docs/ai/agents/behaviours.md): the sockets of Agent Input and
# Agent Output, by id, name, type and description. A group with usage "behaviour" always has them,
# first and in this order; the Chat editor relies on them, so they can't be renamed, retyped or
# removed. Anything else a particular behaviour takes or gives is an ordinary Group Input or Group
# Output socket.
AGENT_INPUTS: tuple[tuple[str, str, str, str], ...] = (
    ("agent_message", "Message", "string", "What the user said this turn"),
    ("agent_images", "Images", "image", "The pictures the user sent with the message"),
    ("agent_history", "History", "messages", "The conversation before this turn"),
    ("agent_chat", "Chat", "string", "The chat's id, for tools that act on it"),
    ("agent_temporary", "Temporary", "bool", "The chat won't be kept: don't remember it"),
    ("agent_model", "Model", "model", "The model the agent uses; empty for the default"),
    (
        "agent_profile",
        "Profile",
        "string",
        "The model profile its options come from; empty for none",
    ),
    ("agent_system", "System Prompt", "string", "The agent's instructions"),
    ("agent_tools", "Tools", "tools", "What the agent can use"),
    ("agent_skills", "Skills", "skills", "Instructions the agent can load when it needs them"),
    ("agent_max_steps", "Max Steps", "int", "Rounds of tool calls before it must answer"),
    ("agent_thinking", "Thinking", "bool", "Let the model reason before answering"),
    ("agent_temperature", "Temperature", "float", "Higher is more varied, lower more predictable"),
    ("agent_context", "Context Length", "int", "Tokens the model reads at once; 0 for what fits"),
)
# The Agent node's input or option each fixed setting feeds, whose default it starts with.
AGENT_SETTINGS: dict[str, str] = {
    "agent_profile": "profile",
    "agent_max_steps": "max_steps",
    "agent_thinking": "thinking",
    "agent_temperature": "temperature",
    "agent_context": "context_length",
}
# What a fixed socket of a type without a widget holds when nothing's linked to it, so an
# instance of the behaviour runs without it.
AGENT_EMPTY: dict[str, Any] = {"agent_images": []}
AGENT_OUTPUTS: tuple[tuple[str, str, str, str], ...] = (
    ("agent_reply", "Reply", "string", "The answer shown in the chat"),
    ("agent_history", "History", "messages", "The conversation after this turn, tool calls too"),
)
AGENT_INPUT_IDS = frozenset(s[0] for s in AGENT_INPUTS)
AGENT_OUTPUT_IDS = frozenset(s[0] for s in AGENT_OUTPUTS)
USAGES = ("workflow", "behaviour")


@cache
def agent_defaults() -> dict[str, Any]:
    """What the fixed settings hold until a behaviour or an agent sets them: the Agent node's
    own defaults, read from its declaration. Imported here, not at the top, because the node
    pack imports this module."""
    from .node import MISSING, spec_of
    from .nodes.ai.agent import Agent

    spec = spec_of(Agent)
    assert spec is not None
    fields = [f for lst in spec.items for f in lst.fields]
    by_id = {i.id: i.default for i in [*spec.inputs, *fields]}
    return {
        sid: by_id[iid]
        for sid, iid in AGENT_SETTINGS.items()
        if by_id.get(iid, MISSING) is not MISSING
    }


def _agent_sockets(
    fixed: tuple[tuple[str, str, str, str], ...], have: list[InterfaceSocket]
) -> list[InterfaceSocket]:
    """The fixed sockets, keeping defaults already set, then the rest."""
    by_id = {s.id: s for s in have}
    out = []
    for sid, name, type_, description in fixed:
        old = by_id.get(sid)
        default = old.default if old is not None and old.type == type_ else None
        if default is None:
            default = agent_defaults().get(sid, AGENT_EMPTY.get(sid))
        out.append(
            InterfaceSocket(id=sid, name=name, type=type_, default=default, description=description)
        )
    ids = {s[0] for s in fixed}
    return out + [s for s in have if s.id not in ids]


class Stroke(_Model):
    """An annotation stroke (docs/editors/annotations.md): its points one after another as
    `[x0, y0, x1, y1, …]` in the group's units. Layout only: the compiler never reads it."""

    id: str
    points: list[float] = Field(default_factory=list)
    # One of the design system's palettes; None is the first, cyan.
    colour: str | None = None
    # Its width in the group's units; None is the editor's default.
    thickness: float | None = Field(default=None, gt=0)


class Group(_Model):
    name: str = ""
    # What the workflow is for, as Blender's node-group usages: "behaviour" makes it a
    # behaviour, with Agent Input and Agent Output beside the Group Input and Group Output
    # (docs/ai/agents/behaviours.md). Saved only when it isn't "workflow".
    usage: Literal["workflow", "behaviour"] = "workflow"
    interface: Interface = Field(default_factory=Interface)
    nodes: list[NodeInstance] = Field(default_factory=list)
    links: list[Link] = Field(default_factory=list)
    asset: Asset | None = None
    # The icon its instances show in their headers (an Iconify name, "lucide:bot"); None is the
    # group icon (docs/graph/groups.md#definitions-and-instances).
    icon: str | None = None
    # Its colour: the theme's primary or accent, or hex; None draws it as the header's text.
    icon_colour: str | None = Field(default=None, pattern=THEME_COLOUR)
    # A link entry: the definition is `link`'s group. Saved with no nodes or links, and the
    # name and interface last seen, so instances keep their sockets if the source goes.
    link: LinkRef | None = None
    # Marks drawn over the nodes with the Annotate tool, layout only as a node's `ui` is
    # (docs/editors/annotations.md#in-the-node-editor). Saved only when there are any.
    annotations: list[Stroke] = Field(default_factory=list)

    @model_validator(mode="after")
    def _agent_interface(self) -> Group:
        # A behaviour's fixed sockets are always there, first, with their own names and types.
        if self.usage == "behaviour":
            self.interface = Interface(
                inputs=_agent_sockets(AGENT_INPUTS, self.interface.inputs),
                outputs=_agent_sockets(AGENT_OUTPUTS, self.interface.outputs),
                panels=self.interface.panels,
            )
        return self


class Workflow(_Model):
    format: Literal["jig.workflow"] = FORMAT
    version: Version = VERSION
    id: str
    name: str = "Untitled"
    root: str
    groups: dict[str, Group]
    # Nothing changes a locked workflow until the user unlocks it in the editor
    # (docs/graph/model.md#locked-workflows). Saved only when true.
    locked: bool = False
    # The catalogue the workflow is filed in while its root isn't an asset; an asset keeps its
    # catalogue in its metadata (docs/library/assets.md#catalogues). Saved only when set.
    catalogue: str | None = None

    @model_validator(mode="before")
    @classmethod
    def _migrate(cls, data: Any) -> Any:
        # Older documents are brought up to date as they're read (`migrate.py`).
        return migrate(data) if isinstance(data, dict) else data

    @model_validator(mode="after")
    def _root_exists(self) -> Workflow:
        if self.root not in self.groups:
            raise ValueError(f"root group {self.root!r} is not in groups")
        return self

    def dump(self) -> dict[str, Any]:
        data = self.model_dump(by_alias=True, mode="json")
        if not data["locked"]:
            del data["locked"]
        if data["catalogue"] is None:
            del data["catalogue"]
        for g in data["groups"].values():
            for k in ("icon", "icon_colour"):
                if g[k] is None:
                    del g[k]
            if g["usage"] == "workflow":
                del g["usage"]
            if not g["annotations"]:
                del g["annotations"]
            _dump_interface(g["interface"])
            for st in g.get("annotations", []):
                for k in ("colour", "thickness"):
                    if st[k] is None:
                        del st[k]
            for lk in g["links"]:
                if lk["order"] is None:
                    del lk["order"]
        return data


def _dump_interface(interface: dict[str, Any]) -> None:
    """An interface's panels, and its sockets' `panel` and `optional`, saved only where set."""
    for sock in [*interface["inputs"], *interface["outputs"]]:
        if sock["panel"] is None:
            del sock["panel"]
        if not sock["optional"]:
            del sock["optional"]
    if not interface["panels"]:
        del interface["panels"]
    for p in interface.get("panels", []):
        if p["toggle"] is None:
            del p["toggle"]
