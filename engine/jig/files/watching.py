"""Files and folders watched for changes, whoever made them (docs/architecture/file-watching.md).

One set of places, each kept for an owner (a window showing it, a trigger, a project), watched as
one by two notifiers (`notifier.py`): the folders alone by one, those with their subfolders by
another, each on a thread of its own, so a socket's thread pool is never held. A place that isn't
a folder (a file, or a folder not there yet) is watched through its folder, and a watched folder
deleted or come is watched again as it now is. What's heard is handed to the event loop, which
keeps what some place wants, leaves out JIG's temporary files, and marks what JIG made itself
(`made`, `writing`), with the automations whose runs made it.

Where notifications don't reach, or Linux's watches run out, the notifier polls instead, said once.
"""

from __future__ import annotations

import asyncio
import os
import re
import threading
import time
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from .notifier import Heard, Notifier

# How long a change JIG made is kept from being announced again as heard, and how long what a
# program JIG ran wrote is still its own once it has finished.
OWN_SECONDS = 5.0
AFTER_WRITING = 2.0
# JIG's temporary files (`storage.write_atomic`'s, `files.write_safely`'s and archives'), never
# news: the file they become is.
_TEMPORARY = re.compile(r"\.[0-9a-f]{8}\.tmp$|\.jig-tmp$")


@dataclass(frozen=True)
class Place:
    """A folder, with its subfolders to `depth` (0 the folder alone, -1 all of them), or a file."""

    path: Path
    depth: int = 0


