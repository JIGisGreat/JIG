"""Rename Post Field (docs/editors/sites/list-and-sidebar.md#renaming-a-parameter): a Web Template's
parameter renamed, and the record field that gives it renamed with it in every post drawn in the
template, so none is left holding its value under the old name, read by nothing. Each post is
written as Update Record writes it (`_post_changed`)."""

from __future__ import annotations

import asyncio
from typing import Any

from .. import database, layouts, revisions, sites
from ..layout_interface import Parameter
from ..messages import quoted
from ..sites import posts, spans
from .base import Cause, Invalid, NotFound, OperationsBase
from .post_keys import post_keys
from .posts import MAX_POSTS

# A post to rename: its record as it was (typed, as the database holds it), the field it has the
# parameter's value under, and the field to give it.
Move = tuple[dict[str, Any], str, str]


def _move(
    record: dict[str, Any], params: list[Parameter], p: Parameter, to: str, field: str = ""
) -> tuple[str, str | None] | None:
    """Where a post keeps `p`'s value now and where it would keep it under the name `to`: the
    field it has, matched by `p`'s name, and the one the sidebar writes for `to`
    (`posts.new_field`), or `field` when it's given (undoing a rename). None when there's
    nothing to rename: no field for it, one keyed by `p`'s id, which a rename leaves matched,
    or one of the fields JIG reads. No new field when it isn't free: the record has a field
    matching it already, JIG reads it, or another parameter's name or new field would match
    it."""
    read = {spans.plain(k) for k in (*posts.EDITED, *posts.KEPT_APART)}
    key = post_keys(record, params)[p.id]
    if key not in record or key == p.id or spans.plain(key) in read:
        return None
    new = field or posts.new_field(to, p.id)
    if new == key:
        return None
    want = {spans.plain(new), spans.plain(to)}
    taken = (
        spans.plain(new) in read
        or any(spans.plain(k) in want for k in record if k != key)
        or any(
            spans.plain(q.name) in want or spans.plain(posts.new_field(q.name, q.id)) in want
            for q in params
            if q.id != p.id
        )
    )
    return key, None if taken else new


