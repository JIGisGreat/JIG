"""Paths and folders: resolving what a user gives, describing an entry, listing a folder, and the
browser's Places (docs/editors/file-browser/README.md)."""

from __future__ import annotations

import os
import re
import stat
import threading
import unicodedata
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path
from typing import Any

from .reading import mime_of
from .refused import no_nul
from .types import parse_types

# A recursive listing stops here rather than taking the engine down on `/`. A folder's own
# entries are listed however many there are, a page at a time (`list_page`): one folder can't be
# made smaller.
MAX_ENTRIES = 50_000
# How many entries Load Folder and `GET /api/files` list unless asked for more (0: all).
LIST_LIMIT = 1000

SHOW = ("all", "files", "folders")


def resolve(base: Path, path: str | os.PathLike[str]) -> Path:
    """A user-given path: `~` expanded, a relative path taken from `base` (the files folder). A
    relative path that starts with the files folder's own name (files/notes) is an error saying
    to leave it off, unless the files folder has a folder of that name: a model writes that
    meaning the files folder, and a save or a new folder would make files/files/notes."""
    no_nul(path)
    p = Path(path).expanduser()
    if p.is_absolute():
        return p
    if p.parts[:1] == (base.name,) and not (base / base.name).exists():
        inside = Path(*p.parts[1:]).as_posix() if len(p.parts) > 1 else ""
        fix = f"give {inside!r}" if inside else "leave it empty for the files folder itself"
        raise ValueError(
            f"there's no folder {str(base / base.name)!r}: relative paths start in the files "
            f"folder, so {fix}"
        )
    return base / p


def join(base: Path, folder: str, name: str) -> Path:
    """A folder and a file name, as Load File and the save nodes take them. Either may be empty,
    and a name that's a path (absolute, or with folders) works too, inside the folder."""
    folder_path = resolve(base, folder) if folder.strip() else base
    if not name.strip():
        return folder_path
    if not folder.strip():
        return resolve(base, name)
    no_nul(name)
    p = Path(name).expanduser()
    return p if p.is_absolute() else folder_path / p


def overlaps(path: Path, other: Path, holding: bool = False) -> bool:
    """Whether `path` is `other` or inside it, or, with `holding`, a folder `other` is in: as
    given and with links followed, so a link to it is it too."""
    mine = {Path(os.path.abspath(path)), Path(os.path.realpath(path))}
    theirs = {Path(os.path.abspath(other)), Path(os.path.realpath(other))}
    return any(
        a.is_relative_to(b) or (holding and b.is_relative_to(a)) for a in mine for b in theirs
    )


def _time(t: float) -> str:
    return datetime.fromtimestamp(t).astimezone().isoformat(timespec="seconds")


def is_hidden(entry: os.DirEntry | Path, st: os.stat_result | None = None) -> bool:
    """Dot files, and on Windows files with the hidden attribute."""
    if entry.name.startswith("."):
        return True
    attrs = getattr(st, "st_file_attributes", 0) if st else 0
    return bool(attrs & getattr(stat, "FILE_ATTRIBUTE_HIDDEN", 0))


def extension(name: str) -> str:
    """The extension without its dot: `notes.md` → `md`. Dot files have none (`.bashrc`)."""
    stem, dot, ext = name.rpartition(".")
    return ext if dot and stem else ""


# The most a name from outside takes, in UTF-8: under the 255 bytes most file systems hold, with
# room for a number a save adds (`.001`) and the temporary name written first.
NAME_BYTES = 200
# What Windows refuses in a name, and a folder's separators.
_REFUSED_CHARACTERS = re.compile(r'[<>:"|?*/\\]')
# Joiners that scripts and emoji need, kept though they're format characters.
_JOINERS = {"\u200c", "\u200d"}


def safe_file_name(name: str, fallback: str = "file") -> str:
    """A name given from outside (a mail's attachment, a download) as one a file here can have:
    its last part only; control characters and invisible format ones (bidi overrides, which
    show `invoice‮gpj.exe` as `invoiceexe.jpg`, and zero-width ones) taken out; what Windows
    refuses made `_`; no dot or space at its start or end, so it isn't hidden; and cut to
    NAME_BYTES, its extension kept. `fallback` when nothing's left."""
    name = name.replace("\\", "/").rsplit("/", 1)[-1]
    name = "".join(
        c for c in name if c in _JOINERS or unicodedata.category(c) not in ("Cc", "Cf", "Cs")
    )
    name = _REFUSED_CHARACTERS.sub("_", name).strip(" .")
    if len(name.encode()) > NAME_BYTES:
        ext = extension(name)
        suffix = f".{ext}" if ext and len(ext.encode()) <= 16 else ""
        stem = name[: len(name) - len(suffix)] if suffix else name
        room = NAME_BYTES - len(suffix.encode())
        stem = stem.encode()[:room].decode(errors="ignore").rstrip(" .")
        name = stem + suffix
    return name or fallback


def _kind(st: os.stat_result) -> str:
    if stat.S_ISDIR(st.st_mode):
        return "folder"
    return "file" if stat.S_ISREG(st.st_mode) else "other"


