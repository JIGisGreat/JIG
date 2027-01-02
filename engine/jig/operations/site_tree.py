"""A site's Pages as a tree (docs/library/sites/a-site.md#subpages): Set Page's Parent, and what
follows a Page that moves: the Pages under it, published or drafts, whose addresses are under its,
moved with it, each leaving a redirect as Move Page does. Walks are `sites/tree.py`'s loops. And
Set Page Order, the Order siblings go by (docs/library/sites/a-site.md#order)."""

from __future__ import annotations

import asyncio
import math
from typing import Any

from .. import sites
from ..sites import head, posts, translations, tree
from .base import Cause, Invalid, OperationsBase
from .sites import _address

# The largest a Page's Order is, either way.
ORDER_MOST = 1_000_000

# A page moved, and where to.
Moves = list[tuple[sites.Published, str]]


def _clear_first(moves: Moves) -> list[int]:
    """The order to move in: a page going to an address another page is leaving goes after it,
    so it's never written over. Any left in a cycle (a swap) keep their own order."""
    here = {p.address: i for i, (p, _) in enumerate(moves)}
    after: dict[int, list[int]] = {}
    waits = [0] * len(moves)
    for i, (_, to) in enumerate(moves):
        j = here.get(to)
        if j is not None and j != i:
            after.setdefault(j, []).append(i)
            waits[i] += 1
    ready = [i for i in range(len(moves) - 1, -1, -1) if not waits[i]]
    order: list[int] = []
    while ready:
        i = ready.pop()
        order.append(i)
        for k in after.get(i, ()):
            waits[k] -= 1
            if not waits[k]:
                ready.append(k)
    moved = set(order)
    return order + [i for i in range(len(moves)) if i not in moved]


