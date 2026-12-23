"""A MaterialX node's panels, from its inputs' `uifolder`s (docs/nodes/materials.md#panels), as
Blender folds Principled BSDF's inputs: each folder a panel, but the first, whose inputs are drawn
outside any as Principled BSDF's Base Colour and Roughness are, and an input with no folder outside
them too. A panel's toggle, drawn in its header, is its first input when that's named after the
panel (`coat`, Standard Surface's) or is its weight (`coat_weight`, OpenPBR's), a Float or a
Boolean: the input that turns the panel's layer on or off, or how much of it there is."""

from __future__ import annotations

import re

from ..node import Input, Panel
from .definitions import NodeDef
from .names import canadian

# The socket types a toggle can be: a weight, or an on or off.
TOGGLES = ("float", "bool")


def panel_id(name: str) -> str:
    """A panel's id: its name in snake case (`thin_film` for Thin Film)."""
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def panels(
    variants: list[NodeDef], inputs: list[Input], ids: dict[tuple[str, str], str]
) -> list[Panel]:
    """The node's panels, in its folders' order, each of its `inputs` in a panel given it in
    `panel`; `ids` are the inputs' socket ids by each port's name and type."""
    folders: dict[str, str] = {}  # socket id -> its folder
    for d in variants:
        for p in d.inputs:
            sid = ids.get((p.name, p.type))
            if sid is not None and (folder := p.get("uifolder")):
                folders.setdefault(sid, folder)
    order = list(dict.fromkeys(folders[i.id] for i in inputs if i.id in folders))
    if len(order) < 2:
        return []
    made: list[Panel] = []
    for folder in order[1:]:
        name = canadian(folder)
        pid = panel_id(name)
        inside = [i for i in inputs if folders.get(i.id) == folder]
        for i in inside:
            i.panel = pid
        first = inside[0]
        named = first.id.lower() in (pid, f"{pid}_weight")
        toggle = first.id if named and first.type in TOGGLES else None
        made.append(Panel(pid, name, toggle=toggle))
    return made