def describe(
    path: Path, st: os.stat_result | None = None, items: bool = True, sniff: bool = True
) -> dict[str, Any]:
    """A file's or folder's metadata, as the nodes' Metadata outputs and the browser show it.
    `items` counts a folder's entries (one more directory read). `sniff` reads the start of a
    file whose extension no table knows to tell whether it's text (`reading.mime_of`); a listing
    leaves it off, one open per entry, and the editor asks about a file when it needs to."""
    lst = path.lstat() if st is None else st
    link = stat.S_ISLNK(lst.st_mode)
    try:
        st = path.stat() if link else lst
    except OSError:  # a link to nothing
        st = lst
    kind = _kind(st)
    name = path.name or str(path)
    info: dict[str, Any] = {
        "path": str(path),
        "name": name,
        "folder": str(path.parent),
        "stem": name[: -len(extension(name)) - 1] if extension(name) else name,
        "extension": extension(name) if kind == "file" else "",
        "kind": kind,
        "size": st.st_size if kind == "file" else None,
        "modified": _time(st.st_mtime),
        "created": _time(getattr(st, "st_birthtime", st.st_ctime)),
        "accessed": _time(st.st_atime),
        "hidden": is_hidden(path, st),
        "link": link,
        "readonly": not os.access(path, os.W_OK),
        "mime": mime_of(path, name, bool(extension(name)), sniff) if kind == "file" else "",
    }
    if link:
        info["target"] = os.readlink(path)
    if kind == "folder" and items:
        try:
            with os.scandir(path) as it:
                info["items"] = sum(1 for _ in it)
        except OSError:
            info["items"] = None
    return info


def info(path: Path) -> dict[str, Any]:
    """Metadata, or `{"exists": False}` for a path with nothing there."""
    try:
        return {"exists": True, **describe(path)}
    except FileNotFoundError:
        return {"exists": False, "path": str(path), "name": path.name}


def list_folder(
    folder: Path,
    show: str = "all",
    types: str | Iterable[str] = "",
    exclude_types: bool = False,
    hidden: bool = False,
    recursive: bool = False,
) -> list[dict[str, Any]]:
    """A folder's entries, all of them (`list_page` for the filters and a page of them)."""
    return list_page(folder, show, types, exclude_types, hidden, recursive)[0]


def list_page(
    folder: Path,
    show: str = "all",
    types: str | Iterable[str] = "",
    exclude_types: bool = False,
    hidden: bool = False,
    recursive: bool = False,
    offset: int = 0,
    limit: int = 0,
) -> tuple[list[dict[str, Any]], int]:
    """A page of a folder's entries, folders first, then by name as people read numbers
    (`name_key`: file2 before file10), and how many there are in all.

    - `show`: `all`, `files` or `folders`.
    - `types`: extensions to keep (or with `exclude_types`, to leave out). They filter files
      only; folders are kept when they're shown. One that names every type (`all`) is no
      filter either way (`Operations.list_folder` refuses it with `exclude_types`).
    - `hidden`: include dot files and hidden files.
    - `recursive`: everything below too, each entry's `relative` path from `folder`. Links to
      folders aren't followed, so a link back up can't loop, and it stops past MAX_ENTRIES.
    - `offset` and `limit`: the page, `limit` 0 for all from `offset`. A plain listing is put
      in order from its names alone, kept while the folder is unchanged, and only the page's
      entries are described, so the first page of a folder of 200,000 comes quickly and the
      pages after it are the same order.
    """
    if show not in SHOW:
        raise ValueError(f"Show must be one of {', '.join(SHOW)}, not {show!r}")
    if not folder.exists():
        raise FileNotFoundError(f"No folder at {folder}")
    if not folder.is_dir():
        raise NotADirectoryError(f"{folder} is a file, not a folder")
    if offset < 0 or limit < 0:
        raise ValueError("Offset and Limit can't be below 0")
    wanted = parse_types(types)
    if recursive:
        found = _walk_below(folder, show, wanted, exclude_types, hidden)
        return found[offset : offset + limit if limit else None], len(found)
    order = _ordered(folder, show, wanted, exclude_types, hidden)
    out: list[dict[str, Any]] = []
    for name in order[offset : offset + limit if limit else None]:
        path = folder / name
        try:
            item = describe(path, path.lstat(), items=False, sniff=False)
        except OSError:  # gone since it was read, or not ours to look at
            continue
        item["relative"] = name
        out.append(item)
    return out, len(order)


_DIGITS = re.compile(r"(\d+)")


def name_key(name: str) -> tuple[Any, ...]:
    """A name's place in a listing, near the editor's own sorting (`localeCompare` with numbers
    and without case or accents): its letters folded, each run of digits as a number."""
    if name.isascii():
        folded = name.lower()
    else:
        folded = "".join(
            c for c in unicodedata.normalize("NFKD", name) if not unicodedata.combining(c)
        ).casefold()
    return tuple(int(p) if i % 2 else p for i, p in enumerate(_DIGITS.split(folded)))


