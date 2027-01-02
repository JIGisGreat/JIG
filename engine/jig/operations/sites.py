"""Sites (docs/library/sites/README.md): made, changed and deleted, each change to one under its
lock (`_site_lock`), and the public server that serves them. Their pages are `site_pages.py`'s."""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import Mapping
from typing import Any

from pydantic import ValidationError

from .. import access, database, files, layouts, sites
from ..messages import Wrong
from ..names import clean_name, unique_name
from ..sites import links, posts, serving
from ..sites.addresses import nested, sharing_address, site_address
from ..sites.public import served_at
from .base import (
    Cause,
    Invalid,
    NotFound,
    OperationsBase,
    _first_error,
    describe,
    user,
)
from .site_starters import STARTERS

# What a site's own fields are, that Update Site changes.
FIELDS = (
    "name",
    "address",
    "theme",
    "side",
    "posts",
    "template",
    "tag_template",
    "page_template",
    "submissions",
    "menu",
    "post_address",
    "description",
    "icon",
    "image",
    "index_template",
    "index_address",
    "post_types",
    "tag_templates",
    "source_link",
    "language",
    "languages",
    "type_names",
)
# What a site's pages' heads and feet, its sitemap and its missing page say of it: a change has
# them written again (`site_files.py`).
HEAD = ("name", "address", "description", "icon", "image", "theme", "side")
SAID = (*HEAD, "source_link", "language")


# How long a site's name can be: a page's title and a browser's tab say it.
NAME_MOST = 100


def _address(text: Any) -> str:
    try:
        return sites.address_of(text)
    except Wrong as e:
        raise Invalid(e.key, **e.values) from e


