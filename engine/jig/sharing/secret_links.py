"""Secrets fed by a link (docs/library/sharing/exporting.md#secrets): a secret input's links
followed back past reroutes, constants whose own input is linked, and into and out of groups,
through link keys into the package's other workflows too, to a constant typed on a node (a String, a
Value), an input's default (a workflow's or group's) or the value typed on a group instance's input,
which an export leaves out as it does what's typed on the secret input itself, or a widget data
source's typed binding for a workflow's input. The walk stops at any other node: what a Format
String makes isn't typed as a key. Walked with a stack, as groups nest and link without limit.
`typed` and `labelled` are `secret_inputs.py`'s too."""

from __future__ import annotations

from collections.abc import Callable, Iterator, Sequence
from typing import Any, TypeGuard

from ..library import parse_key
from .references import group_target

# What a node type is to the walk, and its label: "reroute", "group_input", "group_output",
# "group" (an instance), "constant" (a node that outputs the value typed on its input of the same
# id), or None for any other, where the walk stops.
Roles = Callable[[str], tuple[str, str] | None]

# A group: (its graph's number, its key there).
Group = tuple[int, str]
# A place: (graph number, group key, node id, input socket id).
Place = tuple[int, str, str, str]


def typed(v: Any) -> bool:
    """A value someone typed: not empty."""
    return v not in (None, "", [], {})


def _graphs(doc: Any) -> Iterator[dict[str, Any]]:
    """Every graph in a document: a workflow, wherever one is kept, as what holds its groups."""
    stack = [doc]
    while stack:
        v = stack.pop()
        if isinstance(v, list):
            stack += reversed(v)
        elif isinstance(v, dict):
            groups = v.get("groups")
            if isinstance(groups, dict) and all(isinstance(g, dict) for g in groups.values()):
                yield v
            else:
                stack += reversed([x for x in v.values() if isinstance(x, (dict, list))])


def _nodes(group: dict[str, Any]) -> list[dict[str, Any]]:
    nodes = group.get("nodes")
    return [n for n in nodes if isinstance(n, dict)] if isinstance(nodes, list) else []


def _pair(v: Any) -> TypeGuard[list[Any] | tuple[Any, ...]]:
    """A link's end: (node id, socket id)."""
    return isinstance(v, list | tuple) and len(v) == 2


def labelled(n: dict[str, Any], fallback: str) -> str:
    """A node's own label, else `fallback`."""
    ui = n.get("ui")
    return str((ui.get("label") if isinstance(ui, dict) else "") or fallback)


class _Index:
    """Every graph in the documents, indexed for the walk, with each group's instances in any of
    them: by local id in its own graph, by link key from the others."""

    def __init__(self, docs: Sequence[Any], find: Callable[[str], Any], roles: Roles):
        self.roles = roles
        self.graphs: list[tuple[int, dict[str, Any]]] = []  # (document number, workflow)
        number: dict[int, int] = {}
        for d, doc in enumerate(docs):
            for wf in _graphs(doc):
                number[id(wf)] = len(self.graphs)
                self.graphs.append((d, wf))
        self.names = [str(doc.get("name") or "") if isinstance(doc, dict) else "" for doc in docs]
        self.nodes: dict[Group, dict[str, dict[str, Any]]] = {}
        self.into: dict[Place, list[tuple[str, str]]] = {}
        self.instances: dict[Group, list[tuple[Group, dict[str, Any]]]] = {}
        self.targets: dict[int, Group] = {}  # an instance node's group, by the node's id()
        for g, (_, wf) in enumerate(self.graphs):
            for key, group in wf["groups"].items():
                self.nodes[(g, key)] = {str(n.get("id")): n for n in _nodes(group)}
                links = group.get("links")
                for lk in links if isinstance(links, list) else []:
                    src, dst = (
                        (lk.get("from"), lk.get("to")) if isinstance(lk, dict) else (None, None)
                    )
                    if _pair(src) and _pair(dst):
                        place = (g, key, str(dst[0]), str(dst[1]))
                        self.into.setdefault(place, []).append((str(src[0]), str(src[1])))
        for g, (_, wf) in enumerate(self.graphs):
            for key in wf["groups"]:
                for n in self.nodes[(g, key)].values():
                    ref = n.get("group")
                    if not isinstance(ref, str) or self.role(n) != "group":
                        continue
                    found = group_target(wf, ref, find)
                    if found is not None and id(found[0]) in number:
                        target = (number[id(found[0])], found[1])
                        if target in self.nodes:
                            self.targets[id(n)] = target
                            self.instances.setdefault(target, []).append(((g, key), n))
        # Widgets' data sources, by the workflow group each runs: a binding typed for one of its
        # inputs is as a group instance's value (docs/library/sharing/exporting.md#secrets).
        self.sources: dict[Group, list[tuple[int, dict[str, Any]]]] = {}
        for d, doc in enumerate(docs):
            listed = doc.get("sources") if isinstance(doc, dict) else None
            for s in listed if isinstance(listed, list) else []:
                ok = isinstance(s, dict) and isinstance(s.get("inputs"), dict)
                key = parse_key(s.get("workflow")) if ok else None
                wf = find(key[0]) if key else None
                if key and isinstance(wf, dict) and id(wf) in number:
                    target = (number[id(wf)], key[1])
                    if target in self.nodes:
                        self.sources.setdefault(target, []).append((d, s))

    def role(self, n: dict[str, Any]) -> str | None:
        found = self.roles(str(n.get("type")))
        return found[0] if found else None

    def label(self, g: int, n: dict[str, Any]) -> str:
        """The node's own label, else its group's name or its type's label."""
        found = self.roles(str(n.get("type")))
        groups = self.graphs[g][1]["groups"]
        group = groups.get(str(n.get("group"))) if found and found[0] == "group" else None
        name = group.get("name") if isinstance(group, dict) else None
        return labelled(n, str(name or (found[1] if found else n.get("type"))))

    def inside(self, g: int, d: int) -> str:
        """ " in “Name”" for a value in another document than the secret input's (number `d`)."""
        return self.within(self.graphs[g][0], d)

    def within(self, here: int, d: int) -> str:
        """ " in “Name”" for document `here` when it isn't the secret input's (`d`)."""
        return f" in “{self.names[here]}”" if here != d and self.names[here] else ""

    def sockets(self, at: Group, side: str) -> list[dict[str, Any]]:
        face = self.graphs[at[0]][1]["groups"][at[1]].get("interface")
        listed = face.get(side) if isinstance(face, dict) else None
        return [s for s in listed if isinstance(s, dict)] if isinstance(listed, list) else []


