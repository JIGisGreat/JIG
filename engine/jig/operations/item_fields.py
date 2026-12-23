"""Rename Item Field (docs/editors/layout-editor/interface-and-bindings.md#renaming-an-item-field):
a List parameter's field renamed in the parameter and in every value already given it, so none
silently loses the field. `item_fields.py` renames a value's records; this finds where the values
are kept."""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from .. import dashboards, layouts, sites
from ..bindings import Binding
from ..item_fields import plain, renamed_items, renamed_per_item
from ..layout_interface import ListField, Parameter
from ..sites import tree
from .base import Cause, Invalid, NotFound, OperationsBase, _first_error, describe, user
from .layout_filling import template_value

# Who gives the parameter its values: each layout's key, and the ids of its parameters that are
# given to it (the parameter itself, and a Page's or a template's of the same name inside it).
Owners = dict[str, dict[str, str]]


def _with_default(p: Parameter, old: str, new: str) -> Parameter:
    """A parameter with its Default's records renamed, and the field itself among its own fields
    where it names one (a Page's of the same name may), unless another has the new name."""
    fields = p.fields
    if not any(plain(f.name) == plain(new) for f in fields if plain(f.name) != plain(old)):
        fields = [
            f.model_copy(update={"name": new}) if plain(f.name) == plain(old) else f for f in fields
        ]
    default = renamed_items(p.default, old, new)
    if fields is p.fields and default is p.default:
        return p
    return p.model_copy(update={"fields": fields, "default": default})


def _static(b: Binding | None, old: str, new: str) -> Binding | None:
    """A static binding with its value's records renamed; None when nothing changes, and a
    binding of any other kind (a parameter, an output, a control) is never changed."""
    if b is None or b.kind != "static":
        return None
    got = renamed_items(b.value, old, new)
    return None if got is b.value else b.model_copy(update={"value": got})


def _item_bindings(
    w: layouts.Layout, mine: dict[str, str], old: str, new: str
) -> tuple[int, list[layouts.Component]]:
    """How many Item bindings of `w`'s components are renamed, and those components (already
    copies, changed in place). An Item binding reads the nearest Repeat around its component, so
    only a component whose nearest Repeat has its Items bound to one of the owners' parameters
    (`mine`, by id) is followed: one inside a Repeat over another list, or a Repeat inside one
    over this, reads its own. The tree is flat and walked with loops."""
    every = w.every_component()
    by_id = {c.id: c for c in every}
    ours = {
        c.id
        for c in every
        if c.type == "repeat"
        and (b := c.props.get("items")) is not None
        and b.kind == "param"
        and b.param in mine
    }
    if not ours:
        return 0, []
    near: dict[str, bool] = {}

    def reads(c: layouts.Component) -> bool:
        """Whether `c`'s nearest Repeat above it is one of ours, each answer kept."""
        seen: list[str] = []
        at, got = c.parent, False
        while at is not None and at in by_id:
            if at in near:
                got = near[at]
                break
            seen.append(at)
            if by_id[at].type == "repeat":
                got = at in ours
                break
            at = by_id[at].parent
        for k in seen:
            near[k] = got
        return got

    want, count, changed = plain(old), 0, []
    for c in every:
        hit = False
        for bound in (c.props, c.params):
            for k, b in bound.items():
                f = b.field or ""
                if b.kind != "item" or not f or f == new or plain(f) != want:
                    continue
                if not reads(c):
                    continue
                bound[k] = b.model_copy(update={"field": new})
                count += 1
                hit = True
        if hit:
            changed.append(c)
    return count, changed


def _renamed_layout(
    w: layouts.Layout, owners: Owners, names: dict[str, str], old: str, new: str
) -> tuple[layouts.Layout, int] | None:
    """The layout with the field renamed where it gives the owners' parameters a value: its own
    parameters' Defaults, when it's an owner, and each Widget and Repeat component showing an
    owner (its parameters' static bindings, and a Repeat's own items); and the Item bindings of
    the components of a Repeat over an owner's parameter, with how many. None when nothing does."""
    changed = False
    params = w.parameters
    mine = owners.get(w.key, {})
    if mine:
        params = [_with_default(p, old, new) if p.id in mine else p for p in w.parameters]
        changed = any(a is not b for a, b in zip(params, w.parameters, strict=True))
    every = w.every_component()
    repeats = bool(mine) and any(
        c.type == "repeat" and (b := c.props.get("items")) is not None and b.kind == "param"
        for c in every
    )
    copy = w.model_copy(deep=True) if repeats or any(c.widget in owners for c in every) else w
    bindings = 0
    if copy is not w:
        if mine:
            bindings = _item_bindings(copy, mine, old, new)[0]
            changed = changed or bindings > 0
        for c in copy.every_component():
            theirs = owners.get(c.widget or "")
            if not theirs or c.type not in layouts.WIDGET_COMPONENTS:
                continue
            for pid in theirs:
                b = _static(c.params.get(pid), old, new)
                if b is not None:
                    c.params[pid] = b
                    changed = True
            items = c.props.get("items")
            if c.type == "repeat" and items is not None and items.kind == "static":
                got = items.value
                for pid in theirs:
                    got = renamed_per_item(got, pid, names.get(pid, ""), old, new)
                if got is not items.value:
                    c.props["items"] = items.model_copy(update={"value": got})
                    changed = True
    if not changed:
        return None
    return copy.model_copy(update={"parameters": params}), bindings


