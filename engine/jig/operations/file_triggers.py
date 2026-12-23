"""The File changed trigger (docs/architecture/file-watching.md#the-trigger): automations run for
files created, changed or deleted in a folder.

Each enabled automation's File changed triggers have their folders watched (owner "triggers"),
and each keeps its folder's files as last seen, their sizes and times, in `file-triggers.json`.
What's heard there, from outside JIG or from JIG, but not from the automation's own runs (the
watcher knows whose they are, `WatchOps._wrote_files` and `_writing`), waits until the file has
stayed the same for SETTLE seconds, there or gone, and is then compared with what was last seen:
created, changed, deleted, or neither. As the engine starts, each folder is looked at again, and
what changed while it was down follows the trigger's `missed`; a folder not there keeps its files
as last seen until it comes, and what's different then is heard. A trigger that's new, changed or
enabled again starts from its folder as it is, and looks at it again once it's being watched, a
moment later, so what changed in between is heard."""

from __future__ import annotations

import asyncio
import contextlib
import json
import time
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from typing import Any

from .. import automations, files
from ..automations import file_changes as fc
from ..storage import read_json, write_atomic
from .base import Invalid, OperationsBase

# How long a file must stay the same size and time to be written, and how often waiting files
# are looked at; how often the files as last seen are saved, at most.
SETTLE = 2.0
LOOK = 0.5
SAVE_EVERY = 5.0
# The most runs for changes while the engine was down, the latest.
MOST_MISSED = 100


@dataclass
class _Watched:
    """A trigger being watched: its automation's id, the trigger, and its folder."""

    automation: str
    trigger: automations.Trigger
    folder: Path


@dataclass
class _Waiting:
    """A file heard, waiting to stop growing: as last looked at, since when, and whether only
    its automation's own runs changed it."""

    seen: fc.Seen | None
    since: float
    quiet: bool


@dataclass
class FileTriggers:
    # Each trigger's spec (its folder, pattern and depth) and files as last seen, by trigger id.
    state: dict[str, dict[str, Any]] = field(default_factory=dict)
    watched: dict[str, _Watched] = field(default_factory=dict)
    # Folders not there, looked at again once they are; folders heard deleted or made, looked at
    # again; triggers whose folder wasn't there as the engine started, so what changed while it
    # was down is still to be found.
    missing: set[Path] = field(default_factory=set)
    again: set[Path] = field(default_factory=set)
    unseen: set[str] = field(default_factory=set)
    # Folders a trigger started from before they were watched (`Watching.opened`), looked at
    # again once they are.
    unopened: set[Path] = field(default_factory=set)
    waiting: dict[tuple[str, str], _Waiting] = field(default_factory=dict)
    wake: asyncio.Event = field(default_factory=asyncio.Event)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    saving: asyncio.Lock = field(default_factory=asyncio.Lock)
    task: asyncio.Task | None = None
    due: bool = False
    dirty: bool = False
    saved: float = 0.0


