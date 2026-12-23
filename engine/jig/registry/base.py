"""The registry's tables, and what the compiler asks of them: a socket's type and default, and
an item list's fields and types."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from ..node import MISSING, Input, Items, NodeSpec, Output, TypeFrom
from ..types import BUILTIN_TYPES, SocketType, coerce, resolve

# An Add menu entry: a node type id, a submenu (label, entries), or None, a line before what
# follows (``jig.nodes.menu``).
type MenuEntry = str | tuple[str, list[MenuEntry]] | None


@dataclass(frozen=True)
class Place:
    """How the Add menu and drops place something that isn't a node type (``jig.nodes.menu``)."""

    # The menu, by path of labels, that lists one in no catalogue besides Unassigned.
    menu: tuple[str, ...] = ()
    # The node it's placed as, with no node a group; and the input each of its parts goes in.
    node: str | None = None
    inputs: dict[str, str] = field(default_factory=dict[str, str])


def gathered_type(item_type: str) -> str:
    """The type of a gathered result: pictures stay `image`, a socket holding a list as VAE
    Decode's Images does, so Save Image takes them; any other result is a JSON list."""
    return "image" if item_type == "image" else "json"


class RegistryError(Exception):
    pass


class RegistryBase:
    def __init__(self) -> None:
        self.types: dict[str, SocketType] = {t.id: t for t in BUILTIN_TYPES}
        self.nodes: dict[str, NodeSpec] = {}
        # The Add menu's layout (``jig.nodes.menu``); nodes it doesn't place go by category.
        self.menu: list[MenuEntry] = []
        # What isn't a node type, by kind: agents, files, folders, and the kinds of group asset.
        self.places: dict[str, Place] = {}
        # The files folder's path, filled into descriptions where they say `{files}`
        # (docs/graph/nodes/input-widgets.md#paths); empty, they say "the files folder" alone. The
        # editor is sent it beside the descriptions, which it fills once they're translated.
        self.files = ""

    # ── Resolution (used by the compiler) ────────────────────────────────────

    def socket_type(self, spec: NodeSpec, sock: Input | Output, properties: dict[str, str]) -> str:
        """A socket's type id for a node with the given property values."""
        if isinstance(sock.type, TypeFrom):
            return self._type_from(spec, sock.type.property, properties)
        return resolve(sock.type, self.types).id

    def _type_from(self, spec: NodeSpec, prop_id: str, properties: dict[str, str]) -> str:
        prop = next(p for p in spec.properties if p.id == prop_id)
        value = properties.get(prop.id, prop.default)
        return value if value in self.types else prop.default

    def input_default(self, spec: NodeSpec, inp: Input, properties: dict[str, str]) -> Any:
        """The value an unlinked input with no stored widget value takes."""
        if inp.default is not MISSING:
            if isinstance(inp.type, TypeFrom):
                return coerce(inp.default, self.socket_type(spec, inp, properties))
            return inp.default
        if inp.options:
            return inp.options[0]["value"]
        return self.types[self.socket_type(spec, inp, properties)].default

    def has_widget(self, type_id: str) -> bool:
        t = self.types.get(type_id)
        return bool(t and t.widget)

    # ── Item lists ───────────────────────────────────────────────────────────

    def field(self, items: Items, item_id: str) -> Input | None:
        """The field an item of a field list is (docs/graph/nodes/item-lists.md#field-lists)."""
        return next((f for f in items.fields if f.id == item_id), None)

    def menu_list(self, spec: NodeSpec, input_id: str) -> Items | None:
        """The item list whose names are this enum input's options, if one is
        (docs/graph/nodes/item-lists.md#items-as-a-menu)."""
        return next((lst for lst in spec.items if lst.menu == input_id), None)

    def outputs_of(
        self, spec: NodeSpec, items: Mapping[str, Sequence[Any]], properties: dict[str, str]
    ) -> list[tuple[str, str, str]]:
        """A node's output sockets as (id, name, type id): its declared outputs, then its output
        lists' items (docs/graph/nodes/item-lists.md#output-items) and a zone's items. A zone
        Input's `items` are its Output's."""
        out = [(o.id, o.name, self.socket_type(spec, o, properties)) for o in spec.outputs]
        for lst in spec.items:
            if lst.output or lst.carries:
                out += [
                    (it.id, it.name, self.item_type(spec, lst, it.type, properties))
                    for it in items.get(lst.id, [])
                ]
            elif lst.gathers:  # each pass's values, as a list (docs/graph/zones/kinds.md#for-each)
                out += [(it.id, it.name, gathered_type(it.type)) for it in items.get(lst.id, [])]
        return out

    def item_types(self, items: Items) -> list[str]:
        return [resolve(t, self.types).id for t in items.types]

    def item_type(
        self, spec: NodeSpec, items: Items, stored: str, properties: dict[str, str]
    ) -> str:
        """An item's type id: its own, or the property's for a list typed by one."""
        if items.type_from is None:
            return stored
        return self._type_from(spec, items.type_from, properties)
