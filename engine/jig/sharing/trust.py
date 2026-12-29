"""Trust at import (docs/library/sharing/importing.md#trust-at-import): what in a package can act,
and the
*Never Ask* approvals reset and what runs when shown made to run when asked as it arrives. What
JIG marks, not a scan: a workflow's side-effect nodes, Run Command's commands and Python
Script's code or file, a skill's scripts, an automation's triggers, a dashboard's placements and
a widget's data sources that run when shown or on a timer and what a dashboard's wires run after
them, every *Never Ask* in an agent's Tool Approval and the tool entries of agents, skills and
workflows, and a backup's database (what its SurrealQL may do is `surql.py`'s)."""

from __future__ import annotations

import copy
import json
from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Mapping
from typing import Any

from ..library import parse_key
from ..passed import DEFAULT, is_entry, nevers
from ..scripts import CODE
from .carried_scripts import carried_in
from .references import group_target, reference
from .shared_automations import takes_any
from .wired import source_key, wired, without_yours
from .workspaces import live_editors, without_live

COMMAND_NODE = "system.run_command"
SCRIPT_NODE = "system.python_script"
# A placement's or data source's update mode that runs only when asked.
MANUAL = "manual"

# A node type's side effect in a few words ("Writes a file"), or None: the registry's.
SideEffects = Callable[[str], str | None]
# A node type's label, for naming it.
Label = Callable[[str], str]
# A thing here by kind and id, as a package carries it, or None.
Here = Callable[[str, str], Any]


def _entries_in(value: Any) -> Iterable[dict[str, Any]]:
    """The tool entries in a value: a `tools` value is a list of them."""
    if isinstance(value, list):
        yield from (v for v in value if is_entry(v))


def _tool_name(entry: dict[str, Any], label: Label) -> str:
    ref = entry["ref"]
    if entry["kind"] == "node":
        return label(ref)
    if entry["kind"] in ("category", "catalogue"):
        return f"{entry['kind'].capitalize()} {ref}"
    return ref


def _site_name(holder: dict[str, Any], k: str, node: str, label: Label) -> str:
    if node:
        return label(node)
    return "Tool Approval" if k == "tool_approval" else _tool_name(holder, label)


def _skill_meta(text: str) -> tuple[dict[str, Any], str]:
    from ..agents import parse_skill

    return parse_skill(text)


def _tools_of(kind: str, doc: Any) -> Any:
    """What of a thing can set Never Ask: a skill's front matter, or the document."""
    return _skill_meta(doc)[0] if kind == "skills" and isinstance(doc, str) else doc


def _never(kind: str, doc: Any, label: Label) -> list[str]:
    """The tools a thing sets to Never Ask, by name, "Tool Approval" for an agent's own, and a
    node's name for its own."""
    if kind not in ("agents", "skills", "workflows", "automations", "dashboards", "layouts"):
        return []
    return [_site_name(h, k, n, label) for h, k, n in nevers(_tools_of(kind, doc))]


def shown(kind: str, doc: Any) -> Iterator[tuple[dict[str, Any], str]]:
    """A dashboard's workflow placements and a widget's data sources that run by themselves, when
    shown or on a timer, each with the workflow key it runs (`node:<type>` for a node's). A
    placed widget's runs are its sources'."""
    if kind not in ("dashboards", "layouts") or not isinstance(doc, dict):
        return
    field = "placements" if kind == "dashboards" else "sources"
    for p in doc.get(field) or []:
        if isinstance(p, dict) and p.get("update", MANUAL) != MANUAL:
            key = str(p.get("source") or "") if kind == "dashboards" else source_key(p)
            # A node source too: one without side effects can still send what another gives
            # to a web address (Web Page, Web Search).
            if (reference(key) or ("",))[0] == "workflows" or key.startswith("node:"):
                yield p, key


def _when(p: dict[str, Any]) -> int | None:
    """Seconds between a timer's runs, or None for one run when shown."""
    every = p.get("every", 300)
    return int(every) if p.get("update") == "timer" and isinstance(every, (int, float)) else None


def _shown(kind: str, doc: Any, package: Mapping[str, Any], here: Here) -> list[dict[str, Any]]:
    """What runs by itself when a dashboard or widget is shown: its placements' and sources'
    workflows by name, and how often (`every`, None for once when shown); a dashboard's widgets
    here, which the import leaves as they are, too (`yours`); and what a dashboard's wires run
    after them (`wired.py`, with `after`)."""

    def find(k: str, pid: str) -> Any:
        theirs = package.get(k) or {}
        return theirs[pid] if pid in theirs else here(k, pid)

    def named(key: str) -> str:
        if key.startswith("node:"):
            return key.removeprefix("node:")
        wf = find("workflows", (parse_key(key) or (key,))[0])
        return str(wf.get("name") or key) if isinstance(wf, dict) else key

    out = [
        {"name": str(p.get("title") or p.get("name") or named(key)), "runs": named(key)}
        | {"every": _when(p)}
        for p, key in shown(kind, doc)
    ]
    for p in doc.get("placements") or [] if kind == "dashboards" else []:
        ref = reference(str(p.get("source") or "")) if isinstance(p, dict) else None
        if not ref or ref[0] != "layouts" or ref[1] in (package.get("layouts") or {}):
            continue
        widget = here("layouts", ref[1])
        name = str(p.get("title") or (widget or {}).get("name") or ref[1])
        for s, key in shown("layouts", widget):
            out.append({"name": name, "runs": named(key), "every": _when(s), "yours": True})
    if kind == "dashboards":

        def widget_of(wid: str) -> tuple[Any, bool]:
            theirs = package.get("layouts") or {}
            return (theirs[wid], False) if wid in theirs else (here("layouts", wid), True)

        out += wired(doc, widget_of, named)
    return out


