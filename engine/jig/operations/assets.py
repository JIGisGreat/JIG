"""Assets, resources and catalogues (docs/library/assets.md)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from .. import agents, dashboards, fonts, images, layouts, prompts, revisions, sharing, themes
from ..document import Asset
from ..library import link_key, parse_key
from .base import Cause, Invalid, NotFound, OperationsBase


class AssetOps(OperationsBase):
    # ── Assets (docs/library/assets.md) ───────────────────────────────────────

    def list_assets(self) -> list[dict[str, Any]]:
        """Every asset of every kind (docs/library/assets.md#kinds): workflows, agents, skills,
        prompts, dashboards, layouts, saved workspaces, themes and fonts. A workflow JIG ships
        has `shipped`."""
        # JIG's own workflows are marked, so a picker can keep them apart from the user's.
        shipped = self.defaults.workflow_ids()
        workflows = [
            {**a, "shipped": True} if a["workflow"]["id"] in shipped else a
            for a in self.library.assets()
        ]
        agents_ = [a for a in self.agent_assets() if a["asset"]]
        boards = [d for d in self.dashboard_assets() if d["asset"]]
        boards += [w for w in self.layout_assets() if w["asset"]]
        boards += [w for w in self.workspace_assets() if w["asset"]]
        found = (
            workflows
            + agents_
            + boards
            + self.skill_assets()
            + self.prompt_assets()
            + self.theme_assets()
            + self.font_assets()
        )
        return sorted(found, key=lambda a: a["name"].lower())

    def asset_ref(self, key: str) -> tuple[str, str]:
        """(workflow id, group id) of an asset key, or of a bare workflow id (its root)."""
        key = key.strip()
        ref = parse_key(key)
        if ref:
            return ref
        wf = self.library.load(key) if key else None
        if wf is None:
            raise NotFound("no asset or saved workflow {key}", key=repr(key))
        return key, wf.root

    def set_asset(self, key: str, asset: Asset | None, cause: Cause | None = None) -> str:
        """Mark a group as an asset with this metadata, change it, or (None) clear it.
        Returns its asset key. An agent key marks or clears an agent; its description and
        catalogue are its own, so they're set on it (docs/library/assets.md#kinds)."""
        for prefix, update_own in (
            (agents.AGENT_PREFIX, self.update_agent),
            (dashboards.DASHBOARD_PREFIX, self.update_dashboard),
            (layouts.LAYOUT_PREFIX, self.update_layout),
            (sharing.WORKSPACE_PREFIX, self.update_workspace),
        ):
            if not key.strip().startswith(prefix):
                continue
            if asset is None:
                return update_own(key, {"asset": False}, cause)["key"]
            # Only what's given, so marking one gets the defaults for the rest.
            meta = asset.model_dump(mode="json", exclude_unset=True)
            own = {k: meta.pop(k, None) for k in ("description", "catalogue")}
            change = {"asset": meta or True, **{k: v for k, v in own.items() if v}}
            return update_own(key, change, cause)["key"]
        for prefix, kind, update in (
            (agents.SKILL_PREFIX, "skill", self.update_skill),
            (prompts.PROMPT_PREFIX, "prompt", self.update_prompt),
            (themes.THEME_PREFIX, "theme", self.update_theme),
            (fonts.FONT_PREFIX, "font", self.update_font),
        ):
            if key.strip().startswith(prefix):
                # Always an asset: its metadata is in its file's front matter.
                if asset is None:
                    raise Invalid("a {kind} is always an asset", kind=kind)
                return update(key, asset.model_dump(mode="json"), cause)["key"]
        if key.strip().startswith(images.PREFIX):
            raise Invalid("an image isn't an asset: it's offered wherever a picture is picked")
        wf_id, gid = self.asset_ref(key)
        self.update_group(wf_id, gid, asset=asset, set_asset=True, cause=cause)
        return link_key(wf_id, gid)

    def asset_meta(self, key: str) -> Asset | None:
        if key.strip().startswith(sharing.WORKSPACE_PREFIX):
            return self.workspace_meta(key)
        own_prefixes = (agents.AGENT_PREFIX, dashboards.DASHBOARD_PREFIX, layouts.LAYOUT_PREFIX)
        if key.strip().startswith(own_prefixes):
            a: agents.Agent | dashboards.Dashboard | layouts.Layout
            if key.strip().startswith(agents.AGENT_PREFIX):
                a = self._agent(key)
            elif key.strip().startswith(layouts.LAYOUT_PREFIX):
                a = self._layout(key)
            else:
                a = self._dashboard(key)
            if a.asset is None:
                return None
            return a.asset.model_copy(
                update={"description": a.description, "catalogue": a.catalogue}
            )
        if key.strip().startswith(
            (agents.SKILL_PREFIX, prompts.PROMPT_PREFIX, themes.THEME_PREFIX, fonts.FONT_PREFIX)
        ):
            found = next((x for x in self.list_assets() if x["key"] == key.strip()), None)
            if found is None:
                raise NotFound("no asset {ref}", ref=repr(key.strip()))
            return Asset.model_validate({k: found[k] for k in Asset.model_fields})
        wf_id, gid = self.asset_ref(key)
        wf = self.library.load(wf_id)
        g = wf.groups.get(gid) if wf else None
        if g is None:
            raise NotFound("no group {gid} in {wf_id}", gid=repr(gid), wf_id=repr(wf_id))
        return g.asset

    # ── Resources (docs/editors/resource-manager.md) ──────────────────────────

    def list_resources(self) -> list[dict[str, Any]]:
        """Everything the user has made, asset or not: every saved workflow (by its root's key),
        groups in them that are assets, agents, dashboards, layouts, saved workspaces (`canvas`
        on a canvas), skills, prompts, themes, fonts and images.
        Each has `type`, `key`, `name`, `catalogue`, `description`, `asset`, `updated` (an ISO
        time) and `users`, what uses it (`resource_users`)."""
        out = self._resources()
        users = self.resource_users()
        for r in out:
            r["users"] = users.get(r["key"], [])
        return sorted(out, key=lambda r: r["name"].lower())

    def _resources(self) -> list[dict[str, Any]]:
        """`list_resources` without what uses each, unsorted."""
        out: list[dict[str, Any]] = []
        groups = [a for a in self.library.assets() if not a["root"]]
        for w in self.store.list():
            out.append(
                {
                    "key": link_key(w["id"], self._root_id(w["id"])),
                    "type": "workflow",
                    "name": w["name"],
                    "workflow": {"id": w["id"], "name": w["name"]},
                    "root": True,
                    "usage": w["usage"],
                    "asset": w["asset"],
                    "catalogue": w["catalogue"],
                    "description": w["description"],
                    "preview": w["preview"],
                    "locked": w["locked"],
                    "updated": w["updated"],
                }
            )
        for g in groups:
            out.append({**g, "asset": True})
        out += self.agent_assets()
        out += self.dashboard_assets()
        out += self.layout_assets()
        out += self.workspace_assets()
        out += [{**s, "asset": True} for s in self.skill_assets()]
        out += [{**p, "asset": True} for p in self.prompt_assets()]
        out += self.theme_assets()
        out += self.font_assets()
        out += self.image_resource_list()
        return out

    def resource_users(self) -> dict[str, list[dict[str, str]]]:
        """What uses each resource, by its key, as Blender counts a data-block's users: every
        document that names it besides its own (a workflow linking it, an agent's behaviour,
        prompt, tools or skills, a dashboard's placements, a layout's sources, a saved workspace's
        areas, an automation's or a task's target, an image named in a workflow, a site's icon and
        share picture). Each user is its `kind`, `key` (an id for an automation or a task list)
        and `name`. Chats and the window's layout aren't users."""
        # Each kind, key, name, the keys it names and its own prefix. The keys of a file's
        # document are kept until the file changes: walking every workflow is most of the time.
        docs: list[tuple[str, str, str, set[str], str]] = []
        files: list[Path] = []

        def kept(path: Path, doc: Callable[[], Any]) -> set[str]:
            files.append(path)
            return self.file_keys.get(path, lambda _: sharing.keys_in(doc())) or set()

        for w in self.store.list():
            wf = self.library.load(w["id"])
            if wf is not None:
                key = link_key(wf.id, wf.root)
                keys = kept(self.store._path(wf.id), wf.dump)
                docs.append(("workflow", key, wf.name, keys, link_key(wf.id, "")))
        for a, _ in self.agents.list():
            docs.append(("agent", a.key, a.name, sharing.keys_in(a.model_dump(mode="json")), a.key))
        for d, _ in self.dashboards.list():
            docs.append(
                ("dashboard", d.key, d.name, sharing.keys_in(d.model_dump(mode="json")), d.key)
            )
        for wg, _ in self.layouts.list():
            docs.append(
                ("layout", wg.key, wg.name, sharing.keys_in(wg.model_dump(mode="json")), wg.key)
            )
        for ws, _ in self.workspaces.list():
            key = f"{sharing.WORKSPACE_PREFIX}{ws['id']}"
            docs.append(("workspace", key, ws["name"], sharing.keys_in(ws), key))
        for t, _ in self.themes.list():
            if not self.themes.is_built_in(t.id):
                named = {fonts.FONT_PREFIX + i for i in self.fonts_named(t.model_dump(mode="json"))}
                docs.append(("theme", t.key, t.name, named, t.key))
        for s in self.skills.list():
            docs.append(("skill", s.key, s.name, kept(s.path, s.path.read_text), s.key))
        for p in self.prompts.list():
            docs.append(("prompt", p.key, p.name, kept(p.path, p.path.read_text), p.key))
        for site in self.sites.list():
            # A site's icon and share picture, when they're image resources.
            named = {r for r in (site.icon, site.image) if r.startswith(images.PREFIX)}
            docs.append(("site", site.key, site.name, named, site.key))
        for auto in self.automations.items.values():
            docs.append(("automation", auto.id, auto.name, sharing.keys_in(auto.dump()), auto.id))
        for lst in self.tasks.ordered():
            docs.append(("tasks", lst.id, lst.name, sharing.keys_in(lst.dump()), lst.id))
        self.file_keys.keep(files)
        out: dict[str, list[dict[str, str]]] = {}
        for kind, key, name, keys, own in docs:
            for k in keys:
                # A workflow's own groups are its own: its prefix, `lib:<id>:`.
                if k == own or (own.endswith(":") and k.startswith(own)):
                    continue
                out.setdefault(k, []).append({"kind": kind, "key": key, "name": name})
        for users in out.values():
            users.sort(key=lambda u: u["name"].lower())
        return out

    def _root_id(self, wf_id: str) -> str:
        wf = self.library.load(wf_id)
        return wf.root if wf else "root"

    def set_catalogue(self, key: str, catalogue: str | None, cause: Cause | None = None) -> str:
        """File any resource in a catalogue (None: Unassigned): a workflow, asset or not, a group
        asset, an agent, a dashboard, a layout, a saved workspace, a skill, a prompt or an image
        (docs/library/assets.md#catalogues). Returns its key."""
        key = key.strip()
        catalogue = catalogue or None
        if catalogue is not None:
            ref = catalogue
            catalogue = self._catalogues(lambda: self.library.catalogue(ref))["id"]
        if key.startswith(agents.AGENT_PREFIX):
            return self.update_agent(key, {"catalogue": catalogue}, cause)["key"]
        if key.startswith(dashboards.DASHBOARD_PREFIX):
            return self.update_dashboard(key, {"catalogue": catalogue}, cause)["key"]
        if key.startswith(layouts.LAYOUT_PREFIX):
            return self.update_layout(key, {"catalogue": catalogue}, cause)["key"]
        if key.startswith(sharing.WORKSPACE_PREFIX):
            return self.update_workspace(key, {"catalogue": catalogue}, cause)["key"]
        if key.startswith(agents.SKILL_PREFIX):
            return self.update_skill(key, {"catalogue": catalogue}, cause)["key"]
        if key.startswith(prompts.PROMPT_PREFIX):
            return self.update_prompt(key, {"catalogue": catalogue}, cause)["key"]
        if key.startswith(themes.THEME_PREFIX):
            return self.update_theme(key, {"catalogue": catalogue}, cause)["key"]
        if key.startswith(fonts.FONT_PREFIX):
            return self.update_font(key, {"catalogue": catalogue}, cause)["key"]
        if key.startswith(images.PREFIX):
            return self.update_image(key, {"catalogue": catalogue}, cause)["key"]
        wf_id, gid = self.asset_ref(key)
        with revisions.held:  # read and written whole, as a save is
            self._file_workflow(wf_id, gid, key, catalogue, cause)
        return link_key(wf_id, gid)

    def _file_workflow(
        self, wf_id: str, gid: str, key: str, catalogue: str | None, cause: Cause | None
    ) -> None:
        wf = self.library.load(wf_id) if self._unlocked(wf_id, cause) is not None else None
        if wf is None or gid not in wf.groups:
            raise NotFound("no resource {key}", key=repr(key))
        g = wf.groups[gid]
        if g.asset is not None:
            self.update_group(
                wf_id,
                gid,
                asset=g.asset.model_copy(update={"catalogue": catalogue}),
                set_asset=True,
                cause=cause,
            )
        elif gid == wf.root:
            was = self.store.revision(wf_id)
            self.store.put(wf.model_copy(update={"catalogue": catalogue}))
            path = (
                self._catalogues(lambda: self.library.catalogue(catalogue))["path"]
                if catalogue
                else "Unassigned"
            )
            self._done(
                f"Moved “{wf.name}” to {path}", cause, workflow={"id": wf.id, "name": wf.name}
            )
            self._workflow_placed(wf.id, cause, was, {"catalogue": catalogue})
        else:
            raise Invalid("a group is filed in a catalogue only as an asset: mark it as one first")

    # ── Catalogues ─────────────────────────────────────────────────────────────

    def list_catalogues(self) -> list[dict[str, Any]]:
        return self.library.catalogues()

    def _catalogues(self, fn: Callable[[], Any]) -> Any:
        try:
            return fn()
        except LookupError as e:
            raise NotFound(str(e).strip("'\"")) from e
        except ValueError as e:
            raise Invalid(str(e)) from e

    def add_catalogue(
        self,
        path: str,
        unique: bool = False,
        cause: Cause | None = None,
        cat_id: str | None = None,
    ) -> dict:
        """A catalogue at `path` (with its parents). With `cat_id`, one with that id: a catalogue
        brought back keeps the id its assets name."""
        before = {c["id"] for c in self.library.catalogues()}
        if cat_id:
            ids = self._catalogues(
                lambda: self.library.merge_catalogues([{"id": cat_id, "path": path}])
            )
            cat = self.library.catalogue(ids[cat_id])
        else:
            cat = self._catalogues(lambda: self.library.add_catalogue(path, unique))
        if cat["id"] not in before:
            self._done(f"Added the catalogue “{cat['path']}”", cause)
            self._changed("catalogues")
        return cat

    def rename_catalogue(self, ref: str, name: str, cause: Cause | None = None) -> dict:
        old = self._catalogues(lambda: self.library.catalogue(ref))
        cat = self._catalogues(lambda: self.library.rename_catalogue(ref, name))
        if cat["path"] != old["path"]:
            self._done(f"Renamed the catalogue “{old['path']}” to “{cat['path']}”", cause)
            self._changed("catalogues")
        return cat

    def move_catalogue(self, ref: str, into: str | None, cause: Cause | None = None) -> dict:
        old = self._catalogues(lambda: self.library.catalogue(ref))
        cat = self._catalogues(lambda: self.library.move_catalogue(ref, into))
        if cat["path"] != old["path"]:
            self._done(f"Moved the catalogue “{old['path']}” to “{cat['path']}”", cause)
            self._changed("catalogues")
        return cat

    def delete_catalogue(self, ref: str, cause: Cause | None = None) -> list[dict]:
        gone = self._catalogues(lambda: self.library.delete_catalogue(ref))
        inside = f" and {len(gone) - 1} inside it" if len(gone) > 1 else ""
        self._done(f"Deleted the catalogue “{gone[0]['path']}”{inside}", cause)
        self._changed("catalogues")
        return gone