class PostFieldRenameOps(OperationsBase):
    def _post_parameter(self, layout: str, parameter: str) -> tuple[layouts.Layout, Parameter]:
        """A Web Template and one of its parameters, by id or name."""
        w = self._layout(layout)
        if w.type != "web_template":
            raise Invalid(
                "Posts are drawn in a Web Template: “{name}” is a {type}",
                name=w.name,
                type=layouts.TYPE_NAMES[w.type],
            )
        want = str(parameter or "").strip()
        p = next((q for q in w.parameters if q.id == want), None) or next(
            (q for q in w.parameters if spans.plain(q.name) == spans.plain(want)), None
        )
        if p is None:
            raise NotFound("“{layout}” has no parameter {name}", layout=w.name, name=repr(want))
        return w, p

    def _refuse_taken_name(self, w: layouts.Layout, p: Parameter, to: str) -> None:
        """Refuse a name another of `w`'s parameters has: both would be matched by one field."""
        other = next(
            (q for q in w.parameters if q.id != p.id and spans.plain(q.name) == spans.plain(to)),
            None,
        )
        if other is not None and spans.plain(to) != spans.plain(p.name):
            raise Invalid(
                "“{layout}” has a parameter {name} already",
                layout=w.name,
                name=quoted(other.name),
            )

    def _rename_lock(self, key: str) -> asyncio.Lock:
        """One rename of a template's parameters at a time: each reads its posts as the one
        before left them."""
        locks: dict[str, asyncio.Lock] = self.__dict__.setdefault("_rename_locks", {})
        return locks.setdefault(key, asyncio.Lock())

    def _listed_under(
        self, s: sites.Site, w: layouts.Layout, was: str, new: str, done: dict[str, Any]
    ) -> bool:
        """Each published post drawn in `w` given in lists under the new name (`done`, the
        posts renamed: each one's hash before and after), so what's drawn from the lists finds
        it; whether any page changed."""
        item = {spans.plain(n) for n in (*spans.ITEM, *posts.EDITED, *posts.KEPT_APART)}
        changed = False
        for page in list(s.pages):
            if not page.post:
                continue
            changes: dict[str, Any] = {}
            hashes = done.get(page.post)
            # Unchanged since it was published: it holds what it held, by another name.
            if hashes is not None and page.hash == hashes[0]:
                changes["hash"] = hashes[1]
            if page.layout == w.key and spans.plain(was) != spans.plain(new):
                old = next((k for k in page.fields if spans.plain(k) == spans.plain(was)), None)
                if old is not None:
                    fields = {k: v for k, v in page.fields.items() if k != old}
                    if spans.plain(new) not in item:
                        fields[new] = page.fields[old]
                    changes["fields"] = fields
            if changes:
                s.replace(page, **changes)
                changed = True
        return changed

    async def _post_moves(
        self, w: layouts.Layout, p: Parameter, old: str, to: str, only: dict[str, str] | None
    ) -> tuple[list[Move], list[str], dict[str, str]]:
        """Every post of every site drawn in `w` that keeps `p`'s value under the field of its
        name `old`, to move to the field of `to`, and those whose new field isn't free; with the
        site each post is in, by its id. `only` keeps to those posts, each given the field to write
        (none, the one the sidebar writes)."""
        moves: list[Move] = []
        skipped: list[str] = []
        site_of: dict[str, str] = {}
        for s in self.sites.list():
            spanned = spans.wanted(w.parameters, s=s)
            if p.id in spanned:
                continue
            params = [
                q.model_copy(update={"name": old}) if q.id == p.id else q
                for q in w.parameters
                if q.id not in spanned
            ]
            mine = params[[q.id for q in params].index(p.id)]
            for t in s.types():
                if not t.table:
                    continue
                start = 0
                while True:
                    with self._db():
                        got, total = await self.database.list(
                            t.table, order="id", limit=MAX_POSTS, start=start
                        )
                    for raw in got:
                        r = self._record(raw)
                        rid = r["id"]
                        if rid in site_of or (only is not None and rid not in only):
                            continue
                        if self._template_key(r, s) != w.key:
                            continue
                        record = {k: v for k, v in r.items() if not k.startswith("$")}
                        found = _move(record, params, mine, to, (only or {}).get(rid, ""))
                        if found is None:
                            continue
                        site_of[rid] = s.id
                        if found[1] is None:
                            skipped.append(rid)
                        else:
                            moves.append((raw, found[0], found[1]))
                    start += len(got)
                    if not got or start >= total:
                        break
        return moves, skipped, site_of

    async def post_field_renames(
        self, layout: str, parameter: str, to: str, old: str = ""
    ) -> dict[str, Any]:
        """What Rename Post Field would do, changing nothing: how many posts would have the field
        renamed, and how many keep it as it is because their new field isn't free."""
        w, p = self._post_parameter(layout, parameter)
        new = str(to or "").strip()
        self._refuse_taken_name(w, p, new)
        moves, skipped, _ = await self._post_moves(w, p, old or p.name, new, None)
        return {"layout": w.key, "parameter": p.id, "renamed": len(moves), "skipped": len(skipped)}

    async def rename_post_field(
        self,
        layout: str,
        parameter: str,
        to: str,
        old: str = "",
        posts_only: list[str] | dict[str, str] | None = None,
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """Rename a Web Template's parameter (by id or name) `to`, and with it the field that
        gives it in every post of every site drawn in the template: the field matched by its name
        (or by `old`, the name the posts were written for, when the template has the new one
        already) becomes the one the Sites editor's sidebar writes for the new name. A post whose
        field is keyed by the parameter's id needs nothing, and one that has a field of the new
        name already, or where another parameter has it, keeps its own (`skipped`). A published
        post that was unchanged since stays so, its lists' items are given the new name and the
        pages that list them drawn again. A name another parameter has is refused. `posts_only`
        keeps to those posts, and by id gives each the field to write, for undoing it exactly.
        Gives the posts renamed and skipped, each renamed one's field before and after, and the
        names before and after."""
        key = self._post_parameter(layout, parameter)[0].key
        async with self._rename_lock(key):
            return await self._renamed_posts(layout, parameter, to, old, posts_only, cause)

    async def _renamed_posts(
        self,
        layout: str,
        parameter: str,
        to: str,
        old: str,
        posts_only: list[str] | dict[str, str] | None,
        cause: Cause | None,
    ) -> dict[str, Any]:
        """`rename_post_field`, under the template's lock."""
        new = str(to or "").strip()
        if not new:
            raise Invalid("A parameter needs a name")
        # The template takes its new name first, read and written together as a save is: one
        # saving the old name from here on expects a revision that's gone.
        with revisions.held:
            w, p = self._post_parameter(layout, parameter)
            self._refuse_taken_name(w, p, new)
            was = str(old or "").strip() or p.name
            if p.name != new:
                params = [
                    {**q.model_dump(mode="json"), **({"name": new} if q.id == p.id else {})}
                    for q in w.parameters
                ]
                self.update_layout(w.key, {"parameters": params}, cause)
        only = (
            None
            if posts_only is None
            else dict(posts_only)
            if isinstance(posts_only, dict)
            else dict.fromkeys(posts_only, "")
        )
        moves, skipped, site_of = await self._post_moves(w, p, was, new, only)
        renamed: list[str] = []
        fields: dict[str, tuple[str, str]] = {}
        follows: dict[str, dict[str, tuple[str, str]]] = {}
        for raw, key, field in moves:
            rid = database.format_id(raw["id"])
            before = posts.post_hash(self._record(raw))
            r = await self._post_changed(rid, {key: None, field: raw[key]}, cause)
            renamed.append(rid)
            fields[rid] = (key, field)
            follows.setdefault(site_of[rid], {})[rid] = (before, posts.post_hash(r))
        for sid in [x.id for x in self.sites.list()]:
            async with self._site_lock(sid):
                s = self.sites.get(sid)
                if s is None or not self._listed_under(s, w, was, new, follows.get(sid, {})):
                    continue
                self.sites.put(s)
            self._spread_soon(sid)  # the pages whose lists changed drawn again
        n = len(renamed)
        # Nothing to say when it was named so already and no post had the field to rename.
        if n or p.name != new:
            self._done(
                f"Renamed the field “{was}” to “{new}” in {n} post{'s' if n != 1 else ''} drawn "
                f"in “{w.name}”",
                cause,
                layout={"key": w.key, "name": w.name},
            )
        return {
            "layout": w.key,
            "parameter": p.id,
            "from": was,
            "to": new,
            "renamed": renamed,
            # Each renamed post's field before and after, for undoing and redoing it exactly.
            "fields": {rid: {"from": a, "to": b} for rid, (a, b) in fields.items()},
            "skipped": skipped,
        }
