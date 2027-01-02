"""A site's own Pages (docs/library/sites/a-site.md#a-sites-pages): a Page belongs to one site, a
draft there before it's published, at the address it's to have. New Page makes one in a site, Set
Page's Site gives one to another site (or none), and Publish Page refuses a Page of another
site. A Page published in several sites before E125 belongs to the one it was first published
in; the others keep it published, drawn again with them, but publish it no more."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Coroutine
from typing import Any

from .. import sites
from ..messages import Said
from ..sites import posts, translations, tree
from .base import Cause, Invalid, OperationsBase
from .sites import _address


def _is_page(p: sites.Published) -> bool:
    return not (p.post or p.tag)


def _home(taken: set[str]) -> str:
    """`/` for a new Page of a site with nothing there, its home; else '', its name's."""
    return "" if "/" in taken else "/"


def _named_at(address: str, under: str, name: str) -> bool:
    """Whether a draft's address is the one its name gave it under `under`: the name made a part,
    or that with `-2` and on."""
    base = f"{under}{posts.slug(name, 'page')}"
    if address == f"{base}/":
        return True
    rest = address.removeprefix(f"{base}-").removesuffix("/")
    return address.startswith(f"{base}-") and address.endswith("/") and rest.isdigit()


class SiteDraftOps(OperationsBase):
    def _page_owners(self, every: list[sites.Site] | None = None) -> dict[str, str]:
        """Each Page's site, by its layout's key, as a site id: the site it's a draft in, or else
        the one it was first published in."""
        every = self.sites.list() if every is None else every
        out: dict[str, str] = {}
        first: dict[str, tuple[str, str, str]] = {}
        for s in every:
            for d in s.drafts:
                out.setdefault(d.layout, s.id)
            for p in s.pages:
                if _is_page(p):
                    was = first.get(p.layout)
                    mine = (p.published, s.name.lower(), s.id)
                    if was is None or mine < was:
                        first[p.layout] = mine
        for key, (_, _, sid) in first.items():
            out.setdefault(key, sid)
        return out

    def _drafts_info(self, s: sites.Site) -> list[dict[str, Any]]:
        """A site's draft Pages as Get Site gives them: each one's layout, address and title,
        those whose layout is gone or isn't a Page left out."""
        out = []
        for d in s.drafts:
            w = self.layouts.get(d.layout)
            if w is not None and w.type == "page":
                out.append({"layout": w.key, "address": d.address, "title": w.name})
        return out

    def _page_here(self, s: sites.Site, w: Any) -> None:
        """Refused when the Page `w` belongs to a site other than `s`."""
        owner = self._page_owners().get(w.key)
        if owner is not None and owner != s.id:
            other = self.sites.get(owner)
            raise Invalid(
                "“{page}” is a page of “{site}”: a Page is published in its own site; Set "
                "Page's Site gives it to another once it's unpublished there",
                page=w.name,
                site=other.name if other is not None else owner,
            )

    def _left_over(self, s: sites.Site, over: sites.Published) -> None:
        """A Page published over stays its site's, a draft at its name's address under its
        parent's (docs/library/sites/publishing.md#addresses)."""
        up = s.parents.get(over.layout, "")
        under = (tree.address_in(s, up) if up else "") or "/"
        named = self.layouts.get(over.layout)
        name = named.name if named is not None else over.title
        self._left_a_draft(s, over, self._draft_address(s, name, over.layout, under=under))

    def _left_a_draft(self, s: sites.Site, gone: sites.Published, address: str = "") -> None:
        """A Page unpublished stays its site's, a draft at the address it had (or `address`),
        unless it's published at another there or is another site's; `s` changed in place,
        unsaved."""
        if not _is_page(gone) or s.draft(gone.layout) is not None:
            return
        if any(p.layout == gone.layout and _is_page(p) for p in s.pages):
            return
        if self._page_owners().get(gone.layout, s.id) != s.id:
            return
        if self.layouts.get(gone.layout) is not None:
            at = address or gone.address
            s.drafts = [*s.drafts, sites.Draft(layout=gone.layout, address=at)]

    def _draft_address(self, s: sites.Site, name: str, but: str = "", under: str = "/") -> str:
        """An address for a new draft in `s`: its name made a part (`page` for one with no
        letters or digits), `under` a parent's address, clear of its pages, its redirects and
        its other drafts (`-2` and on), ignoring case."""
        taken = {p.address for p in s.pages} | set(s.redirects)
        taken |= {d.address for d in s.drafts if d.layout != but}
        taken = {t.casefold() for t in taken}
        base = posts.slug(name, "page")
        at, n = f"{under}{base}/", 1
        while at.casefold() in taken:
            n += 1
            at = f"{under}{base}-{n}/"
        return at

    async def new_page(
        self,
        site: str,
        name: Any = "",
        address: Any = "",
        parent: Any = "",
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """A new Page in a site, a draft there until it's published: named `name` (Page at
        first), to be published at `address`, or with none its name made an address
        (`/about/`), in the language the address is under; with a `parent` Page of the site,
        under it, its name made an address under the parent's (`/about/team/`). Its layout's
        key, the site's and the address."""
        s = self._site(site)
        at = _address(address) if str(address or "").strip() else ""
        up = str(parent or "").strip()
        if up:
            w = self._layout(up)
            up = w.key
            if up not in tree.members(s):
                raise Invalid(
                    "“{parent}” isn't a Page of “{site}”: a Page's parent is a Page of its own "
                    "site",
                    parent=w.name,
                    site=s.name,
                )
        made = self.create_layout({"type": "page", "name": str(name or "").strip()}, cause)
        if not up:
            # The first Page of a site with no home is its home (docs/library/sites/a-site.md).
            home = {p.address for p in s.pages} | set(s.redirects) | {d.address for d in s.drafts}
            return await self.set_page_site(made["key"], s.key, at or _home(home), cause)
        async with self._site_lock(s.id):
            s = self._site(s.id)
            base = tree.address_in(s, up)
            # In its parent's language (docs/library/sites/languages.md#translations).
            if tongue := translations.language_in(s, f"page:{up}"):
                language = sites.Translation(language=tongue)
                s.translations = {**s.translations, f"page:{made['key']}": language}
            at = self._placed_in(s, f"page:{made['key']}", at) if at else ""
            at = at or self._draft_address(s, made["name"], under=base)
            s.drafts = [*s.drafts, sites.Draft(layout=made["key"], address=at)]
            s.parents = {**s.parents, made["key"]: up}
            message = f"Made “{made['name']}” a draft of “{s.name}” at {at}"
            self._site_saved(s, message, cause, "updated")
        return {"layout": made["key"], "site": s.key, "address": at}

    async def set_page_site(
        self, layout: str, site: str, address: Any = "", cause: Cause | None = None
    ) -> dict[str, Any]:
        """The site a Page belongs to, a draft there at `address` (or its name made an address)
        until it's published; an empty `site`, none. Its draft address changed when it's
        already the site's. Refused for a Page published in its site now: Unpublish Page first,
        or Move Page for its address. A translation moved to another site loses the ending New
        Translation named it with (`renamed_from`, its name before)."""
        w = self._layout(layout)
        if w.type != "page":
            raise Invalid("Only a Page belongs to a site: “{name}” isn't one", name=w.name)
        to = self._site(site) if str(site or "").strip() else None
        at = _address(address) if str(address or "").strip() else ""
        owner = self._page_owners().get(w.key)
        # A Page joining a site with no translation entry takes the language its address is
        # under (docs/library/sites/languages.md#addresses).
        tongue = ""
        if at and to is not None:
            mine = f"page:{w.key}"
            if owner != to.id and mine not in to.translations:
                tongue = translations.language_at(to, at)
                if tongue:
                    entry = sites.Translation(language=tongue)
                    to.translations = {**to.translations, mine: entry}
            at = self._placed_in(to, mine, at)
        was = self.sites.get(owner) if owner is not None else None
        published = was is not None and any(p.layout == w.key and _is_page(p) for p in was.pages)
        if published and was is not None:
            raise Invalid(
                "“{page}” is published in “{site}”: unpublish it there first, or move it with "
                "Move Page",
                page=w.name,
                site=was.name,
            )
        renamed = ""
        if was is not None and to is not None and was.id != to.id:
            renamed = self._suffix_dropped(was, w.key, tongue, cause)
            w = self._layout(w.key)
        if was is not None and (to is None or was.id != to.id):
            async with self._site_lock(was.id):
                s = self._site(was.id)
                s.drafts = [d for d in s.drafts if d.layout != w.key]
                # Its children are its parent's now, where they are
                # (docs/library/sites/a-site.md#subpages).
                up = s.parents.get(w.key, "")
                kept = {k: (up if v == w.key else v) for k, v in s.parents.items() if k != w.key}
                s.parents = {k: v for k, v in kept.items() if v}
                # Its language is its site's; its translations there keep theirs
                # (docs/library/sites/languages.md#when-an-original-goes).
                s.translations = {k: v for k, v in s.translations.items() if k != f"page:{w.key}"}
                self._site_saved(s, f"Took “{w.name}” out of “{s.name}”", cause, "updated")
        if to is None:
            return {"layout": w.key, "site": "", "address": ""}
        async with self._site_lock(to.id):
            s = self._site(to.id)
            if tongue:
                entry = sites.Translation(language=tongue)
                s.translations = {**s.translations, f"page:{w.key}": entry}
            now = s.draft(w.key)
            at = at or (now.address if now is not None else self._draft_address(s, w.name, w.key))
            moved: list = []
            if now is None or now.address != at:
                # The Pages under a draft whose address changes move with it.
                moves, drafts = (
                    self._under_moves(s, w.key, now.address, at)
                    if now is not None
                    else ([], list(s.drafts))
                )
                self._moves_fit(s, moves)
                moved = await self._moved_pages(s, moves)
                kept = [d for d in drafts if d.layout != w.key]
                s.drafts = [*kept, sites.Draft(layout=w.key, address=at)]
                message = f"Made “{w.name}” a draft of “{s.name}” at {at}"
                self._published(s, message, cause)
        if moved:
            self._drawn_from_here(s.id, moved, cause)
            self._spread_soon(s.id)
        done = {"layout": w.key, "site": s.key, "address": at}
        return done | ({"renamed_from": renamed} if renamed else {})

    # ── A draft's address following its name (docs/library/sites/a-site.md#a-sites-pages) ──

    def _page_renamed(self, key: str, was: str, now: str, cause: Cause | None) -> None:
        """A Page renamed: its draft address, when it's the one its old name gave it, follows
        the new name, on the event loop under its site's lock (a layout's change is made off
        it, in a worker thread)."""
        if was == now:
            return
        self._on_loop(lambda: self._draft_follows(key, was, now, cause))

    def _layout_deleted(self, key: str, cause: Cause | None) -> None:
        """A layout deleted: gone from projects, and a Page's translation entries dropped, on the
        event loop as a rename is followed, unless it's there again by then (undone)."""
        self._forget(key, cause=cause)

        async def dropped() -> None:
            if self.layouts.get(key) is None:
                await self._translations_gone(f"page:{key}".__eq__, cause)

        self._on_loop(dropped)

    def _on_loop(self, task_of: Callable[[], Coroutine[Any, Any, None]]) -> None:
        """A change that follows a layout's, made as a task on the event loop."""
        tasks: set[asyncio.Task] = self.__dict__.setdefault("_renaming", set())

        def start(loop: asyncio.AbstractEventLoop) -> None:
            task = loop.create_task(task_of())
            tasks.add(task)
            task.add_done_callback(tasks.discard)

        try:
            start(asyncio.get_running_loop())
        except RuntimeError:  # a change made off the loop: on it
            loop = self.__dict__.get("_spread_loop")
            if loop is not None and not loop.is_closed():
                loop.call_soon_threadsafe(start, loop)

    async def renames_settled(self) -> None:
        """Wait for what follows layouts' changes (`_on_loop`, the tests')."""
        while tasks := [t for t in self.__dict__.get("_renaming", set()) if not t.done()]:
            await asyncio.gather(*tasks, return_exceptions=True)

    async def _draft_follows(self, key: str, was: str, now: str, cause: Cause | None) -> None:
        """A draft's address made its new name's, the Pages under it moving with it, when it was
        its old name's; a published Page, or a draft at an address typed, keeps its own."""
        owner = self._page_owners().get(key)
        s = self.sites.get(owner) if owner is not None else None
        d = s.draft(key) if s is not None else None
        if s is None or d is None:
            return
        up = s.parents.get(key, "")
        under = (tree.address_in(s, up) if up else "") or "/"
        if not _named_at(d.address, under, was):
            return
        at = self._draft_address(s, now, key, under=under)
        if at == d.address:
            return
        try:
            await self.set_page_site(key, s.key, at, cause)
        except Said as e:  # the address is taken meanwhile: it keeps its own
            self.log.warning(f"“{now}” keeps its address {d.address}: {e}", source="jig")
