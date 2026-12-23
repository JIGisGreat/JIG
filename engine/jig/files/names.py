"""Files and folders by name, for Find Anything
(docs/architecture/operations/window.md#find-anything): each folder searched is walked once and its
names kept, so a search as the user types reads no disk. A folder's names are walked again once a
change inside it is announced (`changed`: JIG's own, and what's heard where something watches),
before it's searched, or in the background once AGE has passed, the kept names answering meanwhile,
for what nothing watched. Nothing is watched for this alone: a whole tree's watches would come out
of the user's share (docs/architecture/file-watching.md).

A walk keeps to DEPTH folders down and MOST names, nearest first, leaves out hidden files and
folders (as the File Browser does unless asked) and SKIPPED, and doesn't follow a link to a
folder, so it ends."""

from __future__ import annotations

import asyncio
import os
import time
from collections import deque
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from .paths import is_hidden

# How far down a folder is walked, and how many names it keeps at most, nearest first.
DEPTH = 6
MOST = 20_000
# How long a folder's names are kept before they're walked again, changes or not.
AGE = 60.0
# How many folders' names are kept past a search, the least lately searched dropped first;
# never one the search just read, so more roots than this aren't each walked every time (B81).
FOLDERS = 32
# Folders of thousands of files no one looks for by name.
SKIPPED = frozenset({"node_modules", "__pycache__"})


@dataclass(frozen=True)
class Named:
    """A file or folder found: its name, the folder it's in, and whether it's a folder."""

    name: str
    folder: str
    is_folder: bool

    @property
    def path(self) -> str:
        return os.path.join(self.folder, self.name)


@dataclass
class Listing:
    """A folder's names as walked, when (`at`), whether it stopped at MOST (`cut`), and whether
    something inside changed since (`stale`)."""

    names: list[Named]
    at: float
    cut: bool = False
    stale: bool = False


def walk(root: str, depth: int = DEPTH, most: int = MOST) -> tuple[list[Named], bool]:
    """The files and folders in `root` to `depth` folders down, nearest first, at most `most`, and
    whether there were more. A folder that can't be read is passed over."""
    out: list[Named] = []
    todo: deque[tuple[str, int]] = deque([(root, 0)])
    while todo:
        folder, level = todo.popleft()
        try:
            with os.scandir(folder) as it:
                entries = sorted(it, key=lambda e: e.name)
        except OSError:
            continue
        for e in entries:
            try:
                # Windows' hidden attribute is in the entry's stat, which it already holds.
                st = e.stat(follow_symlinks=False) if os.name == "nt" else None
                if is_hidden(e, st) or e.name in SKIPPED:
                    continue
                is_folder = e.is_dir()
                if is_folder and level + 1 < depth and not e.is_symlink():
                    todo.append((e.path, level + 1))
            except OSError:
                continue
            if len(out) >= most:
                return out, True
            out.append(Named(e.name, folder, is_folder))
    return out, False


def _inside(path: str, folder: str) -> bool:
    return path == folder or path.startswith(folder.rstrip(os.sep) + os.sep)


class Names:
    """Folders' names as walked, each walked again once it's stale or old; `clock` for tests."""

    def __init__(self, clock: Callable[[], float] = time.monotonic):
        self.clock = clock
        self._kept: dict[str, Listing] = {}
        self._walks: dict[str, asyncio.Task[Listing]] = {}

    async def under(self, root: str) -> Listing:
        """`root`'s names: walked now the first time or once something changed in it, so what
        was just made is found; otherwise as kept, walked again in the background once older
        than AGE."""
        kept = self._kept.pop(root, None)
        if kept is not None:
            self._kept[root] = kept  # the most lately searched last
            if not kept.stale:
                if self.clock() - kept.at > AGE:
                    self._walk(root)
                return kept
            running = self._walks.get(root)
            if running is not None:
                # Begun before the change (a walk begun clears `stale`), so another after it.
                await asyncio.shield(running)
        return await asyncio.shield(self._walk(root))

    def trim(self, searched: Iterable[str]) -> None:
        """Drop the least lately searched folders' names past FOLDERS, but not those just
        `searched`."""
        keep = set(searched)
        for root in [r for r in self._kept if r not in keep][: max(0, len(self._kept) - FOLDERS)]:
            del self._kept[root]

    def _walk(self, root: str) -> asyncio.Task[Listing]:
        running = self._walks.get(root)
        if running is not None:
            return running
        at = self.clock()
        if root in self._kept:
            self._kept[root].stale = False  # a change from now on makes it stale again

        async def go() -> Listing:
            try:
                names, cut = await asyncio.to_thread(walk, root)
                listing = Listing(names, at, cut)
                old = self._kept.pop(root, None)
                listing.stale = old is not None and old.stale
                self._kept[root] = listing
                return listing
            finally:
                self._walks.pop(root, None)

        task = asyncio.get_running_loop().create_task(go())
        self._walks[root] = task
        return task

    def changed(self, paths: Iterable[str]) -> None:
        """Something changed at `paths`: the folders they're in are walked again when next
        searched. From any thread."""
        for p in paths:
            for root, listing in list(self._kept.items()):
                if _inside(p, root):
                    listing.stale = True

    def forget(self) -> None:
        """Drop every folder's names (Delete Everything)."""
        self._kept.clear()
