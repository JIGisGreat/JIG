"""An automation as a package for someone else carries it
(docs/library/sharing/exporting.md#automations-in-a-shared-package): what names this install's
things is left out, so it never points at the sender's."""

from __future__ import annotations

import copy
from pathlib import Path, PurePosixPath
from typing import Any

from ..files import paths as files_paths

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


def takes_any(doc: Any) -> list[str]:
    """What an automation's triggers take any of, of the receiver's: "calendars", "accounts",
    "sites", each once, for the Import dialog
    (docs/library/sharing/importing.md#trust-at-import)."""
    found: list[str] = []
    for t in (doc.get("triggers") or []) if isinstance(doc, dict) else []:
        field = OWN_LISTS.get(str(t.get("kind"))) if isinstance(t, dict) else None
        if field and not t.get(field) and field not in found:
            found.append(field)
    return found


def _outside(folder: str, files: Path) -> bool:
    """Whether a File changed trigger's folder is, or may be, outside the files folder: absolute
    or `~` to somewhere else, or with `..` in it (not followed, as a link may be before it)."""
    try:
        p = files_paths.resolve(files, folder)
    except (ValueError, RuntimeError):
        return True
    return ".." in Path(folder.replace("\\", "/")).parts or not p.is_relative_to(files)


def arrives_off(doc: Any, files: Path) -> bool:
    """Whether an automation from a package, a backup too, arrives off whatever's kept: a
    trigger takes any of the user's calendars, accounts or sites, or is a File changed trigger with
    no folder, which the user chooses here, or one outside the files folder (`files`)
    (docs/library/sharing/importing.md#trust-at-import). Worked out from the document itself,
    never from what a manifest says."""
    if takes_any(doc):
        return True
    triggers = doc.get("triggers") if isinstance(doc, dict) else None
    for t in triggers or []:
        if not isinstance(t, dict) or t.get("kind") != "file_changed":
            continue
        folder = str(t.get("folder") or "").strip()
        if not folder or _outside(folder, files):
            return True
    return False