# The order of the folders listed lately, while each is unchanged (its time, to the nanosecond):
# the pages after the first take it rather than reading and sorting the folder again.
_ORDERS: dict[tuple[Any, ...], list[str]] = {}
_ORDERS_KEPT = 4
_ORDERS_LOCK = threading.Lock()


def _ordered(
    folder: Path, show: str, wanted: set[str], exclude_types: bool, hidden: bool
) -> list[str]:
    """The names a plain listing shows, in order, found from the folder's entries without
    describing them: a folder from the entry's type (a link's target), hidden from the name (and
    on Windows its attributes, which the entry has already)."""
    key = (str(folder), folder.stat().st_mtime_ns, show, frozenset(wanted), exclude_types, hidden)
    with _ORDERS_LOCK:
        kept = _ORDERS.get(key)
    if kept is not None:
        return kept
    rows: list[tuple[bool, tuple[Any, ...], str]] = []
    with os.scandir(folder) as it:
        for e in it:
            try:
                is_folder = e.is_dir()
                windows = e.stat(follow_symlinks=False) if os.name == "nt" else None
            except OSError:
                continue
            if not hidden and is_hidden(e, windows):
                continue
            if show == "files" and is_folder or show == "folders" and not is_folder:
                continue
            if wanted and not is_folder and (extension(e.name).lower() in wanted) == exclude_types:
                continue
            rows.append((not is_folder, name_key(e.name), e.name))
    rows.sort()
    names = [r[2] for r in rows]
    with _ORDERS_LOCK:
        _ORDERS[key] = names
        while len(_ORDERS) > _ORDERS_KEPT:
            _ORDERS.pop(next(iter(_ORDERS)))
    return names


def _walk_below(
    folder: Path, show: str, wanted: set[str], exclude_types: bool, hidden: bool
) -> list[dict[str, Any]]:
    """Everything in `folder` and below, each folder's contents after it, depth first."""
    out: list[dict[str, Any]] = []
    # Explicit stack: folder trees can be deep.
    stack: list[tuple[Path, str]] = [(folder, "")]
    while stack:
        current, prefix = stack.pop()
        try:
            with os.scandir(current) as it:
                entries = sorted(it, key=lambda e: (name_key(e.name), e.name))
        except PermissionError:
            if current == folder:
                raise
            continue
        found: list[dict[str, Any]] = []
        below: list[tuple[Path, str]] = []
        for e in entries:
            try:
                lst = e.stat(follow_symlinks=False)
            except OSError:
                continue
            if not hidden and is_hidden(e, lst):
                continue
            item = describe(Path(e.path), lst, items=False, sniff=False)
            item["relative"] = prefix + e.name
            is_folder = item["kind"] == "folder"
            if is_folder and not item["link"]:
                below.append((Path(e.path), item["relative"] + "/"))
            if show == "files" and is_folder or show == "folders" and not is_folder:
                continue
            if wanted and not is_folder and (item["extension"].lower() in wanted) == exclude_types:
                continue
            found.append(item)
        found.sort(key=lambda i: i["kind"] != "folder")  # stable: names stay sorted
        out.extend(found)
        if len(out) > MAX_ENTRIES:
            raise ValueError(
                f"{folder} has more than {MAX_ENTRIES:,} entries below it. "
                "Turn Recursive off or pick a smaller folder"
            )
        stack.extend(reversed(below))
    return _tree_order(out)


def _tree_order(entries: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Sort a recursive listing so each folder is followed by what's in it."""

    def key(item: dict[str, Any]) -> list[tuple[int, tuple[Any, ...], str]]:
        parts = item["relative"].split("/")
        # Within a folder: subfolders first, then files, each by name.
        return [(0, name_key(p), p) for p in parts[:-1]] + [
            (0 if item["kind"] == "folder" else 1, name_key(parts[-1]), parts[-1])
        ]

    return sorted(entries, key=key)


def places(files: Path, app: Path) -> list[dict[str, str]]:
    """Where the browser's Places start (docs/editors/file-browser/browsing.md#layout): Home, the
    files folder, where the user's work goes; App, where JIG keeps itself; the user's own home,
    named for them (by its path if that's home), unless it's one of those (in Docker it's App); and
    the filesystem's roots."""
    out = [
        {"id": "files", "name": "Home", "path": str(files), "icon": "lucide:house"},
        {"id": "app", "name": "App", "path": str(app), "icon": "lucide:box"},
    ]
    home = Path.home()
    if home not in (files, app):
        # One called home would read as a second Home, the files folder: its path tells it apart.
        name = home.name if home.name and home.name.lower() != "home" else str(home)
        out.append({"id": "home", "name": name, "path": str(home), "icon": "lucide:user"})
    if os.name == "nt":
        for letter in "CDEFGHIJKLMNOPQRSTUVWXYZ":
            if os.path.exists(f"{letter}:\\"):
                out.append(
                    {
                        "id": f"drive-{letter}",
                        "name": f"{letter}:",
                        "path": f"{letter}:\\",
                        "icon": "lucide:hard-drive",
                    }
                )
    else:
        out.append({"id": "root", "name": "Computer", "path": "/", "icon": "lucide:hard-drive"})
    return out
