"""The asset library and linked workflows (docs/graph/groups.md#linked-workflows,
docs/library/assets.md).

Saved workflows are the library, as Blender's asset libraries are folders of .blend files.
Any group in one (the root too: the whole workflow) can be marked as an asset. Another
workflow uses it through a *linked* definition: its `groups` table holds a link entry under
the key ``lib:<workflow id>:<group id>``, and instances reference that key like any local
group. The contents always come from the source's saved file:

- `resolve` fills link entries in, and the groups nested inside them, which get link keys
  of their own (a source's local group ``g`` becomes ``lib:<source>:g``), so nothing from one file
  collides with another's ids. A key that points back into the workflow being resolved is its own
  local group, so a cycle through other files is an ordinary cycle of group ids, which the compiler
  rejects.
- A prompt asset is linked the same way, under its own key ``prompt:<id>``: its definition is
  built from the prompt (`prompts.as_group`), so it has no nested groups.
- Walks use explicit stacks: linking depth is unlimited, like nesting
  (docs/graph/groups.md#definitions-and-instances).
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, TypeGuard

from pydantic import ValidationError

from .catalogues import Catalogues, _free, _join, _leaf, _parent, _with_parents, clean_path
from .document import Group, LinkRef, Workflow
from .messages import Message
from .names import clean_name
from .prompts import PROMPT_PREFIX, PromptStore, as_group
from .storage import WorkflowStore, read_json, write_json

LINK_PREFIX = "lib:"


# Keys into an asset library (`asset_libraries.py`): `lib@<library>:…`, `prompt@<library>:…`.
IN_LIBRARY = ("lib@", "prompt@")


def is_linked(key: str | None) -> TypeGuard[str]:
    """Whether a group key names a linked definition: a workflow's group or a prompt."""
    return key is not None and key.startswith((LINK_PREFIX, PROMPT_PREFIX, *IN_LIBRARY))


def link_key(workflow: str, group: str) -> str:
    return f"{LINK_PREFIX}{workflow}:{group}"


def parse_key(key: str | None) -> tuple[str, str] | None:
    """(workflow id, group id) of a link key, or None for a local group id."""
    if not key or not key.startswith(LINK_PREFIX):
        return None
    wf, sep, gid = key[len(LINK_PREFIX) :].partition(":")
    return (wf, gid) if sep and wf and gid else None


# ── The library ──────────────────────────────────────────────────────────────


