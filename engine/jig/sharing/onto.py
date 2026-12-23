"""Trust onto what's here (docs/library/sharing/importing.md#trust-at-import): what an import writes
can be run by what's here already, which the package can't show. A workflow it replaces is run by
the enabled automation here that runs it, or called unasked by an agent here whose tool is set to
*Never Ask*; one it files into a catalogue is called by an agent here whose catalogue entry is.
So everything here that names what's written, or takes it in by a catalogue entry, directly or
through workflows, agents and skills here that do (`reach`), is found first, and each one's part
is listed and, unless kept, changed (`onto`): an enabled automation turned off, a *Never Ask*
reset, a placement or data source that runs when shown or on a timer set to run when asked. An
agent whose behaviour runs it is listed, and left: it runs with every message."""

from __future__ import annotations

import copy
from collections.abc import Callable, Iterable, Mapping
from typing import Any

from ..passed import DEFAULT, nevers
from .references import reference, references, tool_catalogues
from .trust import MANUAL, Label, _site_name, _skill_meta, shown

Key = tuple[str, str]
# The things written that a catalogue entry takes in, by its catalogue (id or path) and whether
# those under it are.
Filed = Callable[[str, bool], set[Key]]
# What runs what it names when it runs, so what names one of these runs it too.
RUNNERS = frozenset(("workflows", "agents", "skills"))


def _names(doc: Any, filed: Filed) -> set[Key]:
    """What a document runs or may call: what it names, and what its catalogue entries take in."""
    found = references(doc)
    tools = _skill_meta(doc)[0] if isinstance(doc, str) else doc
    for ref, children in tool_catalogues(tools):
        found |= filed(ref, children)
    return found


def reach(here: Mapping[Key, Any], targets: Iterable[Key], filed: Filed) -> dict[Key, set[Key]]:
    """Everything `here` that runs one of `targets` (what an import writes), by naming it, by a
    catalogue entry that takes it in, or through a workflow, agent or skill here that does, each
    with the targets it reaches. Walked with a worklist, as nesting has no limit."""
    named_by: dict[Key, list[Key]] = {}
    for key, doc in here.items():
        for name in _names(doc, filed):
            named_by.setdefault(name, []).append(key)
    reached: dict[Key, set[Key]] = {t: {t} for t in targets}
    out: dict[Key, set[Key]] = {}
    todo = list(reached)
    while todo:
        key = todo.pop()
        for user in named_by.get(key, []):
            new = reached[key] - out.get(user, set())
            if not new:
                continue
            out.setdefault(user, set()).update(new)
            if user[0] in RUNNERS:
                reached[user] = out[user]
                todo.append(user)
    return out


def _calls(entry: dict[str, Any], reached: set[Key], filed: Filed) -> bool:
    """Whether a tool entry calls something reached."""
    if entry["kind"] == "catalogue":
        return bool(filed(entry["ref"], entry.get("children", True) is not False))
    return reference(entry["ref"]) in reached


def _hits(doc: Any, reached: set[Key], filed: Filed) -> list[tuple[dict[str, Any], str, str]]:
    """A document's *Never Ask* that let something reached go unasked: a tool entry that calls
    one, a node's own Approval whose other values name one, and a Tool Approval over values that
    do (`passed.nevers`, at any depth)."""
    out = []
    for holder, k, node in nevers(doc):
        if node:
            hit = _names({x: v for x, v in holder.items() if x != k}, filed) & reached
        elif k == "tool_approval":
            hit = _names(holder.get("values"), filed) & reached
        else:
            hit = _calls(holder, reached, filed)
        if hit:
            out.append((holder, k, node))
    return out


def onto(
    kind: str,
    doc: Any,
    reached: set[Key],
    filed: Filed,
    label: Label,
    *,
    automations: bool = True,
    approvals: bool = True,
) -> tuple[Any, dict[str, Any]]:
    """A thing here that reaches what an import writes (`reached`: the targets, and the
    workflows, agents and skills here that run them), changed, and what in it acts on them:
    `off` (an enabled automation that runs one), `never` (its *Never Ask* tools that call one,
    and an agent's own Tool Approval), `manual` (its placements or data sources that run one when
    shown or on a timer, by name) and `behaviour` (an agent whose behaviour runs one). Automations,
    placements and data sources change only with `automations`, approvals only with `approvals`;
    what's listed is the same either way. Anything else comes back as it was, with nothing."""
    info: dict[str, Any] = {}
    never: list[str] = []
    manual: list[str] = []
    if kind == "automations" and isinstance(doc, dict):
        if doc.get("enabled", True) and references(doc.get("run")) & reached:
            info["off"] = True
            if automations:
                doc = {**doc, "enabled": False}
    elif kind in ("agents", "workflows") and isinstance(doc, dict) or kind == "skills":
        text = isinstance(doc, str)
        meta, body = _skill_meta(doc) if text else (doc, "")
        meta = copy.deepcopy(meta)
        if kind == "agents":
            info["behaviour"] = reference(str(meta.get("behaviour") or "")) in reached
        hits = _hits(meta, reached, filed)
        never = [_site_name(h, k, n, label) for h, k, n in hits]
        for holder, k, _ in hits if approvals else []:
            holder[k] = DEFAULT
        if not text:
            doc = meta
        elif hits and approvals:
            from ..agents import skill_file

            doc = skill_file(meta, body)
    elif kind in ("dashboards", "layouts") and isinstance(doc, dict):
        doc = copy.deepcopy(doc)
        for p, key in list(shown(kind, doc)):
            if reference(key) in reached:
                manual.append(str(p.get("title") or p.get("name") or key))
                if automations:
                    p["update"] = MANUAL
    if never:
        info["never"] = never
    if manual:
        info["manual"] = manual
    return doc, {k: v for k, v in info.items() if v}
