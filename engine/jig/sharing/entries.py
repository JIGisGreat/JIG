"""What a package's zip holds (docs/library/sharing/packages.md): each document and file at its
path in the data folder, so the zip can be unpacked and read with ordinary tools; and opening a
file to inspect or import, whichever it is (a zip, a JSON package or document, or a prompt's
Markdown file).

    manifest.json                    (zips.py)
    workflows/<id>.json              agents/<id>.json, layouts/, dashboards/, automations/,
    prompts/<id>.md                  tasks/, workspaces/ the same
    skills/<id>/SKILL.md             skills/<id>/<its other files>
    agents/<id>/<picture>            dashboards/<id>/<picture>
    fonts/<id>.json                  fonts/<id>/<its files>
    catalogues.json
    chats/folders.json               chats/<id>.json, chats/<id>/<picture>
    database.surql                   layout.json
    projects/<id>.json               calendars/<id>.json (its settings and events)
    contacts/<id>.json (an address book's settings and contacts)
    window/backgrounds/<picture>    library/previews/<picture>
    images/<id>.webp                 images/<id>.json (an image resource and its record)
    scripts/<folder>/<script>.py     scripts/<folder>/<its modules> (carried_scripts.py)
"""

from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from .. import files
from ..old_names import OLD_KIND
from .carried_scripts import SCRIPTS
from .kinds import DOCUMENT_KINDS, PACKAGE, PackageError
from .packages import (
    Package,
    checked,
    database_of,
    empty_contents,
    only_in_backup,
    opened,
)
from .prompt_files import prompt_file
from .zip_files import Files
from .zips import CHUNK, MAX_DATABASE, MAX_SIZE, Source, Zip, is_zip, write

# Kinds kept as JSON, a file each.
JSON_KINDS = tuple(k for k in DOCUMENT_KINDS if k not in ("prompts", "skills"))
# Where things keep files of their own: `<kind>/<id>/<name>` (a skill's at any depth).
OWN_FILES = ("agents", "dashboards", "fonts", "chats")
WINDOW = "window/backgrounds/"
# Assets' previews (docs/library/assets.md#previews), named by content.
PREVIEWS = "library/previews/"
# Image resources the documents name, or a backup's every one, each with its record
# (docs/library/sharing/packages.md#image-resources).
IMAGES = "images/"
# Folders only a backup has: chats, and projects, calendars and address books a file each.
BACKED_UP = ("chats", "projects", "calendars", "contacts")
# A package's documents are read whole and kept while it's inspected or imported, so they have a
# limit together (the database aside, `zips.MAX_DATABASE`), as a JSON file has.
MAX_DOCUMENTS = 256 * 2**20
MAX_JSON = 256 * 2**20


def document(doc: Any) -> bytes:
    """A document as JIG saves one."""
    return json.dumps(doc, indent=2).encode()


def entries(c: dict[str, Any], found: Mapping[str, Source]) -> dict[str, Source]:
    """A package's contents and files as the zip's entries, by path."""
    out: dict[str, Source] = {}
    for kind in DOCUMENT_KINDS:
        for pid, doc in c[kind].items():
            if kind == "prompts":
                out[f"prompts/{pid}.md"] = str(doc).encode()
            elif kind == "skills":
                out[f"skills/{pid}/SKILL.md"] = str(doc).encode()
            else:
                out[f"{kind}/{pid}.json"] = document(doc)
    if c["catalogues"]:
        out["catalogues.json"] = document(c["catalogues"])
    if c["chats"]:
        out["chats/folders.json"] = document(c["chats"].get("folders") or [])
        for chat in c["chats"].get("chats") or []:
            out[f"chats/{chat['id']}.json"] = document(chat)
    if c["database"]:
        out["database.surql"] = str(c["database"].get("surql") or "").encode()
    if c["layout"]:
        out["layout.json"] = document(c["layout"])
    for top in ("projects", "calendars", "contacts"):
        for pid, doc in (c[top] or {}).items():
            out[f"{top}/{pid}.json"] = document(doc)
    for path, src in found.items():
        if path in out:
            raise PackageError("two things in the package would be {path}", path=repr(path))
        out[path] = src
    return out


def write_zip(target: Path, pkg: Package, sign: Callable[[bytes], bytes] | None = None) -> str:
    """Write a package going out to `target` as a zip, signed by `sign` when it's given
    (`signing.Signer.sign`). Returns its fingerprint."""
    return write(target, pkg.meta, entries(pkg.contents, pkg.files), sign)


def _json(z: Zip, name: str) -> Any:
    data = z.read(name)  # checked first: a PackageError is a ValueError too
    try:
        return json.loads(data)
    except ValueError as e:  # UnicodeDecodeError is one
        raise PackageError("{name} isn't readable JSON", name=repr(name)) from e


def _text(z: Zip, name: str, limit: int | None = None) -> str:
    data = z.read(name, limit)
    try:
        return data.decode()
    except UnicodeDecodeError as e:
        raise PackageError("{name} isn't text", name=repr(name)) from e


def _is_file(parts: list[str]) -> bool:
    """Whether an entry is a file something keeps, rather than a document."""
    top = parts[0]
    if top == "skills":
        return len(parts) >= 3 and parts[2:] != ["SKILL.md"]
    if top in OWN_FILES:
        return len(parts) == 3
    if f"{top}/" == IMAGES:
        return len(parts) == 2
    if f"{top}/" == SCRIPTS:
        return len(parts) >= 3
    return "/".join(parts[:2]) + "/" in (WINDOW, PREVIEWS) and len(parts) == 3


