"""What a site publishes beside its pages (docs/library/sites/publishing-basics.md): its icon
and share picture copied into `assets/`, its pages' heads said again when what they say of the
site changes, its sitemap and robots.txt, and its missing page, `404.html`, drawn by the
publish page in the site's theme. Kept up to date at the end of each spread
(`spans.py`), as the feed is."""

from __future__ import annotations

import asyncio
import hashlib
import json
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from .. import images, rendering, sites
from ..account.gate import COOKIE_PREFIX
from ..sites import files as site_files
from ..sites import head, links
from ..sites.language_links import Versions, alternates_hash
from ..sites.site_files import ROBOTS_FILE, SITEMAP_FILE, robots, sitemap
from ..sites.translations import lang_of
from ..version import VERSION
from .base import Cause, Invalid, OperationsBase

# Who keeps a site's own files.
JIG: Cause = {"kind": "jig"}
# The largest picture file an icon or a share picture is made from.
PICTURE_BYTES = 64 * 1024 * 1024
# How wide the publish page draws the missing page.
WIDTH, HEIGHT = 1280, 800


def _hash(made: Any) -> str:
    text = json.dumps(made, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def served_under(s: sites.Site) -> str:
    """The path a site is served under, from its address (`/`, `/blog/`)."""
    path = urlsplit(s.address).path.strip("/") if s.address else ""
    return f"/{path}/" if path else "/"


class SiteFileOps(OperationsBase):
    def _page_head(
        self, s: sites.Site, p: sites.Published, vs: Versions | None = None
    ) -> tuple[str, str]:
        """What a page's head says, from where it's published, and its versions as it names them,
        as a hash (`Published.alternates`); `vs` where the site's pages are, with `p` among them."""
        if not s.languages:
            return head.head(s, p, site_files.up(p.address)), ""
        found = (vs or Versions(s, links.with_own(s.pages, p))).alternates(p)
        return head.head(s, p, site_files.up(p.address), alternates=found), alternates_hash(found)

    def _picture_path(self, ref: str) -> Path:
        """The file an icon or a share picture names: an image resource's (`image:<id>`), or a
        file's; refused when there's none."""
        ref = ref.strip()
        if ref.startswith(images.PREFIX):
            return self.image_resources.file(self._image_resource(ref))
        path = self.path(ref)
        if not path.is_file():
            raise Invalid("There's no picture at {path}", path=ref)
        return path

    def _site_picture(self, ref: str, what: str) -> tuple[str, bytes]:
        """An icon or a share picture made into the file a site keeps: its type and bytes."""
        path = self._picture_path(ref)
        if path.stat().st_size > PICTURE_BYTES:
            raise Invalid("{path} is too large for a site's picture", path=ref)
        data = path.read_bytes()
        try:
            if what == "icon":
                return head.icon_file(data, path.suffix.lower() == ".svg")
            return head.share_file(data)
        except ValueError as e:
            raise Invalid(
                "{path} can't be a site's picture: {error}", path=ref, error=str(e)
            ) from e

    async def _post_picture(self, ref: str) -> tuple[str, tuple[str, bytes] | None]:
        """A post's own share picture, its record's `image`: a web address as it is, or a
        picture made into a file, its name and what's to be written; none when it can't be,
        which the log says."""
        ref = ref.strip()
        if not ref or ref.startswith(("https://", "http://")):
            return ref, None
        try:
            kind, data = await asyncio.to_thread(self._site_picture, ref, "image")
        except (Invalid, OSError) as e:
            self.log.warning(f"A post's picture {ref} isn't shared: {e}", source="jig")
            return "", None
        return site_files.named(kind, data), (kind, data)

    async def _site_own(self, sid: str) -> None:
        """The site's icon and share picture copied, its pages' heads said again if what they
        say of it changed, its sitemap and robots.txt written, and its missing page drawn if
        what it's drawn from changed."""
        s = self._site(sid)
        folder = self.sites.files(s.id)
        pictures: dict[str, tuple[str, bytes]] = {}
        for what in ("icon", "image"):
            ref = getattr(s, what)
            if not ref:
                continue
            try:
                kind, data = await asyncio.to_thread(self._site_picture, ref, what)
            except (Invalid, OSError) as e:
                self.log.warning(f"The {what} of “{s.name}” isn't published: {e}", source="jig")
                continue
            pictures[what] = (kind, data)
        async with self._site_lock(s.id):
            s = self._site(sid)
            # Written inside the lock, so a sweep can't take them before they're kept.
            kept = {
                what: await asyncio.to_thread(sites.write_asset, folder, *picture)
                for what, picture in pictures.items()
            }
            s.kept = kept
            # With more than one post type, a page's head names its feed and the all feed, by name.
            # And the foot, the Source Code Link, when it's on.
            types = [(t.id, t.name) for t in s.types()]
            end = head.foot(s)
            headed = _hash(
                [
                    s.name,
                    s.address,
                    s.description,
                    kept,
                    *([types] if len(types) > 1 else []),
                    *([s.type_names] if len(types) > 1 and s.type_names else []),
                    *([end] if end else []),
                    *([s.language] if s.language else []),
                ]
            )
            # Saved only when what it keeps changed; said in the log only when a page did.
            changed = headed != s.headed
            said = 0
            vs = Versions(s)
            if changed:
                said, _ = await asyncio.to_thread(self._heads_again, s, folder, vs)
                s.headed = headed
            elif s.languages or any(p.alternates for p in s.pages):
                # A page's versions published, moved or unpublished since: the heads that name
                # them said again (docs/library/sites/languages.md#published-in-each-language).
                said, renamed = await asyncio.to_thread(self._heads_again, s, folder, vs, True)
                changed = renamed
            await asyncio.to_thread(sites.write_own, folder, SITEMAP_FILE, sitemap(s, vs))
            await asyncio.to_thread(sites.write_own, folder, ROBOTS_FILE, robots(s))
            if not s.pages and s.missing:
                await asyncio.to_thread(sites.write_own, folder, site_files.MISSING, None)
                s.missing, s.missing_drawn, changed = [], "", True
            if said:
                n = f"{said} page{'s' if said != 1 else ''}"
                self._published(s, f"Wrote again what {n} of “{s.name}” say of it", JIG)
            elif changed:
                self.sites.put(s)
                self._swept(s)
        failed = self.__dict__.setdefault("_missing_failed", {})
        want = self._missing_from(s)
        if s.pages and want != s.missing_drawn and failed.get(s.id) != want:
            await self._missing_drawn(s.id)

    def _heads_again(
        self, s: sites.Site, folder: Path, vs: Versions, versions_only: bool = False
    ) -> tuple[int, bool]:
        """Every page's head and foot said again, and its language, or with `versions_only` only
        those whose versions differ from what their heads name; how many files changed, and
        whether what a page keeps of its versions did."""
        said, kept = 0, False
        end = head.foot(s)
        for p in list(s.pages):
            text, named = self._page_head(s, p, vs)
            if versions_only and named == p.alternates:
                continue
            target = sites.page_file(folder, p.address)
            if target.is_file() and head.set_head(target, text, end, lang_of(s, p.address)):
                said += 1
            if named != p.alternates:
                s.replace(p, alternates=named)
                kept = True
        return said, kept

    def _missing_from(self, s: sites.Site) -> str:
        """What the missing page is drawn from, as a hash: the site's theme and side, its name,
        icon, address and foot, and JIG's version, whose design system draws it."""
        t = self.themes.get(s.theme) if s.theme else None
        made = [t.model_dump(mode="json") if t else None, s.side, s.name, s.kept, s.address]
        if end := head.foot(s):
            made.append(end)
        if s.language:
            made.append(s.language)
        return _hash([*made, VERSION])

    async def _missing_drawn(self, sid: str) -> None:
        """The missing page drawn by the publish page in the site's theme, as the design
        system's 404 page, and written at the site's top; one that can't be is logged."""
        s = self._site(sid)
        failed = self.__dict__.setdefault("_missing_failed", {})
        failed[sid] = self._missing_from(s)  # until it's drawn: tried and logged once a hash
        base = served_under(s)
        job = {"missing": True, "theme": s.theme, "side": s.side, "home": base}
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
            shot.lang = s.language or shot.lang
        except (rendering.RenderError, ValueError) as e:
            self.log.warning(f"Couldn't draw the missing page of “{s.name}”: {e}", source="jig")
            return
        finally:
            self.passes.end(token)
        async with self._site_lock(sid):
            s = self._site(sid)
            if not s.pages:
                return
            me = sites.Published(address="/404/", layout="", title=shot.title or "Page not found")
            text = head.head(s, me, base, missing=True)
            folder = self.sites.files(s.id)
            s.missing = await asyncio.to_thread(
                sites.write_missing, folder, shot, text, base, head.foot(s), s.side
            )
            s.missing_drawn = self._missing_from(s)
            failed.pop(sid, None)
            self._published(s, f"Drew the missing page of “{s.name}”", JIG)
