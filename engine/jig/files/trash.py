"""JIG's trash (docs/editors/file-browser/trash.md): what's deleted in JIG is moved into a trash
folder, with a record of where it came from and when, and kept there until it's restored, deleted
for good, or swept 30 days on.

A trash folder ("bin") holds each item as `<id>/<its name>` beside its record, `<id>.json`. The
record is written first and the item moved after it, so an item is never in a bin without one;
a record whose item is missing is passed over, and swept. The bins are the data folder's
(`Paths.trash`) and the files folder's own (`Paths.files_trash`), for when the files folder is on
another disk or volume than the data folder (Docker's). An item goes into the first bin it can
be renamed into, which is instant whatever its size; one on another disk than both is copied
into the data folder's and then removed, up to `COPY_LIMIT`, and past it is refused
(`OnlyForGood`): the editor asks whether to delete it for good instead."""

from __future__ import annotations

import contextlib
import errno
import json
import os
import shutil
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from .changing import guard, remove
from .writing import numbered

# How long an item is kept, in seconds.
KEPT_DAYS = 30
KEPT_FOR = KEPT_DAYS * 24 * 3600
# The most copied into the trash from another disk, in bytes.
COPY_LIMIT = 1 << 30
# The most entries of a folder looked at to show its size: past it, it's shown without one,
# since a move into the trash is quick whatever's inside.
SIZED = 100_000
# A record whose item never arrived (an engine stopped mid-copy) is swept after this.
STRAY_FOR = 24 * 3600


class OnlyForGood(Exception):
    """What can't go to the trash, only be deleted for good, and why (`reason`): it's `in` the
    trash already, it `holds` a bin, or it's on another disk and too `big` to copy."""

    def __init__(self, reason: str, path: Path):
        super().__init__(f"{path.name} can only be deleted for good ({reason})")
        self.reason = reason
        self.path = path


def _record_file(bin: Path, id: str) -> Path:
    return bin / f"{id}.json"


def _item(bin: Path, record: dict[str, Any]) -> Path:
    return bin / record["id"] / record["name"]


def _one_part(text: Any) -> bool:
    """Whether `text` is a single name within a folder, which can't climb out of it."""
    return (
        isinstance(text, str)
        and text not in ("", ".", "..")
        and "\0" not in text
        and not any(s and s in text for s in ("/", os.sep, os.altsep))
    )


