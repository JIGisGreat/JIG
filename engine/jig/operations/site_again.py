"""Publish Again (docs/library/sites/publishing.md#visibility): a site's pages drawn again with what
they were published with, in their layout and theme as they are now, in the background, a site at a
time, with what spans its pages."""

from __future__ import annotations

from typing import Any

from .. import sites
from ..sites import language_lists, posts, spans
from .base import Cause, NotFound, OperationsBase
from .sites import _address

# Why a page is drawn again by Publish Again, in the log.
AGAIN = "as it was published"


class SiteAgainOps(OperationsBase):
    async def publish_again(
        self, site: str, addresses: Any = None, cause: Cause | None = None
    ) -> dict[str, Any]:
        """The pages at `addresses` (every page, given none) drawn again with what they were
        published with, in their layout and theme as they are now: after a theme, a layout or
        a template changed. A post whose template is another now is published as Publish Post
        does, from its record. In the background, a page at a time: what's to be drawn."""
        s = self._site(site)
        given = [addresses] if isinstance(addresses, str) else list(addresses or [])
        ats = [_address(a) for a in given] if given else [p.address for p in s.pages]
        gone = [a for a in ats if s.page(a) is None]
        if gone:
            raise NotFound(
                "No page is published at {address} in “{site}”", address=gone[0], site=s.name
            )
        again: dict[str, dict[str, Cause | None]] = self.__dict__.setdefault("_again", {})
        again.setdefault(s.id, {}).update(dict.fromkeys(ats, cause))
        n = len(ats)
        self._done(
            f"Publishing {n} page{'s' if n != 1 else ''} of “{s.name}” again",
            cause,
            site={"key": s.key, "name": s.name},
        )
        self._spread_soon(s.id)
        return {"site": s.key, "addresses": ats}

    def _again_wanted(self, sid: str) -> bool:
        return bool(
            self.__dict__.get("_again", {}).get(sid) or self.__dict__.get("_reposts", {}).get(sid)
        )

    def _posts_again(self, sid: str, ids: list[str], cause: Cause | None) -> None:
        """Posts to publish again from their records, in the background with the pass that
        follows: what a tag's rename or deletion changes in the pages of the posts that had it."""
        reposts: dict[str, dict[str, Cause | None]] = self.__dict__.setdefault("_reposts", {})
        reposts.setdefault(sid, {}).update(dict.fromkeys(ids, cause))
        self._spread_soon(sid)

    async def _published_again(self, sid: str) -> list[str]:
        """The pages Publish Again asked for drawn again, several at once; what was drawn. One
        that can't be is logged and left as it is."""
        reposts: dict[str, Cause | None] = self.__dict__.get("_reposts", {}).pop(sid, {})
        s = self.sites.get(sid)

        async def post(rid: str, cause: Cause | None) -> bool:
            try:
                await self.publish_post(sid, rid, cause)
                return True
            except Exception as e:  # logged: the rest are published all the same
                name = s.name if s is not None else sid
                self.log.error(
                    f"Couldn't publish the post {rid} in “{name}” again: {e}", source="jig"
                )
                return False

        await self._drawn_together(
            sid, [(rid, lambda r=rid, c=c: post(r, c)) for rid, c in reposts.items()], stale=False
        )
        wanted: dict[str, Cause | None] = self.__dict__.get("_again", {}).pop(sid, {})

        async def one(at: str, cause: Cause | None) -> bool:
            s = self.sites.get(sid)
            p = s.page(at) if s is not None else None
            if s is None or p is None:
                return False
            try:
                return await self._page_again(s, p, cause)
            except Exception as e:  # logged: the rest are drawn all the same
                self.log.error(f"Couldn't publish {at} in “{s.name}” again: {e}", source="jig")
                return False

        jobs = [(at, lambda at=at, c=cause: one(at, c)) for at, cause in wanted.items()]
        return await self._drawn_together(sid, jobs, stale=False)

    async def _page_again(self, s: sites.Site, p: sites.Published, cause: Cause | None) -> bool:
        lists = language_lists.site_lists(s)
        pictures: list[tuple[str, bytes]] = []
        if p.tag or p.index:
            # Drawn in its tag's or its post type's template as it is now.
            now = self._drawn_in(s, p)
            if not now:
                return False
            p = p.model_copy(update={"layout": now})
        elif p.post:
            r = await self._post(s, p.post)
            template = self._template_key(r, s) or p.layout
            if template != p.layout:
                await self.publish_post(s.key, p.post, cause)
                return True
            # The fields its template takes, for the lists, while its record is as it was
            # published: of the parameters its page was given, so no more than it shows.
            w = self.layouts.get(template)
            if w is not None and posts.post_hash(r) == p.hash:
                spanned = spans.wanted(w.parameters, s=s)
                taken = [q for q in w.parameters if q.id in p.values and q.id not in spanned]
                listed, pictures = await self._listed_of(s, r, taken)
                p = p.model_copy(update={"fields": listed})
        given = lists.values(p.spans, p.address, p.post, p.tag, spans.kind_of(p))
        return await self._drawn_again(s, p, given, AGAIN, cause, lists, pictures)