# What of a layout a rename can change, and so what of a draft it gives back.
DRAFT_PARTS = ("parameters", "components", "pages")


def _renamed_drafts(
    drafts: dict[str, dict[str, Any]],
    saved: dict[str, layouts.Layout],
    owners: Owners,
    names: dict[str, str],
    old: str,
    new: str,
) -> dict[str, dict[str, Any]]:
    """Each draft (a saved layout's key, and its parts as the editor has them) renamed as its
    saved layout is, its parts given back by key for the ones that changed. A draft of a layout
    that isn't saved, or that can't be read as a layout (it's being edited), is left to its
    editor: saving it is checked as any save is."""
    out: dict[str, dict[str, Any]] = {}
    for key, parts in drafts.items():
        w = saved.get(layouts.key_of(key))
        if w is None or not isinstance(parts, dict):
            continue
        data = w.model_dump(mode="json")
        data.update({k: parts[k] for k in DRAFT_PARTS if k in parts})
        try:
            draft = layouts.Layout.model_validate(data)
        except ValidationError:
            continue
        got = _renamed_layout(draft, owners, names, old, new)
        if got is not None:
            dumped = got[0].model_dump(mode="json")
            out[w.key] = {k: dumped[k] for k in DRAFT_PARTS}
    return out


class ItemFieldOps(OperationsBase):
    def _field_owners(
        self, w: layouts.Layout, p: Parameter, every: list[layouts.Layout]
    ) -> tuple[Owners, dict[str, str]]:
        """Who gives `w`'s parameter `p` its values: `w`, and for a Web Template every Page and
        Web Template drawn in it, however far in (their own template, or a Page's site's), with a
        parameter of the same name, as a Page's values reach every template around it by name
        (docs/library/sites/building-a-site.md#templates-in-templates). Each chain is followed with
        a loop. And each owning parameter's name, by id."""
        owners: Owners = {w.key: {p.id: p.name}}
        if w.type != "web_template":
            return owners, {p.id: p.name}
        by_key = {x.key: x for x in every}

        def got(key: str | None) -> layouts.Layout | None:
            return by_key.get(layouts.key_of(key)) if key else None

        sites_of: dict[str, list[sites.Site]] = {}
        for s in self.sites.list():
            for k in tree.members(s):
                sites_of.setdefault(k, []).append(s)
        want = plain(p.name)
        names = {p.id: p.name}
        for x in every:
            if x.key == w.key or x.type not in ("page", "web_template"):
                continue
            mine = [q for q in x.parameters if plain(q.name) == want]
            if not mine:
                continue
            if x.type == "web_template":
                chains = [self._template_chain(x, got)[1:]]
            else:
                chains = [
                    self._template_chain(self._page_template(s, x, got), got)
                    for s in sites_of.get(x.key, [])
                ]
                if x.template and not sites_of.get(x.key):
                    chains.append(self._template_chain(got(x.template), got))
            if any(w.key in (t.key for t in chain) for chain in chains):
                owners[x.key] = {q.id: q.name for q in mine}
                names |= {q.id: q.name for q in mine}
        return owners, names

    async def rename_item_field(
        self,
        layout: str,
        parameter: str,
        old: str,
        new: str,
        cause: Cause | None = None,
        drafts: dict[str, dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Rename an Item Field of a layout's List parameter (by id or name), `old` to `new`,
        and with it every value already given the parameter: its Default, a Widget or Repeat
        component's static binding (and a Repeat's own items) wherever it's shown, its placements
        on dashboards, a Page's published values, and, for a Web Template's, each Page and Web
        Template drawn in it with a parameter of the same name. A record without `old` is left
        as it is, and so is one with `new` already, whose `new` is read. Bindings to anything but
        a value are never changed. What it changed, by kind, and the field's names before and
        after, for undoing it by renaming it back.

        `drafts`: the editor's unsaved copies of layouts, by key, each its `parameters`,
        `components` and `pages`; each is renamed as its saved layout is, and given back in
        `drafts` with those three, for the ones the rename changes, so an open draft follows it
        and saving it keeps the rename. Nothing is written for them."""
        w = self._layout(layout)
        want = str(parameter or "").strip()
        p = next((q for q in w.parameters if q.id == want), None) or next(
            (q for q in w.parameters if plain(q.name) == plain(want)), None
        )
        if p is None:
            raise NotFound("“{layout}” has no parameter {name}", layout=w.name, name=repr(want))
        if p.type != "list":
            raise Invalid("“{name}” isn't a List: only a List's items have fields", name=p.name)
        field = next((f for f in p.fields if plain(f.name) == plain(str(old or ""))), None)
        if field is None:
            names = ", ".join(f.name for f in p.fields) or "none"
            raise Invalid(
                "“{name}” has no Item Field {field}: it has {list}",
                name=p.name,
                field=repr(old),
                list=names,
            )
        try:
            to = ListField(name=str(new or "")).name
        except ValidationError as e:
            raise Invalid(_first_error(e)) from e
        if any(plain(f.name) == plain(to) for f in p.fields if f is not field):
            raise Invalid("“{name}” has a field named {field} already", name=p.name, field=repr(to))
        done: dict[str, Any] = {
            "layout": w.key,
            "parameter": p.id,
            "from": field.name,
            "to": to,
            "changed": {"layouts": [], "dashboards": [], "sites": []},
            "bindings": 0,
            "drafts": {},
        }
        if to == field.name:
            return done
        old = field.name
        every = [x for x, _ in self.layouts.list()]
        owners, names = self._field_owners(w, p, every)
        by = describe(cause or user())
        for x in every:
            got = _renamed_layout(x, owners, names, old, to)
            if got is not None:
                self.layouts.put(got[0])
                done["changed"]["layouts"].append(got[0].key)
                done["bindings"] += got[1]
        for d, _ in self.dashboards.list():
            if self._renamed_placements(d, owners, old, to):
                self.dashboards.put(d)
                done["changed"]["dashboards"].append(d.key)
        # A value given a template's parameter, whichever template owns it.
        by_key = {x.key: x for x in every}
        named = {
            template_value(t, pid)
            for k, mine in owners.items()
            if (t := by_key.get(k)) is not None and t.type == "web_template"
            for pid in mine
        }
        for s in self.sites.list():
            async with self._site_lock(s.id):
                now = self._site(s.id)
                if self._renamed_pages(now, owners, named, old, to):
                    self.sites.put(now)
                    done["changed"]["sites"].append(now.key)
        done["drafts"] = _renamed_drafts(drafts or {}, by_key, owners, names, old, to)
        n = sum(len(v) for v in done["changed"].values())
        message = f"Renamed the Item Field “{old}” of “{p.name}” in “{w.name}” to “{to}”"
        self._done(f"{message}, in {n} documents", cause, layout={"key": w.key, "name": w.name})
        for kind, keys in done["changed"].items():
            for key in keys:
                self._changed(kind, key=key, action="updated", by=by)
        if n:
            self._changed("assets")
        return done

    def _renamed_placements(
        self, d: dashboards.Dashboard, owners: Owners, old: str, new: str
    ) -> bool:
        """A dashboard's placements of the owners with their values' records renamed, in place."""
        changed = False
        for pl in d.placements:
            for pid in owners.get(pl.source, {}):
                if pid in pl.values:
                    got = renamed_items(pl.values[pid], old, new)
                    if got is not pl.values[pid]:
                        pl.values = {**pl.values, pid: got}
                        changed = True
        return changed

    def _renamed_pages(
        self, s: sites.Site, owners: Owners, named: set[str], old: str, new: str
    ) -> bool:
        """A site's published pages of the owners with the values they were published with
        renamed, those of what spans pages aside (worked out again each time), and any given a
        template's parameter that an owner has, as `template/<id>/<parameter>` (`named`); each
        changed page replaced."""
        changed = False
        for page in list(s.pages):
            mine = owners.get(page.layout, {})
            values = dict(page.values)
            for k in [*(k for k in mine if k not in page.spans), *sorted(named)]:
                if k in values:
                    values[k] = renamed_items(values[k], old, new)
            if any(values[k] is not page.values[k] for k in values):
                s.replace(page, values=values)
                changed = True
        return changed