def without_shown(
    kind: str, doc: Any, here: Callable[[str], Any] = lambda _w: None
) -> tuple[Any, int]:
    """A dashboard or widget as it arrives with what runs by itself when shown set to run only
    when asked, and a dashboard without its wires that run something after a widget here runs by
    itself (`here` gives a widget here by id, `wired.without_yours`); a workspace with its node
    editors' Live off (`without_live`), as is a dashboard's or widget's area showing one; and how
    many were changed. Anything else as it was."""
    if kind == "workspaces":
        return without_live(doc)
    if kind not in ("dashboards", "layouts") or not isinstance(doc, dict):
        return doc, 0
    doc = copy.deepcopy(doc)
    found = [p for p, _ in shown(kind, doc)]
    for p in found:
        p["update"] = MANUAL
    doc, live = without_live(doc)
    return doc, len(found) + live + (without_yours(doc, here) if kind == "dashboards" else 0)


def _script(n: dict[str, Any], linked: set[tuple[Any, ...]]) -> dict[str, Any]:
    """What a Python Script runs (docs/nodes/python-script.md): its Mode, and with File the
    script's path, with Code the code, each None when links give it (a Mode from links too)."""
    values = n.get("values") or {}
    if (n.get("id"), "mode") in linked:
        return {"mode": None}
    mode = "code" if values.get("mode") == "code" else "file"
    field, default = ("code", CODE) if mode == "code" else ("script", "")
    given = None if (n.get("id"), field) in linked else str(values.get(field, default) or "")
    return {"mode": mode, "code" if mode == "code" else "file": given}


def _effects(
    doc: dict[str, Any],
    package: Mapping[str, Any],
    here: Here,
    effects: SideEffects,
) -> tuple[Counter[str], list[str | None], list[dict[str, Any]]]:
    """A workflow's side-effect nodes by type and how many, Run Command's commands (None for
    one built from links) and what each Python Script runs (`_script`), with those of the
    groups it links, from `package` or `here`, so an instance of a linked workflow counts as
    what it runs. A worklist, as links nest without limit; a group reached twice counts once."""
    counts: Counter[str] = Counter()
    commands: list[str | None] = []
    scripts: list[dict[str, Any]] = []
    todo = [(doc, g) for g in doc.get("groups") or {}]
    seen: set[tuple[int, str]] = set()
    found: dict[str, Any] = {}

    def find(wid: str) -> Any:
        if wid not in found:
            found[wid] = package.get(wid) or here("workflows", wid)
        return found[wid]

    while todo:
        wf, gid = todo.pop(0)
        group = (wf.get("groups") or {}).get(gid)
        if (id(wf), gid) in seen or not isinstance(group, dict):
            continue
        seen.add((id(wf), gid))
        refs = (
            [f"lib:{lk.get('workflow')}:{lk.get('group')}"]
            if isinstance(lk := group.get("link"), dict) and not lk.get("library")
            else []
        )
        linked = {tuple(x.get("to") or ()) for x in group.get("links") or [] if isinstance(x, dict)}
        for n in group.get("nodes") or []:
            t = n.get("type") if isinstance(n, dict) else None
            if isinstance(ref := n.get("group") if isinstance(n, dict) else None, str):
                refs.append(ref)
            if not isinstance(t, str) or not effects(t):
                continue
            counts[t] += 1
            if t == COMMAND_NODE:
                typed = (n.get("values") or {}).get("command")
                built = (n.get("id"), "command") in linked
                commands.append(None if built else str(typed or "echo Hello"))
            elif t == SCRIPT_NODE:
                scripts.append(_script(n, linked))
        todo += [t for ref in refs if (t := group_target(wf, ref, find)) is not None]
    return counts, commands, scripts


