"""Dashboards (docs/editors/dashboard/README.md)."""

from __future__ import annotations

import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from .. import dashboard_logic, dashboard_wires, dashboards, layouts, revisions
from ..document import Asset
from ..editor_sockets import EDITOR_SOCKETS, EditorSockets
from ..messages import Message, Wrong
from ..names import named
from ..runs import BACKGROUND, INTERACTIVE
from .base import Cause, Invalid, NotFound, OperationsBase, _first_error, describe, user
from .meta import own_meta
from .showing import EDITORS


class BoardOps(OperationsBase):
    # ── Dashboards (docs/editors/dashboard/README.md) ────────────────────────────────

    def _dashboard(self, ref: str) -> dashboards.Dashboard:
        d = self.dashboards.get(str(ref or ""))
        if d is None:
            raise NotFound("no dashboard {ref}", ref=repr(ref))
        return d

    def dashboard_info(self, d: dashboards.Dashboard, targets: bool = True) -> dict[str, Any]:
        """A dashboard as the editor and nodes see it. With `targets`, each workflow form says
        what its workflow takes and gives (or why it's missing)."""
        updated = self.dashboards.updated(d.id) or time.time()
        out = {
            **dashboards.info(d),
            "key": d.key,
            "type": "dashboard",
            "folder": str(self.dashboards.files(d.id)),
            **own_meta(d),
            "updated": datetime.fromtimestamp(updated, UTC).isoformat(),
            # What a change given it as `expect` must still find
            # (docs/architecture/operations/how-it-works.md#whole-document-writes).
            "revision": self.dashboards.revision(d.id),
        }
        if targets:
            for p in out["placements"]:
                if p["source"].startswith(layouts.LAYOUT_PREFIX):
                    p["target"] = self.layout_target(p["source"])
                elif p["source"] != dashboards.AREA_SOURCE:
                    p["target"] = self.target_info(p["source"])
        return out

    def list_dashboards(self) -> list[dict[str, Any]]:
        """Every dashboard, without what its forms run (Get Dashboard has that)."""
        found = [self.dashboard_info(d, targets=False) for d, _ in self.dashboards.list()]
        return sorted(found, key=lambda d: d["name"].lower())

    def get_dashboard(self, ref: str) -> dict[str, Any]:
        return self.dashboard_info(self._dashboard(ref))

    def _dashboard_saved(
        self, d: dashboards.Dashboard, message: str, cause: Cause | None, action: str
    ) -> dict[str, Any]:
        with revisions.held:  # its revision read before another write can land
            self.dashboards.put(d)
            revision = self.dashboards.revision(d.id)
            info = self.dashboard_info(d)
        self._done(message, cause, dashboard={"key": d.key, "name": d.name})
        # With its revision, so a window that has it already needn't read it again.
        by = describe(cause or user())
        self._changed("dashboards", key=d.key, action=action, revision=revision, by=by)
        self._changed("assets")
        return info

    def _dashboard_model(
        self,
        data: dict[str, Any],
        before: dashboards.Dashboard | None = None,
        restored: bool = False,
    ) -> dashboards.Dashboard:
        """A dashboard from `data`, its wires checked (`dashboard_wires.py`): the placements and
        parameters `before` had and it hasn't take their wires with them, and only wires it adds
        are checked; with `restored` (an undo, a redo, a copy), only for loops."""
        old = before.wired() if before else []
        listed = [*(data.get("placements") or []), *(data.get("logic") or [])]
        ids = {p.get("id") for p in listed if isinstance(p, dict)}
        removed = [p.id for p in old if p.id not in ids]
        params = {q.get("id") for q in data.get("parameters") or [] if isinstance(q, dict)}
        dropped = [q.id for q in before.parameters if q.id not in params] if before else []
        context = {"removed": removed, "removed_parameters": dropped}
        try:
            d = dashboards.Dashboard.model_validate(data, context=context)
        except ValidationError as e:
            raise Invalid(_first_error(e)) from e
        given = {q.id: q.type for q in d.parameters}
        try:
            dashboard_logic.check_logic(self.registry, d.logic)
            dashboard_wires.check(d.wired(), old, self.wired_sockets, given, restored)
        except Wrong as e:
            raise Invalid(str(e)) from e
        return d

    def check_dashboard_wires(self, ref: str) -> dict[str, Any]:
        """Whether a dashboard's saved wires loop, as its widgets' interfaces are now: `loop`
        says which wire makes one (None when none does), and `loop_said` is it for translation."""
        d = self._dashboard(ref)
        found = dashboard_wires.loop_in(
            d.wired(), self.wired_sockets, {q.id: q.type for q in d.parameters}
        )
        return {
            "loop": str(found) if found else None,
            "loop_said": found.said() if found else None,
        }

    def wired_sockets(
        self, p: dashboards.Placement | dashboard_logic.LogicNode
    ) -> dashboard_wires.Sockets:
        """What a placement or a logic node offers wires."""
        if isinstance(p, dashboard_logic.LogicNode):
            return dashboard_logic.logic_sockets(self.registry, p)
        return self.placement_sockets(p)

    def placement_sockets(self, p: dashboards.Placement) -> dashboard_wires.Sockets:
        """What a placement offers wires: its workflow's Group Input and Output, its widget's
        interface or its editor's descriptor (a Dashboard's, the shown dashboard's parameters).
        One that's missing offers nothing."""
        if p.source == dashboards.AREA_SOURCE:
            kind = p.area.type if p.area else ""
            found = EDITOR_SOCKETS.get(kind, EditorSockets())
            if kind == "dashboard" and p.area:
                # A nested dashboard takes its parameters, as a group instance its inputs.
                shown = self.dashboards.get(
                    str(p.area.spaces.get("dashboard", {}).get("dashboard"))
                )
                found = EditorSockets(
                    inputs={q.id: q.type for q in shown.parameters} if shown else {}
                )
            return dashboard_wires.area_sockets(p.title or Message(EDITORS.get(kind, kind)), found)
        if p.source.startswith(layouts.LAYOUT_PREFIX):
            w = self.layouts.get(p.source)
            if w is None or w.type != "widget":
                return dashboard_wires.Sockets(p.title or Message("a missing widget"))
            return dashboard_wires.widget_sockets(
                p.title or w.name,
                {q.id: q.type for q in w.parameters},
                {o.id: o.type for o in w.outputs},
                {e.id: e.source is not None for e in w.events},
            )
        try:
            wf = self.runnable(p.source)
        except (NotFound, Invalid):
            return dashboard_wires.Sockets(p.title or Message("a missing workflow"))
        face = wf.groups[wf.root].interface
        return dashboard_wires.form_sockets(
            p.title or wf.name,
            {s.id: s.type for s in face.inputs},
            {s.id: s.type for s in face.outputs},
        )

    def create_dashboard(
        self, data: dict[str, Any] | None = None, cause: Cause | None = None
    ) -> dict[str, Any]:
        """A new dashboard: empty, or with what `data` gives (name, grid, placements,
        background; an `id`, to make one again when its delete is undone). With `restore`, its
        wires were saved before (a copy, an undo), so they're checked only for loops."""
        data = named(
            {k: v for k, v in (data or {}).items() if k not in ("format", "version", "key")}
        )
        restored = bool(data.pop("restore", False))
        if data.get("id") and self.dashboards.get(str(data["id"])) is not None:
            raise Invalid("there's a dashboard {id} already", id=repr(data["id"]))
        if data.get("asset"):
            data["asset"] = self._marked(None, data["asset"])
        d = self._dashboard_model(data, restored=restored)
        if d.background.picture and self.dashboards.picture(d.id, d.background.picture) is None:
            d.background.picture = None
        done = self._dashboard_saved(d, f"Made the dashboard “{d.name}”", cause, "created")
        self._join_made(cause, keys=[d.key])
        return done

    def update_dashboard(
        self, ref: str, changes: dict[str, Any], cause: Cause | None = None
    ) -> dict[str, Any]:
        """Change a dashboard: its name, description, catalogue, icon, grid (`columns`,
        `row_height`, `gap`), `placements`, `parameters` and `logic` (each the whole list),
        `keep_author`,
        `background` (merged: picture (a file name in its folder, or null), dim, blur, and
        `layers`, its effects bottom to top, the whole list, or null for Preferences') or asset
        metadata (`asset`: false clears it, true or an object marks it). With `restore`, an undo
        or a redo, its wires were saved before, so they're checked only for loops. With `expect`,
        the `revision` the caller last saw, a dashboard written since is left as it is
        (`Changed`): the editor's changes, and an undo that would remove another's. A node or an
        agent sends none and changes the dashboard as it is."""
        changes = dict(changes or {})
        expect = changes.pop("expect", None)
        with revisions.held:
            d = self._dashboard(ref)
            revisions.check(expect, self.dashboards.path(d.id), d.name)
            return self._update_dashboard(d, changes, cause)

    def _update_dashboard(
        self, d: dashboards.Dashboard, changes: dict[str, Any], cause: Cause | None
    ) -> dict[str, Any]:
        data = d.model_dump(mode="json")
        named(changes, d.name)
        restored = bool(changes.pop("restore", False))
        if "asset" in changes:
            data["asset"] = self._marked(data["asset"], changes.pop("asset"))
        meta = {k: changes.pop(k) for k in list(changes) if k in Asset.model_fields}
        for k in ("description", "catalogue"):
            if k in meta:
                data[k] = meta.pop(k)
        if meta and data["asset"] is not None:
            data["asset"] = {**data["asset"], **meta}
        if "background" in changes:
            bg = changes.pop("background") or {}
            if not isinstance(bg, dict):
                raise Invalid("background must be an object")
            if "effect" in bg or "effects" in bg:
                raise Invalid(
                    "a background's effects are its layers, each an effect and its settings"
                )
            picture = bg.get("picture")
            if picture and self.dashboards.picture(d.id, str(picture)) is None:
                raise Invalid(
                    "“{name}” has no picture {picture}", name=d.name, picture=repr(picture)
                )
            data["background"] = {**data["background"], **bg}
            if "layers" in bg:
                # Settings kept from before stacks are the stack's own once it's set.
                data["background"].pop("effects", None)
        plain = (
            "name",
            "icon",
            "columns",
            "row_height",
            "gap",
            "placements",
            "parameters",
            "logic",
        )
        for k in (*plain, "keep_author"):
            if k in changes:
                data[k] = changes.pop(k)
        if changes:
            raise Invalid("a dashboard has no {list}", list=", ".join(sorted(changes)))
        new = self._dashboard_model(data, d, restored)
        if new == d:
            return self.dashboard_info(d)  # nothing changed, so nothing is recorded
        return self._dashboard_saved(new, f"Changed the dashboard “{new.name}”", cause, "updated")

    def delete_dashboard(self, ref: str, cause: Cause | None = None) -> str:
        """Delete a dashboard. Its picture is kept until the engine restarts, for undo."""
        d = self._dashboard(ref)
        self.dashboards.delete(d.id)
        self._done(
            f"Deleted the dashboard “{d.name}”", cause, dashboard={"key": d.key, "name": d.name}
        )
        self._changed("dashboards", key=d.key, action="deleted", by=describe(cause or user()))
        self._changed("assets")
        self._forget(d.key, cause=cause)
        return d.key

    def set_dashboard_picture(
        self, ref: str, path: str | None, cause: Cause | None = None
    ) -> dict[str, Any]:
        """Copy a picture, a file or an image reference (a resource's), into the dashboard's
        folder and show it behind its widgets; no path removes it
        (docs/editors/dashboard/dashboards.md#background)."""
        d = self._dashboard(ref)
        name = None
        if path:
            with self._fs():
                source = self.image_file(path, cause=cause)
                name = self.dashboards.add_picture(d.id, source)
        return self.update_dashboard(d.key, {"background": {"picture": name}}, cause)

    def dashboard_picture(self, ref: str, name: str) -> Path:
        """Where one of a dashboard's pictures is, to show it."""
        path = self.dashboards.picture(dashboards.dashboard_id(ref), name)
        if path is None:
            raise NotFound("no picture {name}", name=repr(name))
        return path

    def set_placement_area(
        self, ref: str, placement: str, area: dict[str, Any], cause: Cause | None = None
    ) -> dict[str, Any]:
        """Keep an area widget's editor: its type, state and Editor Settings
        (docs/editors/dashboard/placements.md#area-widgets). It's the editor's view state, saved as
        it changes as the layout is, so it's announced but not written to the log. Read and
        written under `held`, its new revision announced with the one it replaced (`was`), so a
        window that had that one takes the new one rather than reading the dashboard again
        (docs/architecture/operations/how-it-works.md#whole-document-writes)."""
        with revisions.held:
            return self._set_placement_area(ref, placement, area, cause)

    def _set_placement_area(
        self, ref: str, placement: str, area: dict[str, Any], cause: Cause | None
    ) -> dict[str, Any]:
        d = self._dashboard(ref)
        p = d.placement(placement)
        if p is None:
            raise NotFound(
                "“{name}” has no placement {placement}", name=d.name, placement=repr(placement)
            )
        if p.source != dashboards.AREA_SOURCE:
            raise Invalid("“{name}” isn't an area widget", name=p.title or p.source)
        try:
            p.area = dashboards.PlacementArea.model_validate(area)
        except ValidationError as e:
            raise Invalid(_first_error(e)) from e
        was = self.dashboards.revision(d.id)
        self.dashboards.put(d)
        revision = self.dashboards.revision(d.id)
        news = {"view": True, "was": was, "revision": revision, "by": describe(cause or user())}
        self._changed("dashboards", key=d.key, action="updated", **news)
        area_now = p.area.model_dump(mode="json")
        return {"key": d.key, "placement": p.id, "area": area_now, "revision": revision}

    def run_placement(
        self,
        ref: str,
        placement: str,
        inputs: dict[str, Any] | None = None,
        manual: bool = True,
        source: str | None = None,
        secret: list[str] | None = None,
        path: list[str] | None = None,
    ) -> str:
        """Run a workflow form's workflow with its values (`inputs` over the saved ones, for a
        form not yet saved), or one of a placed widget's data sources (`source`) with the inputs
        its bindings give. Run by hand it's an interactive run; by its update mode (on load, a
        timer) a background one, which gives way to the user's (docs/graph/execution/README.md#
        run-priority). `secret`: a widget's inputs given a password's value, kept out of the run's
        records and the log. `path`: for a widget shown inside the placed one, the Widget
        components down to it, from the placed widget's own (docs/editors/layout-editor/README.md#
        a-widget-in-a-widget). Returns the run's id."""
        d = self._dashboard(ref)
        p = d.placement(placement)
        if p is None:
            raise NotFound(
                "“{name}” has no placement {placement}", name=d.name, placement=repr(placement)
            )
        if p.source.startswith(layouts.LAYOUT_PREFIX):
            w = self._layout(p.source)
            if w.type != "widget":
                raise Invalid("“{name}” isn't a widget", name=w.name)
            where = {
                "kind": "dashboard",
                "id": d.id,
                "name": d.name,
                "placement": p.id,
                "title": p.title or w.name,
            }
            w = self.nested_layout(w, path or [])
            return self._run_source(w, source or "", inputs or {}, manual, where, secret)
        if p.source == dashboards.AREA_SOURCE:
            raise Invalid("“{name}” has nothing to run", name=p.title or "the area widget")
        try:
            wf = self.runnable(p.source)
        except (NotFound, Invalid) as e:
            raise Invalid("it can't run: {error}", error=e) from e
        where = {
            "kind": "dashboard",
            "id": d.id,
            "name": d.name,
            "placement": p.id,
            "title": p.title or wf.name,
        }
        values = {**p.values, **(inputs or {})}
        run, issues = self.start_run(
            wf,
            values,
            source=where,
            klass=INTERACTIVE if manual else BACKGROUND,
            place=user(),  # the window's project, where the dashboard is shown
        )
        if run is None:
            errors = "; ".join(i["message"] for i in issues if i["severity"] == "error")
            raise Invalid("“{name}” can't run: {errors}", name=wf.name, errors=errors)
        return run.id

    def dashboard_assets(self) -> list[dict[str, Any]]:
        """Dashboards as the asset library and the Resource Manager list them."""
        out = []
        for d, t in self.dashboards.list():
            out.append(
                {
                    "key": d.key,
                    "type": "dashboard",
                    "name": d.name,
                    "icon": d.icon,
                    **own_meta(d),
                    "updated": datetime.fromtimestamp(t, UTC).isoformat(),
                }
            )
        return out
