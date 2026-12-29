"""Exporting and importing a package's contents, and its files
(docs/library/sharing/packages.md)."""

from __future__ import annotations

import base64
import copy
import hashlib
import re
import shutil
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .. import files, prompts
from ..document import Workflow
from ..library import Library, is_linked
from ..messages import msg
from ..old_names import OLD_KIND, upgraded
from ..storage import ID_PATTERN
from .kinds import (
    DOCUMENT_KINDS,
    JSON_VERSION,
    PACKAGE,
    PROMPT,
    SINGLE,
    PackageError,
)
from .prompt_files import refuse_front
from .shapes import check_catalogues, check_workflow
from .surql import restorable
from .zip_files import Files, only
from .zips import Source, Zip

# ── Exporting ────────────────────────────────────────────────────────────────


def make_local(library: Library, wf: Workflow) -> Workflow:
    """`wf` with every linked group copied in (Blender's Make Local All), so it stands alone."""
    resolved, missing = library.resolve_workflow(wf)
    if missing:
        raise PackageError(
            "“{name}” links groups that are missing, so they can't be copied in", name=wf.name
        )
    keys = sorted(k for k in resolved.groups if is_linked(k))
    if not keys:
        return wf
    names = {
        k: f"local_{hashlib.sha1(k.encode()).hexdigest()[:8]}" for k in keys
    }  # stable, so exporting twice gives the same document
    groups = {}
    for gid, g in resolved.groups.items():
        nodes = [
            n.model_copy(update={"group": names.get(n.group, n.group)}) if n.group else n
            for n in g.nodes
        ]
        update: dict[str, Any] = {"nodes": nodes}
        if gid in names:
            update.update(link=None, asset=None)
        groups[names.get(gid, gid)] = g.model_copy(update=update)
    return wf.model_copy(update={"groups": groups})


def catalogues_for(library: Library, ids: set[str]) -> list[dict[str, Any]]:
    """The catalogues with these ids, with their parents."""
    cats = {c["id"]: c for c in library.catalogues()}
    by_path = {c["path"]: c for c in cats.values()}
    out: dict[str, dict[str, Any]] = {}
    for cid in ids:
        cat = cats.get(cid)
        if cat is None:
            continue
        parts = cat["path"].split("/")
        for i in range(1, len(parts) + 1):
            parent = by_path.get("/".join(parts[:i]))
            if parent:
                out[parent["id"]] = {"id": parent["id"], "path": parent["path"]}
    return sorted(out.values(), key=lambda c: c["path"])


def catalogues_in(kind: str, doc: Any) -> set[str]:
    """The catalogue ids a document is filed in: a workflow's and its assets', or one's own (in a
    prompt's or a skill's front matter)."""
    if kind == "workflows":
        found = {doc.get("catalogue")}
        for g in (doc.get("groups") or {}).values():
            found.add((g.get("asset") or {}).get("catalogue"))
    elif isinstance(doc, str):  # read as front matter: a search of the text took quadratic time
        if "catalogue" not in doc:
            return set()
        if kind == "prompts":
            meta = prompts.parse(doc)[0]
        else:
            from ..agents import parse_skill

            meta = parse_skill(doc)[0]
        found = {meta.get("catalogue")}
    else:
        found = {doc.get("catalogue")}
    return {c for c in found if isinstance(c, str) and c}


# ── Importing ────────────────────────────────────────────────────────────────


def empty_contents() -> dict[str, Any]:
    return {
        **{k: {} for k in DOCUMENT_KINDS},
        "catalogues": [],
        **dict.fromkeys(BACKUP_ONLY),
    }


# What only a backup carries: the user's own chats, database, window, projects, calendars and
# address books (docs/library/sharing/exporting.md#backups-and-shared-packages).
BACKUP_ONLY = {
    "chats": msg("Only a backup carries chats"),
    "database": msg("Only a backup carries a database"),
    "layout": msg("Only a backup carries a window's layout"),
    "projects": msg("Only a backup carries projects"),
    "calendars": msg("Only a backup carries calendars"),
    "contacts": msg("Only a backup carries address books"),
}


def only_in_backup(kind: Any, part: str) -> None:
    """Refuse one of `BACKUP_ONLY` in a package that isn't a backup: a database is run as its
    writer, and chats and a layout are the user's own."""
    if kind != "backup":
        raise PackageError(BACKUP_ONLY[part])


def database_of(surql: str) -> dict[str, Any] | None:
    """A backup's database as its contents hold it: its SurrealQL, checked, and the tables it
    names (not the manifest's), or None for none."""
    return {"tables": restorable(surql), "surql": surql} if surql.strip() else None


# The kinds whose documents are JSON, read up as they're opened.
JSON_DOCUMENTS = tuple(k for k in DOCUMENT_KINDS if k not in ("prompts", "skills"))


