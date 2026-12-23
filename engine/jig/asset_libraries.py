"""Asset libraries (docs/library/assets.md#asset-libraries): folders of assets besides this
install's, as Blender's asset libraries are folders of .blend files, set in Preferences and read
only. A library is a folder laid out as JIG's data folder keeps things (`workflows/*.json`,
`prompts/*.md`, `skills/<id>/SKILL.md`, `agents/*.json`, `dashboards/`, `layouts/`, `workspaces/`,
`catalogues.json`, previews in `previews/`), the shared packages (`.jig`) in it, or one package.
Essentials is the first, always there: the defaults JIG ships (`sharing.DEFAULTS_DIR`).

What's in one is named by keys of its own, the library's id after an `@`, so nothing in it is
mistaken for this install's: `lib@<library>:<workflow>:<group>` for a workflow's group,
`prompt@<library>:<id>`, `skill@<library>:<id>` and so on. Workflows and prompts are linked by
those keys (`library.Library.resolve`); anything is appended, copied in (`AssetLibraryOps`).

The locations are saved in `settings.json` under `libraries`, as the connections are. What one
holds is read by `library_shelf`, its packages each held to a trusted signer or the user's
allowance whenever it's read."""

from __future__ import annotations

import os
import re
import threading
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from . import prompts, sharing
from .document import Group, LinkRef, Workflow
from .library_shelf import PREFIX, Shelf, read_shelf, stamp
from .messages import Message, Said
from .names import clean_name, unique_name
from .old_names import upgraded_key
from .storage import read_json, write_json

ESSENTIALS = "essentials"
ID = re.compile(r"[a-z0-9][a-z0-9-]{0,31}")
# A key into a library: `<prefix>@<library>:<rest>`; a workflow's prefix is `lib`.
KEY = re.compile(
    r"^(lib|prompt|skill|agent|layout|dashboard|workspace)@([a-z0-9][a-z0-9-]{0,31}):(.+)$"
)
KIND = {v: k for k, v in PREFIX.items()}


class LibraryError(Said, ValueError):
    pass


@dataclass(frozen=True)
class Location:
    id: str
    name: str
    path: str
    # Essentials: shipped with JIG, never changed or removed.
    builtin: bool = False
    # The fingerprints of the packages in it the user allowed as they are, unsigned or signed
    # by a key JIG doesn't trust (Preferences' Add Anyway): one replaced isn't, until asked again.
    allowed: tuple[str, ...] = ()


# Whether a library's package is read (`library_shelf.Vet`, given the library too).
LibraryVet = Callable[[Location, sharing.Package], dict[str, Any] | None]


def library_key(kind: str, library: str, pid: str, group: str = "") -> str:
    """The key of something in a library: a workflow's group, or one of another kind."""
    rest = f"{pid}:{group}" if kind == "workflows" else pid
    return f"{PREFIX[kind]}@{library}:{rest}"


def parse_library_key(key: str | None) -> tuple[str, str, str, str] | None:
    """(kind, library, id, group) of a library key (group "" but for a workflow's), or None."""
    m = KEY.match(upgraded_key(key or ""))
    if not m:
        return None
    kind, rest = KIND[m.group(1)], m.group(3)
    if kind != "workflows":
        return kind, m.group(2), rest, ""
    pid, sep, gid = rest.partition(":")
    return (kind, m.group(2), pid, gid) if sep and pid and gid else None


# ── The locations ─────────────────────────────────────────────────────────────