class SiteOps(OperationsBase):
    # The public server, when JIG_PUBLIC_PORT turns it on (docs/library/sites/public-server.md).
    public: serving.Serving | None = None
    # Why it isn't running though it's on, for the Sites editor (H91).
    public_error: str = ""

    # ── Sites (docs/library/sites/README.md) ─────────────────────────────────────────

    async def start_public(self, environ: Mapping[str, str]) -> None:
        """Start the public server if it's on; what went wrong is logged, not raised, so JIG
        starts without it."""
        try:
            at = serving.where(environ)
            if at is None:
                return
            self.public = await serving.start(
                at,
                self.sites.folder,
                self.sites.public,
                self._public_said,
                self.paths.forms,
                access.trusted_proxies(environ),
            )
        except Wrong as e:
            self.public_error = str(e)
            self.log.error(self.public_error, source="jig")
            return
        self.log.info(f"Public pages are served on {at.url}", source="jig")

    def public_status(self) -> dict[str, Any]:
        """Whether the public server is running, where it's read, and why not if it's on and
        isn't (docs/library/sites/public-server.md)."""
        at = self.public.where if self.public is not None else None
        return {"running": at is not None, "url": at.url if at else "", "error": self.public_error}

    def _public_said(self, text: str) -> None:
        self.log.warning(f"The public server: {text}", source="jig")

    async def stop_public(self) -> None:
        if self.public is not None:
            await serving.stop(self.public)
            self.public = None

    def _site_url(self, s: sites.Site) -> str:
        """Where a site is read: its address, or with none, the public server's for it by id;
        empty when neither is known."""
        if s.address:
            return s.address.rstrip("/")
        return f"{self.public.where.url}/{s.id}" if self.public is not None else ""

    def _site(self, ref: str) -> sites.Site:
        s = self.sites.get(str(ref or ""))
        if s is None:
            raise NotFound("no site {ref}", ref=repr(ref))
        return s

    def _site_lock(self, sid: str) -> asyncio.Lock:
        """One change to a site's folder at a time."""
        locks: dict[str, asyncio.Lock] = self.__dict__.setdefault("_site_locks", {})
        return locks.setdefault(sid, asyncio.Lock())

    def site_info(
        self,
        s: sites.Site,
        values: bool = True,
        owners: dict[str, str] | None = None,
        sharing: dict[str, list[dict[str, str]]] | None = None,
        every: list[sites.Site] | None = None,
    ) -> dict[str, Any]:
        """A site as the editor and nodes see it: its key, its folder, where it's read, and
        each page's web address where the site's is known, and whether it's `behind`: drawn
        from a layout or a theme that's changed since; a Page another site has as its own,
        `elsewhere`, that site's key; its draft Pages, each with its title; each Page's parent;
        the other sites with the same address (`same_address`), which only one of is served;
        and those whose address is inside its, or it inside theirs (`nested`, `within`).
        Without `values`, its pages' are left out, most of a site's size (H87)."""
        base = self._site_url(s)
        mine_of: dict[str, str] = self._page_owners() if owners is None else owners
        left: dict[str, Any] = {"format": True, "version": True}
        if not values:
            left["pages"] = {"__all__": {"values", "slots", "fields"}}
        out = s.model_dump(mode="json", exclude=left)
        looks: dict[str, Any] = {}
        for p, page in zip(out["pages"], s.pages, strict=True):
            p["url"] = base + p["address"] if base else ""
            p["behind"] = self._behind(s, page, looks)
            own = page.post or page.tag or page.index
            mine = mine_of.get(page.layout, s.id) if not own else s.id
            p["elsewhere"] = "" if mine == s.id else f"{sites.SITE_PREFIX}{mine}"
        out["drafts"] = self._drafts_info(s)
        self._languages_said(s, out)
        # Each Page's parent among the Pages there are (docs/library/sites/a-site.md#subpages).
        out["parents"] = self._site_parents(s)
        shared = sharing_address(self.sites.list()) if sharing is None else sharing
        out["same_address"] = shared.get(s.id, [])
        out["nested"] = nested(s, self.sites.list() if every is None else every)
        return {**out, "key": s.key, "url": base, "folder": str(self.sites.files(s.id))}

    def list_sites(self) -> list[dict[str, Any]]:
        """Every site, its pages without their values: Get Site gives them."""
        every = self.sites.list()
        owners = self._page_owners(every)
        sharing = sharing_address(every)
        return sorted(
            (
                self.site_info(s, values=False, owners=owners, sharing=sharing, every=every)
                for s in every
            ),
            key=lambda s: s["name"].lower(),
        )

    def get_site(self, ref: str) -> dict[str, Any]:
        return self.site_info(self._site(ref))

    def _site_named(self, name: Any, but: str = "") -> str:
        # The names rule, but for its length: a longer one is refused (`NAME_MOST`).
        text = str(name or "")
        text = " ".join(clean_name(text, limit=len(text)).split())
        if not text:
            raise Invalid("A site needs a name")
        if len(text) > NAME_MOST:
            raise Invalid(
                "A site's name is at most {n} characters: this one has {length}",
                n=NAME_MOST,
                length=len(text),
            )
        return unique_name(text, {s.name for s in self.sites.list() if s.id != but})

    def _address_free(self, address: str, but: str) -> None:
        """Refused when another site has the address: the public server serves one site at an
        address, so the other would never be read."""
        at = served_at(address)
        other = next(
            (s for s in self.sites.list() if s.id != but and served_at(s.address) == at),
            None,
        )
        if other is not None:
            raise Invalid(
                "“{site}” has the address {address} already: the public server serves one site "
                "at an address, so give each its own (another name, or a path after it)",
                site=other.name,
                address=other.address,
            )

    def _site_fields(self, data: dict[str, Any], changes: dict[str, Any]) -> sites.Site:
        unknown = set(changes) - set(FIELDS)
        if unknown:
            raise Invalid("a site has no {list}", list=", ".join(sorted(unknown)))
        if "theme" in changes:
            theme = str(changes["theme"] or "").strip()
            # One deleted since it was chosen, sent back as it was, is none: JIG Default's.
            if theme and theme == data.get("theme") and self.themes.get(theme) is None:
                theme = ""
            changes["theme"] = self._theme(theme).key if theme else None
        if "address" in changes:
            try:
                address = site_address(changes["address"])
            except Wrong as e:
                raise Invalid(e.key, **e.values) from e
            if address and served_at(address) != served_at(data.get("address", "")):
                self._address_free(address, str(data.get("id") or ""))
            changes["address"] = address
        for k in ("posts", "submissions"):
            if k in changes:
                try:
                    changes[k] = database.table_name(changes[k])
                except database.DatabaseError as e:
                    raise Invalid(str(e)) from e
        if "description" in changes:
            changes["description"] = " ".join(str(changes["description"] or "").split())
        if "source_link" in changes:
            changes["source_link"] = bool(changes["source_link"])
        self._languages_tidied(changes)
        for k in ("icon", "image"):
            if k in changes:
                ref = str(changes[k] or "").strip()
                if ref:
                    self._picture_path(ref)
                changes[k] = ref
        if "post_address" in changes:
            try:
                changes["post_address"] = posts.address_pattern(changes["post_address"])
            except Wrong as e:
                raise Invalid(e.key, **e.values) from e
        if "menu" in changes:
            menu = links.menu_targets(changes["menu"])
            wrong = next((t for t in menu if not links.is_target(t)), None)
            if wrong is not None:
                raise Invalid(
                    "A site's Menu lists its pages as page:<key>, post:<id>, tag:<tag> or "
                    "index:<post type>, not {item}",
                    item=wrong,
                )
            changes["menu"] = menu
        if "post_types" in changes:
            tables = {k: changes.get(k, data.get(k)) for k in ("posts", "submissions")}
            changes["post_types"] = self._post_types_of({**data, **tables}, changes["post_types"])
        if "tag_templates" in changes:
            changes["tag_templates"] = self._tag_templates_of(data, changes["tag_templates"])
        if "type_names" in changes:
            changes["type_names"] = self._type_names_of(data, changes)
        if "index_address" in changes:
            changes["index_address"] = self._index_address_of(changes["index_address"])
        for k in ("template", "tag_template", "page_template", "index_template"):
            if k in changes:
                template = str(changes[k] or "").strip()
                # One kept as it was needn't be chosen again: a site's Document Template from
                # before b82b stays until another is chosen; one deleted since is none.
                kept = bool(template) and layouts.key_of(template) == data.get(k)
                if kept and self.layouts.get(template) is None:
                    template = ""
                changes[k] = (
                    self._post_template(template, chosen=not kept).key if template else None
                )
        try:
            made = sites.Site.model_validate({**data, **changes})
        except ValidationError as e:
            raise Invalid(_first_error(e)) from e
        self._indexes_apart(made)
        # Its addresses too, which a language's prefix can't hold.
        fits = {"language", "languages", "post_address", "index_address", "post_types"}
        made = self._languages_fit(data, made) if fits & set(changes) else made
        return self._type_names_fit(data, made, changes)

    def _site_saved(
        self, s: sites.Site, message: str, cause: Cause | None, action: str, later: bool = False
    ) -> None:
        """The site saved and the change logged and announced; `later`, a page drawn again in a
        pass, saved and announced with the rest of the pass's (`_saved_later`), as by what asked
        for the first."""
        self.sites.put(s, later=later)
        if later:
            self.__dict__.setdefault("_later_by", {}).setdefault(s.id, cause)
        self._done(message, cause, site={"key": s.key, "name": s.name})
        if not later:
            self._changed("sites", key=s.key, action=action, by=describe(cause or user()))

    async def create_site(
        self, data: dict[str, Any] | None = None, cause: Cause | None = None
    ) -> dict[str, Any]:
        """A new site, publishing nothing yet: its name, address (where the public reaches it,
        https://…), theme (a theme's key, for pages with none of their own), side, posts (the
        table its posts are records of: `posts`, or `posts_2` and on when another site has it),
        template (the Web Template posts are drawn in), tag_template (its tag pages'),
        page_template (its Pages', unless one names its own), submissions (the table what
        visitors send through its forms goes into, named as posts), menu (the pages its Pages
        list holds, in order, each `page:<layout key>`; none, every top Page by Order then
        title), Posts' index_template and index_address, post_types (its streams of posts beside
        Posts), tag_templates (tags' own templates), language (a BCP 47 tag, `en-CA`; empty,
        JIG's), languages (its others) and type_names (its post types' names in those
        languages); and `starter`, "simple" for the Simple Site's templates
        appended from Essentials and set as its Page, Post and Index Templates, with its sample
        Pages and post, drafts, named in what's returned (`samples`). Made on the event loop, as
        each change to a site is, so none is made between its reading the others' names and
        tables and saving it."""
        data = dict(data or {})
        sid = str(data.pop("id", "") or "") or uuid.uuid4().hex
        starter = str(data.pop("starter", "") or "").strip().lower()
        if starter and starter not in STARTERS:
            raise Invalid("there's no starter {name}: Simple is", name=repr(starter))
        if self.sites.get(sid) is not None:
            raise Invalid("there's a site {id} already", id=repr(sid))
        parts: dict[str, str] = {}
        if starter:
            # Checked before anything's appended, so a site refused leaves nothing behind.
            tried = {**data, "name": data.get("name") or "Site"}
            for k in ("posts", "submissions"):
                tried[k] = str(tried.get(k) or "").strip() or k
            self._site_fields({"id": sid}, tried)
            parts = await self._site_starter(starter, data, cause)
        data["name"] = self._site_named(data.get("name") or "Site")
        for k in ("posts", "submissions"):
            if not str(data.get(k) or "").strip():
                data[k] = sites.free_table(k, {getattr(s, k) for s in self.sites.list()})
        s = self._site_fields({"id": sid}, data)
        self._site_saved(s, f"Made the site “{s.name}”", cause, "created")
        self._join_made(cause, keys=[s.key])
        if not starter:
            return self.site_info(s)
        self._starter_named(s.name, parts, cause)
        made = await self._starter_samples(s.id, parts, cause)
        return {**self.site_info(self._site(s.id)), "samples": made}

    async def update_site(
        self, ref: str, changes: dict[str, Any], cause: Cause | None = None
    ) -> dict[str, Any]:
        """Change a site's name, address, theme, side, posts table, posts' template, tag pages'
        template, Pages' template (`page_template`), submissions table, Menu, description, icon
        or share picture (`image`, an image resource or a file), Posts' index page
        (`index_template`, `index_address`), its other post types (`post_types`, all at once)
        or its tags' own templates (`tag_templates`, all at once), whether its pages end with
        a link to JIG's source (`source_link`), or its `language`, a BCP 47 tag (`en-CA`; empty,
        JIG's), which its pages' `<html lang>` and its feeds say, and its other `languages`
        (docs/library/sites/languages.md#a-sites-languages), its types' `type_names` by language:
        what's published next is drawn with them, what's there stays as it was published, but for
        the tag and index pages, the feeds, the search index, the sitemap, the missing page and
        what every page's head and foot say of
        the site, its language too, which follow. Under the site's lock, so a page written
        meanwhile isn't lost."""
        s = self._site(ref)
        async with self._site_lock(s.id):
            s = self._site(s.id)
            changes = dict(changes or {})
            if "name" in changes and changes["name"] != s.name:
                changes["name"] = self._site_named(changes["name"], but=s.id)
            new = self._site_fields(s.model_dump(mode="json"), changes)
            if new == s:
                return self.site_info(s)
            self._site_saved(new, f"Changed the site “{new.name}”", cause, "updated")
        spread = ("tag_template", "menu", "post_types", "tag_templates", "index_template")
        spread = (*spread, "index_address", "type_names", *SAID)
        if any(getattr(new, k) != getattr(s, k) for k in spread):
            self._spread_soon(new.id)
        return self.site_info(new)

    async def delete_site(self, ref: str, cause: Cause | None = None) -> str:
        """Delete a site, everything it published and what visitors sent that's not yet taken."""
        s = self._site(ref)
        async with self._site_lock(s.id):
            for folder in (self.sites.files(s.id), self.paths.forms / s.id):
                if folder.exists():
                    await asyncio.to_thread(files.remove, folder)
            self.sites.delete(s.id)
        self._done(f"Deleted the site “{s.name}”", cause, site={"key": s.key, "name": s.name})
        self._changed("sites", key=s.key, action="deleted", by=describe(cause or user()))
        self._forget(s.key, cause=cause)
        return s.key
