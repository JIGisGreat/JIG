"""A node's field declarations: its inputs, outputs, properties and item lists, which `node.py`
re-exports (docs/graph/nodes/README.md). Every value a node takes is an ``Input`` and can be linked;
``Property`` only changes the socket layout
(docs/graph/nodes/writing-nodes.md#structural-properties)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any, Literal

from .types import CurveKind, ModelKind, SocketType

MISSING: Any = object()


def _label(attr: str) -> str:
    return attr.replace("_", " ").strip().title()


# An option: its value, or its value and label, or those and the label's context of its own.
type Option = str | tuple[str, str] | tuple[str, str, str]


def _options(options: Iterable[Option] | None) -> list[dict[str, str]] | None:
    """Options as descriptors give them. A third string is the label's context, where the same
    English means another thing elsewhere in the nodes (docs/architecture/i18n/keys.md#keys)."""
    if options is None:
        return None
    out = []
    for opt in options:
        if isinstance(opt, str):
            out.append({"value": opt, "label": _label(opt)})
        elif len(opt) == 3:
            out.append({"value": opt[0], "label": opt[1], "context": opt[2]})
        else:
            out.append({"value": opt[0], "label": opt[1]})
    return out


def _names(names: tuple[str, Mapping[str, str]] | None) -> tuple[str, dict[str, str]] | None:
    return None if names is None else (names[0], dict(names[1]))


def _usage(usage: tuple[str, str | Iterable[str]] | None) -> tuple[str, list[str]] | None:
    if usage is None:
        return None
    menu, values = usage
    return (menu, [values] if isinstance(values, str) else list(values))


@dataclass(frozen=True)
class TypeFrom:
    """Socket type taken from the current value of a ``Property`` on the same node."""

    property: str


class _Declared:
    """Shared bits of Input, Output and Property: id, display name, description, and the name's
    context for translation, given only where the same English means another thing elsewhere in
    the nodes ("Key", a music key, beside an API key's; docs/architecture/i18n/keys.md#keys)."""

    attr: str = ""

    def __init__(
        self,
        id: str | None,
        name: str | None,
        description: str | None,
        context: str | None = None,
    ):
        self._id = id
        self._name = name
        self.description = description
        self.context = context

    @property
    def id(self) -> str:
        return self._id or self.attr

    @property
    def name(self) -> str:
        return self._name or _label(self.id)

    def __set_name__(self, owner: type, attr: str) -> None:
        self.attr = attr


class Input(_Declared):
    def __init__(
        self,
        type: SocketType | type | str | TypeFrom,
        *,
        default: Any = MISSING,
        id: str | None = None,
        name: str | None = None,
        description: str | None = None,
        min: float | None = None,
        max: float | None = None,
        soft_min: float | None = None,
        soft_max: float | None = None,
        step: float | None = None,
        multiline: bool = False,
        options: Iterable[Option] | None = None,
        hide_value: bool = False,
        placeholder: str | None = None,
        suggest: str | None = None,
        suggest_by: str | None = None,
        uses_default: str | None = None,
        secret: bool = False,
        multi: bool = False,
        subtype: Literal["file_path", "dir_path", "date", "factor", "percentage", "pixel"]
        | ModelKind
        | CurveKind
        | None = None,
        folder: str | None = None,
        picture: Literal["shown", "any"] | None = None,
        usage_by_menu: tuple[str, str | Iterable[str]] | None = None,
        names_by_menu: tuple[str, Mapping[str, str]] | None = None,
        options_by_menu: tuple[str, Mapping[str, Iterable[str]]] | None = None,
        subtype_by_menu: str | None = None,
        connections: Iterable[str] | None = None,
        lazy: bool = False,
        typed_only: Iterable[str] = (),
        approvals_inside: bool = False,
        field: bool = False,
        field_on: str | None = None,
        panel: str | None = None,
        context: str | None = None,
    ):
        super().__init__(id, name, description, context)
        if lazy and multi:
            raise ValueError("a multi-input socket can't be lazy")
        self.type = type
        # Takes a field as well as one value, as Blender's field inputs: a calculation the node
        # works out for each element, or gives on (docs/graph/fields.md#where-a-field-goes).
        self.field = field or field_on is not None
        # A field worked out on the geometry another input names, not where the node's outputs
        # are read, as Blender's `field_on`: Sample Index's Value. It never makes a `dependent`
        # output a field (docs/graph/fields.md#sampling).
        self.field_on = field_on
        # What feeds it runs only if the node's `needs()` asks for it; otherwise `run` gets None
        # (docs/graph/execution/running.md#lazy-inputs).
        self.lazy = lazy
        # Values it takes only when set on the node itself: given through a link, a group's input
        # or a workflow's, they're its default instead. An approval's Never Ask is one, so nothing
        # computed or passed in can stop a tool asking (docs/ai/tools/approving.md).
        self.typed_only = frozenset(typed_only)
        # Content that can hold approval settings (an agent's changes, a skill's tools, a workflow
        # document): passed in, every Never Ask in it is Default, so what a model writes can't
        # let a tool go unasked (`passed.without_nevers`, docs/ai/tools/approving.md).
        self.approvals_inside = approvals_inside
        # A text input that holds a path, as Blender's `FILE_PATH` and `DIR_PATH` string subtypes:
        # its widget has a button that picks one in the file dialog
        # (docs/graph/nodes/input-widgets.md#paths). `date` holds a date or a date and time, with a
        # calendar button (docs/graph/nodes/input-widgets.md#dates). A number that's a `factor`, a
        # `percentage` or a `pixel` count, as Blender's subtypes, is drawn as a slider over its
        # bounds (docs/graph/nodes/input-widgets.md#factors). A model's is the kind it offers, one
        # of `MODEL_KINDS` (docs/ai/models/connections.md#the-model-value). A curve's is the kind
        # whose channels it has, `rgb` (docs/graph/nodes/input-widgets.md#curves).
        # `folder` names the `dir_path` input a picked file's folder goes into (Load File's Folder),
        # this one getting its name.
        self.subtype = subtype
        self.folder = folder
        # A `file_path` that takes a picture: its dialog offers the image resources too and may
        # give `image:<id>`, and lists the pictures a place `shown`s or `any` JIG reads
        # (docs/graph/nodes/input-widgets.md#paths).
        self.picture = picture
        # Used only for some values of an enum input or a property of the node, as Blender's
        # `usage_by_menu`: `("if_exists", "number")` or `("if_exists", ["append", "prepend"])`.
        # The editor hides it for the others while the menu isn't linked
        # (docs/graph/nodes/menus-and-panels.md#inputs-a-menu-uses).
        self.usage_by_menu = _usage(usage_by_menu)
        # Named for some values of an enum input or a property of the node, as Blender renames
        # Separate Colour's sockets by its Mode: `("mode", {"hsv": "Hue"})`, its own name for the
        # rest. Its id stays, so its links do
        # (docs/graph/nodes/menus-and-panels.md#names-a-menu-gives).
        self.names_by_menu = _names(names_by_menu)
        # An enum input offering only some of its options for some values of another menu, as
        # Blender's Compare offers only Equal and Not Equal for String:
        # `("data_type", {"string": ["equal", "not_equal"]})`, every option for the values the
        # mapping leaves out. The node takes a value not offered as the first that is
        # (docs/graph/nodes/menus-and-panels.md#options-a-menu-offers).
        self.options_by_menu = (
            None
            if options_by_menu is None
            else (options_by_menu[0], {k: list(v) for k, v in options_by_menu[1].items()})
        )
        # A model input whose kind is an enum input's value (Model Connection's Kind): its picker
        # offers the kind set on the node, and every kind for an empty one
        # (docs/graph/nodes/menus-and-panels.md#a-model-kind-from-a-menu).
        self.subtype_by_menu = subtype_by_menu
        # The kinds of connection that send it (a model call's settings); the editor dims it
        # while the node's model is another's
        # (docs/graph/nodes/menus-and-panels.md#inputs-a-connection-uses).
        self.connections = tuple(connections) if connections is not None else None
        # Takes any number of links, in order; `run` gets a list of their values
        # (docs/graph/nodes/special-sockets.md#multi-input-sockets). It has no widget.
        self.multi = multi
        self.default = default
        self.min, self.max = min, max
        self.soft_min, self.soft_max = soft_min, soft_max
        self.step = step
        self.multiline = multiline
        self.options = _options(options)
        self.hide_value = hide_value
        # Text shown in an empty text field, as a hint (Load File's File: "notes.txt"): never a
        # value, so it can't be appended to or saved.
        self.placeholder = placeholder
        # A suggestion source id (docs/graph/nodes/input-widgets.md#suggested-values): the widget
        # offers values from it.
        self.suggest = suggest
        # Another input of the node whose value the source is given, while it isn't linked: the
        # Profile menu's Model (docs/graph/nodes/input-widgets.md#suggested-values).
        self.suggest_by = suggest_by
        # The image loader's folder whose default an empty value loads (`diffusion_models`), which
        # its widget shows as a model field shows its kind's
        # (docs/ai/models/connections.md#the-model-value).
        self.uses_default = uses_default
        # Never written to the activity log (docs/architecture/logging.md#values).
        self.secret = secret
        # The id of the node's `Panel` it's drawn in, folded with it
        # (docs/graph/nodes/menus-and-panels.md#panels).
        self.panel = panel


class Output(_Declared):
    def __init__(
        self,
        type: SocketType | type | str | TypeFrom,
        *,
        id: str | None = None,
        name: str | None = None,
        description: str | None = None,
        secret: bool = False,
        on_demand: bool = False,
        usage_by_menu: tuple[str, str | Iterable[str]] | None = None,
        names_by_menu: tuple[str, Mapping[str, str]] | None = None,
        field: Literal["source", "dependent"] | None = None,
        context: str | None = None,
    ):
        super().__init__(id, name, description, context)
        self.type = type
        self.secret = secret
        # A field, always (`source`: Position, Index), or when one of the node's field inputs is
        # given one (`dependent`: Math), as Blender's (docs/graph/fields.md#where-a-field-goes).
        self.field = field
        # Given only for some values of an enum input or a property, as an input's: hidden for
        # the others (Separate XYZ's W, for 4D).
        self.usage_by_menu = _usage(usage_by_menu)
        # Named by a menu's value, as an input's `names_by_menu`.
        self.names_by_menu = _names(names_by_menu)
        # Computed only when something uses it (`ctx.output_required`); otherwise `run` may
        # leave it out (docs/graph/nodes/special-sockets.md#on-demand-outputs).
        self.on_demand = on_demand


@dataclass(frozen=True)
class Panel:
    """A fold of a node's inputs, as Blender's panels (Principled BSDF's Coat): its inputs name
    it in `panel`, and `toggle` is the id of one of them drawn in its header, an on or off or a
    weight (docs/graph/nodes/menus-and-panels.md#panels). Given to ``@node`` in ``panels``, in the
    order drawn."""

    id: str
    name: str
    toggle: str | None = None
    description: str | None = None


class Property(_Declared):
    """A non-linkable node setting that changes the node's socket layout. Enum-valued."""

    def __init__(
        self,
        *,
        options: Iterable[Option],
        default: str | None = None,
        id: str | None = None,
        name: str | None = None,
        description: str | None = None,
        context: str | None = None,
    ):
        super().__init__(id, name, description, context)
        self.options = _options(options) or []
        if not self.options:
            raise ValueError("Property needs at least one option")
        self.default = default if default is not None else self.options[0]["value"]


class Items(_Declared):
    """A list of input sockets the user edits, as in Blender's Format String
    (docs/graph/nodes/item-lists.md), or with ``output`` of output sockets, as Blender's Separate
    Bundle (docs/graph/nodes/item-lists.md#output-items).

    ``run`` receives the list as a dict of item name -> value, in item order. With ``fields``, the
    items are picked from those inputs (docs/graph/nodes/item-lists.md#field-lists), and ``run``
    receives the picked ones as a dict of field id -> value. With ``types=TypeFrom(...)`` every item
    has the property's type, and with ``numbered`` the items are named by their place, 0, 1, 2…, as
    Blender's Index Switch's (docs/graph/nodes/item-lists.md#numbered-items). With ``menu``, the
    items are the options of that enum input, as Blender's Menu Switch's, and ``run`` gets the
    chosen item's name (docs/graph/nodes/item-lists.md#items-as-a-menu). An output list's ``run``
    gets ``{name: type id}``, in item order, and returns ``{list id: {name: value}}``."""

    def __init__(
        self,
        *,
        types: Iterable[SocketType | type | str] | TypeFrom = (),
        fields: Iterable[Input] = (),
        numbered: bool = False,
        menu: str | None = None,
        start: int | Iterable[str] = 0,
        default_type: SocketType | type | str | None = None,
        item_name: str | None = None,
        id: str | None = None,
        name: str | None = None,
        description: str | None = None,
        secret: bool = False,
        follows: str | None = None,
        reads: Literal["placeholders", "prompt"] = "placeholders",
        hint: str | None = None,
        output: bool = False,
        lazy: bool = False,
        carries: bool = False,
        gathers: bool = False,
        paired: bool = False,
        panel: str | None = None,
    ):
        super().__init__(id, name, description)
        # The id of the node's `Panel` its items and its empty socket are drawn in, folded with
        # it (docs/graph/nodes/menus-and-panels.md#panels). An input list's only.
        self.panel = panel
        # A zone's items (docs/graph/zones/README.md): each is an input and an output of the same
        # id, carrying its type (`carries`, Repeat's state items), or giving a JSON list of each
        # pass's values (`gathers`, For Each's results). With `paired` they're kept on the
        # zone's Output, which a zone Input shows.
        self.carries = carries
        self.gathers = gathers
        self.paired = paired
        # The items are output sockets, after the node's declared outputs.
        self.output = output
        # Each item is a lazy input, pulled by `needs()` as `(list id, item name)`
        # (docs/graph/execution/running.md#lazy-inputs).
        self.lazy = lazy
        # Dimmed beside the list's empty socket, saying what linking there adds ("Link to add a
        # secret header").
        self.hint = hint
        # The items' values never reach the activity log (docs/architecture/logging.md#values).
        self.secret = secret
        # The id of a text input the items follow, one each, as the editor keeps them while that
        # input isn't linked: its `{placeholder}`s (`reads="placeholders"`, Format String's
        # Format), or the variables of the prompt whose key it holds (`reads="prompt"`, Fill
        # Prompt's Prompt).
        self.follows = follows
        self.reads = reads
        # The inputs the items are picked from, each with its own id and widget: an item is one
        # of them, its socket the field's id (Update Task's Fields).
        self.fields = list(fields)
        # Items named by their place, which the editor keeps as they're added, moved and removed;
        # a new node has `start` of them, or items with those names.
        self.numbered = numbered
        self.start: int | list[str] = start if isinstance(start, int) else list(start)
        # The id of an enum input whose options are the items' names, in order.
        self.menu = menu
        # The property every item takes its type from; the registry gives `types` its options
        # and `default_type` its default.
        self.type_from = types.property if isinstance(types, TypeFrom) else None
        own = [f.type for f in self.fields if not isinstance(f.type, TypeFrom)]
        self.types: list[SocketType | type | str] = (
            [] if isinstance(types, TypeFrom) else list(types) or list(dict.fromkeys(own))
        )
        if not self.types and self.type_from is None:
            raise ValueError("Items needs at least one allowed type")
        self.default_type = default_type if default_type is not None else (self.types or [""])[0]
        self.item_name = item_name or ("Field" if self.fields else "Item")