def acting(
    contents: Mapping[str, Any],
    files: Iterable[str],
    side_effects: SideEffects,
    label: Label,
    trigger: Callable[[dict[str, Any]], tuple[str, Any]],
    here: Here = lambda _k, _i: None,
    moved: Mapping[str, str] | None = None,
) -> list[dict[str, Any]]:
    """What in a package can act, by thing: a workflow's side-effect nodes by name and how many,
    the linked workflows' it runs too, in the package or `here` (a thing here by kind and id),
    Run Command's commands (None for one built from links) and each Python Script's code or
    file (`python`), with the files it carries (`carried`, its folder's place `moved`); a skill's
    scripts; an automation's triggers in words (`trigger`, the
    English and its message) and what it runs; what a dashboard or widget runs when shown
    (`shown`), and the workflows a workspace's node editors run with Live on (`live`); every
    Never Ask; and a backup's database, by the tables it fills. Things that can't act aren't
    listed."""
    paths = list(files)
    out = []
    if db := contents.get("database"):
        tables = list(db.get("tables") or [])
        out.append({"kind": "database", "id": "database", "name": "The database", "tables": tables})
    kinds = ("workflows", "skills", "agents", "automations", "dashboards", "layouts", "workspaces")
    for kind in kinds:
        for pid, doc in (contents.get(kind) or {}).items():
            item: dict[str, Any] = {}
            if kind == "workflows" and isinstance(doc, dict):
                counts, commands, scripts = _effects(
                    doc, contents.get("workflows") or {}, here, side_effects
                )
                labelled: Counter[str] = Counter()
                for t, n in counts.items():
                    labelled[label(t)] += n
                counts = labelled
                if counts:
                    item["side_effects"] = [{"node": k, "count": v} for k, v in counts.items()]
                if commands:
                    item["commands"] = commands
                for s in scripts:
                    if took := carried_in(s.get("file"), paths, moved or {}):
                        s["carried"] = took
                if scripts:
                    item["python"] = scripts
            elif kind == "skills":
                own = f"skills/{pid}/scripts/"
                scripts = [p.removeprefix(f"skills/{pid}/") for p in paths if p.startswith(own)]
                if scripts:
                    item["scripts"] = sorted(scripts)
            elif kind == "automations" and isinstance(doc, dict):
                target = doc.get("run") or {}
                item["trigger"], item["trigger_said"] = trigger(doc)
                item["runs"] = str(target.get("workflow") or target.get("agent") or "")
                item["enabled"] = bool(doc.get("enabled", True))
                # A trigger that takes any of the receiver's calendars, accounts or sites.
                if took := takes_any(doc):
                    item["takes_any"] = took
            elif kind in ("dashboards", "layouts") and (runs := _shown(kind, doc, contents, here)):
                item["shown"] = runs
            if kind in ("workspaces", "dashboards", "layouts") and (
                live := _live(doc, contents, here)
            ):
                item["live"] = live
            if never := _never(kind, doc, label):
                item["never"] = never
            if item:
                name = _name(kind, pid, doc)
                out.append({"kind": kind, "id": pid, "name": name, **item})
    return out


def _live(doc: Any, package: Mapping[str, Any], here: Here) -> list[str]:
    """The workflows, by name, that node editors with Live on, in a workspace or in a dashboard's
    or widget's areas, would run as soon as they're shown."""
    out = []
    for space in live_editors(doc):
        wid = str(space.get("workflow") or "")
        wf = (package.get("workflows") or {}).get(wid) or here("workflows", wid)
        out.append(str(wf.get("name") or wid) if isinstance(wf, dict) else wid)
    return out


def _name(kind: str, pid: str, doc: Any) -> str:
    if isinstance(doc, str):
        return str(_skill_meta(doc)[0].get("name") or pid)
    return str(doc.get("name") or pid) if isinstance(doc, dict) else pid


def without_never(kind: str, doc: Any) -> tuple[Any, int]:
    """A thing as it arrives with every Never Ask made Default, at any depth, and how many were:
    an agent's Tool Approval and tool entries, a skill's tools, a workflow's tools values and its
    nodes' Approval and Tool Approval, an automation's inputs. Anything else, or a thing without
    one, comes back as it was."""
    if not _never(kind, doc, str):
        return doc, 0
    text = isinstance(doc, str)
    meta, body = _skill_meta(doc) if text else (doc, "")
    meta = copy.deepcopy(meta)
    found = list(nevers(meta))
    for holder, k, _ in found:
        holder[k] = DEFAULT
    if not text:
        return meta, len(found)
    from ..agents import skill_file

    return skill_file(meta, body), len(found)


def unchanged(kind: str, pid: str, here: Any, theirs: Any) -> bool:
    """Whether a thing in a package is the one here under its id (`pid`), compared as defaults
    are (docs/library/sharing/importing.md), leaving out what importing changes: whether an
    automation is on, what runs when shown, and Never Ask. One that can't be read isn't."""
    from .defaults import doc_fingerprint, fingerprint, normal
    from .workspaces import workspace_document

    def key(doc: Any) -> str:
        doc, _ = without_never(kind, doc)
        if isinstance(doc, str):
            return doc_fingerprint(kind, normal(kind, doc, pid))
        doc = {**doc, "id": pid}
        if kind == "workflows":
            return fingerprint(doc)
        if kind == "workspaces":
            return json.dumps(workspace_document(doc), sort_keys=True)
        if kind == "automations":
            doc["enabled"] = False
        doc, _ = without_shown(kind, doc)
        return doc_fingerprint(kind, doc)

    try:
        return key(here) == key(theirs)
    except (ValueError, TypeError, KeyError):
        return False
