"""The default content (docs/library/sharing/defaults.md); saved workspaces are in
`workspaces.py`."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from .. import (
    agents,
    dashboards,
    layout_file,
    layouts,
    prompts,
    sharing,
    task_history,
)
from ..automations import Automation
from ..document import Workflow
from ..tasks import TaskList
from .base import Cause, NotFound, OperationsBase, describe, user


class DefaultOps(OperationsBase):
    # ── Default content (docs/library/sharing/defaults.md) ──────────

    def seed_defaults(self, first_start: bool) -> None:
        """Copy the defaults in on first start; afterwards, bring unchanged defaults up to date
        with the ones this version of JIG ships, and remove unchanged ones it no longer ships.
        Changed ones are left for Restore Defaults, or kept as the user's."""
        if not first_start:
            self.retire_defaults()
            self.mend_files_tab()
        shipped = self.defaults.workflows()
        seeded = self.defaults.state()["workflows"]
        added, updated = [], []
        for wid, doc in shipped.items():
            have = self.store.get(wid)
            if first_start and have is None:
                added.append(wid)
            elif wid in seeded and have is not None:
                try:
                    unchanged = sharing.fingerprint(have) == seeded[wid]
                except ValueError:
                    unchanged = False
                if unchanged and seeded[wid] != sharing.fingerprint(doc) and not have.get("locked"):
                    updated.append(wid)
        written: list[tuple[str, Any]] = []
        for wid in added + updated:
            self.store.put(Workflow.model_validate(shipped[wid]))
            self.defaults.remember(wid, shipped[wid])
            written.append(("workflows", shipped[wid]))
        for kind in sharing.KINDS:
            for did, doc in self.defaults.documents(kind).items():
                have = self._default_doc(kind, did)
                was = self.defaults.state()[kind].get(did)
                fresh = sharing.doc_fingerprint(kind, doc)
                # A shipped workspace this install never had is added at any start: it only
                # adds an entry to Add Workspace, and an install from before they were assets
                # would have none (docs/library/sharing/defaults.md#changed-reverted-and-updated).
                unseen = kind == "workspaces" and was is None
                if (first_start or unseen) and have is None:
                    added.append(did)
                elif have is None or was is None or was == fresh:
                    continue
                elif sharing.doc_fingerprint(kind, have) == fresh:
                    # The copy is what ships now already, as a migrated one is (a widget's
                    # Bold read as its Weight): only what was seeded is noted.
                    self.defaults.remember(did, doc, kind)
                    continue
                elif sharing.doc_fingerprint(kind, have) == was:
                    updated.append(did)
                else:
                    continue
                self._put_default(kind, doc)
                self.defaults.remember(did, self._shipped_here(kind, doc), kind)
                written.append((kind, doc))
        added += self._seed_used(written)
        if not first_start:
            self.retire_catalogues()
        if first_start:
            # The files folder, which the Files workspace opens on, is there from the start.
            self.paths.files.mkdir(parents=True, exist_ok=True)
        if first_start and self.defaults.catalogues():
            self.library.merge_catalogues(self.defaults.catalogues())
        if first_start and not self.paths.layout.exists():
            startup = self.startup_layout()
            if startup is not None:
                layout_file.write(self.paths.layout, startup)
        if added:
            self._done(f"Added {len(added)} defaults", {"kind": "jig"})
        if updated:
            self._done(f"Updated {len(updated)} defaults to this version", {"kind": "jig"})

    def startup_layout(self) -> dict[str, Any] | None:
        """The window's layout as a new install starts with it: Home first, showing the default
        Home dashboard, and the shipped workspaces marked as startup ones
        (docs/editors/dashboard/home.md). The editor falls back to it when the saved layout
        can't be used (docs/editors/window/workspaces.md#a-layout-that-cant-be-read). None when
        nothing ships."""
        startup = [
            {
                "id": w["id"],
                "name": w["name"],
                "icon": w.get("icon"),
                "icon_colour": w.get("icon_colour"),
                # The workspace asset it's seeded as, so Update Saved Workspace writes it.
                "saved": f"{sharing.WORKSPACE_PREFIX}{w['id']}",
                **sharing.workspace_layout(w),
            }
            for w in self.defaults.workspaces()
            if w.get("startup")
        ]
        if self.dashboards.get(sharing.HOME_DASHBOARD) is not None:
            home = {
                "id": "ws-home",
                "name": "Home",
                "home": True,
                "root": {
                    "kind": "area",
                    "id": "a-home",
                    "type": "dashboard",
                    "spaces": {"dashboard": {"dashboard": f"dashboard:{sharing.HOME_DASHBOARD}"}},
                },
            }
            startup.insert(0, home)
        if not startup:
            return None
        return {"version": 1, "workspaces": startup, "active": startup[0]["id"]}

    def _seed_used(self, written: list[tuple[str, Any]]) -> list[str]:
        """Add what the defaults just written use, when it's a default this install hasn't got:
        an unchanged Assistant updated to a new version names prompts and skills new in it, and
        their catalogues. Walked with a stack. Returns the ids added."""
        added: list[str] = []
        cats: set[str] = set()
        stack = list(written)
        while stack:
            kind, doc = stack.pop()
            cats |= sharing.catalogues_in(kind, doc)
            for used, did in sharing.references(doc):
                if used == "workflows":
                    new = self.defaults.workflows().get(did)
                    if new is None or self.store.get(did) is not None:
                        continue
                    self.store.put(Workflow.model_validate(new))
                elif used in sharing.KINDS:
                    new = self.defaults.documents(used).get(did)
                    if new is None or self._default_doc(used, did) is not None:
                        continue
                    self._put_default(used, new)
                else:
                    continue
                self.defaults.remember(did, new, used)
                added.append(did)
                stack.append((used, new))
        # The catalogues they're filed in, with their parents, if they aren't here.
        here = {c["id"] for c in self.library.catalogues()}
        shipped = self.defaults.catalogues()
        paths = {c["path"] for c in shipped if c["id"] in cats}
        wanted = [
            c
            for c in shipped
            if c["id"] not in here
            and any(p == c["path"] or p.startswith(f"{c['path']}/") for p in paths)
        ]
        if wanted:
            self.library.merge_catalogues(wanted)
        return added

    def _default_doc(self, kind: str, did: str) -> Any:
        """The document a default was seeded as, as it is now: a prompt's or a skill's text."""
        if kind == "prompts":
            p = self.prompts.get(did)
            return p.path.read_text() if p else None
        if kind == "skills":
            sk = self.skills.get(did)
            return sk.path.read_text() if sk else None
        if kind == "tasks":
            # Only the shipped tasks, and those an earlier version shipped: the user's own are
            # theirs. A list with none of them (an Inbox from before one shipped) isn't the
            # default, unless they were moved to other lists.
            lst = self.tasks.lists.get(did)
            shipped = self.defaults.documents(kind).get(did)
            if lst is None or shipped is None:
                return lst.dump() if lst else None
            ids = {t["id"] for t in shipped["tasks"]} | set(self._retired_tasks(did))
            mine = [t.dump() for t in lst.tasks if t.id in ids]
            here = self._shipped_here(kind, shipped)["tasks"]
            return {**lst.dump(), "tasks": mine} if mine or not here else None
        if kind == "agents":
            a = self.agents.get(did)
            return a.model_dump(mode="json") if a else None
        if kind == "dashboards":
            d = self.dashboards.get(did)
            return d.model_dump(mode="json") if d else None
        if kind == "layouts":
            w = self.layouts.get(did)
            return w.model_dump(mode="json") if w else None
        if kind == "workspaces":
            return self.workspaces.get(did)
        auto = self.automations.get(did)
        return auto.dump() if auto else None

    def _put_default(self, kind: str, doc: Any) -> None:
        """Write a shipped default, with its files (pictures, a skill's resources)."""
        if isinstance(doc, str):
            # A prompt's or a skill's text, its id in its front matter.
            if kind == "prompts":
                self.prompts.write(str(prompts.parse(doc)[0]["id"]), doc)
            else:
                did = str(agents.parse_skill(doc)[0]["id"])
                self.skills.write(did, doc, self.defaults.files(kind, did))
            return
        did = str(doc["id"])
        if kind == "tasks":
            lst = TaskList.model_validate(self._shipped_here("tasks", doc))
            here = self.tasks.lists.get(did)
            if here is not None:
                # A task an earlier version shipped goes with the rest of what it shipped.
                gone = set(self._retired_tasks(did))
                kept = [t for t in here.tasks if t.id not in gone]
                here = here.model_copy(update={"tasks": kept})
            self.tasks.save(task_history.restored(lst, here, time.time(), self._by(None)))
        elif kind == "agents":
            self.agents.put(agents.Agent.model_validate(doc))
        elif kind == "dashboards":
            self.dashboards.put(dashboards.Dashboard.model_validate(doc))
        elif kind == "layouts":
            self.layouts.put(layouts.Layout.model_validate(doc))
        elif kind == "workspaces":
            self.workspaces.put(self._shipped_here(kind, doc))
        else:
            self.automations.put(Automation.model_validate(doc))
        if kind in ("agents", "dashboards"):
            store = self.agents if kind == "agents" else self.dashboards
            for name, data in self.defaults.files(kind, did).items():
                if name == Path(name).name:
                    folder = store.files(did)
                    folder.mkdir(parents=True, exist_ok=True)
                    (folder / name).write_bytes(data)

    def _retired_tasks(self, list_id: str) -> list[str]:
        """The tasks an earlier version shipped in a list and this one doesn't."""
        return self.defaults.retired().tasks.get(list_id, [])

    def _shipped_here(self, kind: str, doc: Any) -> Any:
        """A shipped default as it applies here: a task list less the tasks moved to others, and a
        workspace named apart from the user's own saved workspaces."""
        if kind == "workspaces":
            return {**doc, "name": self._free_name(doc["name"], doc["id"])}
        if kind != "tasks":
            return doc
        gone = {t.id for k, lst in self.tasks.lists.items() if k != doc["id"] for t in lst.tasks}
        return {**doc, "tasks": [t for t in doc["tasks"] if t.get("id") not in gone]}

    def _default_changed(self, kind: str, did: str, cause: Cause | None) -> None:
        """Announce a default put back, as its own operations would."""
        by = describe(cause or user())
        if kind == "prompts":
            # Workflows that link it follow, as they follow a saved workflow they link.
            self._changed("assets")
            self._changed("prompt", key=f"prompt:{did}", action="updated", by=by)
            return
        if kind == "tasks":
            self._changed("tasks", list=did, action="updated", by=by)
            return
        if kind == "skills":
            pass  # the Skills editor follows `assets`
        elif kind == "agents":
            self._changed("agents", key=f"agent:{did}", action="updated")
        elif kind == "dashboards":
            self._changed("dashboards", key=f"dashboard:{did}", action="updated", by=by)
        elif kind == "layouts":
            self._changed("layouts", key=f"layout:{did}", action="updated", by=by)
        elif kind == "workspaces":
            key = f"{sharing.WORKSPACE_PREFIX}{did}"
            self._changed("workspaces", key=key, action="updated", by=by)
        else:
            self._changed("automations", id=did, action="saved", by=by)
            return
        self._changed("assets")

    def list_defaults(self) -> list[dict[str, Any]]:
        """Every shipped default and its state: "unchanged", "changed", "deleted" (seeded, then
        deleted) or "new" (never seeded: new in this version, or added since)."""
        seeded = self.defaults.state()["workflows"]
        out = []
        for wid, doc in self.defaults.workflows().items():
            have = self.store.get(wid)
            if have is None:
                status = "deleted" if wid in seeded else "new"
            else:
                try:
                    same = sharing.fingerprint(have) == sharing.fingerprint(doc)
                except ValueError:
                    same = False
                status = "unchanged" if same else "changed"
            out.append(
                {
                    "kind": "workflow",
                    "id": wid,
                    "name": doc["name"],
                    "status": status,
                    "locked": bool(have and have.get("locked")),
                }
            )
        state = self.defaults.state()
        for kind in sharing.KINDS:
            for did, doc in self.defaults.documents(kind).items():
                have = self._default_doc(kind, did)
                if have is None:
                    status = "deleted" if did in state[kind] else "new"
                else:
                    here = self._shipped_here(kind, doc)
                    same = sharing.doc_fingerprint(kind, have) == sharing.doc_fingerprint(
                        kind, here
                    )
                    status = "unchanged" if same else "changed"
                out.append(
                    {
                        "kind": kind.removesuffix("s"),
                        "id": did,
                        "name": sharing.default_name(kind, doc),
                        "status": status,
                    }
                )
        cats = {c["id"]: c for c in self.library.catalogues()}
        for c in self.defaults.catalogues():
            here = cats.get(c["id"])
            status = (
                "deleted"
                if here is None
                else "unchanged"
                if here["path"] == c["path"]
                else "changed"
            )
            out.append({"kind": "catalogue", "id": c["id"], "name": c["path"], "status": status})
        return out

    def restore_default(self, ref: str, cause: Cause | None = None) -> dict[str, Any]:
        """Revert a default to the shipped copy, or bring a deleted or new one back. A locked
        workflow is refused."""
        shipped = self.defaults.workflows()
        if ref in shipped:
            self._unlocked(ref, cause)
            doc = shipped[ref]
            self.store.put(Workflow.model_validate(doc))
            self.defaults.remember(ref, doc)
            where = {"id": ref, "name": doc["name"]}
            self._done(f"Restored the default “{doc['name']}”", cause, workflow=where)
            self._changed("workflow", id=ref, action="saved", by=describe(cause or user()))
            return {"kind": "workflow", "id": ref, "name": doc["name"]}
        for kind in sharing.KINDS:
            doc = self.defaults.documents(kind).get(ref)
            if doc is None:
                continue
            self._put_default(kind, doc)
            self.defaults.remember(ref, self._shipped_here(kind, doc), kind)
            what, name = kind.removesuffix("s"), sharing.default_name(kind, doc)
            self._done(f"Restored the default {sharing.SINGULAR[kind]} “{name}”", cause)
            self._default_changed(kind, ref, cause)
            return {"kind": what, "id": ref, "name": name}
        cat = next((c for c in self.defaults.catalogues() if c["id"] == ref), None)
        if cat is None:
            raise NotFound("no default {ref}", ref=repr(ref))
        here = next((c for c in self.library.catalogues() if c["id"] == ref), None)
        if here is None:
            self.library.merge_catalogues([cat])
        elif here["path"] != cat["path"]:
            self.library._repath(here, cat["path"])
        self._done(f"Restored the default catalogue “{cat['path']}”", cause)
        self._changed("catalogues")
        return {"kind": "catalogue", "id": ref, "name": cat["path"]}
