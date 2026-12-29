"""An automation as a package for someone else carries it
(docs/library/sharing/exporting.md#automations-in-a-shared-package): what names this install's
things is left out, so it never points at the sender's."""

from __future__ import annotations

import copy
from pathlib import Path, PurePosixPath
from typing import Any

# What each trigger kind names of this install, by its field: calendars, mail accounts and sites,
# by their ids here. Left out, the trigger takes any of the receiver's, which the Import dialog
# says.
OWN_LISTS = {"calendar_event": "calendars", "mail_received": "accounts", "form_submitted": "sites"}


def _in_files(folder: str, files: Path | None) -> str:
    """A File changed trigger's folder as it can go: relative to the files folder, where it names
    the same place in the receiver's, or "" (not chosen yet) for one outside it, a place on the
    sender's machine."""
    text = folder.strip()
    if not text:
        return ""
    p = Path(text)
    if text.startswith("~") or p.is_absolute():
        if files is None:
            return ""
        try:
            p = p.expanduser().relative_to(files)
        except ValueError:
            return ""
        text = p.as_posix()
        if text == ".":
            return ""
    parts = PurePosixPath(text.replace("\\", "/")).parts
    return "" if ".." in parts else text


def shared_automation(doc: Any, files: Path | None = None) -> Any:
    """A copy of an automation's document as a package that isn't a backup carries it: a
    calendar, mail or form trigger's calendars, accounts or sites (this install's ids) left out, a
    File changed trigger's folder kept only inside the files folder (`files`), and its project, a
    backup's alone, left out. Its schedules, start-up, what it runs and its inputs go as they
    are."""
    if not isinstance(doc, dict):
        return doc
    out = copy.deepcopy(doc)
    if out.get("project"):
        out["project"] = None
    for t in out.get("triggers") or []:
        if not isinstance(t, dict):
            continue
        kind = t.get("kind")
        if (field := OWN_LISTS.get(str(kind))) and t.get(field):
            t[field] = []
        if kind == "file_changed" and isinstance(t.get("folder"), str):
            t["folder"] = _in_files(t["folder"], files)
    return out


def left_behind(doc: Any, shared: Any) -> list[str]:
    """What of the sender's `shared_automation` left out of `doc`, comparing its copy `shared`:
    "accounts", "calendars", "sites", "folder", "project", each once, for the sender to be told."""
    if not isinstance(doc, dict):
        return []
    found: list[str] = []
    for a, b in zip(doc.get("triggers") or [], shared.get("triggers") or [], strict=True):
        if not isinstance(a, dict):
            continue
        field = OWN_LISTS.get(str(a.get("kind")))
        if a.get("kind") == "file_changed":
            field = "folder"
        if field and a.get(field) and not b.get(field) and field not in found:
            found.append(field)
    if doc.get("project") and not shared.get("project"):
        found.append("project")
    return found


def _none(chosen: Any) -> bool:
    """Whether a trigger's list chooses nothing: empty names are dropped as it's read."""
    if isinstance(chosen, list):
        return not any(str(x).strip() for x in chosen)
    return not chosen


def takes_any(doc: Any) -> list[str]:
    """What an automation's triggers take any of, of the receiver's: "calendars", "accounts",
    "sites", each once, for the Import dialog
    (docs/library/sharing/importing.md#trust-at-import)."""
    found: list[str] = []
    for t in (doc.get("triggers") or []) if isinstance(doc, dict) else []:
        field = OWN_LISTS.get(str(t.get("kind"))) if isinstance(t, dict) else None
        if field and field not in found and _none(t.get(field)):
            found.append(field)
    return found


# The triggers that read the user's data, by what each reads: an automation with one arrives off
# from any package, a backup too, whatever's kept; a schedule and start-up follow the Keep tick
# (docs/library/sharing/importing.md#trust-at-import).
READS = {
    "mail_received": "mail",
    "calendar_event": "calendars",
    "form_submitted": "forms",
    "file_changed": "files",
}


def reads(doc: Any) -> list[str]:
    """What of the user's an automation's triggers read: "mail", "calendars", "forms", "files",
    each once, in the order its triggers have them. Worked out from the document itself, never
    from what a manifest or the file's kind says."""
    found: list[str] = []
    for t in (doc.get("triggers") or []) if isinstance(doc, dict) else []:
        what = READS.get(str(t.get("kind"))) if isinstance(t, dict) else None
        if what and what not in found:
            found.append(what)
    return found


def arrives_off(doc: Any) -> bool:
    """Whether an automation from a package, a backup too, arrives off whatever's kept: a trigger
    reads the user's mail, calendars, forms or files (`reads`)."""
    return bool(reads(doc))
