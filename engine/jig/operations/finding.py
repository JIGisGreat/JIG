"""Find Anything (docs/architecture/operations/window.md#find-anything): what's been made, found by
its name, description and tags in one search, closest first, as the editor's search finds
(`matching.py`). The command palette asks it as the user types, and agents use its node as a
tool. In a project it finds what the project has, as the window's lists show it
(docs/library/projects.md#being-in-a-project), unless asked for all.

Files and folders are found by name (`finding_files.py`); mail and files' contents need indexes
of their own."""

from __future__ import annotations

import heapq
import json
from collections.abc import Iterable, Iterator
from functools import cached_property
from pathlib import Path
from typing import Any

from .. import doc_set, images, matching, projects
from ..library import link_key
from ..storage import ReadCache
from ..tasks import INBOX
from .base import Invalid, NotFound, Unavailable
from .finding_files import FILE_KINDS, FindFileOps, Thing, file_extras

# Each kind, as the editor's `kinds.ts` names them, in the order they're listed.
KINDS = (
    "workflow",
    "behaviour",
    "agent",
    "skill",
    "prompt",
    "dashboard",
    "layout",
    "theme",
    "font",
    "image",
    "chat",
    "task_list",
    "task",
    "event",
    "contact",
    "automation",
    "project",
    "collection",
    "doc",
    "folder",
    "file",
)
# Kinds kept in the database, which may not be open yet.
IN_DATABASE = frozenset({"chat", "event", "contact"})
LIMIT = 10
MOST = 100
# How much of a description a result carries.
SHOWN = 200


