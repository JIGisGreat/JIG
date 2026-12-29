"""What a node's call takes, from where the plan says each input comes from: the values linked or
typed, converted to the types of the sockets they pass through, a multi-input's joined into a list,
and menus checked against their options.

`Arguments` is the part of `Executor` (`executor.py`) that reads the run's values and inputs.
"""

from __future__ import annotations

from collections.abc import Set as AbstractSet
from dataclasses import replace
from typing import Any

from . import fields
from .calls import NodeError
from .compiler import FlatNode, Source
from .messages import quoted
from .passed import asking, typed_only
from .conversions import SPREAD_INTO
from .types import coerce, convert, spreads


class Arguments:
    # producer path -> its outputs, of the nodes that have run
    values: dict[str, dict[str, Any]]
    # The workflow's parameters, by the root Group Input's socket ids.
    inputs: dict[str, Any]

    def value(self, src: Source) -> Any:
        if src.kind == "ref":
            v = self.values[src.node][src.output]
        elif src.kind == "root_input":
            v = self.inputs.get(src.socket)
            if v is None:  # not given: the socket's default, as for a group instance's input
                v = src.value
        else:
            v = src.value
        # A field between JIG's sockets is converted as a calculation (docs/graph/fields.md#the-
        # value); a shader value into MaterialX's sockets as `types.py` has it.
        field = fields.is_field(v)
        for a, b in zip(src.chain, src.chain[1:], strict=False):
            calculated = field and a in fields.TYPES and b in fields.TYPES
            v = fields.converted(v, a, b) if calculated else convert(v, a, b)
        if field:
            return v
        if src.chain and src.chain[-1] == "tools" and src.chain[0] != "tools":
            v = asking(v)
        return coerce(v, src.chain[-1]) if src.chain else v

    def joined(self, src: Source) -> list[Any]:
        """A multi-input slot's values: a list straight into a socket of text gives its items
        (`spreads`, docs/graph/nodes/special-sockets.md#multi-input-sockets). A null among
        them, or alone, is empty text in a socket of text."""
        *before, to = src.chain or ("any",)
        spread = bool(before) and spreads(before[-1], to)
        items = self.value(replace(src, chain=tuple(before))) if spread else None
        if not isinstance(items, list):
            v = self.value(src)
            return ["" if v is None and to in SPREAD_INTO else v]
        return ["" if v is None else coerce(convert(v, "json", to), to) for v in items]

    def arguments(self, node: FlatNode, unpulled: AbstractSet[str] = frozenset()) -> dict[str, Any]:
        """What `run` (or `needs`) is called with; a lazy input not pulled is None."""
        skip = {*unpulled, *(k for keys in node.multi.values() for k in keys)}
        values = {k: None if k in skip else self.value(s) for k, s in node.inputs.items()}
        kwargs = {
            **node.properties,
            **{
                i.id: [
                    v
                    for k in node.multi[i.id]
                    for v in ([None] if k in unpulled else self.joined(node.inputs[k]))
                ]
                if i.multi
                else values[i.id]
                for i in node.spec.inputs
            },
            # Item lists arrive as name -> value, in item order (docs/graph/nodes/item-lists.md).
            **{lid: {name: values[sid] for sid, name in its} for lid, its in node.items.items()},
            # Output lists as name -> type id, which `run` returns values for by name
            # (docs/graph/nodes/item-lists.md#output-items).
            **{lid: {name: t for _, name, t in its} for lid, its in node.output_items.items()},
        }
        typed_only(node, kwargs)
        for inp in node.spec.inputs:  # menus fed through links or workflow inputs
            if inp.id in unpulled:  # None until it's pulled, and checked then
                continue
            options = {o["value"] for o in inp.options or []}
            if lst := next((x for x in node.spec.items if x.menu == inp.id), None):
                # A menu of the node's items is saved as an item's id, or given its name by a
                # model or by hand; the run gets the name (docs/graph/nodes/item-lists.md).
                its = node.items.get(lst.id, [])
                names = {**{name: name for _, name in its}, **dict(its)}
                options = set(names)
                if isinstance(v := kwargs.get(inp.id), str) and v in names:
                    kwargs[inp.id] = names[v]
            if options and kwargs.get(inp.id) not in options:
                raise NodeError(
                    node.path,
                    "{name}: {value} is not one of its options",
                    name=inp.name,
                    value=quoted(kwargs.get(inp.id)),
                )
        return kwargs
