"""The pages a site's tags and post types have (docs/library/sites/posts.md#tag-templates): a tag
page for each tag its posts have, an index page for each post type with an Index Template, drawn
when what they list changed, and removed when their tag or template is gone. Worked out in
`spans.py`'s spread. Each language has its own, under its prefix (`/fr/tags/cats/`), of its own
posts (docs/library/sites/languages.md#published-in-each-language)."""

from __future__ import annotations

import asyncio

from .. import sites
from ..sites import language_links, posts, spans, translations
from ..sites.language_lists import each_language
from ..sites.post_types import PostType
from .base import OperationsBase
from .spans import JIG


class SpanPageOps(OperationsBase):
    async def _tag_pages(
        self, sid: str, lists: spans.Lists, vs: language_links.Versions | None = None
    ) -> list[str]:
        """A page for each tag each language's posts have, in the site's Tag Template, drawn when
        what it lists changed; one for a tag no post has any more removed."""
        s = self._site(sid)
        vs = vs or language_links.Versions(s)
        # Each tag's page is drawn in its own template, or the site's Tag Template
        # (docs/library/sites/posts.md#tag-templates); a tag with neither has none.
        drawn_in = {
            mine.tag_page(name): (name, posts.tag_page_template(s, name))
            for mine in each_language(lists).values()
            for name, _ in mine.by_tag.values()
        }
        want = {at: name for at, (name, key) in drawn_in.items() if key}
        done: list[str] = []
        for p in [p for p in s.pages if p.tag and p.address not in want]:
            await self._tag_page_gone(s, p)
            done.append(p.address)
        for at, name in want.items():
            t = self.layouts.get(drawn_in[at][1])
            if t is None:
                continue
            p = s.page(at)
            if p is not None and not p.tag:
                self.log.warning(
                    f"The tag page for “{name}” in “{s.name}” isn't drawn: there's a page at {at}",
                    source="jig",
                )
                continue
            named = spans.wanted(t.parameters, tag_page=True, s=s)
            named |= self._lists_in([t, *self._around(s, t)])
            given = lists.values(named, at, tag=name)
            moved = p is not None and self._links_moved(vs, p)
            if (
                p is not None
                and p.layout == t.key
                and p.spanned == spans.given_hash(given)
                and not moved
            ):
                continue
            record = sites.Published(
                address=at, layout=t.key, title=name, spans=named, tag=name, values={}
            )
            if await self._drawn_again(s, record, given, lists=lists):
                done.append(at)
        return done

    async def _index_pages(
        self, sid: str, lists: spans.Lists, vs: language_links.Versions | None = None
    ) -> list[str]:
        """A page for each post type with an Index Template, at its Index Address, listing its
        posts, drawn when what it lists changed; one whose type has none any more, or that's
        moved to another address, removed (docs/library/sites/posts.md#post-types). None while the
        site has nothing else published, so nothing is read until something's published; and in
        another language, under its prefix, none while that language has nothing else published."""
        s = self._site(sid)
        vs = vs or language_links.Versions(s)
        want: dict[str, PostType] = {}
        for lang in ["", *s.languages]:
            mine = [p for p in translations.pages_in(s, s.pages, lang) if not p.index]
            if not mine:
                continue
            for t in s.types():
                if t.index_template and t.index_address:
                    # Never under another language's prefix (a site saved before it was refused).
                    at, there = translations.placed(s, lang, t.index_address)
                    if not there:
                        want[at] = t
        done: list[str] = []
        for p in [p for p in s.pages if p.index]:
            t = want.get(p.address)
            if t is None or t.id != p.index:
                await self._tag_page_gone(s, p)
                done.append(p.address)
        s = self._site(sid)
        for at, kind in want.items():
            t = self.layouts.get(kind.index_template or "")
            p = s.page(at)
            if t is None:
                continue
            if p is not None and p.index != kind.id:
                self.log.warning(
                    f"The index of “{kind.name}” in “{s.name}” isn't drawn: there's a page at {at}",
                    source="jig",
                )
                continue
            named = spans.wanted(t.parameters, s=s, index_page=True)
            named |= self._lists_in([t, *self._around(s, t)])
            given = lists.values(named, at, kind=kind.id)
            moved = p is not None and self._links_moved(vs, p)
            name = translations.type_name(s, kind, translations.language_at(s, at))
            same = p is not None and p.layout == t.key and p.title == name
            if same and p is not None and p.spanned == spans.given_hash(given) and not moved:
                continue
            record = sites.Published(
                address=at, layout=t.key, title=name, spans=named, index=kind.id, values={}
            )
            if await self._drawn_again(s, record, given, lists=lists):
                done.append(at)
        return done

    async def _tag_page_gone(self, s: sites.Site, p: sites.Published) -> None:
        """A tag page, or a post type's index page, removed: its tag's posts, or its type's
        Index Template, are gone."""
        async with self._site_lock(s.id):
            now = self._site(s.id)
            await asyncio.to_thread(sites.remove_page, self.sites.files(now.id), p.address)
            now.pages = [q for q in now.pages if q.address != p.address]
            what = f"the tag page for “{p.tag}”" if p.tag else f"the index at {p.address}"
            self._published(now, f"Removed {what} in “{now.name}”", JIG)