def contents(z: Zip) -> tuple[dict[str, Any], Files]:
    """A zip's contents, as a package's, and its files (read when asked for). An entry that's
    none of a package's is refused, as are documents too big to read together."""
    docs = [n for n in z.names() if not _is_file(n.split("/")) and n != "database.surql"]
    if sum(z.size(n) for n in docs) > MAX_DOCUMENTS:
        raise PackageError("its documents come to more than {most} MB", most=MAX_DOCUMENTS // 2**20)
    c = empty_contents()
    kept: list[str] = []
    folders: Any = None
    chats: list[dict[str, Any]] = []
    kind = z.manifest.get("kind")
    for name in z.names():
        parts = name.split("/")
        top, leaf = parts[0], parts[-1]
        if top == OLD_KIND and len(parts) == 2:
            top = "layouts"  # widgets from before F20d (`old_names.py`)
        if top in BACKED_UP or name in ("database.surql", "layout.json"):
            only_in_backup(kind, top.split(".")[0])  # a part only a backup carries
        if _is_file(parts):
            kept.append(name)
        elif name == "catalogues.json":
            got = _json(z, name)
            c["catalogues"] = (
                [x for x in got if isinstance(x, dict)] if isinstance(got, list) else []
            )
        elif name == "database.surql":
            c["database"] = database_of(_text(z, name, MAX_DATABASE))
        elif name == "layout.json":
            got = _json(z, name)
            c["layout"] = got if isinstance(got, dict) else None
        elif top == "prompts" and len(parts) == 2 and leaf.endswith(".md"):
            c["prompts"][leaf[:-3]] = _text(z, name)
        elif top == "skills" and len(parts) == 3:  # SKILL.md
            c["skills"][parts[1]] = _text(z, name)
        elif name == "chats/folders.json":
            folders = _json(z, name)
        elif top == "chats" and len(parts) == 2 and leaf.endswith(".json"):
            chat = _json(z, name)
            if isinstance(chat, dict):
                chats.append({**chat, "id": leaf[:-5]})
        elif top in BACKED_UP[1:] and len(parts) == 2 and leaf.endswith(".json"):
            c[top] = {**(c[top] or {}), leaf[:-5]: _json(z, name)}
        elif top in JSON_KINDS and len(parts) == 2 and leaf.endswith(".json"):
            c[top][leaf[:-5]] = _json(z, name)
        else:
            raise PackageError(
                "it has {name}, which isn't anything a package holds", name=repr(name)
            )
    if chats or folders is not None:
        chats.sort(key=lambda x: str(x.get("created") or ""))
        c["chats"] = {"folders": folders if isinstance(folders, list) else [], "chats": chats}
    return checked(c), Files(z, kept)


def private_copy(path: Path, folder: Path) -> tuple[Path, str]:
    """A file copied into `folder`, JIG's own, under a new name and hashed as it's copied, so
    what's inspected, imported and kept is what was hashed, whatever happens to the file after
    (docs/library/sharing/signing.md#fingerprints). The copy and its fingerprint."""
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / uuid.uuid4().hex
    h, n = hashlib.sha256(), 0
    try:
        with path.open("rb") as src, target.open("xb") as out:
            while chunk := src.read(CHUNK):
                n += len(chunk)
                if n > MAX_SIZE:
                    raise PackageError("it's too big to import")
                h.update(chunk)
                out.write(chunk)
    except BaseException:
        target.unlink(missing_ok=True)
        raise
    return target, h.hexdigest()


def open_file(path: Path, name: str = "", fingerprint: str = "") -> Package:
    """A file to inspect or import, by what's in it: a zip, a JSON package or document, or (its
    `name` ending in .md) a prompt's Markdown file. With its fingerprint, hashed here unless
    given (`private_copy` hashed what it copied). Close it when done."""
    fingerprint = fingerprint or files.hash_file(path, "sha256")
    with path.open("rb") as f:
        head = f.read(4)
    if is_zip(head):
        z = Zip(path)
        try:
            c, found = contents(z)
        except BaseException:
            z.close()
            raise
        return Package(PACKAGE, dict(z.manifest), c, found, fingerprint, z, path, name or path.name)
    if path.stat().st_size > MAX_JSON:
        raise PackageError(
            "it's more than {most} MB, too big to be a JIG file", most=MAX_JSON // 2**20
        )
    raw = path.read_bytes()
    try:
        if (name or path.name).lower().endswith(".md"):
            pkg = opened(prompt_file(raw.decode(), Path(name or path.name).stem), fingerprint)
        else:
            pkg = opened(json.loads(raw), fingerprint)
    except UnicodeDecodeError as e:
        raise PackageError("it isn't text") from e
    except json.JSONDecodeError as e:
        raise PackageError("it isn't a zip or JSON") from e
    pkg.original, pkg.name = path, name or path.name
    return pkg


# What a JIG file is called: `.jig`, a zip inside, as a `.docx` is. The rest are endings a name
# picked may have, taken off first (`.jig.json` was JSON before F5b).
EXTENSION = ".jig"
ENDINGS = (".jig.zip", ".jig.json", ".jig", ".zip", ".json")


def named(target: Path) -> Path:
    """`target` ending in `.jig`, whatever it ended in."""
    stem = target.name
    for ending in ENDINGS:
        if stem.lower().endswith(ending) and len(stem) > len(ending):
            stem = stem[: -len(ending)]
            break
    return target.with_name(stem + EXTENSION)
