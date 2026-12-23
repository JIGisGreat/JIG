"""Default content: the shipped defaults, their fingerprints, and what was seeded
(docs/library/sharing/defaults.md)."""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .. import prompts
from ..document import Workflow
from ..old_names import OLD_KIND
from ..storage import read_json, write_json
from .kinds import WORKSPACE

# The shipped defaults; `JIG_DEFAULTS_DIR` names others, read at start-up: the browser suite's and
# perf's engines seed a fixed set of their own, so the shipped ones can change without them.
DEFAULTS_DIR = Path(os.environ.get("JIG_DEFAULTS_DIR") or Path(__file__).parent.parent / "defaults")


def fingerprint(doc: dict[str, Any]) -> str:
    """What a workflow's content is, for telling whether a default was changed. Locking isn't
    a change to its content, and neither is the format version: a copy on disk is migrated as
    it's read, so it matches the shipped one it came from."""
    return _hash(_content(doc))


def _content(doc: dict[str, Any]) -> dict[str, Any]:
    data = Workflow.model_validate(doc).dump()
    data.pop("locked", None)
    data.pop("version", None)
    return data


def _hash(data: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


# `defaults.json`'s version: 4 since keys and ids are Canadian English (E12b). Older ones were
# before the first test build, and their fingerprints are no longer converted.
STATE_VERSION = 4


@dataclass(frozen=True)
class Retired:
    """Withdrawn defaults: `documents` by kind (`workflows` or one of `KINDS`), a shipped task
    list's withdrawn tasks by list, and catalogues (`id` and `path`)."""

    documents: dict[str, list[str]] = field(default_factory=dict)
    tasks: dict[str, list[str]] = field(default_factory=dict)
    catalogues: list[dict[str, str]] = field(default_factory=list)


class Defaults:
    """The shipped defaults (`folder`) and what was seeded from them (`state`, in data)."""

    def __init__(self, folder: Path, state: Path):
        self.folder = folder
        self.state_path = state
        self._workflow_ids: set[str] | None = None

    def workflows(self) -> dict[str, dict[str, Any]]:
        out = {}
        for path in sorted((self.folder / "workflows").glob("*.json")):
            doc = read_json(path)
            if doc.get("id"):
                out[doc["id"]] = Workflow.model_validate(doc).dump()
        return out

    def workflow_ids(self) -> set[str]:
        """The shipped workflows' ids: what a workflow picker groups as JIG's own. Read once,
        since what ships doesn't change while JIG runs, and asked for at every listing."""
        if self._workflow_ids is None:
            found = (read_json(p).get("id") for p in (self.folder / "workflows").glob("*.json"))
            self._workflow_ids = {str(x) for x in found if x}
        return self._workflow_ids

    def workspaces(self) -> list[dict[str, Any]]:
        """The shipped workspaces as their files have them, with `order` and `startup` (the ones a
        new install opens with), in that order."""
        out = []
        for path in sorted((self.folder / "workspaces").glob("*.json")):
            doc = read_json(path)
            if doc.get("format") == WORKSPACE and doc.get("id"):
                out.append(doc)
        return sorted(out, key=lambda w: (w.get("order", 99), w["name"]))

    def catalogues(self) -> list[dict[str, Any]]:
        return list(read_json(self.folder / "catalogues.json").get("catalogues") or [])

    def documents(self, kind: str) -> dict[str, Any]:
        """Shipped documents of a kind (`kind` is their folder, one of `KINDS`), by id, as their
        models write them: a JSON file each, a prompt's Markdown file, or a skill's folder."""
        out: dict[str, Any] = {}
        if kind in TEXT_KINDS:
            found = (
                sorted((self.folder / kind).glob("*.md"))
                if kind == "prompts"
                else sorted((self.folder / kind).glob("*/SKILL.md"))
            )
            for path in found:
                did = path.stem if kind == "prompts" else path.parent.name
                out[did] = normal(kind, path.read_text(), did)
            return out
        folders = [self.folder / kind]
        if kind == "layouts":
            # A library laid out before F20d keeps its widgets in `widgets/` (`old_names.py`).
            folders.insert(0, self.folder / OLD_KIND)
        for path in sorted(p for f in folders for p in f.glob("*.json")):
            doc = read_json(path)
            if doc.get("id"):
                out[doc["id"]] = normal(kind, doc)
        return out

    def retired(self) -> Retired:
        """What earlier versions of JIG shipped and this one doesn't (`retired.json`), each
        removed at start-up while it's still as shipped
        (docs/library/sharing/defaults.md#withdrawn-defaults)."""
        data = read_json(self.folder / "retired.json")
        return Retired(
            documents={k: list(v) for k, v in (data.get("documents") or {}).items()},
            tasks={k: list(v) for k, v in (data.get("tasks") or {}).items()},
            catalogues=list(data.get("catalogues") or []),
        )

    def files(self, kind: str, did: str) -> dict[str, bytes]:
        """A shipped default's own files, by path in its folder: an agent's or a dashboard's
        pictures (`agents/<id>/`), or a skill's files besides its SKILL.md."""
        folder = self.folder / kind / did
        if kind not in ("agents", "dashboards", "skills") or not folder.is_dir():
            return {}
        out = {}
        for path in sorted(folder.rglob("*")):
            rel = path.relative_to(folder).as_posix()
            if path.is_file() and rel != "SKILL.md" and not rel.startswith("."):
                out[rel] = path.read_bytes()
        return out

    def state(self) -> dict[str, Any]:
        s = read_json(self.state_path)
        # What was seeded of widgets before F20d is of layouts (`old_names.py`).
        s.setdefault("layouts", s.get(OLD_KIND))
        return {k: dict(s.get(k) or {}) for k in ("workflows", *KINDS)}

    def remember(self, wf_id: str, doc: dict[str, Any] | None, kind: str = "workflows") -> None:
        """Note what a seeded default looks like now (None: forget it)."""
        s = self.state()
        if doc is None:
            s[kind].pop(wf_id, None)
        else:
            s[kind][wf_id] = fingerprint(doc) if kind == "workflows" else doc_fingerprint(kind, doc)
        write_json(self.state_path, {"version": STATE_VERSION, **s})


# Kinds of default besides workflows, by folder: one JSON file each, a prompt's Markdown file or a
# skill's folder (`TEXT_KINDS`, whose documents are their files' text). Workspaces are seeded as
# saved workspaces, workspace assets (docs/editors/window/workspaces.md#adding-a-workspace).
KINDS = (
    "prompts",
    "skills",
    "agents",
    "automations",
    "dashboards",
    "layouts",
    "tasks",
    "workspaces",
)
TEXT_KINDS = ("prompts", "skills")

# The default dashboard a new install's Home shows (docs/editors/dashboard/home.md).
HOME_DASHBOARD = "home"


def normal(kind: str, doc: Any, did: str = "") -> Any:
    """A default's document as its model writes it, so copies compare equal: a prompt's or a
    skill's text with its id (`did`) in its front matter."""
    from ..agents import Agent, skill_with_id
    from ..automations import Automation
    from ..dashboards import Dashboard
    from ..layouts import Layout
    from ..tasks import TaskList

    if kind == "prompts":
        return prompts.with_id(doc, did)
    if kind == "skills":
        return skill_with_id(doc, did)
    if kind == "tasks":
        return TaskList.model_validate(doc).dump()
    if kind == "agents":
        return Agent.model_validate(doc).model_dump(mode="json")
    if kind == "dashboards":
        return Dashboard.model_validate(doc).model_dump(mode="json")
    if kind == "layouts":
        return Layout.model_validate(doc).model_dump(mode="json")
    if kind == "workspaces":
        # A saved workspace, as it's seeded and as Essentials offers it, without the file's
        # `order` and `startup` (docs/library/sharing/defaults.md).
        from .workspaces import workspace_document

        return workspace_document(doc)
    return Automation.model_validate(doc).dump()


def compared(kind: str, doc: Any) -> Any:
    """What counts when a default is compared: a dashboard's area widgets keep their editors'
    view state as it changes (docs/editors/dashboard/placements.md#area-widgets), so only which
    editor each shows counts, or using one would make the dashboard changed. A task's times and
    history are the install's own: a shipped list's tasks get them as it's seeded."""
    if kind in TEXT_KINDS:
        # What the file says, not how its front matter is laid out.
        from ..agents import parse_skill

        meta, body = prompts.parse(doc) if kind == "prompts" else parse_skill(doc)
        return [json.loads(json.dumps(meta, default=str)), body.strip()]
    out = normal(kind, doc)
    if kind == "tasks":
        for t in out["tasks"]:
            for k in ("created", "updated", "completed", "by", "history"):
                t.pop(k, None)
    if kind == "dashboards":
        for p in out["placements"]:
            if p.get("area"):
                p["area"] = {"type": p["area"]["type"]}
    return out


def doc_fingerprint(kind: str, doc: Any) -> str:
    return _hash(compared(kind, doc))


def default_name(kind: str, doc: Any) -> str:
    """What a default is called: its name, or its front matter's for a prompt or a skill."""
    if kind not in TEXT_KINDS:
        return str(doc["name"])
    from ..agents import parse_skill

    meta, _ = prompts.parse(doc) if kind == "prompts" else parse_skill(doc)
    return str(meta.get("name") or "")
