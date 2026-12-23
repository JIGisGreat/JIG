"""What a model reads about an asset when it drafts the asset's description
(docs/library/assets.md#drafting-a-description): the asset as text, built from its document. The
operation (`Operations.asset_content`) finds the document, saved or the editor's unsaved draft.

Pure, and kept short: long values are cut, and the whole is cut at `LIMIT` characters, so a big
workflow still fits a small model's window."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any

from .document import Group, InterfaceSocket, Workflow

# The most of the text a model is sent, and of any one value in it.
LIMIT = 12_000
VALUE = 400


def cut(text: str, most: int = VALUE) -> str:
    text = text.strip()
    return text if len(text) <= most else f"{text[: most - 1].rstrip()}…"


def section(title: str, lines: Iterable[str]) -> str:
    """A titled list, or "" when there's nothing in it."""
    found = [line for line in lines if line]
    return f"{title}:\n" + "\n".join(f"- {line}" for line in found) if found else ""


def join(*parts: str) -> str:
    """The parts that aren't empty, a blank line apart, cut at `LIMIT`."""
    return cut("\n\n".join(p for p in parts if p.strip()), LIMIT)


def socket(s: InterfaceSocket) -> str:
    return f"{s.name} ({s.type})" + (f": {s.description}" if s.description else "")


def workflow(wf: Workflow, group_id: str, label: Callable[[str], str]) -> str:
    """A group (the workflow's root, or one in it) as its inputs, outputs, nodes and links, and
    the groups its nodes use by name and description. `label` names a node type ("Chat")."""
    g = wf.groups[group_id]

    def name(n: Any) -> str:
        own = n.ui.get("label")
        used = wf.groups.get(n.group or "")
        kind = (used.name if used else "") or label(n.type)
        return f"{own} ({kind})" if own and own != kind else kind

    names = {n.id: name(n) for n in g.nodes}
    layout = ("core.frame", "core.reroute")

    def node(n: Any) -> str:
        text = [
            f"{k} = {cut(v)!r}" for k, v in n.values.items() if isinstance(v, str) and v.strip()
        ]
        return (
            names[n.id] + (f": {'; '.join(text)}" if text else "") + (" (muted)" if n.mute else "")
        )

    frames = [
        str(n.ui.get("label")) for n in g.nodes if n.type == "core.frame" and n.ui.get("label")
    ]
    used = {n.group for n in g.nodes if n.group} & wf.groups.keys()
    return join(
        section("Inputs", (socket(s) for s in g.interface.inputs)),
        section("Outputs", (socket(s) for s in g.interface.outputs)),
        section("Nodes", (node(n) for n in g.nodes if n.type not in layout)),
        section(
            "Links",
            (
                f"{names.get(lk.from_[0], lk.from_[0])}.{lk.from_[1]} → "
                f"{names.get(lk.to[0], lk.to[0])}.{lk.to[1]}"
                for lk in g.links
            ),
        ),
        section("Groups it uses", (_group(wf.groups[k]) for k in sorted(used))),
        section("Frames", frames),
    )


def _group(g: Group) -> str:
    about = g.asset.description if g.asset else ""
    return g.name + (f": {cut(about)}" if about else "")