class Shelves:
    """The asset libraries: Essentials and those set in Preferences, each read when asked for
    and kept until something in it changes."""

    def __init__(
        self,
        settings: Path,
        essentials: Path,
        copies: Path | None = None,
        trusted: Path | None = None,
        vet: LibraryVet | None = None,
    ):
        """`vet` says whether each package in a library (not Essentials) is read, from a
        private copy in `copies`, and every library is read again when `trusted`, the Trusted
        Signers' file, changes, as well as when its own files do."""
        self.file = settings
        self.essentials = essentials
        self.vet, self.copies, self.trusted = vet, copies, trusted
        self._read: dict[str, tuple[Any, Shelf]] = {}
        self._lock = threading.Lock()
        if copies is not None and copies.is_dir():
            for old in copies.iterdir():  # Left by an engine that stopped.
                old.unlink(missing_ok=True)

    def locations(self) -> list[Location]:
        own = read_json(self.file).get("libraries")
        out = [Location(ESSENTIALS, "Essentials", str(self.essentials), True)]
        for x in own if isinstance(own, list) else []:
            if isinstance(x, dict) and ID.fullmatch(str(x.get("id"))) and x.get("path"):
                allowed = x.get("allowed")
                name = str(x.get("name") or x["id"])
                fps = tuple(str(a) for a in allowed) if isinstance(allowed, list) else ()
                out.append(Location(str(x["id"]), name, str(x["path"]), allowed=fps))
        return out

    def location(self, lid: str) -> Location:
        for loc in self.locations():
            if loc.id == lid:
                return loc
        raise LibraryError("no asset library {library}", library=repr(lid))

    def _save(self, own: list[Location]) -> None:
        data = read_json(self.file)
        data["libraries"] = [{k: v for k, v in asdict(x).items() if k != "builtin"} for x in own]
        write_json(self.file, data)

    def _held_by(self, path: str, other: str = "") -> Location | None:
        """The library (not `other`) that's at this path, however it's spelled."""
        here = os.path.realpath(path)
        return next(
            (x for x in self.locations() if x.id != other and os.path.realpath(x.path) == here),
            None,
        )

    def _refuse_twice(self, path: str, other: str = "") -> None:
        if (twin := self._held_by(path, other)) is not None:
            raise LibraryError(
                "{path} is already an asset library, “{name}”", path=repr(path), name=twin.name
            )

    def add(self, name: str, path: str, allowed: tuple[str, ...] = ()) -> Location:
        self._refuse_twice(path)
        where = Path(path)
        name = clean_name(name) or (where.stem if where.is_file() else where.name) or "Library"
        own = [x for x in self.locations() if not x.builtin]
        taken = {x.name for x in self.locations()}
        name = unique_name(name, taken)
        base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:24] or "library"
        ids = {x.id for x in self.locations()}
        lid, n = base, 1
        while lid in ids:
            n += 1
            lid = f"{base}-{n}"
        made = Location(lid, name, path, allowed=allowed)
        self._save([*own, made])
        return made

    def change(
        self,
        lid: str,
        name: str | None = None,
        path: str | None = None,
        allowed: tuple[str, ...] | None = None,
    ) -> Location:
        """A library renamed, or pointed at a path; `allowed` replaces what the user allowed in
        it (None keeps it)."""
        loc = self.location(lid)
        if loc.builtin:
            raise LibraryError("Essentials is JIG's own: it can't be changed")
        if path:
            self._refuse_twice(path, lid)
        own = [x for x in self.locations() if not x.builtin]
        if name is not None:
            name = clean_name(name)
            if not name:
                raise LibraryError("a library needs a name")
            if any(x.name == name and x.id != lid for x in self.locations()):
                raise LibraryError("there's already a library named {name}", name=repr(name))
        name = name if name is not None else loc.name
        kept = loc.allowed if allowed is None else allowed
        made = Location(lid, name, path or loc.path, allowed=kept)
        self._save([made if x.id == lid else x for x in own])
        self._forget(lid)
        return made

    def remove(self, lid: str) -> Location:
        loc = self.location(lid)
        if loc.builtin:
            raise LibraryError("Essentials is JIG's own: it can't be removed")
        self._save([x for x in self.locations() if not x.builtin and x.id != lid])
        self._forget(lid)
        return loc

    def reset(self) -> None:
        """No library of the user's, as on a first start: their settings entries go, and every
        private copy of a package read from one (Essentials stays)."""
        data = read_json(self.file)
        if data.pop("libraries", None) is not None:
            write_json(self.file, data)
        with self._lock:
            kept, self._read = list(self._read.values()), {}
        for _, shelf in kept:
            shelf.drop()
        if self.copies is not None and self.copies.is_dir():
            for old in self.copies.iterdir():
                old.unlink(missing_ok=True)

    def _forget(self, lid: str) -> None:
        with self._lock:
            hit = self._read.pop(lid, None)
        if hit:
            hit[1].drop()

    def _trust_stamp(self) -> tuple[int, int] | None:
        try:
            st = self.trusted.stat() if self.trusted else None
        except OSError:
            return None
        return (st.st_mtime_ns, st.st_size) if st else None

    def shelf(self, lid: str) -> Shelf | None:
        """What a library holds, or None when there's no such library."""
        try:
            loc = self.location(lid)
        except LibraryError:
            return None
        path = Path(loc.path)
        # Read again when its files change, or what decides which of its packages are read:
        # the user's allowances (in `loc`) and the Trusted Signers.
        # A folder that's gone or can't be read since changes nothing in its stamp when empty.
        here = (path.exists(), os.access(path, os.R_OK | os.X_OK))
        key = (loc, here, stamp(path), self._trust_stamp())
        with self._lock:
            hit = self._read.get(lid)
            if hit and hit[0] == key:
                return hit[1]
            vet, copies = self.vet, self.copies
            if loc.builtin or vet is None:
                shelf = read_shelf(path)
            else:
                shelf = read_shelf(path, lambda pkg: vet(loc, pkg), copies)
            self._read[lid] = (key, shelf)
        if hit:
            hit[1].drop()
        return shelf

    def workflow(self, lid: str, wid: str) -> Workflow | None:
        shelf = self.shelf(lid)
        return shelf.workflow(wid) if shelf else None

    def text(self, kind: str, lid: str, pid: str) -> tuple[str, Path] | None:
        """A prompt's or a skill's text in a library, and where it's kept."""
        shelf = self.shelf(lid)
        doc = shelf.contents.get(kind, {}).get(pid) if shelf else None
        if not isinstance(doc, str) or shelf is None:
            return None
        return doc, shelf.origin.get((kind, pid), Path(lid) / kind / pid)

    def linked(self, key: str) -> tuple[Group | None, Message | None]:
        """A library's workflow group or prompt as a linked definition, or None and why it's
        missing. What it names inside is the same library's: its local groups and the `lib:` and
        `prompt:` keys in it get the library's keys (docs/graph/groups.md#linked-workflows)."""
        ref = parse_library_key(key)
        if ref is None or ref[0] not in ("workflows", "prompts"):
            return None, Message("it isn't a key into an asset library")
        kind, lid, pid, gid = ref
        if kind == "prompts":
            got = self.text("prompts", lid, pid)
            if got is None:
                return None, Message("the prompt is missing from its library")
            g = prompts.as_group(prompts.prompt_of(*got))
            return g.model_copy(update={"link": LinkRef(prompt=pid, library=lid)}), None
        src = self.workflow(lid, pid)
        if src is None:
            return None, Message("the library, or the workflow in it, is missing")
        g = src.groups.get(gid)
        if g is None or g.link is not None:
            return None, Message("“{name}” no longer has this group", name=src.name)

        def remap(ref_id: str) -> str:
            if ref_id.startswith("lib:"):
                return f"lib@{lid}:{ref_id[4:]}"
            if ref_id.startswith(prompts.PROMPT_PREFIX):
                return f"prompt@{lid}:{ref_id[len(prompts.PROMPT_PREFIX) :]}"
            if parse_library_key(ref_id):
                return ref_id
            return library_key("workflows", lid, pid, ref_id)

        nodes = [n.model_copy(update={"group": remap(n.group)}) if n.group else n for n in g.nodes]
        update = {
            "name": src.name if gid == src.root else g.name,
            "nodes": nodes,
            "asset": None,
            "link": LinkRef(workflow=pid, group=gid, library=lid),
        }
        return g.model_copy(update=update), None
