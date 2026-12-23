"""What a dashboard's wires run when it's shown (docs/library/sharing/importing.md#trust-at-import):
a placement that runs by itself (a form, or a widget's data source, `trust.shown`) finishes, its
event's wires run what they name, and what those run finishes in turn, as the editor carries them
(docs/editors/dashboard/wiring.md#wires). Walked with a stack, each event once, so wiring that loops
(which Update Dashboard refuses) stops where it comes back. Read from the package's documents as
they are, without the models, as the rest of trust at import is. Unless the import keeps what
runs when shown, the wires after a widget here are removed (`without_yours`)."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import Any

from .references import reference

MANUAL = "manual"
# A form's one action and one event; a widget's one action (`dashboard_wires.py`).
RUN = "run"
FINISHED = "finished"
REFRESH = "refresh"

# A widget by id, and whether it's the user's own, here, rather than the package's.
Widget = Callable[[str], tuple[Any, bool]]


def _runs(p: dict[str, Any]) -> bool:
    return p.get("update", MANUAL) != MANUAL


def _sources(widget: Any) -> list[dict[str, Any]]:
    got = widget.get("sources") if isinstance(widget, dict) else None
    return [s for s in got or [] if isinstance(s, dict)]


def source_key(s: dict[str, Any]) -> str:
    """What a widget's data source runs, as a key: its workflow's, or `node:<type>` for a node
    (docs/editors/layout-editor/layout-document.md#a-node-as-a-data-source)."""
    return f"node:{s['node']}" if s.get("node") else str(s.get("workflow") or "")


def _events(widget: Any, sources: set[str]) -> list[str]:
    """A widget's events that are one of `sources` finishing."""
    got = widget.get("events") if isinstance(widget, dict) else None
    return [
        str(e.get("id"))
        for e in got or []
        if isinstance(e, dict) and e.get("source") in sources and e.get("id")
    ]


def wired(
    doc: dict[str, Any], widget: Widget, named: Callable[[str], str]
) -> Iterator[dict[str, Any]]:
    """What the wires of a dashboard (`doc`) run when it's shown: each as the placement it runs
    (`name`), the workflow's name (`runs`) or an area widget's editor and action (`editor`,
    `does`), and the placement whose event leads to it (`after`); `yours` when what starts it is
    a widget here, which the import leaves running as it is. `named` names a workflow by key."""
    placements = {str(p.get("id")): p for p in doc.get("placements") or [] if isinstance(p, dict)}

    def title(p: dict[str, Any]) -> str:
        if p.get("title"):
            return str(p["title"])
        source = str(p.get("source") or "")
        ref = reference(source)
        if ref and ref[0] == "workflows":
            return named(source)
        if ref and ref[0] == "layouts":
            w, _ = widget(ref[1])
            return str((w or {}).get("name") or ref[1]) if isinstance(w, dict) else ref[1]
        return str((p.get("area") or {}).get("type") or p.get("id") or "")

    def what(p: dict[str, Any]) -> tuple[str, str]:
        return reference(str(p.get("source") or "")) or ("", "")

    # Where the walk starts: each placement's events that come of a run by itself.
    stack: list[tuple[str, str, bool]] = []
    for pid, p in placements.items():
        kind, ref = what(p)
        if kind == "workflows" and _runs(p):
            stack.append((pid, FINISHED, False))
        elif kind == "layouts":
            w, here = widget(ref)
            auto = {str(s.get("id")) for s in _sources(w) if _runs(s)}
            stack += [(pid, e, here) for e in _events(w, auto)]
    stack.reverse()
    seen: set[tuple[str, str]] = set()
    while stack:
        pid, event, yours = stack.pop()
        if (pid, event) in seen:
            continue
        seen.add((pid, event))
        after = title(placements[pid])
        for a in placements[pid].get("actions") or []:
            if not isinstance(a, dict) or a.get("event") != event or a.get("do") is None:
                continue
            target = placements.get(str(a.get("placement")))
            if target is None:
                continue
            tid = str(target.get("id"))
            kind, ref = what(target)
            base = {"name": title(target), "after": after, "every": None}
            base |= {"yours": True} if yours else {}
            if kind == "workflows" and a["do"] == RUN:
                yield base | {"runs": named(str(target.get("source")))}
                stack.append((tid, FINISHED, yours))
            elif kind == "layouts" and a["do"] == REFRESH:
                w, _ = widget(ref)
                # A source with no workflow or node runs nothing, as the editor's Refresh skips it.
                sources = [s for s in _sources(w) if s.get("workflow") or s.get("node")]
                for s in sources:
                    yield base | {"runs": named(source_key(s))}
                ids = {str(s.get("id")) for s in sources}
                stack += [(tid, e, yours) for e in reversed(_events(w, ids))]
            elif target.get("source") == "area":
                editor = str((target.get("area") or {}).get("type") or "")
                yield base | {"editor": editor, "does": str(a["do"])}


def without_yours(doc: dict[str, Any], here: Callable[[str], Any]) -> int:
    """Remove from a dashboard (`doc`, changed in place) the wires that would run something after
    a widget here (`here` gives its document, None for the package's) runs by itself, so the
    package's wires start nothing unasked; what they send is kept, as it runs nothing. How many
    were removed."""
    removed = 0
    for p in doc.get("placements") or []:
        ref = reference(str(p.get("source") or "")) if isinstance(p, dict) else None
        if not ref or ref[0] != "layouts" or not isinstance(p.get("actions"), list):
            continue
        w = here(ref[1])
        events = set(_events(w, {str(s.get("id")) for s in _sources(w) if _runs(s)}))
        kept = [
            a
            for a in p["actions"]
            if not (isinstance(a, dict) and a.get("event") in events and a.get("do") is not None)
        ]
        removed += len(p["actions"]) - len(kept)
        p["actions"] = kept
    return removed
