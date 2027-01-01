"""Posts lists (docs/library/sites/building-a-site.md#posts-lists): the lists of a page, its Web
Templates and the widgets their Widget components show whose Source is Posts, found when it's drawn
so what spans pages fills them (`spans.py`) and draws the page again when they'd differ; and
Published Posts, what one would list, for the Layout Editor's canvas, a dashboard and a node: a
site's published posts, or inside JIG its drafts and scheduled ones too, from their records."""

from __future__ import annotations

from typing import Any

from .. import layouts, sites
from ..sites import language_lists, post_lists, posts, spans, translations
from .base import Invalid, OperationsBase
from .layout_filling import MOST_INNER
from .post_keys import listed_fields

# What each Status lists of a post's own status.
SHOWN = {
    post_lists.DRAFTS: {posts.DRAFT},
    post_lists.SCHEDULED: {posts.SCHEDULED},
    post_lists.ALL: {posts.DRAFT, posts.SCHEDULED},
}
STATUS_NAMES = {
    post_lists.DRAFTS: "Drafts",
    post_lists.SCHEDULED: "Scheduled",
    post_lists.ALL: "All",
}
# The records read of each post type's table, at most.
MOST_RECORDS = 1000


class PostListOps(OperationsBase):
    def _lists_in(self, within: list[layouts.Layout]) -> dict[str, str]:
        """The Posts lists of `within` (a page and the templates around it), each named
        `list/<layout id>/<path>` by the layout it's in and the components down to it, what it
        lists by its settings; those inside a Widget component's widget, however deep, a level at
        a time, up to `MOST_INNER` widgets."""
        named: dict[str, str] = {}
        seen = 0
        for w in within:
            todo: list[tuple[str, layouts.Layout]] = [("", w)]
            while todo and seen < MOST_INNER:
                path, at = todo.pop()
                seen += 1
                for c in at.every_component():
                    q = post_lists.settings(c, at.parameters)
                    if q is not None and post_lists.unpublished(q):
                        raise Invalid(
                            "“{name}” has a list of posts whose Status is {status}: only "
                            "published posts go on a site's pages, so set its Status to "
                            "Published, or show it on a dashboard",
                            name=at.name,
                            status=STATUS_NAMES[q["status"]],
                        )
                    if q is not None:
                        named[post_lists.named(w.id, f"{path}{c.id}")] = post_lists.what(q)
                    elif c.type == "widget" and c.widget:
                        inner = self.layouts.get(c.widget)
                        if inner is not None and inner.type == "widget":
                            todo.append((f"{path}{c.id}/", inner))
        return named

    async def published_posts(
        self,
        site: str,
        type: str = "",
        tag: str = "",
        count: Any = post_lists.COUNT,
        order: str = "newest",
        status: str = post_lists.PUBLISHED,
        language: str = "",
    ) -> dict[str, Any]:
        """The posts a Posts list with these settings shows, as it gives them: each a Title, Link
        (from the site's home), Date, Summary, Tags, Address and Type, and the record fields its
        template takes, by its parameters' names, with its record's Id and its Status; of a post
        type by its id or name, or every type's; with a tag, or any; newest, oldest or by title;
        5 at first, 100 at most. Published, as its pages were published; Drafts, Scheduled or
        All (those three) read from the posts' records, for JIG itself and never a page. Of one
        of the site's languages, by its tag; the main one's for none
        (docs/library/sites/languages.md#published-in-each-language)."""
        s = self._site(site)
        q = post_lists.query(type, tag, count, order, False, status)
        lang = self._language_named(s, language)
        published = (
            language_lists.each_language(language_lists.site_lists(s))[lang].entries
            if q["status"] in (post_lists.PUBLISHED, post_lists.ALL)
            else []
        )
        found = list(published)
        said = {e.post: posts.PUBLISHED for e in published}
        if q["status"] != post_lists.PUBLISHED:
            for e, st in await self._unpublished_entries(s, SHOWN[q["status"]]):
                if translations.language_in(s, f"post:{e.post}") != lang:
                    continue
                found.append(e)
                said[e.post] = st
        names = {t.id: t.name for t in s.types()}
        listed = spans.Lists(spans.latest_first(found), names=names).query(q)
        return {"posts": [_item(e, said[e.post]) for e in listed]}

    async def _unpublished_entries(
        self, s: sites.Site, wanted: set[str]
    ) -> list[tuple[spans.Entry, str]]:
        """The site's posts whose records' status is one `wanted`, as the lists see them, and each
        one's status: its record's title, address, date, summary and tags, and the fields its
        template takes, as they are now."""
        out: list[tuple[spans.Entry, str]] = []
        params: dict[str, list[Any]] = {}
        for t in s.types():
            if not t.table:
                continue
            with self._db():
                found, _ = await self.database.list(
                    t.table, order="date", desc=True, limit=MOST_RECORDS
                )
            for raw in found:
                r = self._record(raw)
                st = posts.status(r)
                if st not in wanted:
                    continue
                key = self._template_key(r, s)
                if key not in params:
                    w = self.layouts.get(key) if key else None
                    spanned = spans.wanted(w.parameters, s=s) if w is not None else {}
                    params[key] = [p for p in (w.parameters if w else []) if p.id not in spanned]
                entry = spans.Entry(
                    r["id"],
                    str(r.get("title") or ""),
                    str(r.get("address") or ""),
                    posts.when(r.get("date")),
                    str(r.get("summary") or ""),
                    spans.tag_list(r.get("tags")),
                    unlisted=bool(r.get("unlisted")),
                    type=t.id,
                    fields=listed_fields(r, params[key]),
                )
                out.append((entry, st))
        return out


def _item(e: spans.Entry, status: str) -> dict[str, Any]:
    """A post as a Posts list drawn inside JIG gives it: as a page's list does, and its record's
    id and status, so it can be opened; one with no address yet links nowhere."""
    got = spans.item(e, "/") | {"id": e.post, "status": status}
    return got if e.address else got | {"link": ""}