class SiteTreeOps(OperationsBase):
    def _site_parents(self, s: sites.Site) -> dict[str, str]:
        """The site's Pages' parents among its Pages whose layouts are there: a parent deleted is
        passed over to its own (`tree.effective`)."""
        alive = {k for k in tree.members(s) if self.layouts.get(k) is not None}
        return tree.parents_of(s, alive)

    def _under_moves(
        self, s: sites.Site, layout: str, old: str, new: str
    ) -> tuple[Moves, list[sites.Draft]]:
        """What moves with a Page that moves from `old` to `new`: the published pages of the Pages
        under it whose addresses are under `old`, each with where it goes, and the site's drafts
        with theirs moved. One with an address of its own elsewhere stays where it is."""
        if old == new:
            return [], list(s.drafts)
        below = set(tree.descendants(layout, self._site_parents(s)))
        moves = [
            (p, to)
            for p in s.pages
            if p.layout in below and tree.is_page(p) and (to := tree.moved(p.address, old, new))
        ]
        drafts = [
            d.model_copy(update={"address": to})
            if d.layout in below and (to := tree.moved(d.address, old, new))
            else d
            for d in s.drafts
        ]
        return moves, drafts

    def _moves_fit(self, s: sites.Site, moves: Moves) -> None:
        """Refused when a page would land on a page that stays, or two on one address. One that
        is moving on too leaves its address free."""
        going = [to for _, to in moves]
        leaving = {id(p) for p, _ in moves}
        for _, to in moves:
            there = s.page(to)
            if (there is not None and id(there) not in leaving) or going.count(to) > 1:
                raise Invalid(
                    "There's a page at {address} in “{site}” already", address=to, site=s.name
                )

    async def _moved_pages(self, s: sites.Site, moves: Moves) -> Moves:
        """Each page moved to where it goes, its file, its head and a redirect at its old
        address; `s` changed in place, unsaved. The pages as they are now, with where each was."""
        folder = self.sites.files(s.id)
        done: dict[int, tuple[sites.Published, str]] = {}
        for i in _clear_first(moves):
            p, to = moves[i]
            at = p.address
            await asyncio.to_thread(sites.move_page, folder, at, to)
            now = s.replace(p, address=to)
            moved = sites.page_file(folder, to)
            text, named = self._page_head(s, now)
            now = s.replace(now, alternates=named)
            await asyncio.to_thread(head.set_head, moved, text, head.foot(s))
            await self._redirected(s, folder, at, to)
            done[i] = (now, at)
        s.pages.sort(key=lambda q: q.address)
        return [done[i] for i in range(len(moves))]

    def _drawn_from_here(self, sid: str, moved: Moves, cause: Cause | None) -> None:
        """A page with links that's gone deeper or shallower is drawn again from where it is now,
        as its links are ways from where it is."""
        again: dict[str, dict[str, Cause | None]] = self.__dict__.setdefault("_again", {})
        for p, was in moved:
            if p.links and was.count("/") != p.address.count("/"):
                again.setdefault(sid, {})[p.address] = cause

    async def set_page_parent(
        self,
        site: str,
        layout: str,
        parent: Any = "",
        address: Any = "",
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """A Page of the site given a parent Page of the same site (`parent`, its key; empty, none:
        it's at the top), and moved to its own last part under the parent's address
        (`/about/team/`), or to `address` when one is given, with the Pages under it; published,
        it leaves a redirect as Move Page does. A parent under the Page itself is refused, as a
        loop, and so is one of another site's."""
        s = self._site(site)
        w = self._layout(layout)
        to_key = str(parent or "").strip()
        async with self._site_lock(s.id):
            s = self._site(s.id)
            pages = {k for k in tree.members(s) if self.layouts.get(k) is not None}
            if w.key not in pages:
                raise Invalid("“{page}” isn't a Page of “{site}”", page=w.name, site=s.name)
            up = self._layout(to_key) if to_key else None
            if up is not None and up.key not in pages:
                raise Invalid(
                    "“{parent}” isn't a Page of “{site}”: a Page's parent is a Page of its own "
                    "site",
                    parent=up.name,
                    site=s.name,
                )
            mine = translations.language_in(s, f"page:{w.key}")
            if up is not None and translations.language_in(s, f"page:{up.key}") != mine:
                raise Invalid(
                    "“{parent}” is in another language: a Page's parent is in its own",
                    parent=up.name,
                )
            parents = tree.parents_of(s, pages)
            if up is not None and (up.key == w.key or w.key in tree.ancestors(up.key, parents)):
                raise Invalid(
                    "“{page}” can't be under “{parent}”: that's under it, so it would be under "
                    "itself",
                    page=w.name,
                    parent=up.name,
                )
            was = tree.address_in(s, w.key)
            part = tree.last_part(was) or posts.slug(w.name, "page")
            base = tree.address_in(s, up.key) if up is not None else "/"
            given = str(address or "").strip()
            at = _address(given) if given else tree.under(base, part)
            at = self._placed_in(s, f"page:{w.key}", at)
            if up is not None:
                s.parents = {**s.parents, w.key: up.key}
            else:
                s.parents = {k: v for k, v in s.parents.items() if k != w.key}
            moves, drafts = self._under_moves(s, w.key, was, at)
            mine = s.draft(w.key)
            if mine is None:
                own = sorted(
                    (p for p in s.pages if p.layout == w.key and tree.is_page(p)),
                    key=lambda p: p.address,
                )
                moves = [(own[0], at), *moves] if own and own[0].address != at else moves
            else:
                drafts = [
                    d.model_copy(update={"address": at}) if d.layout == w.key else d for d in drafts
                ]
            self._moves_fit(s, moves)
            moved = await self._moved_pages(s, moves)
            s.drafts = drafts
            named = up.name if up is not None else ""
            message = (
                f"Put “{w.name}” under “{named}” in “{s.name}”, at {at}"
                if named
                else f"Put “{w.name}” at the top of “{s.name}”, at {at}"
            )
            self._published(s, message, cause)
        self._drawn_from_here(s.id, moved, cause)
        self._spread_soon(s.id)
        return {"layout": w.key, "parent": up.key if up is not None else "", "address": at}

    async def set_page_order(
        self, site: str, order: Any, cause: Cause | None = None
    ) -> dict[str, Any]:
        """The Order of Pages of the site, an object of layout keys to whole numbers, each set
        and the rest kept; 0 is none. Siblings in the Pages list, and the Pages a menu lists with
        no Menu, go by Order, then title (docs/library/sites/a-site.md#order). What lists the
        site's Pages is drawn again. Gives every Page's Order there is."""
        s = self._site(site)
        if not isinstance(order, dict) or not order:
            raise Invalid("Order is an object of a Page's key (layout:<id>) to a whole number")
        async with self._site_lock(s.id):
            s = self._site(s.id)
            pages = {k for k in tree.members(s) if self.layouts.get(k) is not None}
            now = dict(s.order)
            for key, value in order.items():
                w = self._layout(str(key).strip())
                if w.key not in pages:
                    raise Invalid("“{page}” isn't a Page of “{site}”", page=w.name, site=s.name)
                if isinstance(value, bool) or not isinstance(value, int | float):
                    raise Invalid("A Page's Order is a whole number, not {value}", value=value)
                if not math.isfinite(value):
                    raise Invalid("A Page's Order is a whole number, not {value}", value=value)
                n = int(value)
                if n != value or abs(n) > ORDER_MOST:
                    raise Invalid(
                        "A Page's Order is a whole number from -{n} to {n}, not {value}",
                        n=ORDER_MOST,
                        value=value,
                    )
                if n:
                    now[w.key] = n
                else:
                    now.pop(w.key, None)
            if now == s.order:
                return {"order": now}
            s.order = now
            names = len(order)
            self._site_saved(
                s,
                f"Set the Order of {names} Page{'s' if names != 1 else ''} in “{s.name}”",
                cause,
                "updated",
            )
        self._spread_soon(s.id)
        return {"order": now}
