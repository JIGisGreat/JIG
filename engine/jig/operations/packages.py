"""Packages: what one carries, reading and writing its things, opening one, and what importing it
would do (docs/library/sharing/README.md)."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .. import agents, dashboard_results, sharing
from ..version import VERSION
from .base import Invalid, NotFound, OperationsBase


class PackageOps(OperationsBase):
    # ── Packages (docs/library/sharing/README.md) ────────────────────────────────────
    # Things kept one per file, as a package carries them (docs/library/sharing/packages.md).

    def _package_ids(self, kind: str) -> list[str]:
        """Every id of a kind that's here."""
        if kind == "workflows":
            return [w["id"] for w in self.store.list()]
        if kind == "prompts":
            return [p.id for p in self.prompts.list()]
        if kind == "skills":
            return [s.id for s in self.skills.list()]
        if kind == "agents":
            return [a.id for a, _ in self.agents.list()]
        if kind == "layouts":
            return [w.id for w, _ in self.layouts.list()]
        if kind == "themes":
            # The built-in ones are on every install, so no package carries them.
            return [t.id for t, _ in self.themes.list() if not self.themes.is_built_in(t.id)]
        if kind == "fonts":
            return [f.id for f, _ in self.fonts.list()]
        if kind == "dashboards":
            return [d.id for d, _ in self.dashboards.list()]
        if kind == "automations":
            return list(self.automations.items)
        if kind == "tasks":
            # A chat's list goes with its chat, which no package carries.
            return [lst.id for lst in self.tasks.ordered() if not lst.chat]
        if kind == "workspaces":
            return [ws["id"] for ws, _ in self.workspaces.list()]
        return []

    def _package_doc(self, kind: str, pid: str) -> tuple[Any, dict[str, Path]] | None:
        """One thing as a package carries it, with its files by path in the package; None if
        it isn't here."""
        if kind == "workflows":
            wf = self.library.load(pid)
            # A lock is the user's, on their install: copies go out unlocked.
            return (wf.model_copy(update={"locked": False}).dump(), {}) if wf else None
        if kind == "prompts":
            p = self.prompts.get(pid)
            return (p.path.read_text(), {}) if p else None
        if kind == "skills":
            s = self.skills.get(pid)
            if s is None:
                return None
            got = self.skills.file_paths(s.id)
            return s.path.read_text(), {f"skills/{s.id}/{r}": f for r, f in got.items()}
        if kind in ("agents", "dashboards"):
            store = self.agents if kind == "agents" else self.dashboards
            thing = store.get(pid)
            if thing is None:
                return None
            if isinstance(thing, agents.Agent):
                names = [getattr(thing, slot) for slot in agents.PICTURES]
            else:
                names = [thing.background.picture]
            found = {}
            for name in names:
                if name and (path := store.picture(thing.id, name)):
                    found[f"{kind}/{thing.id}/{name}"] = path
            return thing.model_dump(mode="json"), found
        if kind == "layouts":
            w = self.layouts.get(pid)
            return (w.model_dump(mode="json"), {}) if w else None
        if kind == "themes":
            t = None if self.themes.is_built_in(pid) else self.themes.get(pid)
            return (t.model_dump(mode="json"), {}) if t else None
        if kind == "fonts":
            f = self.fonts.get(pid)
            if f is None:
                return None
            folder = self.fonts.files(f.id)
            return f.model_dump(mode="json"), {
                f"fonts/{f.id}/{x.file}": folder / x.file for x in f.files
            }
        if kind == "automations":
            a = self.automations.get(pid)
            return (a.dump(), {}) if a else None
        if kind == "tasks":
            lst = self.tasks.lists.get(pid)
            # A synced list goes as a copy kept only in JIG: its link is this install's.
            return (lst.unsynced().dump(), {}) if lst else None
        if kind == "workspaces":
            ws = self.workspaces.get(pid)
            return (ws, {}) if ws else None
        return None

    def _write_imported(
        self, kind: str, pid: str, thing: Any, found: Mapping[str, Any], was: str
    ) -> None:
        """Save one thing from a package, with its files (`was` is its id in the package)."""
        if kind == "workflows":
            self.store.put(thing)
        elif kind == "prompts":
            self.prompts.write(pid, thing)
        elif kind == "skills":
            own = f"skills/{was}/"
            self.skills.write(pid, thing, sharing.Under(found, own))
        elif kind == "agents":
            self.agents.put(thing)
        elif kind == "layouts":
            self.layouts.put(thing)
        elif kind == "themes":
            self.themes.put(thing)
        elif kind == "fonts":
            self.fonts.put(thing)
        elif kind == "dashboards":
            self.dashboards.put(thing)
            self.kept_results.only(pid, [])  # what it replaced kept them, not it
        elif kind == "automations":
            self.automations.put(thing)
        elif kind == "tasks":
            self.tasks.save(thing)
        elif kind == "workspaces":
            self.workspaces.put({**thing, "id": pid})
        if kind in ("agents", "dashboards", "fonts"):
            store = {"agents": self.agents, "dashboards": self.dashboards}.get(kind, self.fonts)
            own = f"{kind}/{was}/"
            for p in found:
                name = p[len(own) :]
                # A dashboard's kept results are this install's: never taken from a package.
                if kind == "dashboards" and name == dashboard_results.FILE:
                    continue
                if p.startswith(own) and name == Path(name).name:
                    folder = store.files(pid)
                    folder.mkdir(parents=True, exist_ok=True)
                    sharing.save_file(found, p, folder / name)

    def _gather(
        self, wanted: list[tuple[str, str]], follow: bool, catalogues: bool = False
    ) -> tuple[dict[str, Any], dict[str, sharing.Source]]:
        """The documents wanted, as a package's contents, and their files; with `follow`, what
        they use too (whatever they name by key), and what that uses, and with `catalogues` the
        workflow assets filed in the catalogues their tool entries name (*Include tools'
        catalogues*, docs/library/sharing/exporting.md#links-and-dependencies). Walked with a
        stack."""
        out = sharing.empty_contents()
        found: dict[str, sharing.Source] = {}
        cats: set[str] = set()
        followed: set[tuple[str, bool]] = set()
        assets: list[dict[str, Any]] | None = None
        stack = list(reversed(wanted))
        while stack:
            kind, pid = stack.pop()
            if pid in out[kind]:
                continue
            got = self._package_doc(kind, pid)
            if got is None:
                if (kind, pid) in wanted:
                    raise NotFound("no {kind} {pid}", kind=sharing.SINGULAR[kind], pid=repr(pid))
                continue  # Something it names that's gone: it goes without.
            doc, more = got
            out[kind][pid] = doc
            found.update(more)
            cats |= sharing.catalogues_in(kind, doc)
            if not follow:
                continue
            uses = set(sharing.references(doc))
            # A theme names its fonts by their families' names, not by key.
            uses |= {("fonts", i) for i in self.fonts_named(doc)} if kind == "themes" else set()
            # A workspace names the workflows its node editors show by their ids alone.
            uses |= sharing.workspace_workflows(doc) if kind == "workspaces" else set()
            if catalogues and (named := self._tool_catalogues(kind, doc) - followed):
                followed |= named
                assets = assets if assets is not None else self.library.assets()
                ids: set[str] = set()
                for ref, children in named:
                    ids |= self.library.catalogue_ids(ref, children)
                uses |= {
                    ("workflows", a["workflow"]["id"]) for a in assets if a.get("catalogue") in ids
                }
            stack.extend(r for r in sorted(uses, reverse=True) if r[1] not in out[r[0]])
        out["catalogues"] = sharing.catalogues_for(self.library, cats)
        return out, found

    @staticmethod
    def _tool_catalogues(kind: str, doc: Any) -> set[tuple[str, bool]]:
        """The catalogues a document's tool entries name; a skill's are in its front matter."""
        if kind == "prompts":
            return set()
        if kind == "skills":
            meta = agents.parse_skill(doc)[0]
            tools = meta.get("tools") or []
            doc = {"tools": agents.tool_entries(tools if isinstance(tools, list) else [tools])}
        return sharing.tool_catalogues(doc)

    def _package_file(self, kind: str, pid: str) -> Path | None:
        """The file a thing is kept in, for when it last changed."""
        if kind == "prompts":
            p = self.prompts.get(pid)
            return p.path if p else None
        if kind == "skills":
            sk = self.skills.get(pid)
            return sk.path if sk else None
        if kind == "tasks":
            return self.tasks._path(pid)
        store: Any = {
            "workflows": self.store,
            "agents": self.agents,
            "layouts": self.layouts,
            "themes": self.themes,
            "fonts": self.fonts,
            "dashboards": self.dashboards,
            "automations": self.automations,
            "workspaces": self.workspaces,
        }.get(kind)
        return store._path(pid) if store is not None else None

    def _updated(self, c: dict[str, Any], found: dict[str, sharing.Source]) -> str | None:
        """When what a package carries last changed (docs/library/sharing/packages.md): its
        documents' and files' times, its chats' and its events'. A workspace from the window has
        none, nor has a backup's database."""
        times: list[datetime] = []
        paths = [f for f in found.values() if isinstance(f, Path)]
        for kind in sharing.DOCUMENT_KINDS:
            paths += [f for pid in c[kind] if (f := self._package_file(kind, pid))]
        if c["layout"]:
            paths.append(self.paths.layout)
        paths += [self.projects.folder / f"{pid}.json" for pid in c["projects"] or {}]
        paths += [self.calendars.folder / f"{cid}.json" for cid in c["calendars"] or {}]
        paths += [self.address_books.folder / f"{bid}.json" for bid in c["contacts"] or {}]
        for f in paths:
            try:
                times.append(datetime.fromtimestamp(f.stat().st_mtime, UTC))
            except (OSError, ValueError):
                continue
        for chat in (c["chats"] or {}).get("chats") or []:
            try:
                times.append(datetime.fromisoformat(str(chat.get("updated"))).astimezone(UTC))
            except ValueError:
                continue
        records = [(x, "events") for x in (c["calendars"] or {}).values()]
        records += [(x, "contacts") for x in (c["contacts"] or {}).values()]
        for cal, key in records:
            stamps = [e.get("updated") for e in cal.get(key) or []]
            if seen := [float(t) for t in stamps if isinstance(t, int | float)]:
                times.append(datetime.fromtimestamp(max(seen), UTC))
        if not times:
            return None
        return max(times).isoformat(timespec="seconds").replace("+00:00", "Z")

    def _package(
        self,
        kind: str,
        name: str,
        description: str,
        c: dict[str, Any],
        found: dict[str, sharing.Source],
        items: list[str] | None = None,
    ) -> sharing.Package:
        """A package going out, with its manifest (docs/library/sharing/packages.md)."""
        meta = {
            "format": sharing.PACKAGE,
            "version": sharing.PACKAGE_VERSION,
            "kind": kind,
            "jig": VERSION,
            "name": name,
            "description": description,
            "updated": self._updated(c, found),
            **({"items": items} if items else {}),
            **({"database": {"tables": c["database"]["tables"]}} if c["database"] else {}),
        }
        return sharing.Package(sharing.PACKAGE, meta, c, dict(sorted(found.items())))

    def share_problems(self, keys: list[str]) -> list[dict[str, Any]]:
        """What keeps each of these from being shared
        (docs/library/sharing/exporting.md#backups-and-shared-packages): it must be an asset with a
        description, an author and a licence, or an automation that's here."""
        names = {r["key"]: r["name"] for r in self.list_resources()}
        out = []
        for key in keys:
            if key.startswith(sharing.AUTOMATION_PREFIX):
                # Not an asset: it needs no details, and goes with what it runs.
                ref = sharing.item_reference(key)
                if ref is None or self.automations.get(ref[1]) is None:
                    out.append({"key": key, "name": key, "missing": [], "why": "it isn't here"})
                continue
            try:
                meta = self.asset_meta(key)
            except (NotFound, Invalid):
                out.append({"key": key, "name": key, "missing": [], "why": "it isn't here"})
                continue
            name = names.get(key, key)
            if meta is None:
                out.append({"key": key, "name": name, "missing": [], "why": "it isn't an asset"})
                continue
            missing = [f for f in ("description", "author", "licence") if not getattr(meta, f)]
            if missing:
                why = f"it has no {sharing.words(missing)}"
                out.append({"key": key, "name": name, "missing": missing, "why": why})
        return out
