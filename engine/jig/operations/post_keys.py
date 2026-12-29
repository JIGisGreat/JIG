"""Which of a post's record fields give its template's parameters
(docs/library/sites/posts.md#a-post-is-a-record): for its page, its sidebar (`post_fields`) and
what its lists' items give (docs/library/sites/posts.md#what-spans-pages)."""

from __future__ import annotations

from typing import Any

from ..layout_interface import Parameter
from ..sites import posts, spans
from .layout_filling import _item_keys


def post_keys(record: dict[str, Any], params: list[Parameter]) -> dict[str, str]:
    """The record field that gives each of a post's template's parameters, by its id: the one
    matched as a mail merge's is, else the one the sidebar writes (`posts.new_field`), in the
    record or not yet. Two parameters that would share a new one, or one that would take a field
    JIG reads, are kept apart by the parameter's id."""
    keys = _item_keys(record, params)
    taken = {spans.plain(k) for k in (*keys.values(), *posts.EDITED, *posts.KEPT_APART)}
    rest = [(p, posts.new_field(p.name, p.id)) for p in params if p.id not in keys]
    # Those matched by name once written come first, so writing one doesn't move another's.
    rest.sort(key=lambda got: spans.plain(got[1]) != spans.plain(got[0].name))
    for p, key in rest:
        if spans.plain(key) in taken:
            key = p.id
        taken.add(spans.plain(key))
        keys[p.id] = key
    return keys


def listed_fields(record: dict[str, Any], params: list[Parameter]) -> dict[str, Any]:
    """What a post's list item gives of its record: the fields that give `params`, the
    template's parameters its page is given from it (`spans.own_fields`)."""
    record = {k: v for k, v in record.items() if not k.startswith("$")}
    return spans.own_fields(record, post_keys(record, params).values())