def checked(c: dict[str, Any]) -> dict[str, Any]:
    """A package's contents, checked: every id one JIG gives (`ID_PATTERN`, whole), so none is
    written under a file name another id has, and its prompts' front matter
    (`prompts.front_problem`)."""
    for kind in (*DOCUMENT_KINDS, "projects", "calendars", "contacts"):
        for pid in c[kind] or {}:
            if not ID_PATTERN.fullmatch(pid):
                raise PackageError(
                    "it has an id JIG doesn't give, {id}, among its {kind}",
                    id=repr(pid[:80]),
                    kind=kind,
                )
    for pid, text in c["prompts"].items():
        refuse_front(str(text), repr(pid))
    for pid, doc in c["workflows"].items():
        check_workflow(doc, pid)
    check_catalogues(c["catalogues"])
    # Names from before a rename, in documents an older JIG made (`old_names.py`).
    for kind in (*JSON_DOCUMENTS, "layout"):
        upgraded(c[kind])
    return c


def contents(data: Any) -> dict[str, Any]:
    """What a file holds, as a package's contents with every kind present (empty where it has
    none): a package, or one document. Its prompts are `checked`."""
    return checked(_contents(data))


def _contents(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise PackageError("not a JIG file: expected a JSON object")
    fmt = data.get("format")
    out = empty_contents()
    if fmt == PACKAGE:
        if not isinstance(data.get("version"), int) or data["version"] > JSON_VERSION:
            raise PackageError("this package was made by a newer version of JIG")
        c = data.get("contents") or {}
        if not isinstance(c, dict):
            raise PackageError("the package's contents aren't readable")
        if OLD_KIND in c and "layouts" not in c:
            c = {**c, "layouts": c[OLD_KIND]}  # widgets from before F20d (`old_names.py`)
        for k in DOCUMENT_KINDS:
            if not isinstance(c.get(k) or {}, dict):
                raise PackageError("the package's {field} aren't readable", field=k)
            out[k] = {str(i): d for i, d in (c.get(k) or {}).items()}
        out["catalogues"] = [x for x in c.get("catalogues") or [] if isinstance(x, dict)]
        for k in BACKUP_ONLY:
            if c.get(k):
                only_in_backup(data.get("kind"), k)
            out[k] = c.get(k) if isinstance(c.get(k), dict) else None
        if out["database"]:
            out["database"] = database_of(str(out["database"].get("surql") or ""))
        return out
    if fmt in SINGLE:
        out[SINGLE[fmt]] = {str(data.get("id")): data}
        return out
    if fmt == PROMPT:
        out["prompts"] = {str(data.get("id")): str(data.get("text") or "")}
        return out
    raise PackageError("not a JIG file (format {format})", format=repr(fmt))


def files_of(data: Any) -> dict[str, bytes]:
    """A package's binary files, by their path in it (`agents/<id>/<name>`)."""
    raw = data.get("files") if isinstance(data, dict) and data.get("format") == PACKAGE else None
    out = {}
    for path, text in (raw or {}).items():
        parts = str(path).split("/")
        if (
            len(parts) < 3
            or len(str(path)) > 1024
            or any(
                p in ("", ".", "..")
                or p.startswith(".")
                or not p.isprintable()
                or len(p.encode()) > 255
                for p in parts
            )
        ):
            raise PackageError(
                "the package has a file with a strange path, {path}", path=repr(path)
            )
        try:
            out[str(path)] = base64.b64decode(str(text), validate=True)
        except ValueError as e:
            raise PackageError("the package's file {path} isn't readable", path=repr(path)) from e
    return out


# Background pictures (docs/editors/window/backgrounds.md): every one is named by its content as
# `background-<id>.<ext>`, wherever it's kept (an agent's chats, a dashboard, a chat, the
# window's), so a package's are found by name; an id of 16 characters, or 12 for one kept before
# (`storage.copy_picture`). The window's go under `window/backgrounds/`.
BACKGROUND = re.compile(r"background-[0-9a-f]{12}(?:[0-9a-f]{4})?\.(?:png|jpe?g|gif|webp)")
WINDOW_BACKGROUNDS = "window/backgrounds"


def is_background(path: str) -> bool:
    """Whether a package's file is a background picture."""
    return BACKGROUND.fullmatch(path.rsplit("/", 1)[-1]) is not None


def without_backgrounds(
    c: dict[str, Any], found: Mapping[str, Any]
) -> tuple[dict[str, Any], Mapping[str, Any]]:
    """A package's contents and files with no background pictures: the files are left out, and
    what names one shows none (a `picture` setting goes, so an area follows Preferences again;
    an agent's or a chat's `background` is null). Walked with a stack."""
    c = copy.deepcopy(c)
    stack: list[Any] = [c]
    while stack:
        x = stack.pop()
        if isinstance(x, dict):
            for k in list(x):
                v = x[k]
                if isinstance(v, str) and BACKGROUND.fullmatch(v):
                    if k == "picture":
                        del x[k]
                    elif k == "background":
                        x[k] = None
                elif isinstance(v, (dict, list)):
                    stack.append(v)
        elif isinstance(x, list):
            stack.extend(x)
    return c, only(found, [p for p in found if not is_background(p)])


def file_size(found: Mapping[str, Any], path: str) -> int:
    """A package's file's size, without reading it from a zip."""
    if isinstance(found, Files):
        return found.size(path)
    src = found[path]
    return src.stat().st_size if not isinstance(src, bytes) else len(src)


def save_file(found: Mapping[str, Any], path: str, target: Path) -> None:
    """Write a package's file to `target`: from a zip a piece at a time, never read whole."""
    if isinstance(found, (Files, Under)):
        found.save(path, target)
        return
    src = found[path]
    if isinstance(src, Path):
        shutil.copyfile(src, target)
    else:
        target.write_bytes(src)


# What an import leaves free beyond its files, for its documents and everything else.
SPARE = 256 * 2**20


def room_for(found: Mapping[str, Any], folder: Path) -> None:
    """Refuse a package whose files won't fit in `folder`, with `SPARE` to spare."""
    need = sum(file_size(found, p) for p in found)
    free = shutil.disk_usage(folder).free if need else 0
    if need and need + SPARE > free:
        raise PackageError(
            "its files need {need} GB, and there's {free} GB free where JIG keeps its data",
            need=f"{need / 1e9:.1f}",
            free=f"{free / 1e9:.1f}",
        )


def same_file(found: Mapping[str, Any], path: str, here: Path) -> bool:
    """Whether a package's file is the same as the file `here`, by size and then by hash."""
    if file_size(found, path) != here.stat().st_size:
        return False
    if isinstance(found, Files):
        return found.sha256(path) == files.hash_file(here)
    src = found[path]
    if isinstance(src, Path):
        return files.hash_file(src) == files.hash_file(here)
    return hashlib.sha256(src).hexdigest() == files.hash_file(here)


class Under(Mapping[str, Any]):
    """A package's files under a folder (`skills/<id>/`), by their paths in it, each read only
    when it's asked for, so a skill's large files are written one at a time."""

    def __init__(self, found: Mapping[str, Any], prefix: str) -> None:
        self._found, self._prefix = found, prefix
        self._names = [p[len(prefix) :] for p in found if p.startswith(prefix)]

    def __getitem__(self, name: str) -> Any:
        return self._found[self._prefix + name]

    def save(self, name: str, target: Path) -> None:
        save_file(self._found, self._prefix + name, target)

    def __iter__(self) -> Iterator[str]:
        return iter(self._names)

    def __len__(self) -> int:
        return len(self._names)


@dataclass
class Package:
    """A package, or a single document, with what it holds: going out (its files bytes or the
    files they're copied from) or opened to inspect and import (a zip's files read only when
    asked for, so close it when done). `meta` is the manifest without its entries, or a JSON
    package's own fields; a single document has none."""

    format: str
    meta: dict[str, Any]
    contents: dict[str, Any]
    files: Mapping[str, Source] = field(default_factory=dict)
    fingerprint: str | None = None
    zip: Zip | None = None
    # The file it was opened from, or its bytes when given rather than read: kept with an
    # import's record (docs/library/sharing/importing.md#the-imports-list).
    original: Path | bytes | None = None
    # The name of the file it came from, for the Imports list; "" for a dropped one's copy.
    name: str = ""
    # `original` is a copy of the file made to open it, removed on close.
    temporary: bool = False
    # What each automation going out left of the sender's behind, `{name, what}`, told to them
    # and never written into the package (`shared_automations.left_behind`).
    left_behind: list[dict[str, Any]] = field(default_factory=list)

    def close(self) -> None:
        if self.zip is not None:
            self.zip.close()
        if self.temporary and isinstance(self.original, Path):
            self.original.unlink(missing_ok=True)

    def __enter__(self) -> Package:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()


def opened(data: Any, fingerprint: str | None = None) -> Package:
    """A JSON file's package or document (`contents`, `files_of`)."""
    c = contents(data)
    fmt = data.get("format")
    meta = (
        {k: v for k, v in data.items() if k not in ("contents", "files")} if fmt == PACKAGE else {}
    )
    return Package(fmt, meta, c, files_of(data), fingerprint)


def file_fingerprint(data: bytes) -> str:
    """A file's fingerprint (docs/library/sharing/signing.md#fingerprints): the SHA-256 of its
    bytes, as `sha256sum` and Hash File give it."""
    return hashlib.sha256(data).hexdigest()
