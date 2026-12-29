"""Which of a post's record fields give its template's parameters
(docs/library/sites/posts.md#a-post-is-a-record): for its page, its sidebar (`post_fields`) and
what its lists' items give (docs/library/sites/posts.md#what-spans-pages)."""

from __future__ import annotations

from typing import Any

from ..layout_interface import Parameter
from ..sites import posts, spans
from .base import OperationsBase
from .layout_filling import _item_keys

# What List Posts gives of a post itself in place of a record's field, and a Posts list doesn't.
LIST_POSTS_OWN = ("url", "published", "changed", "behind")


def post_keys(record: dict[str, Any], params: list[Parameter]) -> dict[str, str]:
    """The record field that gives each of a post's template's parameters, by its id: the one of
    its id, else the one the sidebar writes for its name (`posts.new_field`), else the one matched
    as a mail merge's is, else the one to write. A field of the user's own goes to one parameter
    only; those JIG reads may give several. Two parameters that would share a new one, or one that
    would take a field JIG reads, are kept apart by the parameter's id."""
    read = {spans.plain(k) for k in (*posts.EDITED, *posts.KEPT_APART)}
    keys = {p.id: p.id for p in params if p.id in record}
    used = {k for k in keys.values() if spans.plain(k) not in read}
    # Those named as their field is come first, so writing one doesn't move another's.
    named = sorted(
        ((p, posts.new_field(p.name, p.id)) for p in params if p.id not in keys),
        key=lambda got: spans.plain(got[1]) != spans.plain(got[0].name),
    )
    for p, key in named:
        if key in record and key not in used and spans.plain(key) not in read:
            keys[p.id] = key
            used.add(key)
    for p in params:
        if p.id not in keys:
            key = _item_keys({k: v for k, v in record.items() if k not in used}, [p]).get(p.id)
            if key is not None:
                keys[p.id] = key
                if spans.plain(key) not in read:
                    used.add(key)
    taken = read | {spans.plain(k) for k in keys.values()}
    for p, key in named:
        if p.id in keys:
            continue
        if spans.plain(key) in taken:
            key = p.id
        taken.add(spans.plain(key))
        keys[p.id] = key
    return keys


def listed_fields(record: dict[str, Any], params: list[Parameter]) -> dict[str, Any]:
    """What a post's list item gives of its record: the fields that give `params`, the
    template's parameters its page is given from it, each under its parameter's name
    (`spans.own_fields`)."""
    record = {k: v for k, v in record.items() if not k.startswith("$")}
    keys = post_keys(record, params)
    named: dict[str, str] = {}
    for p in params:
        key = keys[p.id]
        name = p.name if p.name.strip() and not p.name.startswith("$") else key
        # Two of one name: the first has it, the other goes by its field's.
        named.setdefault(name if name not in named else key, key)
    return spans.own_fields(record, named)


class PostFieldOps(OperationsBase):
    async def post_fields(self, site: str, post: str) -> dict[str, Any]:
        """The fields a post's template asks for beside those JIG fills: each parameter of the
        Web Template it's drawn in, but for the record's that are edited already and those given
        what spans pages, with the record field that gives it, or with none, the one to write;
        `replaced` names whose own a list gives in its place (`list`, `list_posts`). And
        `others`, the record's filled fields of the user's own that the template doesn't use."""
        s = self._site(site)
        r = await self._post(s, post)
        key = self._template_key(r, s)
        w = self.layouts.get(key) if key else None
        if w is None:
            return {"template": key, "fields": [], "others": []}
        record = {k: v for k, v in r.items() if not k.startswith("$")}
        spanned = spans.wanted(w.parameters, s=s)
        params = [p for p in w.parameters if p.id not in spanned]
        keys = post_keys(record, params)
        own = {spans.plain(n) for n in (*posts.EDITED, *posts.KEPT_APART)}
        listed = {spans.plain(n) for n in spans.ITEM}
        fields = [
            {
                "key": keys[p.id],
                "param": p.model_dump(mode="json"),
                "replaced": "list"
                if spans.plain(p.name) in listed
                else "list_posts"
                if spans.plain(keys[p.id]) in LIST_POSTS_OWN
                else None,
            }
            for p in params
            if spans.plain(p.id) not in own and spans.plain(p.name) not in own
        ]
        # A record's field of a spanned parameter's name is drawn in its place, so is used.
        given = [p for p in w.parameters if p.id in spanned]
        used = {*keys.values(), *_item_keys(record, given).values()}
        reads = own | {"image", "redirectsleft"}
        others = [
            k
            for k, v in record.items()
            if k not in used and spans.plain(k) not in reads and v not in (None, "")
        ]
        return {"template": key, "fields": fields, "others": others}
