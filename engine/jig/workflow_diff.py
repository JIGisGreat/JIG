"""What changed between two saves of a workflow, in words, for the log: "added Math, String and 2
links, changed 3 values, moved 4 nodes" (docs/architecture/logging.md#saves).

Every group is compared, nested ones too, and what's found is added up across them. A group that's
new or gone is named, and the nodes inside it aren't counted. Linked definitions come and go with
their instances, so they aren't named."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable

from .document import Group, InterfaceSocket, Link, NodeInstance, Workflow

# More kinds of node than this are counted rather than named.
NAMED = 3


def join(items: list[str]) -> str:
    """ "a", "a and b", "a, b and c"."""
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} and {items[-1]}"


def _n(n: int, one: str, many: str) -> str:
    return one if n == 1 else f"{n} {many}"


def _names(names: list[str]) -> list[str]:
    """Nodes by name, "2 Math nodes" for repeats, or how many when there are many kinds."""
    kinds = Counter(names)
    if len(kinds) > NAMED:
        return [f"{len(names)} nodes"]
    return [name if n == 1 else f"{n} {name} nodes" for name, n in kinds.items()]


def _sockets(
    old: list[InterfaceSocket], new: list[InterfaceSocket], noun: str
) -> tuple[list[str], list[str], list[str]]:
    """The sockets added, removed and changed, named, or counted when there are more than two."""
    was = {s.id: s for s in old}
    now = {s.id: s for s in new}

    def named(sockets: list[InterfaceSocket]) -> list[str]:
        if len(sockets) > 2:
            return [f"{len(sockets)} {noun}s"]
        return [f"the {noun} “{s.name}”" for s in sockets]

    return (
        named([s for s in new if s.id not in was]),
        named([s for s in old if s.id not in now]),
        named([s for s in new if s.id in was and was[s.id] != s]),
    )


def _ends(links: list[Link]) -> dict[tuple[tuple[str, str], tuple[str, str]], Link]:
    return {(link.from_, link.to): link for link in links}


def _differ(a: dict, b: dict) -> int:
    """How many keys two dicts hold differently."""
    return sum(1 for k in a.keys() | b.keys() if a.get(k) != b.get(k))


def changes(old: Workflow, new: Workflow, label: Callable[[str], str]) -> str:
    """What `new` changed from `old`, in words, or "" when it's the same. `label` names a node
    type ("Math")."""
    if old == new:
        return ""

    def name(n: NodeInstance, wf: Workflow) -> str:
        if n.ui.get("label"):
            return str(n.ui["label"])
        g = wf.groups.get(n.group or "")
        return (g.name if g else "") or label(n.type)

    added: list[str] = []
    removed: list[str] = []
    changed: list[str] = []
    renamed: list[str] = []
    added_nodes: list[str] = []
    removed_nodes: list[str] = []
    links_added = links_removed = values = moved = looks = relabelled = muted = unmuted = 0
    settings = (old.catalogue, old.locked) != (new.catalogue, new.locked)
    annotated = False

    for gid, g in new.groups.items():
        if gid not in old.groups and g.link is None:
            added.append(f"the group “{g.name}”")
    for gid, g in old.groups.items():
        if gid not in new.groups and g.link is None:
            removed.append(f"the group “{g.name}”")

    for gid, g in new.groups.items():
        was: Group | None = old.groups.get(gid)
        if was is None or g.link is not None or was == g:
            continue
        if gid != new.root and was.name != g.name:
            renamed.append(f"the group “{was.name}” to “{g.name}”")
        if (was.asset, was.icon, was.icon_colour, was.usage) != (
            g.asset,
            g.icon,
            g.icon_colour,
            g.usage,
        ):
            settings = True
        annotated = annotated or was.annotations != g.annotations
        for noun, before, after in (
            ("input", was.interface.inputs, g.interface.inputs),
            ("output", was.interface.outputs, g.interface.outputs),
        ):
            a, r, c = _sockets(before, after, noun)
            added += a
            removed += r
            changed += c

        then = {n.id: n for n in was.nodes}
        now = {n.id: n for n in g.nodes}
        for n in g.nodes:
            o = then.get(n.id)
            if o is None or o.type != n.type:
                added_nodes.append(name(n, new))
                continue
            if o == n:
                continue
            values += _differ(o.values, n.values) + _differ(o.properties, n.properties)
            values += _differ(o.items, n.items) + (o.group != n.group)
            moved += (o.position, o.parent) != (n.position, n.parent)
            relabelled += o.ui.get("label") != n.ui.get("label")
            looks += _differ({**o.ui, "label": None}, {**n.ui, "label": None}) > 0
            if o.mute != n.mute:
                muted += n.mute
                unmuted += o.mute
        removed_nodes += [
            name(o, old) for o in was.nodes if o.id not in now or now[o.id].type != o.type
        ]

        before, after = _ends(was.links), _ends(g.links)
        links_added += len(after.keys() - before.keys())
        links_removed += len(before.keys() - after.keys())
        values += sum(1 for k in before.keys() & after.keys() if before[k].order != after[k].order)

    if added_nodes:
        added = _names(added_nodes) + added
    if removed_nodes:
        removed = _names(removed_nodes) + removed
    if links_added:
        added.append(_n(links_added, "a link", "links"))
    if links_removed:
        removed.append(_n(links_removed, "a link", "links"))
    if values:
        changed.insert(0, _n(values, "a value", "values"))
    if looks:
        changed.append(f"how {_n(looks, 'a node looks', 'nodes look')}")
    if annotated:
        changed.append("its annotations")
    if settings:
        changed.append("its settings")
    if relabelled:
        renamed.append(_n(relabelled, "a node", "nodes"))

    clauses = [
        ("renamed it from", [f"“{old.name}”"] if old.name != new.name else []),
        ("added", added),
        ("removed", removed),
        ("changed", changed),
        ("renamed", renamed),
        ("moved", [_n(moved, "a node", "nodes")] if moved else []),
        ("muted", [_n(muted, "a node", "nodes")] if muted else []),
        ("unmuted", [_n(unmuted, "a node", "nodes")] if unmuted else []),
    ]
    words = [f"{verb} {join(items)}" for verb, items in clauses if items]
    return ", ".join(words) or "changed its settings"
