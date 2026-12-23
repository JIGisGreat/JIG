"""A workflow's document written whole, by an agent or a workflow rather than the node editor
(docs/ai/building-workflows.md#saving): what's left out is filled in (`filled`), then the
document is checked (`checked`), each problem said with where it is and what would fix it, so
whoever wrote it can mend it and save again. What the editor saves is always whole; this is for
documents written by hand."""

from __future__ import annotations

import copy
import difflib
import json
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pydantic import ValidationError

from .compiler import Issue, Severity
from .compiler.sockets import NodeSockets
from .document import FORMAT, VERSION, Group, Workflow
from .library import LINK_PREFIX, is_linked
from .migrate import TooNew, migrate
from .registry import Registry
from .storage import ID_PATTERN

GET = "as Get Workflow gives one"


@dataclass(frozen=True)
class Problem:
    """What's wrong with a document, where (its group, node and socket ids), and what would fix
    it. An error stops it being saved; a warning is said and it's saved anyway."""

    what: str
    fix: str = ""
    group: str | None = None
    node: str | None = None
    socket: str | None = None
    severity: Severity = "error"
    # Where a run would meet it: the group instances it's in, then the node (`Issue.path`).
    path: str | None = None

    @classmethod
    def of(cls, issue: Issue) -> Problem:
        """What compiling found, as a problem; its path only when it's in a group instance."""
        node = issue.node or (issue.path if issue.group is None else None)
        path = issue.path if issue.path != node else None
        return cls(issue.message, "", issue.group, node, issue.socket, issue.severity, path)

    @property
    def message(self) -> str:
        where = [
            f"{k} “{v}”"
            for k, v in (("group", self.group), ("node", self.node), ("socket", self.socket))
            if v
        ]
        said = f"{', '.join(where)}: {self.what}" if where else self.what
        if not self.fix:
            return f"{said}."
        return f"{said}. {self.fix}" + ("" if self.fix.endswith("?") else ".")

    def to_dict(self) -> dict[str, Any]:
        out = {k: v for k, v in self.__dict__.items() if v}
        return {"message": self.message, **out}


def filled(
    document: Any,
    wf_id: str | None,
    reg: Registry,
    entry: Callable[[str], Group | None],
) -> tuple[dict[str, Any] | None, list[Problem]]:
    """`document` (an object, or JSON text of one) with what's left out filled in: the format and
    its version, its id (`wf_id`, else its own, else a new one), its name and root, its groups'
    names, nodes' and links' ids, interface sockets' names, multi-input links' order, and an
    entry for each saved workflow's group it links (`entry`, by link key). Older documents are
    migrated. None, with why, when it isn't a document at all."""
    if isinstance(document, str):
        try:
            document = json.loads(document)
        except ValueError as e:
            return None, [Problem(f"the document isn't JSON ({e})", f"Write it as JSON, {GET}")]
    if not isinstance(document, dict) or not isinstance(document.get("groups"), dict):
        fix = f"Give an object with its groups by id and the root group's id, {GET}"
        return None, [Problem("the document has no groups", fix)]
    doc = copy.deepcopy(document)
    doc.setdefault("format", FORMAT)
    doc.setdefault("version", VERSION)  # read as 1 when it's missing
    try:
        doc = migrate(doc)
    except TooNew as e:
        return None, [Problem(str(e))]
    doc["id"] = wf_id or doc.get("id") or uuid.uuid4().hex
    if not isinstance(doc["id"], str) or not ID_PATTERN.fullmatch(doc["id"]):
        fix = "Use letters, digits, - and _, up to 64, or leave it out for a new one"
        return None, [Problem(f"{doc['id']!r} can't be a workflow's id", fix)]
    groups: dict[str, Any] = doc["groups"]
    if "root" not in doc:
        own = [gid for gid in groups if not is_linked(str(gid))]
        doc["root"] = own[0] if len(own) == 1 else "root"
    root = groups.get(doc["root"])
    root_name = root.get("name") if isinstance(root, dict) else None
    doc.setdefault("name", root_name or "Untitled")
    for gid, g in list(groups.items()):
        if isinstance(g, dict):
            _fill_group(gid, g, doc, reg, entry)
    return doc, []


