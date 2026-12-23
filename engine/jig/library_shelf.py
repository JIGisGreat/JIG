"""What one asset library holds (docs/library/assets.md#asset-libraries), read from its folder
or package as a `Shelf`, for `asset_libraries.Shelves`, which keeps each until it changes.

A package in one is read through a private copy (`sharing.private_copy`), hashed as it's copied,
and asked about by its fingerprint before anything in it is read (`Vet`): its signature, which
`AssetLibraryOps._shelf_vet` holds to a trusted signer or the user's allowance. What it says no
to isn't read, and is listed with why (`Shelf.held`). The copy is what its files are read from
later, so a package changed after it was read is never half read."""

from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from . import sharing
from .document import Workflow

# The kinds a library offers, with their keys' prefixes.
PREFIX = {
    "workflows": "lib",
    "prompts": "prompt",
    "skills": "skill",
    "agents": "agent",
    "layouts": "layout",
    "dashboards": "dashboard",
    "workspaces": "workspace",
}
OWN_FILES = ("agents", "dashboards", "skills")

# Whether a library's package is read, given it opened (its fingerprint the bytes read): None to
# read it, or why not, its signature as Inspect gives it.
Vet = Callable[[sharing.Package], dict[str, Any] | None]


@dataclass
class Shelf:
    """A library's contents as a package's (`kind` → id → document; prompts and skills their
    files' text), its catalogues, and where its files are, by their path in a package: a file,
    or a package (its private copy) and the entry in it."""

    contents: dict[str, dict[str, Any]] = field(default_factory=dict)
    catalogues: list[dict[str, Any]] = field(default_factory=list)
    files: dict[str, Path | tuple[Path, str]] = field(default_factory=dict)
    # Where each document was read from, for a prompt's or skill's `path`.
    origin: dict[tuple[str, str], Path] = field(default_factory=dict)
    problems: list[str] = field(default_factory=list)
    # Packages not read, as `Vet` said: each one's file name, fingerprint and signature.
    held: list[dict[str, Any]] = field(default_factory=list)
    # The private copies its packages were read from, by the package's file, with their
    # fingerprints; removed when the shelf is replaced (`drop`).
    copies: dict[Path, tuple[Path, str]] = field(default_factory=dict)
    workflows: dict[str, Workflow | None] = field(default_factory=dict)
    # Its assets as listed (`AssetLibraryOps._library_assets`), made once: a changed library
    # is read again as a new shelf.
    listed: list[dict[str, Any]] | None = None

    def workflow(self, wid: str) -> Workflow | None:
        if wid not in self.workflows:
            doc = self.contents.get("workflows", {}).get(wid)
            try:
                self.workflows[wid] = Workflow.model_validate(doc) if doc else None
            except (ValidationError, ValueError):
                self.workflows[wid] = None
        return self.workflows[wid]

    def read(self, path: str) -> bytes:
        src = self.files[path]
        if isinstance(src, Path):
            return src.read_bytes()
        copy, fingerprint = self.copies.get(src[0], (src[0], ""))
        with sharing.open_file(copy, src[0].name, fingerprint) as pkg:
            got = pkg.files[src[1]]
            return got.read_bytes() if isinstance(got, Path) else got

    def drop(self) -> None:
        """Remove its private copies, once nothing reads from it."""
        for copy, _ in self.copies.values():
            copy.unlink(missing_ok=True)
        self.copies.clear()


def _folder(folder: Path, shelf: Shelf) -> None:
    d = sharing.Defaults(folder, folder / ".unused")
    try:
        shelf.contents["workflows"] = d.workflows()
    except (ValidationError, ValueError, OSError) as e:
        shelf.problems.append(f"workflows: {e}")
    for kind in ("prompts", "skills", "agents", "layouts", "dashboards", "workspaces"):
        try:
            shelf.contents[kind] = d.documents(kind)
        except (ValidationError, ValueError, OSError) as e:
            shelf.problems.append(f"{kind}: {e}")
            continue
        for pid in shelf.contents[kind]:
            leaf = f"{pid}.md" if kind == "prompts" else f"{pid}/SKILL.md"
            shelf.origin[(kind, pid)] = folder / kind / leaf
            if kind not in OWN_FILES or not (folder / kind / pid).is_dir():
                continue
            for p in sorted((folder / kind / pid).rglob("*")):
                rel = p.relative_to(folder / kind / pid).as_posix()
                if p.is_file() and rel != "SKILL.md" and not rel.startswith("."):
                    shelf.files[f"{kind}/{pid}/{rel}"] = p
    try:
        shelf.catalogues = d.catalogues()
    except (ValueError, OSError):
        shelf.catalogues = []
    for previews in (folder / "previews", folder / sharing.PREVIEWS):
        if previews.is_dir():
            for p in sorted(previews.glob("*.webp")):
                shelf.files[f"{sharing.PREVIEWS}{p.name}"] = p


