"""Writing files atomically, and what a save does when its file is there
(docs/editors/file-browser/nodes.md#saving)."""

from __future__ import annotations

import os
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from ..names import numbered_name, unique_name
from .paths import extension
from .reading import encode
from .refused import NAME_MAX, Taken, TooLong


def check_target(target: Path, overwrite: bool) -> None:
    """Refuse to write a file over a folder, or over a file without `overwrite`."""
    if target.is_dir():
        raise IsADirectoryError(f"{target} is a folder")
    if target.exists() and not overwrite:
        raise Taken(target)


def write_bytes(target: Path, data: bytes, overwrite: bool = True) -> Path:
    """Write a file atomically (a temporary file renamed over it), making folders as needed."""
    check_target(target, overwrite)
    fd, tmp = temporary(target)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        publish(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)
    return target


def temporary(target: Path) -> tuple[int, Path]:
    """A new hidden file beside `target`, making its folder, for writing before `publish`
    renames it over `target`: an open descriptor and its path. A name of its own, so two writes
    to one file at once can't trip over each other's."""
    if len(os.fsencode(target.name)) > NAME_MAX:
        raise TooLong(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    # Its name cut short, so a long name that fits makes a temporary file whose name does too.
    start = os.fsencode(target.name)[:80].decode(errors="ignore")
    try:
        fd, name = tempfile.mkstemp(prefix=f".{start}.", suffix=".jig-tmp", dir=target.parent)
    except OSError as e:
        raise _on(target, e) from e
    return fd, Path(name)


def _on(target: Path, e: OSError) -> OSError:
    """A write's error, naming the file being written rather than the temporary one."""
    return OSError(e.errno, e.strerror, str(target))


def publish(tmp: Path, target: Path) -> None:
    """A temporary file written beside `target` renamed over it, with the permissions it had or
    a new file's."""
    try:
        if target.exists():  # keep the file's permissions; mkstemp makes it private
            shutil.copymode(target, tmp)
        else:
            tmp.chmod(0o666 & ~UMASK)
        tmp.replace(target)
    except OSError as e:
        raise _on(target, e) from e


def _read_umask() -> int:
    # Only readable by setting it, so it's read once, at import, before threads write files.
    mask = os.umask(0o022)
    os.umask(mask)
    return mask


UMASK = _read_umask()


def write_text(target: Path, text: str, overwrite: bool = True, encoding: str = "utf-8") -> Path:
    return write_bytes(target, encode(text, encoding), overwrite)


# What a save does when its file is already there (docs/editors/file-browser/nodes.md#saving).
IF_EXISTS = ("overwrite", "number", "append", "prepend", "error")


# What a save that writes a whole new file does when its file is there (Download File, Save Media):
# Save Text's choices, but for adding to it.
REPLACE = ("overwrite", "number", "error")


def check_replace(target: Path, if_exists: str) -> None:
    """Refuse a whole new file at `target` when it's a folder, or there and `if_exists` is
    error. Called again just before it's put in place, for a file made meanwhile."""
    if target.is_dir():
        raise IsADirectoryError(f"{target} is a folder")
    if target.exists() and if_exists == "error":
        raise FileExistsError(f"{target} exists and If Exists is Error")


@dataclass
class Listed:
    """A list's files saved so far, each numbered (Save Image's), and the number the next
    looks from, so a long list doesn't count from 1 for each file."""

    paths: set[Path] = field(default_factory=set)
    next: int = 1


def numbered(
    target: Path,
    padding: int = 3,
    delimiter: str = ".",
    listed: Listed | None = None,
    on_disk: bool = True,
) -> Path:
    """The first free name numbered as Blender numbers a copy: `notes.txt` → `notes.001.txt`,
    and `notes.001.txt` → `notes.002.txt` (a number of another width is part of the name, so
    `notes_2026.txt` → `notes_2026_001.txt`). `target` itself when it's free.

    A list's files (`listed`) are each numbered, the first too, so `shot.png` is
    `shot.001.png`, `shot.002.png`…; with `on_disk` off, a file that's there doesn't count as
    taken, so saving the list again names its files the same."""
    if any(c in delimiter for c in "/\\\0"):
        raise ValueError(f"A delimiter can't hold a slash: {delimiter!r}")
    ext = extension(target.name)
    suffix = f".{ext}" if ext else ""
    stem = target.name[: -len(suffix)] if suffix else target.name

    def taken(s: str) -> bool:
        path = target.with_name(s + suffix)
        return (listed is not None and path in listed.paths) or (on_disk and path.exists())

    if listed is None:
        return target.with_name(unique_name(stem, taken, padding, delimiter, exact=True) + suffix)
    name, n = numbered_name(stem, taken, padding, delimiter, exact=True, start=listed.next)
    found = target.with_name(name + suffix)
    listed.paths.add(found)
    listed.next = n + 1
    return found


def joined(earlier: str, later: str, separator: str = "") -> str:
    """Two texts as Append and Prepend join them: the later on a line of its own, or with the
    separator on a line of its own and a blank line either side."""
    if not earlier or not later:
        return earlier + later
    if not separator:
        return earlier + ("" if earlier.endswith("\n") else "\n") + later
    return f"{earlier.rstrip(chr(10))}\n\n{separator.strip(chr(10))}\n\n{later.lstrip(chr(10))}"


def destination(source: Path, folder: Path | None, name: str) -> Path:
    """Where a copy or move goes: into `folder` (default: the source's own) as `name` (default:
    the source's name)."""
    return (folder or source.parent) / (name.strip() or source.name)