def _fill_group(
    gid: str, g: dict[str, Any], doc: dict[str, Any], reg: Registry, entry: Callable
) -> None:
    g.setdefault("name", doc["name"] if gid == doc["root"] else gid)
    for side in ("inputs", "outputs"):
        for s in (g.get("interface") or {}).get(side) or []:
            if isinstance(s, dict) and "name" not in s and isinstance(s.get("id"), str):
                s["name"] = s["id"]
    nodes = [n for n in g.get("nodes") or [] if isinstance(n, dict)]
    _ids(nodes, "n")
    by_id = {n["id"]: n for n in nodes}
    links = [lk for lk in g.get("links") or [] if isinstance(lk, dict)]
    _ids(links, "l")
    # Links into a multi-input socket each have their place, after those given one.
    taken: dict[tuple[str, str], int] = {}
    for lk in links:
        to = _to(lk)
        if to is not None and isinstance(lk.get("order"), int):
            taken[to] = max(taken.get(to, -1), lk["order"])
    for lk in links:
        to = _to(lk)
        if to is None or lk.get("order") is not None:
            continue
        spec = reg.nodes.get(str((by_id.get(to[0]) or {}).get("type")))
        if spec and any(i.id == to[1] and i.multi for i in spec.inputs):
            lk["order"] = taken[to] = taken.get(to, -1) + 1
    for n in nodes:
        key = n.get("group")
        if isinstance(key, str) and key.startswith(LINK_PREFIX) and key not in doc["groups"]:
            found = entry(key)
            if found is not None:
                doc["groups"][key] = found.model_dump(by_alias=True, mode="json")


def _to(link: dict[str, Any]) -> tuple[str, str] | None:
    to = link.get("to")
    if isinstance(to, list) and len(to) == 2 and all(isinstance(x, str) for x in to):
        return to[0], to[1]
    return None


def _ids(items: list[dict[str, Any]], prefix: str) -> None:
    """An id for each item that hasn't one, or has one an item before it has."""
    seen = {i["id"] for i in items if isinstance(i.get("id"), str)}
    used: set[str] = set()
    k = 1
    for i in items:
        given = i.get("id")
        if isinstance(given, str) and given and given not in used:
            used.add(given)
            continue
        if prefix == "n" and isinstance(given, str) and given:
            continue  # a node's id is linked by: two the same is said, not guessed at
        while f"{prefix}_{k}" in seen or f"{prefix}_{k}" in used:
            k += 1
        i["id"] = f"{prefix}_{k}"
        used.add(i["id"])


def checked(doc: dict[str, Any], reg: Registry) -> tuple[Workflow | None, list[Problem]]:
    """`doc` as a workflow, and what's wrong with it: what doesn't fit the format, then in each
    group nodes of unknown types, groups that aren't there, and links to nodes or sockets that
    aren't there. Values for inputs a node doesn't have are warnings."""
    try:
        wf = Workflow.model_validate(doc)
    except ValidationError as e:
        return None, [_invalid(err, doc) for err in e.errors()]
    except TooNew as e:
        return None, [Problem(str(e))]
    problems: list[Problem] = []
    sockets = NodeSockets(wf, reg)
    for gid, g in wf.groups.items():
        problems += _check_group(gid, g, wf, reg, sockets)
    return wf, problems