def _summary(path: Path) -> dict[str, Any]:
    """An agent's, dashboard's, widget's, theme's or font's file as searched: its id, name,
    description, tags (an asset's, or its own) and icon, without making a model of it."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    asset = data.get("asset")
    tags = asset.get("tags") if isinstance(asset, dict) else data.get("tags")
    return {
        "id": str(data.get("id") or path.stem),
        "name": str(data.get("name") or ""),
        "description": str(data.get("description") or ""),
        "tags": " ".join(str(t) for t in tags) if isinstance(tags, list) else "",
        "icon": data.get("icon") if isinstance(data.get("icon"), str) else None,
    }


def _tags(meta: dict[str, Any]) -> str:
    tags = meta.get("tags")
    return " ".join(str(t) for t in tags) if isinstance(tags, list) else ""


class _Scope:
    """Which keys a project has, as the window's lists find them (`project.svelte.ts`' `shows`):
    a workflow by any of its link keys. None has everything."""

    def __init__(
        self, project: str | None = None, keys: Iterable[str] = (), paths: Iterable[str] = ()
    ):
        self.project = project
        self.keys = None if project is None else set(keys)
        # The files and folders it points to, whose files are found.
        self.paths = None if project is None else list(paths)
        self.workflows = {k.split(":")[1] for k in self.keys or () if k.startswith("lib:")}

    def has(self, *keys: str) -> bool:
        if self.keys is None:
            return True
        for k in keys:
            if k.startswith("lib:") and k.split(":")[1] in self.workflows:
                return True
            if k in self.keys:
                return True
        return False


class FindOps(FindFileOps):
    # ── Find Anything ────────────────────────────────────────────────────────

    @cached_property
    def _find_files(self) -> ReadCache[dict[str, Any]]:
        """Agents', dashboards', layouts', themes' and fonts' files as searched, read again when
        one changes."""
        return ReadCache()

    async def find_anything(
        self,
        query: str,
        kinds: Iterable[str] | str | None = None,
        project: str = "",
        all_projects: bool = False,
        limit: int = LIMIT,
    ) -> dict[str, Any]:
        """What `query` finds, closest first, at most `limit` of each kind (`KINDS`; `kinds` keeps
        those, all when empty), and how many of each it `found`. Each result is its `kind`,
        `key`, `id`, `name`, `description` (its start) and `score`, and some more: an icon, a
        task's `list`, an event's `calendar` and `begins`, a contact's `address_book`, a file's
        or folder's `path` and `folder`, a file's `extension` and `mime`. An empty query finds
        everything, by name. In `project` (a project's or collection's key), or the one the
        window or run is in when it's empty, only what it has (files in the folders it points
        to), unless `all_projects`; projects and JIG's docs (`doc`) are always all found.
        Kinds in the database are `unsearched` while it can't be reached."""
        wanted = self._find_kinds(kinds)
        limit = max(1, min(int(limit or LIMIT), MOST))
        scope = _Scope() if all_projects else self._find_scope(project)
        ranked: list[dict[str, Any]] = []
        found: dict[str, int] = {}
        unsearched: list[str] = []
        for kind in wanted:
            if kind in FILE_KINDS:
                scored = await self._find_named(kind, query, scope.paths)
            else:
                try:
                    things = await self._find_things(kind, scope)
                except Unavailable:
                    unsearched.append(kind)
                    continue
                scored = [(s, t) for t in things if (s := matching.score(query, t[2], *t[3])) > 0]
            found[kind] = len(scored)
            best = heapq.nsmallest(limit, scored, key=lambda st: (-st[0], st[1][2].lower()))
            ranked += [self._find_result(t, s) for s, t in best]
        ranked.sort(key=lambda r: (-r["score"], r["name"].lower()))
        return {"results": ranked, "found": found, "unsearched": unsearched}

    @staticmethod
    def _find_kinds(kinds: Iterable[str] | str | None) -> list[str]:
        if isinstance(kinds, str):
            kinds = kinds.split(",")
        given = [k.strip() for k in kinds or () if k and k.strip()]
        for k in given:
            if k not in KINDS:
                raise Invalid(
                    "{kind} isn't a kind Find Anything finds: one of {kinds}",
                    kind=repr(k),
                    kinds=", ".join(KINDS),
                )
        return [k for k in KINDS if k in given] if given else list(KINDS)

    def _find_scope(self, project: str) -> _Scope:
        """The project or collection named, or the window's or run's project; none outside
        one. One named that isn't there is an error; the window's that's gone is none."""
        ref = project.strip()
        if ref:
            p = self.projects.get(ref)
            if p is None:
                raise NotFound("no project or collection {ref}", ref=repr(ref))
            return _Scope(p.key, p.keys, p.paths)
        key = self.scope()
        p = self.projects.get(key) if key else None
        return _Scope(p.key, p.keys, p.paths) if p is not None else _Scope()

    @staticmethod
    def _find_result(t: Thing, score: float) -> dict[str, Any]:
        kind, key, name, _, shown, extra = t
        text = " ".join(shown.split())
        if len(text) > SHOWN:
            text = text[: SHOWN - 1].rstrip() + "…"
        return {
            "kind": kind,
            "key": key,
            "name": name,
            "description": text,
            "score": round(score, 2),
            **extra,
            **(file_extras(kind, key) if kind in FILE_KINDS else {}),
        }

    async def _find_things(self, kind: str, scope: _Scope) -> list[Thing]:
        """Every thing of a kind in the scope, as it's searched."""
        if kind in IN_DATABASE:
            with self._db():
                return await self._find_kept(kind, scope)
        if kind in ("project", "collection", "task_list", "task", "doc"):
            return list(self._find_listed(kind, scope))
        return [t for t in self._find_listed(kind, scope) if scope.has(t[1])]

    def _find_listed(self, kind: str, scope: _Scope) -> Iterator[Thing]:
        if kind in ("workflow", "behaviour"):
            for w in self.store.list():
                if (w["usage"] == "behaviour") == (kind == "behaviour"):
                    yield (
                        kind,
                        link_key(w["id"], w["root"]),
                        w["name"],
                        (w["description"], " ".join(w["tags"])),
                        w["description"],
                        {"id": w["id"]},
                    )
        elif kind in ("agent", "dashboard", "layout"):
            store = {"agent": self.agents, "dashboard": self.dashboards, "layout": self.layouts}
            yield from self._find_in_files(kind, store[kind].folder)
        elif kind == "theme":
            # The built-in ones, part of the app, then the user's.
            built_in = self.themes.built_in()
            for t in built_in.values():
                tags = " ".join(t.tags)
                yield (kind, t.key, t.name, (t.description, tags), t.description, {"id": t.id})
            for found in self._find_in_files(kind, self.themes.folder):
                if found[5]["id"] not in built_in:
                    yield found
        elif kind == "font":
            yield from self._find_in_files(kind, self.fonts.folder)
        elif kind in ("skill", "prompt"):
            for s in self.skills.list() if kind == "skill" else self.prompts.list():
                tags = _tags(s.meta)
                yield (kind, s.key, s.name, (s.description, tags), s.description, {"id": s.id})
        elif kind == "image":
            for found, name, description in self.image_resources.names():
                yield (
                    kind,
                    images.PREFIX + found,
                    name,
                    (description,),
                    description,
                    {"id": found},
                )
        elif kind in ("task_list", "task"):
            yield from self._find_tasks(kind, scope)
        elif kind == "doc":
            # JIG's own docs, the same in every project: each page by its title and what it covers.
            for g in doc_set.JIG.groups():
                for p in g["pages"]:
                    covers = p["covers"]
                    path = p["path"]
                    yield (kind, f"doc:{path}", p["title"], (covers, path), covers, {"id": path})
        elif kind == "automation":
            for a in self.automations.items.values():
                key = f"automation:{a.id}"
                yield (kind, key, a.name, (a.description,), a.description, {"id": a.id})
        else:
            records = self.projects.all()
            for p in records.values():
                if p.type != kind:
                    continue
                # A collection inside the project or collection, through any of its parents.
                inside = {x.key for x in projects.ancestors(p, records)}
                if kind == "collection" and scope.project not in (None, *inside):
                    continue
                yield (kind, p.key, p.name, (), "", {"id": p.id})

    def _find_in_files(self, kind: str, folder: Path) -> Iterator[Thing]:
        if not folder.is_dir():
            return
        paths = list(folder.glob("*.json"))
        self._find_files.keep(paths, folder)  # not what's deleted since
        for path in paths:
            s = self._find_files.get(path, _summary)
            if s and s["name"]:
                extra = {"id": s["id"], "icon": s["icon"]}
                key = f"{kind}:{s['id']}"
                yield (kind, key, s["name"], (s["description"], s["tags"]), s["description"], extra)

    def _find_tasks(self, kind: str, scope: _Scope) -> Iterator[Thing]:
        for lst in self.tasks.ordered():
            whole = scope.has(f"task_list:{lst.id}")
            if kind == "task_list":
                if whole or lst.id == INBOX:
                    yield (kind, f"task_list:{lst.id}", lst.name, (), "", {"id": lst.id})
                continue
            for t in lst.tasks:
                key = f"task:{t.id}"
                if whole or scope.has(key):
                    extra = {"id": t.id, "list": lst.id, "icon": t.icon}
                    yield (kind, key, t.title, (t.notes, " ".join(t.tags)), t.notes, extra)

    async def _find_kept(self, kind: str, scope: _Scope) -> list[Thing]:
        """Chats, events or contacts: their names from the database, kept by their stores
        between changes, scored here."""
        out: list[Thing] = []
        if kind == "chat":
            for c in await self.chats.titles():
                key = f"chat:{c['id']}"
                if scope.has(key):
                    out.append((kind, key, c["title"], (), "", {"id": c["id"]}))
        elif kind == "event":
            for e in await self.events.named():
                key = f"event:{e['ref']}"
                if scope.has(f"calendar:{e['calendar']}", key):
                    where = e.get("location") or ""
                    extra = {"id": e["ref"], "calendar": e["calendar"], "begins": e.get("begins")}
                    out.append((kind, key, e.get("title") or "", (where,), where, extra))
        else:
            for c in await self.contacts.named():
                key = f"contact:{c['ref']}"
                if scope.has(f"addressbook:{c['book']}", key):
                    org = c.get("organization") or ""
                    extra = {"id": c["ref"], "address_book": c["book"]}
                    out.append((kind, key, c.get("name") or "", (org,), org, extra))
        return out