class Library:
    def __init__(self, store: WorkflowStore, catalogues: Path, prompts: PromptStore | None = None):
        self.store = store
        self.prompts = prompts
        self.catalogues_path = catalogues
        self.shelves: Any = None  # The asset libraries (`asset_libraries.Shelves`).
        # Parsed workflows by id, with the file's mtime: the library is read often.
        self._cache: dict[str, tuple[int, Workflow | None]] = {}

    def forget(self) -> None:
        """Drop what's been read, so everything is read again (Delete Everything)."""
        self._cache.clear()

    def load(self, wf_id: str) -> Workflow | None:
        """A saved workflow, or None if it's missing or can't be read."""
        try:
            path = self.store._path(wf_id)
            mtime = path.stat().st_mtime_ns
        except (ValueError, OSError):
            self._cache.pop(wf_id, None)
            return None
        hit = self._cache.get(wf_id)
        if hit and hit[0] == mtime:
            return hit[1]
        try:
            wf = Workflow.model_validate(self.store.get(wf_id))
        except (ValidationError, ValueError, OSError):
            wf = None
        self._cache[wf_id] = (mtime, wf)
        return wf

    # ── Links ────────────────────────────────────────────────────────────────

    def resolve(
        self, self_id: str, keys: Iterable[str]
    ) -> tuple[dict[str, Group], dict[str, Message]]:
        """Definitions for link keys, and every linked group nested in them: (definitions by
        key, missing keys with the reason). `self_id` is the workflow they're used in."""
        out: dict[str, Group] = {}
        missing: dict[str, Message] = {}
        stack = list(keys)
        while stack:
            key = stack.pop()
            if key in out or key in missing:
                continue
            if key.startswith(IN_LIBRARY):
                got, why = self.shelves.linked(key) if self.shelves else (None, None)
                if got is None:
                    missing[key] = why or Message("no libraries")
                else:
                    out[key] = got
                    stack.extend(n.group for n in got.nodes if is_linked(n.group))
                continue
            if key.startswith(PROMPT_PREFIX):
                prompt = self.prompts.get(key) if self.prompts else None
                if prompt is None:
                    missing[key] = Message("the prompt is missing")
                else:
                    out[key] = as_group(prompt)
                continue
            ref = parse_key(key)
            if ref is None:
                continue
            wid, gid = ref
            src = self.load(wid)
            if src is None:
                missing[key] = Message("the workflow it's linked from is missing")
                continue
            g = src.groups.get(gid)
            if g is None or g.link is not None:
                missing[key] = Message("“{name}” no longer has this group", name=src.name)
                continue

            def remap(ref_id: str, wid: str = wid) -> str:
                k = ref_id if is_linked(ref_id) else link_key(wid, ref_id)
                p = parse_key(k)
                return p[1] if p and p[0] == self_id else k

            nodes = [
                n.model_copy(update={"group": remap(n.group)}) if n.group else n for n in g.nodes
            ]
            name = src.name if gid == src.root else g.name
            out[key] = g.model_copy(
                update={
                    "name": name,
                    "nodes": nodes,
                    "asset": None,
                    "link": LinkRef(workflow=wid, group=gid),
                }
            )
            stack.extend(n.group for n in nodes if is_linked(n.group))
        return out, missing

    def resolve_workflow(self, wf: Workflow) -> tuple[Workflow, dict[str, Message]]:
        """`wf` with its linked definitions filled in, and the ones that are missing."""
        keys = [k for k, g in wf.groups.items() if g.link is not None]
        if not keys:
            return wf, {}
        found, missing = self.resolve(wf.id, keys)
        return wf.model_copy(update={"groups": {**wf.groups, **found}}), missing

    # ── Assets ───────────────────────────────────────────────────────────────

    def uses(self, wid: str, gid: str) -> set[str]:
        """Workflows a group links from, directly or through other groups and links."""
        out: set[str] = set()
        stack = [(wid, gid)]
        seen: set[tuple[str, str]] = set()
        while stack:
            at = stack.pop()
            if at in seen:
                continue
            seen.add(at)
            wf = self.load(at[0])
            g = wf.groups.get(at[1]) if wf else None
            if g is None:
                continue
            for n in g.nodes:
                if not n.group:
                    continue
                ref = parse_key(n.group)
                if ref:
                    out.add(ref[0])
                    stack.append(ref)
                else:
                    stack.append((at[0], n.group))
        return out

    def assets(self) -> list[dict[str, Any]]:
        """Every asset in the saved workflows."""
        out = []
        for item in self.store.list():
            wf = self.load(item["id"])
            if wf is None:
                continue
            for gid, g in wf.groups.items():
                if g.asset is None or g.link is not None:
                    continue
                out.append(
                    {
                        "key": link_key(wf.id, gid),
                        "type": "workflow",
                        "name": wf.name if gid == wf.root else g.name,
                        "workflow": {"id": wf.id, "name": wf.name},
                        "group": gid,
                        "root": gid == wf.root,
                        "locked": wf.locked,
                        "usage": g.usage,
                        "interface": g.interface.model_dump(mode="json"),
                        **g.asset.model_dump(mode="json"),
                        "updated": item["updated"],
                        "uses": sorted(self.uses(wf.id, gid)),
                    }
                )
        return sorted(out, key=lambda a: a["name"].lower())

    # ── Catalogues (docs/library/assets.md#catalogues) ─────────────────────────────

    def catalogues(self) -> list[dict[str, Any]]:
        try:
            data = Catalogues.model_validate(read_json(self.catalogues_path))
        except ValidationError:
            return []
        return [c.model_dump() for c in data.catalogues]

    def _save_catalogues(self, catalogues: list[dict[str, Any]]) -> list[dict[str, Any]]:
        unique = {c["id"]: c for c in _with_parents(catalogues)}
        data = {
            "version": 1,
            "updated": datetime.now(UTC).isoformat(),
            "catalogues": list(unique.values()),
        }
        write_json(self.catalogues_path, data)
        return data["catalogues"]

    def catalogue(self, ref: str, cats: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        """A catalogue by id, or by path ("Text/Summaries"), of those here or of `cats`."""
        cats = self.catalogues() if cats is None else cats
        found = next((c for c in cats if c["id"] == ref), None)
        if found is None:
            path = clean_path(ref)
            found = next((c for c in cats if c["path"] == path), None)
        if found is None:
            raise LookupError(f"no catalogue {ref!r}")
        return found

    def catalogue_ids(
        self, ref: str, children: bool = True, cats: list[dict[str, Any]] | None = None
    ) -> set[str]:
        """The ids of a catalogue (by id or path) and, with `children`, those under it: what an
        agent's or a skill's catalogue entry takes in (docs/ai/tools/choosing-tools.md), of those
        here or of `cats`. Empty when it's gone."""
        cats = self.catalogues() if cats is None else cats
        try:
            cat = self.catalogue(ref, cats)
        except LookupError:
            return set()
        under = f"{cat['path']}/"
        return {
            c["id"]
            for c in cats
            if c["path"] == cat["path"] or (children and c["path"].startswith(under))
        }

    def add_catalogue(self, path: str, unique: bool = False) -> dict[str, Any]:
        """A catalogue at `path`, with its parents, as Blender makes them. If one is there already
        it's returned, unless `unique`, which picks a free name instead ("Catalogue.001"). Each
        part's name is cleaned as a name a person sets is (`names.py`)."""
        path = clean_path("/".join(clean_name(part) for part in path.split("/")))
        cats = self.catalogues()
        existing = next((c for c in cats if c["path"] == path), None)
        if existing and not unique:
            return existing
        parent = _parent(path)
        cat = {"id": str(uuid.uuid4()), "path": _join(parent, _free(cats, parent, _leaf(path)))}
        self._save_catalogues([*cats, cat])
        return cat

    def rename_catalogue(self, ref: str, name: str) -> dict[str, Any]:
        cat = self.catalogue(ref)
        name = clean_name(name.replace("/", " "))
        if not name:
            raise ValueError("a catalogue needs a name")
        if name == _leaf(cat["path"]):
            return cat
        parent = _parent(cat["path"])
        return self._repath(cat, _join(parent, _free(self.catalogues(), parent, name, cat["id"])))

    def move_catalogue(self, ref: str, into: str | None) -> dict[str, Any]:
        """Put a catalogue, with everything in it, inside another (`into`, by id or path), or at
        the top. Not into itself or anything inside it."""
        cat = self.catalogue(ref)
        target = self.catalogue(into)["path"] if into else ""
        if target == cat["path"] or target.startswith(f"{cat['path']}/"):
            raise ValueError("a catalogue can't go inside itself")
        if target == _parent(cat["path"]):
            return cat
        name = _free(self.catalogues(), target, _leaf(cat["path"]), cat["id"])
        return self._repath(cat, _join(target, name))

    def _repath(self, cat: dict[str, Any], path: str) -> dict[str, Any]:
        old = cat["path"]
        moved = [
            {**c, "path": path + c["path"][len(old) :]}
            if c["path"] == old or c["path"].startswith(f"{old}/")
            else c
            for c in self.catalogues()
        ]
        self._save_catalogues(moved)
        return {**cat, "path": path}

    def merge_catalogues(self, incoming: list[dict[str, Any]]) -> dict[str, str]:
        """Add catalogues from elsewhere (an import, the defaults), keeping their ids. One whose id
        is here already stays as it is; one whose path is here under another id is that one.
        Returns each incoming id's id here."""
        ids, cats, added = self.planned_catalogues(incoming)
        if added:
            self._save_catalogues(cats)
        return ids

    def planned_catalogues(
        self, incoming: list[dict[str, Any]]
    ) -> tuple[dict[str, str], list[dict[str, Any]], bool]:
        """What `merge_catalogues` would do, saving nothing: each incoming id's id here, the
        catalogues there would be, and whether any are added."""
        cats = self.catalogues()
        by_id = {c["id"]: c for c in cats}
        by_path = {c["path"]: c for c in cats}
        ids: dict[str, str] = {}
        added = []
        for c in incoming:
            cid, path = str(c.get("id") or ""), clean_path(str(c.get("path") or ""))
            if cid in by_id:
                ids[cid] = cid
            elif path in by_path:
                ids[cid] = by_path[path]["id"]
            else:
                cat = {"id": cid or str(uuid.uuid4()), "path": path}
                added.append(cat)
                by_id[cat["id"]] = by_path[path] = cat
                ids[cid] = cat["id"]
        return ids, [*cats, *added], bool(added)

    def delete_catalogue(self, ref: str) -> list[dict[str, Any]]:
        """Delete a catalogue and those inside it; returns what was deleted. Their assets become
        Unassigned, as in Blender: assets name catalogues by id, so no workflow changes."""
        cat = self.catalogue(ref)
        path = cat["path"]
        cats = self.catalogues()
        gone = [c for c in cats if c["path"] == path or c["path"].startswith(f"{path}/")]
        self._save_catalogues([c for c in cats if c not in gone])
        return gone
