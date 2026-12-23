"""The File changed trigger's files (docs/architecture/file-watching.md#the-trigger): which files a
trigger takes, its folder as last seen (each file's size and time, by its path from the folder),
what changed between two looks, and the event data a change carries."""

from __future__ import annotations

import os
from datetime import datetime
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any

from .documents import Trigger

# Partial downloads and Office's lock files, never a file a trigger takes.
PARTIAL = (".part", ".partial", ".crdownload", ".download", ".tmp")
# The most files a trigger keeps as last seen; past it, a change while the engine was down is
# found only among these.
MOST_KNOWN = 100_000

# A file as last seen: its size and modification time.
Seen = tuple[int, float]


def patterns(t: Trigger) -> list[str]:
    """The trigger's globs, lower-case: any name when there are none."""
    return [g.strip().lower() for g in t.pattern.split(",") if g.strip()]


def takes_name(t: Trigger, name: str, globs: list[str] | None = None) -> bool:
    """Whether a file's name is one the trigger takes: not hidden or partly written, and matching
    a glob, ignoring case."""
    low = name.lower()
    if name.startswith((".", "~$")) or low.endswith(PARTIAL):
        return False
    globs = patterns(t) if globs is None else globs
    return not globs or any(fnmatchcase(low, g) for g in globs)


def relative(t: Trigger, folder: Path, path: Path) -> str | None:
    """A path's place in the trigger's folder ("a.pdf", "sub/a.pdf"), or None when it's outside
    it, deeper than its depth, or in a hidden folder."""
    if not path.is_relative_to(folder) or path == folder:
        return None
    parts = path.relative_to(folder).parts
    if t.depth >= 0 and len(parts) - 1 > t.depth:
        return None
    if any(p.startswith(".") for p in parts[:-1]):
        return None
    return "/".join(parts)


def seen(path: Path) -> Seen | None:
    """A file's size and time, or None when it isn't a file."""
    try:
        st = path.stat()
    except OSError:
        return None
    if not os.path.isfile(path):
        return None
    return st.st_size, st.st_mtime


def scan(t: Trigger, folder: Path, start: Path | None = None) -> dict[str, Seen]:
    """The files the trigger takes in its folder, or in `start` inside it, to its depth, walked
    with a stack; MOST_KNOWN at most. OSError when the folder itself can't be read, as for one
    not there, so it isn't taken for empty."""
    found: dict[str, Seen] = {}
    globs = patterns(t)
    first = start or folder
    stack = [first]
    while stack and len(found) < MOST_KNOWN:
        here = stack.pop()
        try:
            entries = list(os.scandir(here))
        except OSError:
            if here == first:
                raise
            continue
        for e in entries:
            path = Path(e.path)
            rel = relative(t, folder, path)
            if rel is None:
                continue
            try:
                if e.is_dir(follow_symlinks=False):
                    if not e.name.startswith(".") and (t.depth < 0 or rel.count("/") < t.depth):
                        stack.append(path)
                    continue
                if not e.is_file() or not takes_name(t, e.name, globs):
                    continue
                st = e.stat()
            except OSError:
                continue
            found[rel] = (st.st_size, st.st_mtime)
            if len(found) >= MOST_KNOWN:
                break
    return found


def differences(was: dict[str, Seen], now: dict[str, Seen]) -> list[tuple[str, str, float | None]]:
    """What changed between two looks, as (change, path from the folder, the file's time; None
    for one deleted): oldest first, the deleted last."""
    out: list[tuple[str, str, float | None]] = []
    for rel, (size, mtime) in now.items():
        old = was.get(rel)
        if old is None:
            out.append(("created", rel, mtime))
        elif tuple(old) != (size, mtime):
            out.append(("changed", rel, mtime))
    out.sort(key=lambda c: c[2] or 0.0)
    out += [("deleted", rel, None) for rel in sorted(set(was) - set(now))]
    return out


def event_data(path: Path, change: str, at: float) -> dict[str, Any]:
    """What a firing carries, for From trigger bindings."""
    when = datetime.fromtimestamp(at).astimezone().isoformat(timespec="seconds")
    return {
        "path": str(path),
        "folder": str(path.parent),
        "name": path.name,
        "change": change,
        "time": when,
    }