def _not_read(sig: dict[str, Any]) -> str:
    """Why a package wasn't read, from its signature, for the library's problems."""
    if sig.get("state") == "broken":
        return f"its signature is broken: {sig.get('why')}"
    if sig.get("state") == "unknown":
        who = (sig.get("signer") or {}).get("fingerprint", "")
        return f"it's signed by a key JIG doesn't trust ({who}), and it wasn't allowed as it is"
    return "it isn't signed, and it wasn't allowed as it is"


def _package(path: Path, shelf: Shelf, vet: Vet | None, copies: Path | None) -> None:
    copy, fingerprint = None, ""
    try:
        if copies is not None:
            copy, fingerprint = sharing.private_copy(path, copies)
        with sharing.open_file(copy or path, path.name, fingerprint) as pkg:
            why = vet(pkg) if vet else None
            c, names, fingerprint = pkg.contents, list(pkg.files), pkg.fingerprint or ""
    except (sharing.PackageError, ValueError, OSError) as e:
        if copy is not None:
            copy.unlink(missing_ok=True)
        shelf.problems.append(f"{path.name}: {e}")
        return
    if why is not None:
        if copy is not None:
            copy.unlink(missing_ok=True)
        shelf.held.append({"file": path.name, "fingerprint": fingerprint, "signature": why})
        shelf.problems.append(f"{path.name} isn't read: {_not_read(why)}")
        return
    if copy is not None:
        shelf.copies[path] = (copy, fingerprint)
    for kind in PREFIX:
        for pid, doc in (c.get(kind) or {}).items():
            if pid in shelf.contents.setdefault(kind, {}):
                continue  # The folder's own, or an earlier package's, wins.
            shelf.contents[kind][pid] = doc
            shelf.origin[(kind, pid)] = path
    known = {x.get("id") for x in shelf.catalogues}
    shelf.catalogues += [x for x in c.get("catalogues") or [] if x.get("id") not in known]
    for name in names:
        shelf.files.setdefault(name, (path, name))


# Where a folder library's files are: these folders' files, every level down, and its own
# packages and catalogues (`_folder`, `read_shelf`).
WATCHED = (*PREFIX, "previews", "library")


def stamp(path: Path) -> frozenset[tuple[str, int, int]]:
    """What changes when anything in a library does: each file's time and size. Read with
    `os.scandir`, a folder at a time, as listing and linking ask on every use (H47)."""
    out: set[tuple[str, int, int]] = set()
    try:
        if path.is_file():
            st = path.stat()
            return frozenset({(str(path), st.st_mtime_ns, st.st_size)})
    except OSError:
        return frozenset()
    stack = [str(path / k) for k in WATCHED]
    try:
        with os.scandir(path) as top:
            for e in top:
                if e.name.endswith(".jig") or e.name == "catalogues.json":
                    st = e.stat()
                    out.add((e.path, st.st_mtime_ns, st.st_size))
    except OSError:
        return frozenset()
    while stack:
        try:
            with os.scandir(stack.pop()) as entries:
                for e in entries:
                    if e.name.startswith("."):
                        continue
                    if e.is_dir():
                        stack.append(e.path)
                    else:
                        st = e.stat()
                        out.add((e.path, st.st_mtime_ns, st.st_size))
        except OSError:
            continue
    return frozenset(out)


def read_shelf(path: Path, vet: Vet | None = None, copies: Path | None = None) -> Shelf:
    """A library's folder or package read, each package asked about first (`vet`) and read
    from a private copy in `copies` (with none, from where it is, unchecked: tests')."""
    shelf = Shelf()
    if path.is_dir() and not os.access(path, os.R_OK | os.X_OK):
        shelf.problems.append("it can't be read: JIG hasn't the permission")
    elif path.is_file():
        _package(path, shelf, vet, copies)
    elif path.is_dir():
        _folder(path, shelf)
        for p in sorted(path.glob("*.jig")):
            _package(p, shelf, vet, copies)
    elif path.exists():
        shelf.problems.append("it can't be read: JIG hasn't the permission")
    else:
        shelf.problems.append(
            "the file isn't there" if path.suffix.lower() == ".jig" else "the folder isn't there"
        )
    return shelf