class FileTriggerOps(OperationsBase):
    @cached_property
    def file_triggers(self) -> FileTriggers:
        found = read_json(self.paths.file_triggers).get("triggers") or {}
        state = {
            tid: {"spec": s.get("spec"), "files": {k: tuple(v) for k, v in s["files"].items()}}
            for tid, s in found.items()
            if isinstance(s, dict) and isinstance(s.get("files"), dict)
        }
        return FileTriggers(state=state)

    async def start_file_triggers(self) -> None:
        """The app's start-up, once watching: what changed while JIG was down, then watch."""
        ft = self.file_triggers
        self.listeners.add(self._file_triggers_changed)
        self.watching.newly_opened = self._file_trigger_folders_opened
        await self._look_at_file_triggers(startup=True)
        ft.task = asyncio.create_task(self._file_trigger_loop())

    async def stop_file_triggers(self) -> None:
        ft = self.file_triggers
        self.listeners.discard(self._file_triggers_changed)
        self.watching.newly_opened = None
        if ft.task is not None:
            ft.task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await ft.task
            ft.task = None
        if ft.dirty:
            await self._save_file_triggers()

    def _file_triggers_changed(self, event: dict[str, Any]) -> None:
        """A listener: automations changed (from any thread), so the triggers are looked at
        again, on the loop, once however many changes came together."""
        what, loop, ft = event.get("what"), self.watching.loop, self.file_triggers
        if what not in ("automations", "reset") or event.get("action") == "ran" or loop is None:
            return
        if what == "reset":
            ft.state, ft.waiting, ft.unseen = {}, {}, set()
        self._look_at_triggers_again(loop)

    def _file_trigger_folders_opened(self) -> None:
        """On the loop, a notifier made: the folders triggers started from before they were
        watched are looked at again now they are, as a folder come is."""
        ft, loop = self.file_triggers, self.watching.loop
        opened = {Path(p) for p in self.watching.opened()}
        now = ft.unopened & opened
        if now and loop is not None:
            ft.unopened -= now
            ft.again |= now
            self._look_at_triggers_again(loop)

    def _look_at_triggers_again(self, loop: asyncio.AbstractEventLoop) -> None:
        ft = self.file_triggers
        if not ft.due:
            ft.due = True
            loop.call_soon_threadsafe(lambda: self._in_background(self._look_at_file_triggers()))

    def _in_background(self, work: Any) -> None:
        task = asyncio.ensure_future(work)
        self.background.add(task)
        task.add_done_callback(self.background.discard)

    async def _look_at_file_triggers(self, startup: bool = False) -> None:
        """Watch the enabled triggers' folders; a trigger new or changed starts from its folder
        as it is, at start-up each finds what changed while JIG was down, and a folder come (or
        deleted and made again) has what's different in it heard."""
        ft = self.file_triggers
        async with ft.lock:
            ft.due = False
            watched: dict[str, _Watched] = {}
            for a in self.automations.items.values():
                for t in a.triggers if a.enabled else ():
                    if t.kind == "file_changed" and t.folder:
                        try:
                            watched[t.id] = _Watched(a.id, t, self.path(t.folder))
                        except Invalid:
                            continue
            ft.watched = watched
            missing = {w.folder for w in watched.values() if not w.folder.is_dir()}
            came = (ft.missing | ft.again) - missing
            ft.missing, ft.again = missing, set()
            # A folder not there is watched through its own folder (`Watching`), to hear it come.
            self.watching.set(
                "triggers", [files.Place(w.folder, w.trigger.depth) for w in watched.values()]
            )
            ft.waiting = {k: v for k, v in ft.waiting.items() if k[0] in watched}
            ft.unseen &= set(watched)
            ft.unopened &= {w.folder for w in watched.values()}
            for tid in set(ft.state) - set(watched):
                del ft.state[tid]
                ft.dirty = True
            for w in watched.values():
                await self._look_at_folder(w, startup, w.folder in came)
            if ft.waiting:
                ft.wake.set()
            if ft.dirty:
                await self._save_file_triggers()

    async def _look_at_folder(self, w: _Watched, startup: bool, came: bool) -> None:
        ft, t = self.file_triggers, w.trigger
        spec = json.dumps([str(w.folder), t.pattern, t.depth])
        kept = ft.state.get(t.id)
        same = kept is not None and kept["spec"] == spec
        if same and not (startup or came or t.id in ft.unseen):
            return
        if (startup or not same) and str(w.folder) not in self.watching.opened():
            # Looked at before it's watched: looked at again once it is, noted first, as that
            # may be while it's scanned.
            ft.unopened.add(w.folder)
        try:
            if w.folder in ft.missing:
                raise FileNotFoundError(w.folder)
            now = await asyncio.to_thread(fc.scan, t, w.folder)
        except OSError:
            # Not there (a drive not mounted), or can't be read: its files stay as last seen.
            if not same:
                ft.state[t.id], ft.dirty = {"spec": spec, "files": {}}, True
            elif startup:
                ft.unseen.add(t.id)
            return
        if not same or kept is None:
            ft.state[t.id], ft.dirty = {"spec": spec, "files": now}, True
            return
        if startup or t.id in ft.unseen:
            ft.unseen.discard(t.id)
            ft.state[t.id], ft.dirty = {"spec": spec, "files": now}, True
            self._files_while_down(w, fc.differences(kept["files"], now))
            return
        # Come, or made again: what's different is heard, and settles as any change does.
        at = time.monotonic()
        for _change, rel, _at in fc.differences(kept["files"], now):
            self._wait_for_file(t.id, rel, at, False)

    def _files_while_down(self, w: _Watched, changes: list[tuple[str, str, float | None]]) -> None:
        t = w.trigger
        missed = [c for c in changes if c[0] in t.changes]
        a = self.automations.get(w.automation)
        if not missed or a is None:
            return
        if t.missed == "run_each":
            for change, rel, at in missed[-MOST_MISSED:]:
                event = fc.event_data(w.folder / rel, change, at or time.time())
                self.automations.fire_safely(a, t, event)
        if t.missed == "skip" or len(missed) > MOST_MISSED:
            n = len(missed) if t.missed == "skip" else len(missed) - MOST_MISSED
            self._files_missed(a, t, n)

    def _files_missed(self, a: automations.Automation, t: automations.Trigger, n: int) -> None:
        what = "a file" if n == 1 else f"{n} files"
        self.log.info(
            f"Skipped “{a.name}” for {what} changed while JIG wasn't running",
            automation={"id": a.id, "name": a.name},
        )
        self.automations.record(a.id, {"at": time.time(), "status": "missed", "trigger": t.kind})
        self._changed("automations", id=a.id, action="ran")

    async def _save_file_triggers(self) -> None:
        """The files as last seen, copied on the loop and written in a thread."""
        ft = self.file_triggers
        async with ft.saving:
            ft.dirty, ft.saved = False, time.monotonic()
            state = {
                tid: {"spec": s["spec"], "files": dict(s["files"])} for tid, s in ft.state.items()
            }
            self.watching.made(self.paths.file_triggers)

            def write() -> None:
                write_atomic(self.paths.file_triggers, json.dumps({"triggers": state}))

            # A full disk costs finding what changed while JIG was down, not the runs.
            with contextlib.suppress(OSError):
                await asyncio.to_thread(write)

    # ── Changes heard ────────────────────────────────────────────────────────────

    def _file_triggers_heard(self, heard: list[files.Heard]) -> None:
        """Changes in the triggers' folders, from `_heard`: a file waits to stay the same, there
        or gone; a folder come in brings its files; a trigger's folder come or deleted is looked
        at again."""
        ft = self.file_triggers
        if not ft.watched:
            return
        now = time.monotonic()
        folders = {w.folder for w in ft.watched.values()}
        for h in heard:
            if h.path == self.paths.file_triggers:
                continue
            if h.path in folders:
                if h.change != "changed" and self.watching.loop is not None:
                    ft.again.add(h.path)
                    self._look_at_triggers_again(self.watching.loop)
                continue
            for tid, w in ft.watched.items():
                rel = fc.relative(w.trigger, w.folder, h.path)
                if rel is None or tid not in ft.state or w.folder in ft.missing:
                    continue
                own = w.automation in h.by
                if h.path.is_dir():
                    self._in_background(self._folder_heard(tid, w, h.path, own))
                elif not h.path.exists():
                    self._file_gone(w, rel, now, own)
                elif fc.takes_name(w.trigger, h.path.name):
                    self._wait_for_file(tid, rel, now, own)
        if ft.waiting:
            ft.wake.set()

    async def _folder_heard(self, tid: str, w: _Watched, folder: Path, own: bool) -> None:
        """A folder come in, or changed: its files wait, found in a thread."""
        try:
            found = await asyncio.to_thread(fc.scan, w.trigger, w.folder, folder)
        except OSError:
            return
        now = time.monotonic()
        for rel in found:
            self._wait_for_file(tid, rel, now, own)
        if found:
            self.file_triggers.wake.set()

    def _wait_for_file(self, tid: str, rel: str, now: float, own: bool) -> None:
        ft = self.file_triggers
        was = ft.waiting.get((tid, rel))
        # Once its own runs changed it, it stays theirs until it's written: a long write of
        # theirs is heard as from outside once the watcher's moment has passed.
        ft.waiting[(tid, rel)] = _Waiting(None, now, own or (was is not None and was.quiet))

    def _file_gone(self, w: _Watched, rel: str, now: float, own: bool) -> None:
        """A file deleted, or a folder with the files in it: each waits, as it may come back (a
        file saved by replacing it, a folder moved away and back)."""
        known: dict[str, fc.Seen] = self.file_triggers.state[w.trigger.id]["files"]
        for k in [k for k in known if k == rel or k.startswith(rel + "/")]:
            self._wait_for_file(w.trigger.id, k, now, own)

    def _fire_file(self, w: _Watched, rel: str, change: str, at: float) -> None:
        a = self.automations.get(w.automation)
        if a is not None and a.enabled:
            event = fc.event_data(w.folder / rel, change, at)
            self.automations.fire_safely(a, w.trigger, event)

    async def _file_trigger_loop(self) -> None:
        """Fire for the waiting files that have stayed the same, and save now and then."""
        ft = self.file_triggers
        while True:
            ft.wake.clear()
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(ft.wake.wait(), LOOK if ft.waiting else 30.0)
            self._settle_files(time.monotonic())
            if ft.dirty and time.monotonic() - ft.saved >= SAVE_EVERY:
                await self._save_file_triggers()

    def _settle_files(self, now: float) -> None:
        ft = self.file_triggers
        for key, waiting in list(ft.waiting.items()):
            tid, rel = key
            w, kept = ft.watched.get(tid), ft.state.get(tid)
            if w is None or kept is None:
                ft.waiting.pop(key, None)
                continue
            found = fc.seen(w.folder / rel)
            if found != waiting.seen:
                waiting.seen, waiting.since = found, now
                continue
            if now - waiting.since < SETTLE:
                continue
            del ft.waiting[key]
            old = kept["files"].get(rel)
            if found is None:
                if old is None:  # come and gone again
                    continue
                del kept["files"][rel]
                change, at = "deleted", time.time()
            else:
                kept["files"][rel] = found
                change = "created" if old is None else "changed" if tuple(old) != found else ""
                at = found[1]
            ft.dirty = True
            # Its own runs' changes don't run it again, whenever the watcher heard them: an
            # operation in a thread is heard as it writes, before it says what it made.
            own = waiting.quiet or w.automation in self.watching.made_by(w.folder / rel)
            if change in w.trigger.changes and not own:
                self._fire_file(w, rel, change, at)
