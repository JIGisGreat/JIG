"""A site's pages (docs/library/sites/publishing.md#publishing-a-page): published by the publish
page in headless Chromium, each change in the site's folder under its lock, and unlisted or not.
Unpublished and moved is `site_moves.py`'s, published again `site_again.py`'s."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Iterable
from datetime import UTC, datetime
from typing import Any

from .. import layouts, rendering, sites
from ..account.gate import COOKIE_PREFIX
from ..sites import field_pictures, head, language_links, links, spans, translations
from .base import Cause, Invalid, NotFound, OperationsBase, Unavailable
from .sites import _address

# How wide the publish page draws a page: a reader's window, the page flowing to theirs.
WIDTH, HEIGHT = 1280, 800


def _same(now: sites.Published | None, was: sites.Published | None) -> bool:
    """Whether the page at an address is still the one drawn again: but for whether it's
    unlisted and its post's hash, which change in place."""
    if now is None or was is None:
        return now is was
    return now.model_copy(update={"unlisted": was.unlisted, "hash": was.hash}) == was


class SitePageOps(OperationsBase):
    async def set_visibility(
        self, site: str, address: str, visibility: str, cause: Cause | None = None
    ) -> dict[str, Any]:
        """The page at `address` made `public` or `unlisted`: an unlisted one stays at its
        address but is left out of every list, tag page, the feed and the search index, and
        asks search engines not to index it. A post's record follows (`unlisted`). Nothing is
        drawn again but the lists it was in or is in now."""
        at = _address(address)
        want = str(visibility or "").strip().lower()
        if want not in ("public", "unlisted"):
            raise Invalid("A page is public or unlisted, not {visibility}", visibility=want)
        unlisted = want == "unlisted"
        s = self._site(site)
        async with self._site_lock(s.id):
            s = self._site(s.id)
            at = s.known(at)
            p = s.page(at)
            if p is None:
                raise NotFound(
                    "No page is published at {address} in “{site}”", address=at, site=s.name
                )
            if p.unlisted == unlisted:
                return self.site_info(s)
            await asyncio.to_thread(sites.set_unlisted, self.sites.files(s.id), at, unlisted)
            p = s.replace(p, unlisted=unlisted)
            self._published(s, f"Made “{p.title}” at {at} in “{s.name}” {want}", cause)
        if p.post:
            await self._post_follows(s.id, p.post, {"unlisted": unlisted}, cause)
        self._spread_soon(s.id)
        return self.site_info(self._site(s.id))

    # ── Its pages (docs/library/sites/publishing.md#publishing-a-page) ──────────────────

    def _published(
        self, s: sites.Site, message: str, cause: Cause | None, later: bool = False
    ) -> None:
        """The site saved after a change to its folder, then `assets/` kept to what its pages
        use; `later`, once the pass is saved (`_saved_later`), as till then the document on
        disk lists what the pages it drew used before."""
        self._site_saved(s, message, cause, "updated", later)
        if not later:
            self._swept(s)

    def _swept(self, s: sites.Site) -> None:
        """`assets/` kept to what the pages use; but for a site a pass was cut short in, whose
        document doesn't list what the pages it drew use, every page drawn again first."""
        if not s.pages:
            self.sites.settled(s.id)
        if not self.sites.cut_short(s.id):
            used = {a for p in s.pages for a in p.assets} | s.own_assets()
            sites.sweep(self.sites.files(s.id), used)
            return
        self.log.warning(
            f"JIG stopped while drawing pages of “{s.name}” again: drawing them all again",
            source="jig",
        )
        again: dict[str, dict[str, Cause | None]] = self.__dict__.setdefault("_again", {})
        again.setdefault(s.id, {}).update(dict.fromkeys(p.address for p in s.pages))
        self._spread_soon(s.id)

    async def publish_page(
        self,
        site: str,
        layout: str,
        address: str,
        values: Any = None,
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """A Page drawn by Chromium as the Layout Editor draws it, its parameters given `values`
        and its data sources run, and written into the site at `address` (`/about/`), over what
        was there; no longer a draft there. Refused for a Page of another site. What was
        published, with the components a reader can't use yet (`still`)."""
        s = self._site(site)
        w = self._layout(layout)
        if w.type != "page":
            raise Invalid(
                "Only a Page is published: “{name}” is a {type}",
                name=w.name,
                type=w.type.replace("_", " "),
            )
        at = self._placed_in(s, f"page:{w.key}", s.known(_address(address)))
        self._page_here(s, w)
        self._not_over_own(s, at)
        own = self._render_values(w, values)
        chain = self._around(s, w)
        t = chain[0] if chain else None
        me = sites.Published(address=at, layout=w.key, title=w.name)
        named, given = self._span_given(
            s, w.parameters, at, set(own), chain=chain, page=me, within=[w, *chain]
        )
        [copy] = await self._filled(w, {**given, **own}, None, cause, chain=chain)
        shot = await self._drawn(s, w, copy, chain, me)
        record = sites.Published(
            address=at,
            layout=w.key,
            title=w.name,
            values=copy["values"],
            still=shot.still,
            description=w.description,
            spans=named,
            spanned=spans.given_hash(given) if named else "",
            template=t.key if t is not None else "",
        )
        message = f"Published “{w.name}” at {at} in “{s.name}”"
        was = s.page(at)
        s, target = await self._written(s.id, record, shot, w.description, message, cause)
        # What lists the site's pages, or links to this one, follows.
        self._spread_soon(s.id)
        out = self._page_done(s, record, target)
        if was is not None and was.layout != w.key:
            left = s.draft(was.layout)
            out["replaced"] = {
                "layout": was.layout,
                "title": was.title,
                "draft": left.address if left is not None else "",
            }
        return out

    def _not_over_own(self, s: sites.Site, at: str) -> None:
        """Refused when what's published at `at` is a post's page, a tag page or an index
        page, which are their posts', tags' and post types': a Page isn't published over one,
        as a post isn't over a Page."""
        p = s.page(at)
        if p is None or not (p.post or p.tag or p.index):
            return
        what = "a post's" if p.post else "a tag page" if p.tag else "an index page"
        raise Invalid(
            "{address} in “{site}” is {what}, “{title}”: a Page isn't published over it; move "
            "or unpublish it first, or publish the Page at another address",
            address=at,
            site=s.name,
            what=what,
            title=p.title,
        )

    async def _drawn(
        self,
        s: sites.Site,
        w: Any,
        copy: dict[str, Any],
        chain: list[layouts.Layout] | None = None,
        own: sites.Published | None = None,
    ) -> sites.Snapshot:
        """A Page or a Web Template drawn by the publish page, in the site's theme if none of
        them has one; in `chain`, the Web Templates around it, innermost first, each level's
        own components in the slots of the one around it
        (docs/library/sites/building-a-site.md#templates-in-templates), and the innermost template's
        slots given what `copy["slots"]` has (a post's Body). It's given where it's published,
        `own`'s address, and where each of the site's pages is, `own` among them, for its links
        (docs/library/sites/publishing.md#links-to-the-sites-pages)."""
        at = own.address if own is not None else "/"
        vs = language_links.Versions(s, links.with_own(s.pages, own))
        job = {
            "at": at,
            "links": vs.for_page(at),
            # Its language's home, and its versions in the site's languages, for its Search and
            # Language Switcher (docs/library/sites/languages.md#published-in-each-language).
            "language_home": language_links.home_of(s, at),
            "versions": vs.of(own) if own is not None else {},
            "publish": True,
            "layout": w.key,
            "copies": [copy],
            "theme": s.theme,
            "side": s.side,
            "chain": [t.key for t in chain or []],
        }
        token = self.passes.make(job)
        page = rendering.Page(
            f"{self.print_base}/publish",
            (f"{COOKIE_PREFIX}{self.print_port}", token),
            WIDTH,
            HEIGHT,
        )
        try:
            [drawn] = await self.renderer.draw(page, "html")
            shot = sites.Snapshot.read(json.loads(drawn))
            # In its language, the site's Language or the one its address is under; else the
            # one JIG drew it in (docs/library/sites/languages.md#publishing).
            shot.lang = translations.lang_of(s, own.address if own else "/") or shot.lang
            return shot
        except rendering.RenderError as e:
            raise Unavailable(str(e)) from e
        except ValueError as e:
            raise Unavailable(
                "Couldn't publish “{name}”: {error}", name=w.name, error=str(e)
            ) from e
        finally:
            self.passes.end(token)

    async def _written(
        self,
        sid: str,
        record: sites.Published,
        shot: sites.Snapshot,
        description: str,
        message: str,
        cause: Cause | None,
        moved_from: str = "",
        again: bool = False,
        was: sites.Published | None = None,
        pictures: Iterable[tuple[str, bytes]] = (),
    ) -> tuple[sites.Site, Any]:
        """What was drawn written into the site at its record's address, over what was there;
        `moved_from`, where it was, left as a redirect to it. A page that's not a post's stays
        unlisted if what it's over was. With `again`, drawn again in the background from `was`:
        written only if the page is still as it was (not unpublished, moved or published since,
        which its own spread draws), unlisted or not as it is now; otherwise no target.
        `pictures`, a post's share picture and those its list item gives, each a type and bytes,
        are written into `assets/`."""
        at = record.address
        async with self._site_lock(sid):
            s = self._site(sid)
            now = s.page(at)
            if again and not _same(now, was):
                self.log.info(f"{at} in “{s.name}” changed as it was drawn again", source="jig")
                return s, None
            if now is not None and again:
                record = record.model_copy(update={"unlisted": now.unlisted, "hash": now.hash})
            elif now is not None and not record.post:
                record = record.model_copy(update={"unlisted": now.unlisted})
            folder = self.sites.files(s.id)
            record = record.model_copy(update={"description": description})
            vs = language_links.Versions(s, links.with_own(s.pages, record))
            text, named = self._page_head(s, record, vs)
            own = [s.kept["icon"]] if "icon" in s.kept else []
            for picture in pictures:
                await asyncio.to_thread(sites.write_asset, folder, *picture)
            own += field_pictures.asset_names(record.fields)
            if record.image and not record.image.startswith(("https://", "http://")):
                own.append(record.image)
            target, assets = await asyncio.to_thread(
                sites.write_page,
                folder,
                at,
                shot,
                text,
                record.unlisted,
                own,
                head.foot(s),
                s.side,
            )
            record = record.model_copy(
                update={
                    "links": language_links.resolved(shot.links, vs.for_page(at), vs.of(record)),
                    "alternates": named,
                    "assets": assets,
                    "drawn": self._drawn_from(s, record.layout, record.template),
                    "published": record.published or datetime.now(UTC).isoformat(),
                    "forms": shot.forms,
                }
            )
            over = s.page(at)
            s.pages = [p for p in s.pages if p.address not in (at, moved_from)] + [record]
            s.pages.sort(key=lambda p: p.address)
            if over is not None and not again and over.layout != record.layout:
                self._left_over(s, over)
            s.drafts = [
                d
                for d in s.drafts
                if record.post or record.tag or record.index or d.layout != record.layout
            ]
            s.redirects.pop(at, None)
            if moved_from and moved_from != at:
                await self._redirected(s, folder, moved_from, at)
            self._published(s, message, cause, later=again)
        if shot.still:
            self.log.warning(
                f"“{record.title}” at {at} in “{s.name}” has what a reader can't use yet: "
                + ", ".join(shot.still),
                source="jig",
            )
        if missing := self._unlinked(record):
            self.log.warning(
                f"“{record.title}” at {at} in “{s.name}” links to what isn't published: "
                + ", ".join(missing),
                source="jig",
            )
        return s, target

    def _unlinked(self, record: sites.Published) -> list[str]:
        """What a page links to that isn't published, by name: a Page's layout's, or its
        target."""
        out = []
        for t, address in record.links.items():
            if address or not links.is_target(t):
                continue
            w = self.layouts.get(t.removeprefix("page:")) if t.startswith("page:") else None
            out.append(w.name if w is not None else t)
        return out

    def _page_done(self, s: sites.Site, record: sites.Published, target: Any) -> dict[str, Any]:
        base = self._site_url(s)
        return {
            "site": s.key,
            "address": record.address,
            "path": str(target),
            "url": base + record.address if base else "",
            "still": record.still,
            "unlinked": self._unlinked(s.page(record.address) or record),
        }