# A step of the walk: where it is, the secret input's document number, and where that input is.
_Step = tuple[Place, int, str]


def strip_fed(
    docs: Sequence[Any],
    find: Callable[[str], Any],
    sinks: Callable[[str, dict[str, Any]], list[tuple[str, str]]],
    roles: Roles,
) -> list[list[str]]:
    """Remove, in place, the constants and defaults that the documents' secret inputs are linked
    from, in any of them (`find` gives a workflow among them by id, for link keys); where each
    was, by the document of its secret input, as "Node › Input (from String)", "(from String in
    “Keeper”)" when the value was in another. `sinks` gives a node's secret input ids and where
    each is ("Git Push › Token"), or none."""
    index = _Index(docs, find, roles)
    out: list[list[str]] = [[] for _ in docs]
    stack: list[_Step] = []
    for (g, key), nodes in index.nodes.items():
        d = index.graphs[g][0]
        for nid, n in nodes.items():
            stack += [((g, key, nid, sid), d, where) for sid, where in sinks(key, n)]
    seen: set[Place] = set()
    while stack:
        place, d, where = stack.pop()
        if place in seen:
            continue
        seen.add(place)
        at = (place[0], place[1])
        for src, out_id in index.into.get(place, []):
            n = index.nodes[at].get(src)
            if n is not None:
                out[d] += _step(index, at, n, out_id, (d, where), stack)
    return out


def _step(
    index: _Index,
    at: Group,
    n: dict[str, Any],
    out_id: str,
    sink: tuple[int, str],
    stack: list[_Step],
) -> list[str]:
    """One link back from a secret input, to `n`'s output `out_id`: what's left out there, with
    where the walk goes on pushed onto `stack`."""
    (g, key), (d, where) = at, sink
    role, nid = index.role(n), str(n.get("id"))
    values = n.get("values")
    left: list[str] = []
    if role == "reroute":
        stack.append(((g, key, nid, "input"), d, where))
    elif role == "constant":
        if isinstance(values, dict) and typed(values.get(out_id)):
            del values[out_id]
            left.append(f"{where} (from {index.label(g, n)}{index.inside(g, d)})")
        # Its own input linked: what it outputs comes from there.
        stack.append(((g, key, nid, out_id), d, where))
    elif role == "group_input":
        for s in index.sockets(at, "inputs"):
            if s.get("id") == out_id and typed(s.get("default")):
                s["default"] = None
                name = s.get("name") or out_id
                left.append(f"{where} (from the input {name}{index.inside(g, d)})")
        for (og, okey), inst in index.instances.get(at, []):
            on = inst.get("values")
            if isinstance(on, dict) and typed(on.get(out_id)):
                del on[out_id]
                left.append(f"{where} (from {index.label(og, inst)}{index.inside(og, d)})")
            stack.append(((og, okey, str(inst.get("id")), out_id), d, where))
        for sd, source in index.sources.get(at, []):
            bound = source["inputs"].get(out_id)
            static = isinstance(bound, dict) and bound.get("kind", "static") == "static"
            if static and typed(bound.get("value")):
                del source["inputs"][out_id]
                name = f"the data source {source.get('name') or 'Data'}"
                left.append(f"{where} (from {name}{index.within(sd, d)})")
    elif role == "group" and (inner := index.targets.get(id(n))) is not None:
        for oid, o in index.nodes[inner].items():
            if index.role(o) == "group_output":
                stack.append(((inner[0], inner[1], oid, out_id), d, where))
    return left
