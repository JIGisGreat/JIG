"""Node descriptors, the registry as GET /api/nodes serves it to the editor."""

from __future__ import annotations

import inspect
from typing import Any

from ..node import MISSING, Input, Items, NodeSpec, Output, Panel, Property, TypeFrom
from ..types import CONVERSIONS, resolve
from .base import MenuEntry, RegistryBase

# The Add menu's last domain, of the nodes it places nowhere, shown only then
# (docs/editors/node-editor/editing.md#placing-nodes).
OTHER = "Other"


class Descriptors(RegistryBase):
    def text(self, doc: str | None) -> str:
        """A docstring or description as plain text, as tooltips and models are given it: `{files}`
        is the files folder, with its path when the engine has given it one."""
        folder = f"the files folder ({self.files})" if self.files else "the files folder"
        return inspect.cleandoc(doc).replace("{files}", folder) if doc else ""

    def shown(self, doc: str | None) -> str:
        """A docstring or description as the editor is sent it: plain text keeping its
        `{files}`, which the editor fills in once it's translated
        (docs/architecture/i18n/README.md)."""
        return inspect.cleandoc(doc) if doc else ""

    def descriptor(self) -> dict[str, Any]:
        """The registry as served by GET /api/nodes."""
        return {
            "types": [t.descriptor() for t in self.types.values()],
            "conversions": [list(pair) for pair in CONVERSIONS],
            "nodes": [self._node_descriptor(s) for s in self.nodes.values()],
            "menu": self.menu_descriptor(),
            "places": self.places_descriptor(),
            "files": self.files,
        }

    def described(self, spec: NodeSpec) -> dict[str, Any]:
        """A node type's descriptor as a model reads it (Describe Node Type): as /api/nodes
        serves it, its descriptions' `{files}` filled in."""
        d = self._node_descriptor(spec)
        parts = [d, *d["properties"], *d["inputs"], *d["outputs"]]
        for items in d["items"]:
            parts += [items, *items.get("fields", [])]
        for part in parts:
            if part.get("description"):
                part["description"] = self.text(part["description"])
        return d

    def fields_descriptor(self, items: Items) -> list[dict[str, Any]]:
        """A field list's fields as /api/nodes serves them, for what offers them beside a node
        (a model profile's options, docs/ai/models/nodes.md#model-profiles)."""
        return [self._input_descriptor(f) for f in items.fields]

    def places_descriptor(self) -> dict[str, Any]:
        """Each kind's place: ``{menu, node, inputs}``. A node that isn't registered, or lacks one
        of the inputs, is left out with them, so nothing is placed as it."""
        out: dict[str, Any] = {}
        for kind, p in self.places.items():
            d: dict[str, Any] = {"menu": list(p.menu)}
            spec = self.nodes.get(p.node) if p.node else None
            ids = {i.id for i in spec.inputs} if spec else set[str]()
            if spec and all(i in ids for i in p.inputs.values()):
                d["node"] = p.node
                d["inputs"] = dict(p.inputs)
            out[kind] = d
        return out

    def menu_descriptor(self) -> list[Any]:
        """The Add menu: each entry a node type id, a submenu ``{label, items}``, or ``None`` for
        a line before what follows. Ids not registered are left out, with any submenu left empty;
        registered nodes it doesn't place follow in an Other domain, a heading per category, so
        every node is listed. A zone is listed by its Input, which the editor places with its
        Output."""
        placed: set[str] = set()

        def build(entries: list[MenuEntry]) -> list[Any]:
            out: list[Any] = []
            for e in entries:
                if e is None:
                    out.append(None)
                elif isinstance(e, str):
                    if e in self.nodes:
                        placed.add(e)
                        out.append(e)
                        if self.nodes[e].zone:  # a zone's Input places its Output with it
                            placed.add(self.nodes[e].pair or "")
                else:
                    items = build(e[1])
                    if any(i is not None for i in items):
                        out.append({"label": e[0], "items": items})
            return out

        menu = build(self.menu)
        rest: dict[str, list[str]] = {}
        for spec in self.nodes.values():
            if spec.id not in placed and not spec.legacy:
                rest.setdefault(spec.category, []).append(spec.id)
        if not rest:
            return menu
        return [
            *menu,
            {"label": OTHER, "items": [{"label": c, "items": i} for c, i in rest.items()]},
        ]

    def _type_fields(self, t: Any) -> dict[str, Any]:
        if isinstance(t, TypeFrom):
            return {"type": None, "type_from": t.property}
        return {"type": resolve(t, self.types).id}

    def _node_descriptor(self, spec: NodeSpec) -> dict[str, Any]:
        return {
            "id": spec.id,
            "label": spec.label,
            **({"label_context": spec.label_context} if spec.label_context else {}),
            "category": spec.category,
            "description": self.shown(spec.description) or None,
            "version": spec.version,
            "kind": spec.kind,
            "properties": [_property_descriptor(p) for p in spec.properties],
            "inputs": [self._input_descriptor(i) for i in spec.inputs],
            "outputs": [self._output_descriptor(o) for o in spec.outputs],
            "items": [self._items_descriptor(i) for i in spec.items],
            **({"side_effects": spec.side_effects} if spec.side_effects else {}),
            **({"icon": spec.icon} if spec.icon else {}),
            **({"slow": True} if spec.slow else {}),
            **({"live": False} if not spec.live else {}),
            **({"search": list(spec.search)} if spec.search else {}),
            **({"pair": spec.pair} if spec.pair else {}),
            **({"zone": spec.zone} if spec.zone else {}),
            **({"keeps": True} if spec.keeps else {}),
            **({"legacy": True} if spec.legacy else {}),
            **({"panels": [_panel_descriptor(p) for p in spec.panels]} if spec.panels else {}),
        }

    def _items_descriptor(self, items: Items) -> dict[str, Any]:
        d: dict[str, Any] = {
            "id": items.id,
            "name": items.name,
            "types": [resolve(t, self.types).id for t in items.types],
            "default_type": resolve(items.default_type, self.types).id,
            "item_name": items.item_name,
        }
        if items.description:
            d["description"] = self.shown(items.description)
        if items.hint:
            d["hint"] = items.hint
        if items.follows:
            d["follows"] = items.follows
            d["reads"] = items.reads
        if items.fields:
            d["fields"] = [self._input_descriptor(f) for f in items.fields]
        if items.type_from:
            d["type_from"] = items.type_from
        if items.numbered:
            d["numbered"] = True
        if items.menu:
            d["menu"] = items.menu
        if items.start:
            d["start"] = items.start
        if items.output:
            d["output"] = True
        if items.lazy:
            d["lazy"] = True
        if items.panel:
            d["panel"] = items.panel
        for flag in ("carries", "gathers", "paired"):
            if getattr(items, flag):
                d[flag] = True
        return d

    def _input_descriptor(self, inp: Input) -> dict[str, Any]:
        d: dict[str, Any] = {
            "id": inp.id,
            "name": inp.name,
            **({"context": inp.context} if inp.context else {}),
            **self._type_fields(inp.type),
        }
        if inp.description:
            d["description"] = self.shown(inp.description)
        default = inp.default
        if default is MISSING:
            if isinstance(inp.type, TypeFrom):
                default = None
            elif inp.options:
                default = inp.options[0]["value"]
            else:
                default = resolve(inp.type, self.types).default
        d["default"] = default
        for key in ("min", "max", "soft_min", "soft_max", "step", "options"):
            if getattr(inp, key) is not None:
                d[key] = getattr(inp, key)
        if inp.multiline:
            d["multiline"] = True
        if inp.hide_value:
            d["hide_value"] = True
        if inp.placeholder:
            d["placeholder"] = inp.placeholder
        if inp.suggest:
            d["suggest"] = inp.suggest
        if inp.suggest_by:
            d["suggest_by"] = inp.suggest_by
        if inp.uses_default:
            d["uses_default"] = inp.uses_default
        if inp.subtype:
            d["subtype"] = inp.subtype
        if inp.folder:
            d["folder"] = inp.folder
        if inp.picture:
            d["picture"] = inp.picture
        if inp.usage_by_menu:
            menu, values = inp.usage_by_menu
            d["usage_by_menu"] = {"menu": menu, "values": values}
        if inp.names_by_menu:
            menu, names = inp.names_by_menu
            d["names_by_menu"] = {"menu": menu, "names": names}
        if inp.options_by_menu:
            menu, offered = inp.options_by_menu
            d["options_by_menu"] = {"menu": menu, "options": offered}
        if inp.subtype_by_menu:
            d["subtype_by_menu"] = inp.subtype_by_menu
        if inp.connections is not None:
            d["connections"] = list(inp.connections)
        if inp.multi:
            d["multi"] = True
            d["default"] = []
        if inp.lazy:
            d["lazy"] = True
        if inp.field:
            d["field"] = True
        if inp.field_on:
            d["field_on"] = inp.field_on
        if inp.panel:
            d["panel"] = inp.panel
        return d

    def _output_descriptor(self, out: Output) -> dict[str, Any]:
        d: dict[str, Any] = {"id": out.id, "name": out.name, **self._type_fields(out.type)}
        if out.context:
            d["context"] = out.context
        if out.description:
            d["description"] = self.shown(out.description)
        if out.on_demand:
            d["on_demand"] = True
        if out.field:
            d["field"] = out.field
        if out.usage_by_menu:
            menu, values = out.usage_by_menu
            d["usage_by_menu"] = {"menu": menu, "values": values}
        if out.names_by_menu:
            menu, names = out.names_by_menu
            d["names_by_menu"] = {"menu": menu, "names": names}
        return d


def _property_descriptor(p: Property) -> dict[str, Any]:
    d: dict[str, Any] = {"id": p.id, "name": p.name, "options": p.options, "default": p.default}
    if p.context:
        d["context"] = p.context
    if p.description:
        d["description"] = p.description
    return d


def _panel_descriptor(p: Panel) -> dict[str, Any]:
    d: dict[str, Any] = {"id": p.id, "name": p.name}
    if p.toggle:
        d["toggle"] = p.toggle
    if p.description:
        d["description"] = p.description
    return d