class Watching:
    """The places watched, by owner, and what's heard in them, given to `heard` on the event
    loop once `start`ed."""

    def __init__(self, polling: bool = False):
        self.polling = polling
        self.places: dict[str, tuple[Place, ...]] = {}
        self.heard: Callable[[list[Heard]], None] | None = None
        self.said: Callable[[str], object] = lambda _message: None
        # Told on the loop each time a notifier has been made, so what `opened` has changed.
        self.newly_opened: Callable[[], None] | None = None
        self.loop: asyncio.AbstractEventLoop | None = None
        self._notifiers: dict[bool, Notifier] = {}
        # What's wanted, worked out as the places change: files (and folders not there), folders
        # alone, deeper folders.
        self._files: set[Path] = set()
        self._flat: set[Path] = set()
        self._deep: dict[Path, int] = {}
        # What JIG changed itself, and whether it announced it: until when it's its own, and the
        # automations whose runs did; and what's being written now (`writing`).
        self._own: dict[tuple[Path, bool], tuple[float, frozenset[str]]] = {}
        self._writing: dict[object, tuple[tuple[Path, ...], frozenset[str]]] = {}
        self._lock = threading.Lock()

    # ── The places ────────────────────────────────────────────────────────────

    def set(self, owner: str, places: Iterable[Place]) -> None:
        """An owner's places, in place of what it had; none drops it."""
        found = tuple(dict.fromkeys(places))
        if found == self.places.get(owner, ()):
            return
        if found:
            self.places[owner] = found
        else:
            self.places.pop(owner, None)
        self._changed()

    def drop(self, owner: str) -> None:
        self.set(owner, ())

    def owners(self, path: Path) -> list[str]:
        """Whose places a path is in."""
        return [o for o, places in self.places.items() if any(_inside(path, p) for p in places)]

    def _changed(self) -> None:
        files: set[Path] = set()
        flat: set[Path] = set()
        deep: dict[Path, int] = {}
        for places in self.places.values():
            for p in places:
                if not p.path.is_dir():
                    # Its folder, as a file saved by replacing it is a new file, and a folder not
                    # there yet is heard as it comes.
                    files.add(p.path)
                elif p.depth == 0:
                    flat.add(p.path)
                else:
                    was = deep.get(p.path, 0)
                    deep[p.path] = -1 if -1 in (was, p.depth) else max(was, p.depth)
        self._files, self._flat, self._deep = files, flat, deep
        if self.loop is not None:
            folders = flat | {f.parent for f in files}
            self._notifier(False).want(sorted(str(p) for p in folders - set(deep)))
            self._notifier(True).want(sorted(str(p) for p in deep))

    def _notifier(self, recursive: bool) -> Notifier:
        found = self._notifiers.get(recursive)
        if found is None:
            found = self._notifiers[recursive] = Notifier(recursive, self)
            found.start()
        return found

    def renew(self) -> None:
        """Watch the same places afresh: a folder deleted and made again isn't watched any more
        (Delete Everything's)."""
        self._changed()
        for n in list(self._notifiers.values()):
            n.renew()

    def check(self) -> None:
        """From a notifier's thread, once it's made: if a place became a folder, or stopped
        being one, it's watched as it now is, on the loop."""
        loop = self.loop
        if loop is not None and not loop.is_closed():
            loop.call_soon_threadsafe(self._check)

    def _check(self) -> None:
        places = {p.path for ps in self.places.values() for p in ps}
        roots = self._flat | set(self._deep)
        came = [Heard("created", p) for p in places if p in self._files and p.is_dir()]
        gone = [Heard("deleted", p) for p in places if p in roots and not p.is_dir()]
        if came or gone:
            # Unheard, as it happened before it could be: said to what watches it all the same.
            self._deliver(came + gone)
        for n in list(self._notifiers.values()):
            if not n.failed and any(p not in n.opened and os.path.isdir(p) for p in n.wanted):
                n.renew()
        if self.newly_opened is not None:
            self.newly_opened()

    def opened(self) -> set[str]:
        """The folders being watched now: a place set a moment ago may not be yet."""
        return {p for n in list(self._notifiers.values()) for p in n.opened}

    def wanted(self, path: Path) -> bool:
        """Whether a change at `path` is in a place watched."""
        if path in self._files or path.parent in self._flat or path in self._flat:
            return True
        for folder, depth in self._deep.items():
            if path == folder:
                return True
            if path.is_relative_to(folder) and (
                depth < 0 or len(path.relative_to(folder).parts) <= depth + 1
            ):
                return True
        return False

    # ── JIG's own changes ─────────────────────────────────────────────────────

    def made(
        self,
        *paths: Path,
        by: frozenset[str] = frozenset(),
        told: bool = True,
        seconds: float | None = None,
    ) -> None:
        """Paths JIG has just changed: what's heard at them, or inside them, for a moment is its
        own, made `by` these automations' runs, and not news when JIG `told` of it itself."""
        now = time.monotonic()
        until = now + (OWN_SECONDS if seconds is None else seconds)
        with self._lock:
            for p in paths:
                was = self._own.get((p, told))
                if was is not None and was[0] >= now:
                    self._own[(p, told)] = (max(until, was[0]), by | was[1])
                else:
                    self._own[(p, told)] = (until, by)

    @contextmanager
    def writing(self, *paths: Path, by: frozenset[str] = frozenset()) -> Iterator[None]:
        """While a program JIG runs may write in `paths`, and AFTER_WRITING once it's done: what's
        heard there is made `by` these automations' runs, though still news, as JIG can't say
        what changed."""
        key = object()
        with self._lock:
            self._writing[key] = (paths, by)
        try:
            yield
        finally:
            with self._lock:
                del self._writing[key]
            self.made(*paths, by=by, told=False, seconds=AFTER_WRITING)

    def made_by(self, path: Path) -> frozenset[str]:
        """The automations whose runs JIG is still counting a change at `path` as made by."""
        found = self._theirs(path, time.monotonic())
        return found[0] if found else frozenset()

    def _theirs(self, path: Path, now: float) -> tuple[frozenset[str], bool] | None:
        """Whether JIG made a change heard at `path`: None if not, else the automations whose
        runs did and whether JIG told of it. Looked up by the path and each folder above it, so
        a batch of thousands heard after as many written costs no more than a few (H133)."""
        by: frozenset[str] = frozenset()
        told: bool | None = None
        with self._lock:
            for p in (path, *path.parents):
                for said in (True, False):
                    found = self._own.get((p, said))
                    if found is None or found[0] < now:
                        continue
                    by, told = by | found[1], said if told is None else told and said
            for paths, who in self._writing.values():
                if any(path == p or path.is_relative_to(p) for p in paths):
                    by, told = by | who, False
        return None if told is None else (by, told)

    def _expire(self, now: float) -> None:
        """Forget JIG's own changes whose moment has passed."""
        with self._lock:
            for key in [k for k, (until, _) in self._own.items() if until < now]:
                del self._own[key]

    # ── Running ──────────────────────────────────────────────────────────────

    def start(self, heard: Callable[[list[Heard]], None], said: Callable[[str], object]) -> None:
        """Watch from now on, on this event loop."""
        self.heard = heard
        self.loop = loop = asyncio.get_running_loop()
        # Said from a notifier's thread too, so on the loop.
        self.said = lambda message: loop.call_soon_threadsafe(said, message)
        self._changed()

    def stop(self) -> None:
        notifiers, self._notifiers = list(self._notifiers.values()), {}
        self.loop = None
        for n in notifiers:
            n.stop()
        for n in notifiers:
            n.join(timeout=2)

    def poll(self, why: str) -> None:
        """Notifications failed, the watches most likely ran out: poll from now on, said once."""
        if self.polling:
            return
        self.polling = True
        # Linux's inotify runs out of watches (one a folder), or of instances (one a notifier,
        # shared with every program the user runs), each with its own setting.
        many = "os error 24" in why or "Too many open files" in why
        setting = "max_user_instances" if many else "max_user_watches"
        self.said(
            "Too many folders to be told of their changes, so they're looked at every second "
            f"instead ({why}). On Linux, raising fs.inotify.{setting} lets JIG be told."
        )

    def deliver(self, batch: list[Heard]) -> None:
        """From a notifier's thread: what it heard, to the event loop."""
        loop = self.loop
        if loop is not None and not loop.is_closed():
            loop.call_soon_threadsafe(self._deliver, batch)

    def _deliver(self, batch: list[Heard]) -> None:
        self._roots_heard(batch)
        now = time.monotonic()
        self._expire(now)
        found: list[Heard] = []
        for h in batch:
            if not self.wanted(h.path) or _TEMPORARY.search(h.path.name):
                continue
            if any(_TEMPORARY.search(p) for p in h.path.parent.parts):
                continue
            theirs = self._theirs(h.path, now)
            found.append(Heard(h.change, h.path, *theirs) if theirs else h)
        if found and self.heard is not None:
            self.heard(sorted(found, key=lambda h: str(h.path)))

    def _roots_heard(self, batch: list[Heard]) -> None:
        """A watched folder deleted, or one not there come, is watched again as it now is: a
        folder deleted and made again isn't watched any more."""
        roots = self._flat | set(self._deep)
        came = any(h.path in self._files and h.path.is_dir() for h in batch)
        gone = any(h.path in roots and h.change == "deleted" for h in batch)
        if gone:
            self.renew()
        elif came:
            self._changed()


def _inside(path: Path, place: Place) -> bool:
    if path == place.path:
        return True
    if not path.is_relative_to(place.path):
        return False
    depth = len(path.relative_to(place.path).parts) - 1
    return place.depth < 0 or depth <= place.depth
