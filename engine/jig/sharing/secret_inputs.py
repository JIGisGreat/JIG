"""Secrets left out of what's exported for someone else (docs/library/sharing/exporting.md#secrets):
the values typed on a node's secret inputs (`Input(secret=True)`, `Items(secret=True)`: a Git token,
Secret Headers, Run Command's Environment, a passphrase), on workflows' nodes and on node tool
entries' set inputs, in any document and in a skill's front matter. A link to Get Environment
Variable is a link, and stays. Walked with a stack, as documents nest without limit."""

from __future__ import annotations

import copy
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field
from typing import Any

from .kinds import DOCUMENT_KINDS
from .secret_links import Roles, labelled, strip_fed, typed

# The manifest's list of what was left out, which Inspect shows whoever imports it.
LEFT_OUT = "secrets_left_out"
# As many as Inspect shows, each cut to so many characters: the manifest is the sender's.
SHOWN, LONGEST = 200, 300


@dataclass(frozen=True)
class SecretInputs:
    """A node type's label, and its secret inputs and secret item lists, by id to name."""

    label: str
    inputs: Mapping[str, str] = field(default_factory=dict)
    lists: Mapping[str, str] = field(default_factory=dict)


# A node type's secret inputs, or None for a type with none (or not here).
Secrets = Callable[[str], SecretInputs | None]


def _sites(doc: Any) -> Iterator[tuple[str, dict[str, Any], Any, str]]:
    """Every node and node tool entry in a document: (its type, the values set on it, its item
    lists, its own label or "")."""
    stack = [doc]
    while stack:
        v = stack.pop()
        if isinstance(v, list):
            stack += reversed(v)
            continue
        if not isinstance(v, dict):
            continue
        if isinstance(v.get("type"), str) and isinstance(v.get("values"), dict):
            yield v["type"], v["values"], v.get("items"), labelled(v, "")
        elif (
            v.get("kind") == "node"
            and isinstance(v.get("ref"), str)
            and isinstance(v.get("set"), dict)
        ):
            yield v["ref"], v["set"], v.get("items"), ""
        stack += reversed([x for x in v.values() if isinstance(x, (dict, list))])


def _none(_: str) -> None:
    return None


def _sinks(secrets: Secrets) -> Callable[[str, dict[str, Any]], list[tuple[str, str]]]:
    """A node's secret inputs and secret items, by socket id, each with where it is."""

    def sinks(_: str, n: dict[str, Any]) -> list[tuple[str, str]]:
        found = secrets(str(n.get("type")))
        if found is None:
            return []
        label = labelled(n, found.label)
        out = [(sid, f"{label} › {name}") for sid, name in found.inputs.items()]
        items = n.get("items")
        for lid, name in found.lists.items():
            listed = items.get(lid) if isinstance(items, dict) else None
            for it in listed if isinstance(listed, list) else []:
                iid = it.get("id") if isinstance(it, dict) else None
                if isinstance(iid, str):
                    out.append((iid, f"{label} › {name} › {it.get('name') or iid}"))
        return out

    return sinks


def _strip(doc: Any, secrets: Secrets) -> list[str]:
    """Remove the secrets typed in a document, in place; where each was, as "Node › Input"."""
    out: list[str] = []
    for node_type, values, items, own in list(_sites(doc)):
        found = secrets(node_type)
        if found is None:
            continue
        label = own or found.label
        for sid, name in found.inputs.items():
            if typed(values.get(sid)):
                del values[sid]
                out.append(f"{label} › {name}")
        for lid, name in found.lists.items():
            listed = items.get(lid) if isinstance(items, dict) else None
            for it in listed if isinstance(listed, list) else []:
                iid = it.get("id") if isinstance(it, dict) else None
                if isinstance(iid, str) and typed(values.get(iid)):
                    del values[iid]
                    out.append(f"{label} › {name} › {it.get('name') or iid}")
    return out


def _skill(text: str, secrets: Secrets) -> tuple[str, list[str], str]:
    """A SKILL.md without the secrets its tool entries set, what was left out, and its name."""
    from ..agents import skills  # agents imports sharing

    meta, body = skills.parse_skill(text)
    name = str(meta.get("name") or "")
    tools = meta.get("tools")
    if not isinstance(tools, list) or not any(isinstance(t, dict) for t in tools):
        return text, [], name
    entries = copy.deepcopy(skills.tool_entries(tools))
    left = _strip(entries, secrets)
    if not left:
        return text, [], name
    meta = {**meta, "tools": skills.tool_items(entries)}
    return skills.skill_file(meta, body), left, name


def without_secrets(
    c: Mapping[str, Any], secrets: Secrets, roles: Roles = _none
) -> tuple[dict[str, Any], list[str]]:
    """A package's contents with the secrets typed in them removed, those linked to a secret
    input (`roles` says what each node type is to the walk, secret_links.py) too, and what was
    removed, each as `“Thing”: Node › Input`."""
    out = dict(c)
    left: list[str] = []
    copies = {
        kind: {
            pid: copy.deepcopy(d) for pid, d in (c.get(kind) or {}).items() if isinstance(d, dict)
        }
        for kind in DOCUMENT_KINDS
    }
    listed = [(kind, pid) for kind, docs in copies.items() for pid in docs]
    # Linked ones first, across documents, as a link key reaches into another workflow.
    walked = strip_fed(
        [copies[k][p] for k, p in listed], copies["workflows"].get, _sinks(secrets), roles
    )
    fed = dict(zip(listed, walked, strict=True))
    for kind in DOCUMENT_KINDS:
        changed = {}
        for pid, doc in (c.get(kind) or {}).items():
            if kind == "skills" and isinstance(doc, str):
                text, here, name = _skill(doc, secrets)
                name = name or pid
                if here:
                    changed[pid] = text
            elif isinstance(doc, dict):
                # The copy, changed or not: the walk may have changed it for another's input.
                changed[pid] = copies[kind][pid]
                here = fed[(kind, pid)] + _strip(changed[pid], secrets)
                name = str(doc.get("name") or pid)
            else:
                continue
            left += [f"“{name}”: {where}" for where in here]
        if changed:
            out[kind] = {**c[kind], **changed}
    return out, left


def left_out(meta: Mapping[str, Any]) -> list[str]:
    """What a package's manifest says was left out, as Inspect shows it."""
    listed = meta.get(LEFT_OUT)
    if not isinstance(listed, list):
        return []
    return [x[:LONGEST] for x in listed if isinstance(x, str)][:SHOWN]
