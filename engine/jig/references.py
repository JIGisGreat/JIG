"""What the cache keeps by its content and passes as a reference, `<kind>:<id>`
(docs/graph/images/image-values.md#references): images (`image:`, `images.py`), Media's recipes
(`media:`, `media/references.py`), geometry (`geometry:`, `geometry/store.py`), materials
(`material:`, `materials/store.py`), and the image nodes' conditionings and latents (`tensor:`,
`tensors.py`). The id is the first 16 characters of the content's SHA-256, so the same content is
kept once and a reference never names two.

What's kept is temporary: `Kept.sweep` keeps what something uses, setting its time to now, and
deletes the rest once it's gone an hour unused (docs/graph/images/image-values.md#kept-while-used);
`Kept.sweep_unused` is the engine's, asking what's used just before it deletes.
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import os
import re
import time
from collections.abc import Callable, Iterable
from pathlib import Path
from stat import S_ISREG

from . import made
from .files.writing import write_bytes

ID_LENGTH = 16
ID = re.compile(r"[0-9a-f]{16}")
# Every kind's reference anywhere in a text.
REFERENCE = re.compile(r"(?:image|media|tensor|geometry|material):[0-9a-f]{16}(?![0-9a-f])")
# How long what nothing uses is kept.
KEEP_SECONDS = 60 * 60


def content_id(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:ID_LENGTH]


def ref_id(value: str, prefix: str) -> str | None:
    """The id of a reference with `prefix`, spaces around it ignored, or None if `value` isn't
    one."""
    value = value.strip()
    if not value.startswith(prefix):
        return None
    found = value[len(prefix) :]
    return found if ID.fullmatch(found) else None


def ids_in(text: str, prefix: str) -> set[str]:
    """The ids of every reference with `prefix` in a text: a cache entry's JSON, a run's events."""
    if prefix not in text:
        return set()
    return set(re.findall(re.escape(prefix) + r"([0-9a-f]{16})(?![0-9a-f])", text))


def refs_in(text: str) -> set[str]:
    """Every reference of any kind in a text, whole (`image:<id>`)."""
    return set(REFERENCE.findall(text)) if ":" in text else set()


class Kept:
    """A cache folder of files named by their content's id."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder

    def write(self, path: Path, data: bytes) -> None:
        """Keep `data` as `path`, written atomically (`files.writing`); one already kept has its
        time set to now, as if it had just been made."""
        if path.is_file():
            self.touch(path)
            return
        write_bytes(path, data)
        made.wrote(path)  # a zone's pass's, let go when nothing names it (`made.py`)

    def find(self, found: str, also: Iterable[Path] = ()) -> Path | None:
        """The file of an id: in the cache, then the folders in `also` (a chat's)."""
        raise NotImplementedError

    def size(self, found: str) -> int:
        """The size of an id's file in this folder, 0 when it isn't here (a resource's, a
        chat's, or gone): what the result cache counts for naming it."""
        path = self.find(found)
        if path is None or path.parent != self.folder:
            return 0
        try:
            return path.stat().st_size
        except OSError:
            return 0

    def copy(self, ids: Iterable[str], folder: Path) -> None:
        """Keep a copy of each id's file in `folder` (a chat's), so it outlives the cache's."""
        for found in ids:
            path = self.find(found)
            if path is None or (folder / path.name).is_file():
                continue
            with contextlib.suppress(OSError):
                folder.mkdir(parents=True, exist_ok=True)
                (folder / path.name).write_bytes(path.read_bytes())

    def sweep(self, used: set[str], now: float | None = None) -> int:
        """Set the time of the `used` files to now and delete the others not used for
        KEEP_SECONDS; returns how many were deleted. Writes left unfinished go too."""
        now = time.time() if now is None else now
        files, old = self._scan(now - KEEP_SECONDS)
        gone = self._drop([p for p in old if p.stem not in used], now - KEEP_SECONDS)
        self._mark([p for p in files if p.stem in used], now)
        return gone

    async def sweep_unused(self, in_use: Callable[[], set[str]]) -> int:
        """`sweep`, with what's used asked for on the event loop: the folder is read in a thread,
        then `in_use` is taken and the old files it doesn't name deleted together, so a run can't
        name one in between (F2br); the used files' times are set in a thread after."""
        now = time.time()
        files, old = await asyncio.to_thread(self._scan, now - KEEP_SECONDS)
        used = in_use()
        gone = self._drop([p for p in old if p.stem not in used], now - KEEP_SECONDS)
        await asyncio.to_thread(self._mark, [p for p in files if p.stem in used], now)
        return gone

    def _scan(self, cutoff: float) -> tuple[list[Path], list[Path]]:
        """The folder's files, and those of them last used before `cutoff`."""
        files: list[Path] = []
        old: list[Path] = []
        if not self.folder.is_dir():
            return files, old
        for path in self.folder.iterdir():
            try:
                stat = path.stat()
            except OSError:
                continue
            if S_ISREG(stat.st_mode):
                files.append(path)
                if stat.st_mtime < cutoff:
                    old.append(path)
        return files, old

    @staticmethod
    def _drop(paths: list[Path], cutoff: float) -> int:
        """Delete each of `paths` still last used before `cutoff`, one kept again since being
        left; returns how many went."""
        gone = 0
        for path in paths:
            try:
                if path.stat().st_mtime < cutoff:
                    path.unlink()
                    gone += 1
            except OSError:
                pass
        return gone

    def _mark(self, paths: list[Path], now: float) -> None:
        for path in paths:
            self.touch(path, now)

    def touch(self, path: Path, now: float | None = None) -> None:
        """Set the time of one of the cache's files, as used; other folders' files are left."""
        if path.parent != self.folder:
            return
        made.seen(path)
        with contextlib.suppress(OSError):
            os.utime(path, None if now is None else (now, now))
