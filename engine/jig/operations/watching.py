"""Files and folders watched for changes made outside JIG (docs/architecture/file-watching.md): what
windows show, projects' files' folders and JIG's own folders; what's heard announced as JIG's own
changes are, projects' pointers following a file moved outside JIG, and a workflow, prompt or skill
changed outside JIG announced as that thing's change; and what JIG changed itself, by whom, for
file triggers (`file_triggers.py`)."""

from __future__ import annotations

import json
import os
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from typing import Any

from .. import files
from ..document import Workflow
from ..prompts.files import read_prompt
from ..storage import ID_PATTERN
from .base import Cause, Invalid, OperationsBase

# A change heard from outside JIG, as `describe` would give it.
OUTSIDE: Cause = {"kind": "outside", "text": "outside JIG"}
# The most places one window shows at once (its browsers' folders, open tree folders and files).
MAX_SHOWN = 256


class WatchOps(OperationsBase):
    @cached_property
    def watching(self) -> files.Watching:
        """The places watched, started by the app; JIG_WATCH_POLLING is read once, here. An
        operation that changes files tells it what it changed (`made`), so it isn't heard again."""
        return files.Watching(self.engine_settings().watch_polling)

    def start_watching(self) -> None:
        """Watch from now on (the app's start-up), with what can't be watched said in Info."""
        if self.watching.polling:
            self.log.info(
                "Files are watched for changes by looking at them every second (JIG_WATCH_POLLING)",
                source="jig",
            )
        self.watching.start(self._heard, lambda message: self.log.warning(message, source="jig"))
        self.store.wrote = self.prompts.wrote = self.skills.wrote = self.watching.made
        self.listeners.add(self._projects_changed)
        self.listeners.add(self._reset)
        self.watch_own()
        self.watch_projects()

    def stop_watching(self) -> None:
        self.listeners.discard(self._projects_changed)
        self.listeners.discard(self._reset)
        self.watching.stop()

    def watch_shown(self, window: str, paths: list[str]) -> None:
        """The folders and files a window shows, watched until it shows others or its events
        socket closes (`unwatch_shown`). Not an operation on the user's data, so no node."""
        places: list[files.Place] = []
        for p in paths[:MAX_SHOWN]:
            try:
                places.append(files.Place(self.path(p)))
            except (Invalid, OSError, ValueError):
                continue
        self.watching.set(f"shown:{window}", places)

    def unwatch_shown(self, window: str) -> None:
        self.watching.drop(f"shown:{window}")

    def _wrote_files(self, cause: Cause | None, *paths: Path) -> None:
        """Tell the watcher what an operation changed, as it's announced: what's heard there for
        a moment is JIG's own, made by the automations behind `cause`, which file triggers
        need (docs/architecture/file-watching.md#the-trigger)."""
        self.watching.made(*paths, by=self._automations_behind(cause))

    @contextmanager
    def _writing(self, cause: Cause | None, *paths: Path) -> Iterator[None]:
        """Around a program JIG runs (Run Command, Python Script, git), which may write anywhere
        in `paths` while it runs: what's heard there is made by the automations behind `cause`,
        so their triggers don't start again, and still announced, as JIG can't say what."""
        with self.watching.writing(*paths, by=self._automations_behind(cause)):
            yield

    def _automations_behind(self, cause: Cause | None) -> frozenset[str]:
        """The automation whose run `cause` is, or whose run started it, through the runs
        between (Run Workflow's), as far as they're still kept."""
        source = (cause or {}).get("source")
        seen: set[str] = set()
        while isinstance(source, dict):
            if source.get("kind") == "automation" and source.get("id"):
                return frozenset([str(source["id"])])
            parent = source.get("run") if source.get("kind") == "run" else None
            if not parent or parent in seen or self.runs is None:
                break
            seen.add(parent)
            run = self.runs.runs.get(parent)
            source = run.source if run is not None else None
        return frozenset()

    def _heard(self, heard: list[files.Heard]) -> None:
        """Changes JIG didn't announce itself, from outside it or from a program it ran,
        announced as its own are: the paths and their folders, so what shows them follows
        (docs/architecture/operations/how-it-works.md#keeping-views-current). File triggers hear
        JIG's own too."""
        outside = [h for h in heard if not h.told]
        if outside:
            touched = {h.path for h in outside}
            folders = sorted({str(p.parent) for p in touched} | {str(p) for p in touched})
            self._changed("files", paths=folders, by=dict(OUTSIDE))
            self._own_heard(outside)
            self._projects_heard(outside)
        self._file_triggers_heard(heard)

    # ── JIG's own folders: workflows, prompts and skills ────────────────────────

    def watch_own(self, afresh: bool = False) -> None:
        """The workflows, prompts and skills folders, always watched, made if they're missing so
        they can be; `afresh` after Delete Everything emptied and made them again."""
        own = (self.paths.workflows, self.paths.prompts, self.paths.skills)
        for d in own:
            d.mkdir(parents=True, exist_ok=True)
        # A skill's folder and the files in it.
        self.watching.set("own", [files.Place(own[0]), files.Place(own[1]), files.Place(own[2], 1)])
        if afresh:
            self.watching.renew()

    def _reset(self, event: dict[str, Any]) -> None:
        """A listener: after Delete Everything, JIG's folders are watched afresh, on the loop."""
        loop = self.watching.loop
        if event.get("what") == "reset" and loop is not None:
            loop.call_soon_threadsafe(self.watch_own, True)

    def _own_heard(self, heard: list[files.Heard]) -> None:
        """A workflow, prompt or skill changed outside JIG, announced as JIG announces its own
        change to it, so an open workflow reloads, or warns before saving over it, and lists
        follow (each store reads a file again once its time or size changed). One that can't be
        read is said in Info."""
        assets = False
        for path, change in {h.path: h.change for h in heard}.items():
            there, ours = path.exists(), ID_PATTERN.fullmatch(path.stem)
            if path.name.startswith("."):
                continue
            if ours and path.parent == self.paths.workflows and path.suffix == ".json":
                action = "saved" if there else "deleted"
                self._changed("workflow", id=path.stem, action=action, by=dict(OUTSIDE))
                self._unreadable(path, "workflow")
            elif ours and path.parent == self.paths.prompts and path.suffix == ".md":
                found = read_prompt(path)
                key = found.key if found else f"prompt:{path.stem}"
                action = "deleted" if not there else "created" if change == "created" else "saved"
                self._changed("prompt", key=key, action=action, by=dict(OUTSIDE))
                self._unreadable(path, "prompt")
                assets = True
            elif path.parent == self.paths.skills or (
                path.name == "SKILL.md" and path.parent.parent == self.paths.skills
            ):
                self._unreadable(path if path.name == "SKILL.md" else path / "SKILL.md", "skill")
                assets = True
        if assets:
            self._changed("assets", by=dict(OUTSIDE))

    def _unreadable(self, path: Path, kind: str) -> None:
        """Say in Info that a file changed outside JIG can't be read, and why, when it can't."""
        try:
            text = path.read_text()
            if kind == "workflow":
                Workflow.model_validate(json.loads(text))
            return
        except (FileNotFoundError, IsADirectoryError, NotADirectoryError):
            return
        except (OSError, ValueError) as e:  # not allowed, not text, not JSON, not a workflow
            why = str(e).splitlines()[0]
        self.log.warning(
            f"The {kind} file {path} was changed outside JIG and can't be read: {why}",
            source="jig",
        )

    # ── Projects' files (docs/library/projects.md#what-a-project-is) ─────────────

    @cached_property
    def _pointed(self) -> _Pointers:
        return _Pointers()

    def watch_projects(self) -> None:
        """Projects' files' and folders' folders, watched while a project points into them; made
        again whenever projects change."""
        self._pointed.due = False
        paths = sorted({x for r in self.projects.all().values() for x in r.paths})
        self._pointed.files = {x: _identity(x) for x in paths}
        self.watching.set("projects", [files.Place(Path(x).parent) for x in paths])

    def _projects_changed(self, event: dict[str, Any]) -> None:
        """A listener: projects changed (from any thread), so their places are worked out again,
        on the loop, once however many changes came together."""
        loop = self.watching.loop
        if event.get("what") not in ("projects", "reset") or loop is None or self._pointed.due:
            return
        self._pointed.due = True
        loop.call_soon_threadsafe(self.watch_projects)

    def _projects_heard(self, heard: list[files.Heard]) -> None:
        """A pointer's file gone and the same file come elsewhere in one batch is a move outside
        JIG, which the pointers follow; one gone or back otherwise only shows as missing or not,
        announced to what lists the project's items."""
        pointed = self._pointed.files
        if not pointed:
            return
        gone = {
            str(h.path): pointed[str(h.path)]
            for h in heard
            if h.change == "deleted" and pointed.get(str(h.path)) and not os.path.lexists(h.path)
        }
        came = {str(h.path): _identity(str(h.path)) for h in heard if h.change != "deleted"}
        moved: dict[str, str] = {}
        for path, found in came.items():
            source = next((g for g, was in gone.items() if was == found), None)
            if source is not None and path not in pointed:
                moved[source] = path
                del gone[source]
        for source, target in moved.items():
            self._files_moved(Path(source), Path(target), dict(OUTSIDE))
        back = {p for p, found in came.items() if p in pointed and pointed[p] is None and found}
        for p, found in came.items():
            if p in pointed:
                pointed[p] = found
        for p in gone:
            pointed[p] = None
        shown = back | set(gone)
        if not shown:
            return
        for r in self.projects.all().values():
            if shown & set(r.paths):
                self._changed("projects", key=r.key, action="items", by=dict(OUTSIDE))


@dataclass
class _Pointers:
    """Every path a project or collection points to, with the file there (its device and inode)
    to know it again once moved, or None while it's missing; and whether they're to be read
    again."""

    files: dict[str, tuple[int, int] | None] = field(default_factory=dict)
    due: bool = False


def _identity(path: str) -> tuple[int, int] | None:
    """The file at `path`, as its device and inode, or None when there's none."""
    try:
        st = os.stat(path, follow_symlinks=False)
    except OSError:
        return None
    return st.st_dev, st.st_ino
