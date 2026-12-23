"""Workflow storage: one JSON file per workflow, `<id>.json`, in the `workflows/` folder
of the data directory (see `paths.py`)."""

from __future__ import annotations

import json
import os
import re
import uuid
from collections.abc import Callable, Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from . import references, revisions
from .document import Workflow
from .files.writing import write_bytes
from .messages import Said

ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


class InvalidId(Said, ValueError):
    pass


class ReadCache[T]:
    """What was read from each file, kept while the file is unchanged, so listing a folder of
    them reads only what changed. A file's time and size are checked on every use, so one
    changed by hand, or by another program, is read again."""

    def __init__(self) -> None:
        # By the path's text: hashing a Path costs several times as much.
        self._held: dict[str, tuple[tuple[int, int, int], T]] = {}

    def get(self, path: Path, read: Callable[[Path], T]) -> T | None:
        """What `read` makes of the file, read again only if it changed; None if it's gone."""
        name = str(path)
        try:
            st = os.stat(name)
        except OSError:
            self._held.pop(name, None)
            return None
        stamp = _stamp(st)
        held = self._held.get(name)
        if held is not None and held[0] == stamp:
            return held[1]
        value = read(path)
        self._held[name] = (stamp, value)
        return value

    def hold(self, path: Path, value: T) -> None:
        """`value` kept as what the file holds, just written by `write_atomic`: a new file each
        time, so its inode tells it from what was there, however soon it's changed again."""
        self._held[str(path)] = (_stamp(os.stat(path)), value)

    def forget(self, path: Path) -> None:
        """Read it again next time (after writing it: a change within the file system's clock
        tick that kept its size would otherwise go unseen)."""
        self._held.pop(str(path), None)

    def keep(self, paths: Iterable[Path], folder: Path | None = None) -> None:
        """Drop what's held for files other than these (deleted since), or with `folder` only
        what's held for its files, for a cache over several folders."""
        keep = {str(p) for p in paths}
        inside = str(folder) + os.sep if folder is not None else ""
        # A copy of the names, and gone already is fine: a sync endpoint's thread may list
        # the folder while another's does.
        for name in [n for n in list(self._held) if n not in keep and n.startswith(inside)]:
            self._held.pop(name, None)


def _stamp(st: os.stat_result) -> tuple[int, int, int]:
    """What tells a file's change: its time, its size, and its inode, which a file put in its
    place has a new one of."""
    return (st.st_mtime_ns, st.st_size, st.st_ino)


class WorkflowStore:
    def __init__(self, directory: Path):
        self.dir = directory
        self._summaries: ReadCache[dict[str, Any] | None] = ReadCache()
        # Told of each file it's about to change, so the watcher knows the change for JIG's own.
        self.wrote: Callable[[Path], object] = lambda _path: None

    def _path(self, wf_id: str) -> Path:
        if not ID_PATTERN.fullmatch(wf_id):
            raise InvalidId("invalid workflow id {wf_id}", wf_id=repr(wf_id))
        return self.dir / f"{wf_id}.json"

    def list(self) -> list[dict[str, Any]]:
        if not self.dir.is_dir():
            return []
        files = list(self.dir.glob("*.json"))
        self._summaries.keep(files)
        # Copies: a caller may add to what it gets.
        items = [dict(s) for f in files if (s := self._summaries.get(f, _summary)) is not None]
        return sorted(items, key=lambda i: i["updated"], reverse=True)

    def get(self, wf_id: str) -> dict[str, Any] | None:
        path = self._path(wf_id)
        return json.loads(path.read_text()) if path.is_file() else None

    def revision(self, wf_id: str) -> str:
        """The saved document's revision (`revisions.py`), `""` if there's none."""
        return revisions.of_file(self._path(wf_id))

    def put(self, workflow: Workflow) -> None:
        # Under `held`, as every write is, so none lands between another's revision check and its
        # write (docs/architecture/operations/how-it-works.md#whole-document-writes).
        path = self._path(workflow.id)
        with revisions.held:
            self.dir.mkdir(parents=True, exist_ok=True)
            self.wrote(path)
            write_atomic(path, json.dumps(workflow.dump(), indent=2))
            self._summaries.forget(path)

    def delete(self, wf_id: str) -> bool:
        path = self._path(wf_id)
        with revisions.held:
            self._summaries.forget(path)
            if not path.is_file():
                return False
            self.wrote(path)
            path.unlink()
            return True


