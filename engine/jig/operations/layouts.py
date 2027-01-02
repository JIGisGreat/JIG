"""Layouts (docs/editors/layout-editor/README.md)."""

from __future__ import annotations

import time
from datetime import UTC, datetime
from typing import Any

from pydantic import ValidationError

from .. import layouts, revisions
from ..compiler import errors_in
from ..document import Asset
from ..messages import Message, why_missing
from ..names import named
from ..runs import BACKGROUND, INTERACTIVE
from .base import Cause, Invalid, NotFound, OperationsBase, _first_error, describe, user
from .meta import own_meta


class LayoutOps(OperationsBase):
    # ── Layouts (docs/editors/layout-editor/README.md) ───────────────────────────────

    def _layout(self, ref: str) -> layouts.Layout:
        w = self.layouts.get(str(ref or ""))
        if w is None:
            raise NotFound("no layout {ref}", ref=repr(ref))
        return w

    def layout_info(self, w: layouts.Layout, targets: bool = True) -> dict[str, Any]:
        """A layout as the editor and nodes see it. With `targets`, each data source says what
        its workflow takes and gives (or why it's missing)."""
        updated = self.layouts.updated(w.id) or time.time()
        out = {
            **layouts.info(w),
            "key": w.key,
            **own_meta(w),
            "updated": datetime.fromtimestamp(updated, UTC).isoformat(),
        }
        if targets:
            for s in out["sources"]:
                s["target"] = self.data_source_target(s)
            # What a draft's save sends back as `expect`.
            out["revision"] = revisions.of_file(self.layouts.path(w.id))
        return out

    def layout_target(self, key: str) -> dict[str, Any]:
        """What a dashboard's placement of a widget shows: its name, or why it's missing (a
        layout of another type is never placed)."""
        w = self.layouts.get(key)
        if w is None:
            return {"key": key, **why_missing(Message("the widget is missing"))}
        if w.type != "widget":
            return {"key": w.key, "name": w.name, **why_missing(Message("it isn't a widget"))}
        return {"key": w.key, "name": w.name}

    def list_layouts(self) -> list[dict[str, Any]]:
        """Every layout, in full but without what its data sources run (Get Layout has that)."""
        found = [self.layout_info(w, targets=False) for w, _ in self.layouts.list()]
        return sorted(found, key=lambda w: w["name"].lower())

    def get_layout(self, ref: str) -> dict[str, Any]:
        return self.layout_info(self._layout(ref))

    def _no_loop(self, w: layouts.Layout) -> None:
        """Refuse a layout that would hold itself through the widgets it shows, however deep
        (docs/editors/layout-editor/interface-and-bindings.md#a-widget-in-a-widget): what each holds
        is walked with a stack, the saved layouts read with `w` in place of its saved self."""
        for _, first in w.holds():
            stack = [first]
            seen: set[str] = set()
            while stack:
                key = stack.pop()
                if key == w.key:
                    inner = self.layouts.get(first)
                    raise Invalid(
                        "“{name}” can't show “{inner}”: that holds “{name}”, so it would hold "
                        "itself",
                        name=w.name,
                        inner=inner.name if inner else first,
                    )
                if key in seen:
                    continue
                seen.add(key)
                got = self.layouts.get(key)
                if got is not None:
                    stack.extend(k for _, k in got.holds())

    def _no_template_loop(self, w: layouts.Layout) -> None:
        """Refuse a Web Template drawn in a template that's drawn in it, however far out
        (docs/library/sites/building-a-site.md#templates-in-templates): its parents followed with a
        loop, the saved layouts read with `w` in place of its saved self."""
        if w.type != "web_template" or not w.template:
            return
        key: str | None = w.template
        seen: set[str] = set()
        while key and key not in seen:
            if key == w.key:
                parent = self.layouts.get(w.template)
                raise Invalid(
                    "“{name}” can't be drawn in “{parent}”: that's drawn in “{name}”, so it "
                    "would be drawn in itself",
                    name=w.name,
                    parent=parent.name if parent else w.template,
                )
            seen.add(key)
            got = self.layouts.get(key)
            key = got.template if got is not None and got.type == "web_template" else None

    def _parent_has_slot(self, w: layouts.Layout) -> None:
        """Refuse a Web Template drawn in a Web Template with no Slot: nothing could be drawn in
        it (docs/library/sites/building-a-site.md#templates-in-templates). Only a parent newly named
        is looked at, so one that lost its last slot since leaves what's drawn in it saving as
        before."""
        if w.type != "web_template" or not w.template:
            return
        saved = self.layouts.get(w.key)
        if saved is not None and saved.type == "web_template" and saved.template == w.template:
            return
        parent = self.layouts.get(w.template)
        if parent is not None and parent.type == "web_template" and not parent.has_slot():
            raise Invalid(
                "“{name}” can't be drawn in “{parent}”: it has no slot to be drawn in",
                name=w.name,
                parent=parent.name,
            )

    def nested_layout(self, w: layouts.Layout, path: list[str]) -> layouts.Layout:
        """The widget a Widget or Repeat component shows, and the one inside that, down `path`
        (component ids, from `w`'s own): where a nested widget's data source is run."""
        for cid in path:
            c = next((x for x in w.every_component() if x.id == cid), None)
            if c is None or c.widget is None:
                raise NotFound("“{name}” shows no widget at {id}", name=w.name, id=repr(cid))
            inner = self.layouts.get(c.widget)
            if inner is None:
                raise NotFound("“{name}” shows a widget that's missing", name=w.name)
            if inner.type != "widget":
                raise Invalid("“{name}” isn't a widget", name=inner.name)
            w = inner
        return w

    def _based_on(self, w: layouts.Layout) -> None:
        """Refuse a page based on a layout that isn't a Document Template, or a Page or a Web
        Template drawn in one that isn't a Web Template. One that's missing is
        drawn without it, as a missing widget is shown missing, and so is one it was based on
        already that's another type now (a flowing Page Template read up as a Web Template)."""
        saved = self.layouts.get(w.key)
        had = set(saved.templates()) if saved is not None else set()
        if w.template is not None and (saved is None or saved.template != w.template):
            got = self.layouts.get(w.template)
            if got is not None and got.type != "web_template":
                raise Invalid(
                    "“{own}” is drawn in a Web Template, and “{name}” is a {type}",
                    own=w.name,
                    name=got.name,
                    type=layouts.TYPE_NAMES[got.type],
                )
        for key in w.templates():
            got = self.layouts.get(key)
            if got is not None and got.type != "page_template" and key not in had:
                raise Invalid(
                    "a page is based on a Document Template, and “{name}” is a {type}",
                    name=got.name,
                    type=layouts.TYPE_NAMES[got.type],
                )

    def _layout_saved(
        self, w: layouts.Layout, message: str, cause: Cause | None, action: str
    ) -> dict[str, Any]:
        self._no_loop(w)
        self._no_template_loop(w)
        self._parent_has_slot(w)
        self._based_on(w)
        self.layouts.put(w)
        self._done(message, cause, layout={"key": w.key, "name": w.name})
        self._changed("layouts", key=w.key, action=action, by=describe(cause or user()))
        self._changed("assets")
        return self.layout_info(w)

    def _layout_model(self, data: dict[str, Any]) -> layouts.Layout:
        try:
            got = layouts.Layout.model_validate(data)
        except ValidationError as e:
            raise Invalid(_first_error(e)) from e
        return got

    def create_layout(
        self, data: dict[str, Any] | None = None, cause: Cause | None = None
    ) -> dict[str, Any]:
        """A new layout: empty, or with what `data` gives (type, name, size, a page size for a
        fixed-size page, parameters, outputs, events, sources, components; an `id`, to make one
        again when its delete is undone)."""
        # Its version stays, so an older document is brought up to date rather than read as this
        # version's (B44).
        data = named({k: v for k, v in (data or {}).items() if k not in ("format", "key")})
        if data.get("id") and self.layouts.get(str(data["id"])) is not None:
            raise Invalid("there's a layout {id} already", id=repr(data["id"]))
        if data.get("asset"):
            data["asset"] = self._marked(None, data["asset"])
        data.setdefault("project", self._place(cause or user()).get("project"))
        if data.get("type") == "page_template" and not data.get("page"):
            data["page"] = dict(layouts.NEW_PAGE)  # a Document Template has a page size
        if data.get("type") == "layout" and not data.get("pages"):
            # A Layout starts with a page, its components on it.
            data["pages"] = [{"components": data.pop("components", None) or []}]
        w = self._layout_model(data)
        done = self._layout_saved(w, f"Made the layout “{w.name}”", cause, "created")
        self._join_made(cause, keys=[w.key])
        return done

    def update_layout(
        self,
        ref: str,
        changes: dict[str, Any],
        cause: Cause | None = None,
        expect: str | None = None,
    ) -> dict[str, Any]:
        """Change a layout: its type, name, description, catalogue, icon, size (`w`, `h`, and `fit`:
        its height fitted where it's placed rather than `h` rows), `page` (a fixed-size page's
        `w` and `h` in pixels, or null for one that flows), `parameters`, `outputs`, `events`,
        `sources`, `components` or a Layout's `pages` (each the whole list; a page its `components`,
        `notes` and `template`, a Document Template's key), a Page's `template` (the Web
        Template drawn around it, its components' `slot` naming the slot each fills; null is its
        site's Page Template) or a Web Template's (its parent, drawn around it in the same way;
        null is none, and one that would be drawn in itself is refused), its `theme` (a theme's
        key, or null for JIG Default's, a Document Template's the page's, a Web Template's the
        site's) and `side`
        (light or dark), its `surface` (Background and Padding, as bindings), the `project` its
        data sources run in (a key, or null for none), or asset metadata (`asset`: false clears
        it, true or an object marks it). With `expect`, a layout written since that revision is
        refused (docs/architecture/operations/how-it-works.md#whole-document-writes)."""
        with revisions.held:  # read, checked and written together
            w = self._layout(ref)
            revisions.check(expect, self.layouts.path(w.id), w.name)
            return self._update_layout(w, changes, cause)

    def _update_layout(self, w: layouts.Layout, changes: dict, cause: Cause | None) -> dict:
        data = w.model_dump(mode="json")
        changes = named(dict(changes or {}), w.name)
        if "asset" in changes:
            data["asset"] = self._marked(data["asset"], changes.pop("asset"))
        meta = {k: changes.pop(k) for k in list(changes) if k in Asset.model_fields}
        for k in ("description", "catalogue"):
            if k in meta:
                data[k] = meta.pop(k)
        if meta and data["asset"] is not None:
            data["asset"] = {**data["asset"], **meta}
        fields = (
            "type",
            "name",
            "icon",
            "w",
            "h",
            "fit",
            "page",
            "theme",
            "side",
            "parameters",
            "outputs",
            "events",
            "sources",
            "components",
            "pages",
            "template",
            "surface",
        )
        for k in (*fields, "project"):
            if k in changes:
                data[k] = changes.pop(k)
        _retyped(data, w.type)
        if changes:
            raise Invalid("a layout has no {list}", list=", ".join(sorted(changes)))
        new = self._layout_model(data)
        if new == w:
            return self.layout_info(w)  # nothing changed, so nothing is recorded
        out = self._layout_saved(new, f"Changed the layout “{new.name}”", cause, "updated")
        if new.type == "page" and new.name != w.name:
            # A draft Page's address follows its name (docs/library/sites/a-site.md).
            self._page_renamed(new.key, w.name, new.name, cause)
        return out

    def delete_layout(self, ref: str, cause: Cause | None = None) -> str:
        """Delete a layout. Dashboards that place it show that it's missing."""
        w = self._layout(ref)
        self.layouts.delete(w.id)
        self._done(f"Deleted the layout “{w.name}”", cause, layout={"key": w.key, "name": w.name})
        self._changed("layouts", key=w.key, action="deleted", by=describe(cause or user()))
        self._changed("assets")
        self._layout_deleted(w.key, cause)
        return w.key

    def run_layout_source(
        self,
        ref: str,
        source: str,
        inputs: dict[str, Any] | None = None,
        manual: bool = True,
        unsaved: dict[str, Any] | None = None,
        secret: list[str] | None = None,
    ) -> str:
        """Run one of a layout's data sources, with the inputs its bindings give, as the Layout
        Editor's live canvas does. Returns the run's id. `unsaved` is the data source as the
        editor has it, not saved yet (docs/editors/layout-editor/the-editor.md#saving), run in place
        of the saved one, as the node editor runs its unsaved workflow. `secret`: inputs given a
        password control's value, kept out of the run's records and the log, as well as those
        the saved layout says are."""
        w = self._layout(ref)
        if unsaved is not None:
            try:
                draft = layouts.DataSource.model_validate({**unsaved, "id": source})
            except ValidationError as e:
                raise Invalid(_first_error(e)) from e
            w = w.model_copy(update={"sources": [draft, *(s for s in w.sources if s.id != source)]})
        where = {"kind": "layout", "id": w.id, "name": w.name, "source": source}
        return self._run_source(w, source, inputs or {}, manual, where, secret)

    def _run_source(
        self,
        w: layouts.Layout,
        source: str,
        inputs: dict[str, Any],
        manual: bool,
        where: dict[str, Any],
        secret: list[str] | None = None,
        project: str | None = None,
    ) -> str:
        """Run a layout's data source: only the workflow or the node the layout names, so the
        editor can't run anything else through it. The inputs are what its bindings gave,
        resolved where they're shown (control values live there). A password's are kept out of
        the run's records and the log (docs/editors/layout-editor/running-and-rendering.md#running).
        It runs in the layout's project, else `project` (a chat's, for a widget kept in its
        message)."""
        s = w.source(source)
        if s is None:
            raise NotFound("“{name}” has no data source {source}", name=w.name, source=repr(source))
        try:
            wf = self.source_workflow(s)
        except (NotFound, Invalid) as e:
            raise Invalid("“{name}” can't run: {error}", name=s.name, error=e) from e
        ids = {x.id for x in wf.groups[wf.root].interface.inputs}
        values = {k: v for k, v in inputs.items() if k in ids}
        run, issues = self.start_run(
            wf,
            values,
            source={**where, "data": s.name},
            klass=INTERACTIVE if manual else BACKGROUND,
            secret={*(secret or ()), *w.secret_inputs(s)},
            place={"project": w.project or project},
        )
        if run is None:
            errors = errors_in(issues)
            raise Invalid("“{name}” can't run: {errors}", name=wf.name, errors=errors)
        return run.id

    def layout_assets(self) -> list[dict[str, Any]]:
        """Layouts as the asset library and the Resource Manager list them, each with its `layout`
        type."""
        out = []
        for w, t in self.layouts.list():
            out.append(
                {
                    "key": w.key,
                    "type": "layout",
                    "layout": w.type,
                    "name": w.name,
                    "icon": w.icon,
                    **own_meta(w),
                    "updated": datetime.fromtimestamp(t, UTC).isoformat(),
                }
            )
        return out


def _retyped(data: dict[str, Any], was: str) -> None:
    """A layout made a Layout keeps its components as its first page, and a Layout of one page
    made another type keeps that page's as its own, unless the change gave them. Made a Web
    Template, it flows; made a Document Template, it has a page size. A Page or a Web Template
    made another type isn't drawn in a Web Template any more, nor are its components in its
    slots."""
    if data["type"] == was:
        return
    if was in ("page", "web_template"):
        # Only a Page or a Web Template is drawn in a Web Template, its own in its slots.
        data["template"] = None
        for c in data.get("components") or []:
            c.pop("slot", None)
    if data["type"] == "layout" and not data.get("pages"):
        data["pages"] = [{"components": data.get("components") or []}]
        data["components"] = []
    elif was == "layout" and not data.get("components") and len(data.get("pages") or []) == 1:
        data["components"] = data["pages"][0].get("components") or []
        data["pages"] = []
    if data["type"] == "web_template" and data.get("page"):
        # A Web Template flows, so nothing on it has a place.
        data["page"] = None
        for c in data.get("components") or []:
            c.pop("box", None)
    elif data["type"] == "page_template" and not data.get("page"):
        data["page"] = dict(layouts.NEW_PAGE)
