"""What spans a site's pages (docs/library/sites/posts.md#what-spans-pages): the lists a page's
parameters named for them are given when it's drawn (`sites/spans.py`), and after a post is
published, moved or unpublished, the pages whose lists that changed drawn again, the tag pages
drawn or removed, and the feed and the search index written, in the background, one site at a
time, and then what the site publishes beside its pages (`site_files.py`)."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Iterable
from typing import Any

from .. import layouts, rendering, sites
from ..sites import (
    feeds,
    language_links,
    language_lists,
    post_lists,
    post_types,
    spans,
    translations,
)
from .base import Cause, OperationsBase, describe
from .layout_filling import TEMPLATE, template_value

# Who draws a page again for what it lists.
JIG: Cause = {"kind": "jig"}


def _slots(p: sites.Published, w: layouts.Layout) -> dict[str, str]:
    """What a page's template's slots are given: what it was published with, or for a post
    published before its template had a slot, its Body as its parameter Body was given."""
    if p.slots or not p.post or not w.has_slot():
        return dict(p.slots)
    body = next((p.values.get(q.id) for q in w.parameters if spans.plain(q.name) == "body"), "")
    return {"Content": str(body or "")}


class SpanOps(OperationsBase):
    def _span_given(
        self,
        s: sites.Site,
        parameters: list[Any],
        at: str,
        given: set[str],
        own: spans.Entry | None = None,
        tag: str = "",
        chain: list[layouts.Layout] | None = None,
        page: sites.Published | None = None,
        within: list[layouts.Layout] | None = None,
    ) -> tuple[dict[str, str], dict[str, Any]]:
        """A layout's parameters named for what spans pages, less those `given` sets, and what
        they're given on the page at `at`: `own` the post it is, as it's being published, `page`
        the Page it is, `tag` the tag a tag page is for. Those of the Web Templates around it,
        `chain`, are named `template/<id>/<parameter>`, but for those the layout gives by name
        (docs/library/sites/building-a-site.md#templates-in-templates); and the Posts lists of
        `within`, the layout and its templates, `list/<layout id>/<path>`
        (docs/library/sites/building-a-site.md#posts-lists)."""
        wanted = spans.wanted(parameters, bool(tag), s)
        named = {k: v for k, v in wanted.items() if k not in given}
        named |= self._chain_spans(s, parameters, chain or [], tag_page=bool(tag))
        named |= self._lists_in(within or [])
        if not named:
            return {}, {}
        lists = language_lists.site_lists(s, own, page)
        return named, lists.values(named, at, own.post if own else "", tag)

    def _chain_spans(
        self,
        s: sites.Site,
        parameters: list[Any],
        chain: list[layouts.Layout],
        tag_page: bool = False,
        index_page: bool = False,
    ) -> dict[str, str]:
        """The parameters of the templates around a page named for what spans pages, each as
        `template/<id>/<parameter>`, but for those the page's own `parameters` give by name,
        as the page's values reach every template around it by name."""
        mine = {spans.plain(p.name) for p in parameters}
        named: dict[str, str] = {}
        for t in chain:
            for p in t.parameters:
                what = spans.wanted([p], tag_page, s, index_page).get(p.id)
                if what and spans.plain(p.name) not in mine:
                    named[template_value(t, p.id)] = what
        return named

    def _spread_soon(self, sid: str) -> None:
        """What spans the site's pages worked out again in the background; a change while it's
        being worked out has it worked out once more after."""
        wanted: set[str] = self.__dict__.setdefault("_spread_wanted", set())
        tasks: dict[str, asyncio.Task] = self.__dict__.setdefault("_spread_tasks", {})
        try:
            loop = self.__dict__["_spread_loop"] = asyncio.get_running_loop()
        except RuntimeError:  # a change made off the loop: on it
            loop = self.__dict__.get("_spread_loop")
            if loop is not None and not loop.is_closed():
                loop.call_soon_threadsafe(self._spread_soon, sid)
            return
        wanted.add(sid)
        task = tasks.get(sid)
        if task is None or task.done():
            tasks[sid] = loop.create_task(self._spreading(sid))

    async def _spreading(self, sid: str) -> None:
        wanted: set[str] = self.__dict__["_spread_wanted"]
        while sid in wanted or self._again_wanted(sid):
            wanted.discard(sid)
            if self.sites.get(sid) is None:  # deleted since it was asked for: nothing to draw
                self.__dict__.get("_again", {}).pop(sid, None)
                return
            try:
                await self._published_again(sid)
                await self.spread(sid)
            except Exception as e:  # logged: the change that asked for it is done
                if self.sites.get(sid) is None:  # deleted while it was drawn
                    return
                self.log.error(
                    f"Couldn't draw what spans the site {sid}'s pages: {e}", source="jig"
                )

    async def spread_settled(self, sid: str) -> None:
        """Wait for what spans a site's pages to be worked out (the tests')."""
        tasks: dict[str, asyncio.Task] = self.__dict__.get("_spread_tasks", {})
        while (task := tasks.get(sites.site_id(sid))) is not None and not task.done():
            await asyncio.shield(task)

    async def spread(self, sid: str) -> list[str]:
        """Every page whose lists changed drawn again, the tag pages drawn and removed, and the
        feed and the search index written; the addresses drawn or removed."""
        try:
            return await self._spread(sid)
        finally:
            await self._saved_later(sites.site_id(sid))

    async def _spread(self, sid: str) -> list[str]:
        s = self._site(sid)
        lists = language_lists.site_lists(s)
        vs = language_links.Versions(s)
        todo = []
        for p in s.pages:
            # Tag and index pages are drawn by their own passes, in their templates as they are.
            if p.tag or p.index or not (p.spans or p.links):
                continue
            given = lists.values(p.spans, p.address, p.post, kind=spans.kind_of(p))
            # What it lists, or where a page it links to is now, differs: a page moved, say, or
            # its version in this page's language published.
            if self._links_moved(vs, p) or (p.spans and spans.given_hash(given) != p.spanned):
                todo.append((p, given))
        done = await self._drawn_together(
            s.id,
            [
                (p.address, lambda p=p, g=g: self._drawn_again(s, p, g, lists=lists))
                for p, g in todo
            ],
        )
        done += await self._tag_pages(s.id, lists, vs)
        done += await self._index_pages(s.id, lists, vs)
        s = self._site(sid)
        folder = self.sites.files(s.id)
        # Each language's posts, its feeds and search index beside its pages (`fr/feed.xml`).
        tongues = ["", *s.languages]
        async with self._site_lock(s.id):
            for lang in tongues:
                here = folder / language_links.folder_of(lang) if lang else folder
                es = spans.listed(spans.entries(translations.pages_in(s, s.pages, lang)))
                index = spans.index(es) if es else None
                await asyncio.to_thread(_feeds_written, s, here, es, lang)
                await asyncio.to_thread(sites.write_own, here, spans.INDEX_FILE, index)
        # Its icon and share picture, its pages' heads, sitemap, robots.txt and missing page.
        await self._saved_later(s.id)
        await self._site_own(s.id)
        return done

    def _links_moved(self, vs: language_links.Versions, p: sites.Published) -> bool:
        """Whether a page's links go elsewhere now than when it was drawn: where a page it links
        to is, in its language (docs/library/sites/languages.md#published-in-each-language), and
        its versions, when it draws a Language Switcher."""
        if not p.links:
            return False
        found = vs.of(p) if language_links.VERSIONS in p.links else {}
        return language_links.resolved(list(p.links), vs.for_page(p.address), found) != p.links

    async def _drawn_together(
        self,
        sid: str,
        jobs: list[tuple[str, Callable[[], Awaitable[bool]]]],
        stale: bool = True,
    ) -> list[str]:
        """Pages drawn as many at once as the browser draws (`rendering.DRAWS`), in order; the
        addresses drawn. With `stale`, once the site's changed again what's left isn't
        started, since what it would list is out of date: the spread after draws it."""
        slots = asyncio.Semaphore(rendering.DRAWS)
        wanted: set[str] = self.__dict__.setdefault("_spread_wanted", set())

        async def one(at: str, job: Callable[[], Awaitable[bool]]) -> str | None:
            async with slots:
                if stale and sid in wanted:
                    return None
                return at if await job() else None

        try:
            got = await asyncio.gather(*(one(at, job) for at, job in jobs))
        finally:
            await self._saved_later(sid)
        return [at for at in got if at]

    async def _saved_later(self, sid: str) -> None:
        """The pages a pass drew again saved together, announced once as by what asked for the
        first of them (H87), and only then `assets/` kept to what its pages use, so the
        document on disk never lists a file that's gone, even if JIG stops mid-pass."""
        by: Cause | None = self.__dict__.get("_later_by", {}).pop(sid, None)
        async with self._site_lock(sid):
            if self.sites.flush(sid):
                key = f"{sites.SITE_PREFIX}{sid}"
                self._changed("sites", key=key, action="updated", by=describe(by or JIG))
            if (s := self.sites.get(sid)) is not None:
                self._swept(s)

    async def _drawn_again(
        self,
        s: sites.Site,
        p: sites.Published,
        given: dict,
        why: str = "for what it lists",
        cause: Cause | None = None,
        lists: spans.Lists | None = None,
        pictures: Iterable[tuple[str, bytes]] = (),
    ) -> bool:
        """A page drawn again with what it lists now, its other values as it was published; one
        that can't be is logged and left as it is, and one that's changed in `s` meanwhile
        (unpublished, moved, published) is left as it is now."""
        was = s.page(p.address)
        w = self.layouts.get(p.layout)
        if w is None:
            self.log.warning(
                f"Couldn't draw {p.address} in “{s.name}” again: its layout is gone", source="jig"
            )
            return False
        try:
            # The templates around it as they are now, and what they're given of what spans
            # pages (docs/library/sites/building-a-site.md#templates-in-templates).
            chain = self._around(s, w)
            t = chain[0] if w.type == "page" and chain else None
            named = p.spans
            if w.type == "page" and (t is not None or p.template):
                mine = set(p.values) - set(p.spans)
                named, given = self._span_given(s, w.parameters, p.address, mine, chain=chain)
            elif chain or any(k.startswith(TEMPLATE) for k in p.spans):
                theirs = self._chain_spans(s, w.parameters, chain, bool(p.tag), bool(p.index))
                named = {k: v for k, v in p.spans.items() if not k.startswith(TEMPLATE)} | theirs
                extra = {k: v for k, v in theirs.items() if k not in given}
                given = {k: v for k, v in given.items() if k in named}
                if extra:
                    found = (lists or language_lists.site_lists(s)).values(
                        extra, p.address, p.post, p.tag, spans.kind_of(p)
                    )
                    given |= found
            # Its Posts lists as its layout and templates have them now.
            listed = self._lists_in([w, *chain])
            named = {k: v for k, v in named.items() if not k.startswith(post_lists.LIST)} | listed
            given = {k: v for k, v in given.items() if not k.startswith(post_lists.LIST)}
            if listed:
                found = lists or language_lists.site_lists(s)
                given |= found.values(listed, p.address, p.post, p.tag, spans.kind_of(p))
            # A parameter the layout no longer has is left behind.
            has = {q.id for q in w.parameters}
            values = {
                k: v
                for k, v in {**p.values, **given}.items()
                if k in has or k.startswith((TEMPLATE, post_lists.LIST))
            }
            [copy] = await self._filled(w, values, None, cause or JIG, chain=chain)
            copy["slots"] = _slots(p, w)
            shot = await self._drawn(s, w, copy, chain, p)
            record = p.model_copy(
                update={
                    "values": copy["values"],
                    "still": shot.still,
                    "spans": named,
                    "spanned": spans.given_hash(given),
                    "template": t.key if t is not None else "",
                }
            )
            message = f"Drew “{p.title}” at {p.address} in “{s.name}” again, {why}"
            _, target = await self._written(
                s.id,
                record,
                shot,
                p.description,
                message,
                cause or JIG,
                again=True,
                was=was,
                pictures=pictures,
            )
        except Exception as e:
            self.log.error(f"Couldn't draw {p.address} in “{s.name}” again: {e}", source="jig")
            return False
        return target is not None


def _feeds_written(s: sites.Site, folder: Any, es: list[spans.Entry], language: str = "") -> None:
    """Each post type's feed of a language ('' the main one) written into `folder`, its own, of
    its posts, the latest first: Posts' at `feed.xml`, any other's at `feeds/<id>.xml`, its index
    page as its home; one with no posts, or a site with no address, which a feed needs, has none,
    and a feed of a type that's gone is removed. A site with more than one type has a feed of all
    their posts together, at `feeds/all.xml`. Each says its language."""
    wanted: set[str] = set()
    under = language_links.folder_of(language)
    home = f"/{under}"
    lang = language or s.language
    for t in s.types():
        mine = spans.of_type(es, t.id)
        file = post_types.feed_file(t.id)
        wanted.add(file)
        called = translations.type_name(s, t, language)
        name = s.name if t.id == post_types.POSTS else f"{called} · {s.name}"
        start = home.rstrip("/") + t.index_address if t.index_template else home
        text = (
            feeds.feed(name, s.address, mine, under + file, start, lang)
            if s.address and mine
            else None
        )
        sites.write_own(folder, file, text)
    # Every type's posts together, newest first, once the site has more than one type.
    everything = post_types.all_feed_file()
    if len(s.types()) > 1:
        wanted.add(everything)
        name = f"{s.name} · Everything"
        text = (
            feeds.feed(name, s.address, es, under + everything, home, lang)
            if s.address and es
            else None
        )
        sites.write_own(folder, everything, text)
    kept = folder / post_types.FEEDS
    if kept.is_dir():
        for f in kept.iterdir():
            if f.is_file() and f"{post_types.FEEDS}/{f.name}" not in wanted:
                f.unlink()
        if not any(kept.iterdir()):
            kept.rmdir()
