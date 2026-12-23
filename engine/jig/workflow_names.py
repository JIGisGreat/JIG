"""The names a saved workflow holds, cleaned as a save sets them (`names.py`,
docs/graph/model.md#names): its own, its groups', their sockets' and panels', and
its nodes' and frames' labels. One that's what the saved workflow had at the same place stays as
it was, so a name read from an older file isn't changed by saving it again. An item's name is a
key (Make Object's, a table's headers, a menu's options) and is never touched; nor is a linked
group's entry, the name last seen of another workflow's group."""

from __future__ import annotations

from typing import Any

from .document import Group, Workflow
from .names import set_name


def _socket_names(g: Group | None) -> dict[tuple[str, str], str]:
    if g is None:
        return {}
    face = g.interface
    return {
        **{("in", s.id): s.name for s in face.inputs},
        **{("out", s.id): s.name for s in face.outputs},
        **{("panel", p.id): p.name for p in face.panels},
    }


def _labels(g: Group | None) -> dict[str, Any]:
    return {n.id: n.ui.get("label") for n in g.nodes} if g is not None else {}


def _group_named(g: Group, old: Group | None) -> None:
    if g.link is not None:
        return
    g.name = set_name(g.name, old.name if old else None)
    was = _socket_names(old)
    face = g.interface
    for where, things in (("in", face.inputs), ("out", face.outputs), ("panel", face.panels)):
        for s in things:
            s.name = set_name(s.name, was.get((where, s.id)))
    labels = _labels(old)
    for n in g.nodes:
        label = n.ui.get("label")
        if isinstance(label, str):
            n.ui = {**n.ui, "label": set_name(label, labels.get(n.id))}


def workflow_named(wf: Workflow, old: Workflow | None) -> Workflow:
    """`wf` with its names cleaned, those unchanged from `old` (the saved one) kept. A workflow
    left nameless is Untitled."""
    wf = wf.model_copy(deep=True)
    wf.name = set_name(wf.name, old.name if old else None, "Untitled")
    for gid, g in wf.groups.items():
        _group_named(g, old.groups.get(gid) if old else None)
    return wf