def _record(bin: Path, id: str) -> dict[str, Any] | None:
    """The record `id` of a bin, its item there; None for anything else, such as one written
    by hand to reach outside its own folder: a bin in the files folder is where runs write."""
    if not _one_part(id):
        return None
    try:
        record = json.loads(_record_file(bin, id).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(record, dict) or record.get("id") != id:
        return None
    source = record.get("from")
    if not _one_part(record.get("name")) or not isinstance(source, str):
        return None
    folder, item = bin / id, _item(bin, record)
    if not os.path.isabs(source) or not (item.exists() or item.is_symlink()):
        return None
    real = os.path.join(os.path.realpath(bin), id)
    if folder.is_symlink() or os.path.realpath(folder) != real:
        return None
    # A link is moved as itself, wherever it points.
    if not item.is_symlink() and os.path.realpath(item) != os.path.join(real, record["name"]):
        return None
    return record


def _inside(path: Path, folder: Path) -> bool:
    a, b = os.path.abspath(path), os.path.abspath(folder)
    return a == b or a.startswith(b.rstrip(os.sep) + os.sep)


def in_trash(path: Path, bins: list[Path]) -> bool:
    """Whether `path` is a bin or in one: deleting it there is for good."""
    return any(_inside(path, b) for b in bins)


def _size_within(path: Path, limit: int) -> bool:
    """Whether a file or folder takes `limit` bytes or fewer, walked with a stack and stopped as
    soon as it's past."""
    total = 0
    stack = [path]
    while stack:
        p = stack.pop()
        try:
            st = p.lstat()
        except OSError:
            continue
        total += st.st_size
        if total > limit:
            return False
        if p.is_dir() and not p.is_symlink():
            with contextlib.suppress(OSError), os.scandir(p) as it:
                stack.extend(Path(e.path) for e in it)
    return True


def _folder_size(path: Path) -> int | None:
    """What a folder's files take, in bytes; None past `SIZED` entries."""
    total = seen = 0
    stack: list[str] = [os.fspath(path)]
    while stack:
        with contextlib.suppress(OSError), os.scandir(stack.pop()) as it:
            for e in it:
                seen += 1
                if seen > SIZED:
                    return None
                if e.is_dir(follow_symlinks=False):
                    stack.append(e.path)
                else:
                    with contextlib.suppress(OSError):
                        total += e.stat(follow_symlinks=False).st_size
    return total


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _forget(bin: Path) -> None:
    """A bin changed here: read it again next time, even within its time's last tick."""
    with _cache_lock:
        _cache.pop(bin, None)


def _write_record(bin: Path, record: dict[str, Any]) -> None:
    _forget(bin)
    part = bin / f"{record['id']}.json.part"
    part.write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
    part.replace(_record_file(bin, record["id"]))


def _drop(bin: Path, id: str) -> None:
    """A record and its folder gone, whatever's left in it."""
    _forget(bin)
    if not _one_part(id):  # `..` would be the folder the bin is in
        return
    _record_file(bin, id).unlink(missing_ok=True)
    folder = bin / id
    if folder.is_dir() and not folder.is_symlink():
        shutil.rmtree(folder, ignore_errors=True)


def put(
    path: Path, bins: list[Path], contents: bool, pointers: dict[str, list[str]] | None = None
) -> dict[str, Any]:
    """Move a file or folder into the trash, the first bin it renames into, else copied into the
    first; its record, with `pointers` (the projects' paths into it, to put back on restoring)."""
    guard(path)
    if not path.exists() and not path.is_symlink():
        raise FileNotFoundError(f"Nothing at {path}")
    if in_trash(path, bins):
        raise OnlyForGood("in", path)
    if any(_inside(b, path) for b in bins):
        raise OnlyForGood("holds", path)
    folder = path.is_dir() and not path.is_symlink()
    if folder and not contents and any(path.iterdir()):
        raise OSError(f"{path.name} isn't empty. Turn on Folder Contents to delete it all")
    st = path.lstat()
    record: dict[str, Any] = {
        "id": uuid.uuid4().hex,
        "name": path.name,
        "from": os.path.abspath(path),
        "deleted": _now(),
        "kind": "folder" if folder else "link" if path.is_symlink() else "file",
        "size": _folder_size(path) if folder else st.st_size,
        "pointers": pointers or {},
    }
    for bin in bins:
        if _rename_into(path, bin, record):
            _forget(bin)  # its item's arrival changes only the item's folder's time
            return {**record, "bin": str(bin)}
    if not _size_within(path, COPY_LIMIT):
        raise OnlyForGood("big", path)
    bin = bins[0]
    bin.mkdir(parents=True, exist_ok=True)
    (bin / record["id"]).mkdir()
    _write_record(bin, record)
    # Under another name until it's whole, so a copy under way isn't listed, or emptied.
    part = bin / record["id"] / f"{record['id']}.part"
    try:
        if folder:
            shutil.copytree(path, part, symlinks=True)
        else:
            shutil.copy2(path, part, follow_symlinks=False)
        os.replace(part, _item(bin, record))
    except BaseException:
        _drop(bin, record["id"])
        raise
    _forget(bin)
    # Only once it's all in the trash; what can't be removed stays, and says so.
    remove(path)
    return {**record, "bin": str(bin)}


def _rename_into(path: Path, bin: Path, record: dict[str, Any]) -> bool:
    """Into `bin` by renaming, which is instant: False when it's on another disk or volume."""
    try:
        bin.mkdir(parents=True, exist_ok=True)
        (bin / record["id"]).mkdir()
    except OSError:
        return False
    _write_record(bin, record)
    try:
        os.rename(path, _item(bin, record))
    except OSError as e:
        _drop(bin, record["id"])
        if e.errno == errno.EXDEV:
            return False
        raise
    return True


# ── Reading ──────────────────────────────────────────────────────────────

_cache: dict[Path, tuple[int, list[dict[str, Any]]]] = {}
_cache_lock = threading.Lock()


def _read_bin(bin: Path) -> list[dict[str, Any]]:
    """A bin's records whose items are there, kept while the bin is unchanged (its time): a
    trash of thousands is read once."""
    try:
        mtime = bin.stat().st_mtime_ns
    except OSError:
        return []
    with _cache_lock:
        kept = _cache.get(bin)
        if kept and kept[0] == mtime:
            return kept[1]
    out: list[dict[str, Any]] = []
    names: list[str] = []
    with contextlib.suppress(OSError), os.scandir(bin) as it:
        names = [e.name for e in it]
    have = set(names)
    for name in names:
        if not name.endswith(".json"):
            continue
        id = name[: -len(".json")]
        if id not in have or (record := _record(bin, id)) is None:
            continue
        out.append({**record, "bin": str(bin)})
    with _cache_lock:
        _cache[bin] = (mtime, out)
    return out


def listing(bins: list[Path]) -> list[dict[str, Any]]:
    """Everything in the trash, the latest deleted first, each with its `bin`."""
    out = [r for b in bins for r in _read_bin(b)]
    return sorted(out, key=_deleted_at, reverse=True)


def find(bins: list[Path], id: str) -> dict[str, Any]:
    for bin in bins:
        if (record := _record(bin, id)) is not None:
            return {**record, "bin": str(bin)}
    raise FileNotFoundError(f"Nothing in the trash has the id {id}")


# ── Restoring and deleting ───────────────────────────────────────────────


def restore(record: dict[str, Any]) -> Path:
    """Put an item back where it came from, making the folders it was in. Something there now
    is kept, and the item numbered beside it (`notes.001.txt`), as Number names a save."""
    bin = Path(record["bin"])
    item = _item(bin, record)
    target = Path(record["from"])
    if target.exists() or target.is_symlink():
        target = numbered(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.rename(item, target)
    except OSError as e:
        if e.errno != errno.EXDEV:
            raise
        shutil.move(item, target)
    _drop(bin, record["id"])
    return target


def erase(record: dict[str, Any]) -> None:
    """Delete an item from the trash for good."""
    _drop(Path(record["bin"]), record["id"])


def _deleted_at(record: dict[str, Any]) -> float:
    try:
        return datetime.fromisoformat(str(record.get("deleted"))).timestamp()
    except ValueError:
        return 0.0


def sweep(bins: list[Path], kept: float = KEPT_FOR) -> int:
    """Delete for good what's been in the trash longer than `kept` seconds (0: everything, Empty
    Trash), and what an engine stopped part way left, after `STRAY_FOR` whatever `kept` is,
    since a move into the trash may be under way; how many items went."""
    now = time.time()
    gone = 0
    for bin in bins:
        listed = {r["id"]: r for r in _read_bin(bin)}
        for r in listed.values():
            if now - _deleted_at(r) >= kept:
                erase(r)
                gone += 1
        # A record without its item, or a folder without its record, past a day.
        strays: list[os.DirEntry[str]] = []
        with contextlib.suppress(OSError), os.scandir(bin) as it:
            strays = [
                e
                for e in it
                if e.name.removesuffix(".json").removesuffix(".json.part") not in listed
            ]
        for e in strays:
            with contextlib.suppress(OSError):
                if now - e.stat(follow_symlinks=False).st_mtime >= STRAY_FOR:
                    _drop(bin, e.name.removesuffix(".json.part").removesuffix(".json"))
                    Path(e.path).unlink(missing_ok=True)
    return gone