def _summary(path: Path) -> dict[str, Any] | None:
    """A workflow file as listed, or None if it can't be read."""
    try:
        data = json.loads(path.read_text())
        updated = path.stat().st_mtime
    except (OSError, ValueError):  # not JSON, or not text
        return None
    groups = data.get("groups") if isinstance(data.get("groups"), dict) else {}
    root = groups.get(data.get("root")) or {}
    asset = root.get("asset") if isinstance(root.get("asset"), dict) else None
    return {
        "id": path.stem,
        "name": data.get("name", path.stem),
        "locked": bool(data.get("locked")),
        "updated": datetime.fromtimestamp(updated, UTC).isoformat(),
        # What the root is for, whether it's an asset, and its catalogue (an asset's is in its
        # metadata), for pickers and the Resource Manager.
        "usage": root.get("usage") or "workflow",
        "asset": asset is not None,
        "catalogue": (asset or {}).get("catalogue") if asset else data.get("catalogue"),
        "description": (asset or {}).get("description") or "",
        "preview": (asset or {}).get("preview") or "",
        # Its root group's id, for its link key, and an asset's tags, for Find Anything.
        "root": str(data.get("root") or "root"),
        "tags": [str(t) for t in (asset or {}).get("tags") or [] if isinstance(t, str)],
    }


def safe_name(name: str) -> str:
    """A file name from an id: letters, digits, `-` and `_`, up to 64 characters."""
    return "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in name)[:64] or "_"


def read_json(path: Path) -> dict[str, Any]:
    """A JSON object from a file; empty if it's missing or unreadable."""
    try:
        data = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def write_atomic(path: Path, text: str, mode: int | None = None) -> None:
    """Write a file atomically: a crash never leaves it half-written. Each write has its own
    temporary file, so two writes of the same file at once (endpoints run in worker threads)
    don't collide: the last to finish wins. `mode` makes the file with those permissions, so it's
    never readable by others even for a moment (`account.json`)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        if mode is None:
            tmp.write_text(text)
        else:
            with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode), "w") as f:
                f.write(text)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def write_json(path: Path, data: Any, mode: int | None = None) -> None:
    """Write JSON atomically (`write_atomic`)."""
    write_atomic(path, json.dumps(data, indent=2), mode)


# ── Pictures (agents', dashboards', chats', the window's) ────────────────────────

PICTURE_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
}
# Pictures larger than this aren't copied.
PICTURE_LIMIT = 20 * 1024 * 1024


def copy_picture(folder: Path, slot: str, source: Path) -> str:
    """Copy a picture into `folder`, atomically; returns its file name, `<slot>-<id><ext>`, the id
    its content's as a reference's (`references.content_id`; one copied before has 12
    characters). Named by its content, so replacing a picture keeps the old one (for undo) until
    it's swept."""
    ext = source.suffix.lower()
    if ext not in PICTURE_TYPES:
        kinds = ", ".join(PICTURE_TYPES)
        raise ValueError(f"{source.name} isn't a picture JIG shows ({kinds})")
    if source.stat().st_size > PICTURE_LIMIT:
        raise ValueError(f"{source.name} is larger than {PICTURE_LIMIT // (1024 * 1024)} MB")
    data = source.read_bytes()
    name = f"{slot}-{references.content_id(data)}{ext}"
    if not (folder / name).exists():
        write_bytes(folder / name, data)
    return name


def picture_in(folder: Path, name: str) -> Path | None:
    """A picture file in `folder` by its name, never a path outside it."""
    if not name or name != Path(name).name or name.startswith("."):
        return None
    path = folder / name
    return path if path.is_file() else None


def sweep_pictures(folder: Path, slots: tuple[str, ...], used: set[str | None]) -> None:
    """Delete the pictures in `folder` that aren't `used`, which were kept only for undo."""
    if not folder.is_dir():
        return
    for f in folder.iterdir():
        if f.is_file() and f.stem.split("-")[0] in slots and f.name not in used:
            f.unlink(missing_ok=True)


def pictures_named(folder: Path, texts: list[Path]) -> set[str]:
    """The pictures in `folder` whose names appear in any of the `texts` (JSON files that name
    them, wherever in the document they are)."""
    if not folder.is_dir():
        return set()
    names = {f.name for f in folder.iterdir() if f.is_file()}
    used: set[str] = set()
    for path in texts:
        try:
            text = path.read_text()
        except OSError:
            continue
        used |= {n for n in names - used if n in text}
    return used