def _check_group(
    gid: str, g: Group, wf: Workflow, reg: Registry, sockets: NodeSockets
) -> list[Problem]:
    out: list[Problem] = []
    nodes = {}
    for n in g.nodes:
        if n.id in nodes:
            out.append(Problem("two nodes have this id", "Give each its own", gid, n.id))
        nodes[n.id] = n
    for side, sockets_ in (("inputs", g.interface.inputs), ("outputs", g.interface.outputs)):
        seen: set[str] = set()
        for s in sockets_:
            if s.id in seen:
                what = f"two {side[:-1]} sockets have this id"
                out.append(Problem(what, "Give each its own", gid, None, s.id))
            seen.add(s.id)
    known: dict[str, tuple[set[str], set[str]] | None] = {}
    for n in g.nodes:
        spec = reg.nodes.get(n.type)
        if spec is None:
            out.append(Problem(f"there's no node type {n.type!r}", alike(n.type, reg), gid, n.id))
            continue
        if spec.kind == "group" and n.group not in wf.groups:
            fix = "Name a group in groups by its id, or a saved workflow's: lib:<workflow>:<group>"
            out.append(Problem(f"there's no group {n.group!r}", fix, gid, n.id))
        for k, what in (("pair", n.pair), ("parent", n.parent)):
            if what is not None and what not in nodes:
                out.append(Problem(f"its {k} {what!r} isn't a node here", "", gid, n.id))
        known[n.id] = has = sockets.of(gid, n)
        inputs = has[0] if has else set(n.values)
        for vid in sorted(set(n.values) - inputs):
            what = f"{spec.label} has no input {vid!r}, so this value is unused"
            fix = _sockets("inputs", inputs)
            out.append(Problem(what, fix, gid, n.id, vid, "warning"))
    into: set[tuple[str, str]] = set()
    for lk in g.links:
        for (nid, sid), side in ((lk.from_, 1), (lk.to, 0)):
            if nid not in nodes:
                out.append(Problem(f"link {lk.id!r} is from or to no node", "", gid, nid))
                continue
            has = known.get(nid)
            if has is not None and sid not in has[side]:
                kind = "output" if side else "input"
                what = f"{_label(nodes[nid].type, reg)} has no {kind} {sid!r}"
                fix = _sockets(f"{kind}s", has[side])
                out.append(Problem(what, fix, gid, nid, sid))
        spec = reg.nodes.get(nodes[lk.to[0]].type) if lk.to[0] in nodes else None
        multi = spec is not None and any(i.id == lk.to[1] and i.multi for i in spec.inputs)
        if lk.to in into and spec is not None and not multi:
            fix = "An input takes one link: take the others out"
            out.append(Problem("this input has more than one link", fix, gid, *lk.to))
        into.add(lk.to)
    return out


def _label(type_id: str, reg: Registry) -> str:
    spec = reg.nodes.get(type_id)
    return spec.label if spec else type_id


def _sockets(kind: str, ids: set[str]) -> str:
    return f"Its {kind} are {', '.join(sorted(ids))}" if ids else f"It has no {kind}"


def alike(type_id: str, reg: Registry) -> str:
    """Node types named like one that isn't there, by id or label."""
    labels = {s.label.lower(): t for t, s in reg.nodes.items()}
    near = difflib.get_close_matches(type_id, list(reg.nodes), n=3, cutoff=0.6)
    near += [labels[x] for x in difflib.get_close_matches(type_id.lower(), list(labels), n=2)]
    near = list(dict.fromkeys(near))
    if near:
        either = f"{', '.join(near[:-1])} or {near[-1]}" if len(near) > 1 else near[0]
        return f"Did you mean {either}?"
    return "Find Node Types finds one by what it does"


def _invalid(err: Any, doc: dict[str, Any]) -> Problem:
    """A validation error as a problem: its place in the document as a group, a node and the
    field, and what was expected."""
    loc = [str(x) for x in err["loc"]]
    group = node = None
    if len(loc) >= 2 and loc[0] == "groups":
        group = loc[1]
        rest = loc[2:]
        if len(rest) >= 2 and rest[0] in ("nodes", "links") and rest[1].isdigit():
            g = doc["groups"].get(group)
            items = (g.get(rest[0]) if isinstance(g, dict) else None) or []
            ok = isinstance(items, list) and int(rest[1]) < len(items)
            item = items[int(rest[1])] if ok else {}
            if rest[0] == "nodes" and isinstance(item, dict):
                node = item.get("id")
            rest = [rest[0][:-1] if node is None else "", *rest[2:]]
        loc = [x for x in rest if x]
    field = ".".join(loc)
    kind = err.get("type")
    if kind == "extra_forbidden":
        what, fix = f"{field} isn't part of the format", "Take it out"
    elif kind == "missing":
        what, fix = f"{field} is missing", f"Give it, {GET}"
    else:
        what, fix = f"{field}: {err['msg']}" if field else err["msg"], ""
    return Problem(what, fix, group, node)
