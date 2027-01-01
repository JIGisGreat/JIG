"""A site's pages unpublished and moved (docs/library/sites/publishing.md#publishing-a-page): each
change in the site's folder under its lock, a redirect left where a page was, and the posts'
records following. Publishing them is `site_pages.py`'s."""

from __future__ import annotations

import asyncio
from typing import Any

from .. import sites
from ..sites import links
from .base import Cause, Invalid, NotFound, OperationsBase
from .sites import _address


class SiteMoveOps(OperationsBase):
    async def _redirected(self, s: sites.Site, folder: Any, at: str, to: str) -> None:
        """A redirect left at `at` to `to`, and those that led to `at` led on to `to`, so none
        sends the reader on twice."""
        await asyncio.to_thread(sites.write_redirect, folder, at, to)
        s.redirects.pop(to, None)
        s.redirects = {k: (to if v == at else v) for k, v in s.redirects.items()}
        s.redirects[at] = to
        for old, new in s.redirects.items():
            if new == to and old != at:
                await asyncio.to_thread(sites.write_redirect, folder, old, to)

    async def unpublish_page(
        self, site: str, address: str, cause: Cause | None = None
    ) -> dict[str, Any]:
        """The page at `address` removed from the site, or the redirect there; a Page of the
        site's left a draft there at that address."""
        at = _address(address)
        s = self._site(site)
        async with self._site_lock(s.id):
            s = self._site(s.id)
            at = s.known(at)
            gone = s.page(at)
            if gone is None and at not in s.redirects:
                raise NotFound(
                    "Nothing is published at {address} in “{site}”", address=at, site=s.name
                )
            await asyncio.to_thread(sites.remove_page, self.sites.files(s.id), at)
            s.pages = [p for p in s.pages if p.address != at]
            s.redirects.pop(at, None)
            if gone is not None:
                self._left_a_draft(s, gone)
            what = f"“{gone.title}”" if gone else "the redirect"
            self._published(s, f"Unpublished {what} at {at} in “{s.name}”", cause)
        if gone is not None and gone.post:
            await self._post_follows(s.id, gone.post, {"status": "draft"}, cause)
        if gone is not None:
            self._spread_soon(s.id)
        return self.site_info(s)

    async def move_page(
        self, site: str, address: str, to: str, cause: Cause | None = None
    ) -> dict[str, Any]:
        """The page at `address` moved to `to`, leaving a redirect at `address`; not onto
        another page. Moving one back where it was removes the redirect there. Gives the site,
        and the redirects this move left (`redirects_left`), for undoing it."""
        at, to = _address(address), _address(to)
        s = self._site(site)
        async with self._site_lock(s.id):
            s = self._site(s.id)
            before = set(s.redirects)
            at, to = s.known(at), s.known(to)
            p = s.page(at)
            if p is None:
                raise NotFound(
                    "No page is published at {address} in “{site}”", address=at, site=s.name
                )
            if at != to and p.tag:
                raise Invalid("A tag page's address is its tag's: it can't be moved")
            if at != to and p.index:
                raise Invalid(
                    "An index page is at its post type's Index Address: change that in the "
                    "site's Settings (Update Site's post_types or index_address)"
                )
            # Kept under its language's prefix (docs/library/sites/languages.md#addresses).
            to = self._placed_in(s, links.target_of(p), to)
            if at == to:
                return {**self.site_info(s), "redirects_left": []}
            # The Pages under it whose addresses are under its move with it
            # (docs/library/sites/a-site.md#subpages).
            moves, drafts = (
                self._under_moves(s, p.layout, at, to)
                if p.layout and not (p.post or p.tag or p.index)
                else ([], list(s.drafts))
            )
            self._moves_fit(s, [(p, to), *moves])
            moved = await self._moved_pages(s, [(p, to), *moves])
            p = moved[0][0]
            s.drafts = drafts
            self._published(s, f"Moved “{p.title}” from {at} to {to} in “{s.name}”", cause)
        if p.post:
            await self._post_follows(s.id, p.post, {"address": to}, cause)
        self._drawn_from_here(s.id, moved, cause)
        self._spread_soon(s.id)
        left = sorted(set(self._site(s.id).redirects) - before)
        return {**self.site_info(s), "redirects_left": left}
