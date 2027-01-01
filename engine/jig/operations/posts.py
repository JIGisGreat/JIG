"""A site's posts (docs/library/sites/posts.md): records in the table the site names, written
with the record operations, each drawn in a Web Template when it's published, and moved and
unpublished as pages are; scheduled ones are `post_watching.py`'s."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from .. import database, layouts, sites
from ..sites import post_types, posts, spans, translations
from ..sites.language import prefix
from .base import Cause, Invalid, NotFound, OperationsBase, describe, user
from .layout_filling import _item_values
from .post_keys import post_keys
from .sites import _address

# The posts a listing gives at most, the database's own limit.
MAX_POSTS = 1000


def _iso(at: datetime) -> str:
    return at.astimezone(UTC).isoformat().replace("+00:00", "Z")


class PostOps(OperationsBase):
    def _post_template(self, ref: str, chosen: bool = False) -> layouts.Layout:
        """The Web Template a post, a tag page or a Page is drawn in. A sized Page Template a
        site was given before templates were told apart (b82b), a Document Template now, is
        still drawn in, but isn't `chosen` again."""
        w = self._layout(ref)
        if w.type == "web_template" or (w.type == "page_template" and not chosen):
            return w
        raise Invalid(
            "A site's pages, posts and tag pages are drawn in a Web Template: “{name}” is a {type}",
            name=w.name,
            type=layouts.TYPE_NAMES[w.type],
        )

    async def _post(self, s: sites.Site, ref: Any) -> dict[str, Any]:
        """A post of the site's, of any of its post types, its record as JSON."""
        if not any(t.table for t in s.types()):
            raise Invalid("“{site}” has no posts table: Update Site names one", site=s.name)
        try:
            rid = database.parse_id(str(ref or "").strip())
        except (database.DatabaseError, ValueError) as e:
            raise Invalid("{post} isn't a record's id", post=repr(ref)) from e
        if s.type_for(database.format_id(rid)) is None:
            raise Invalid(
                "{post} isn't a post of “{site}”: its posts are in “{table}”",
                post=database.format_id(rid),
                site=s.name,
                table="”, “".join(t.table for t in s.types() if t.table),
            )
        with self._db():
            r = await self.database.get(rid)
        if r is None:
            raise NotFound("no post {post}", post=database.format_id(rid))
        return self._record(r)

    async def _post_changed(
        self, rid: str, changes: dict[str, Any], cause: Cause | None
    ) -> dict[str, Any]:
        """A post's record changed by what's done to it, announced as a record's change; the
        operation logs what it did."""
        with self._db():
            r = self._record(await self.database.update(rid, changes))
        table = r["id"].split(":", 1)[0]
        self._changed(
            "database",
            database=database.USER,
            table=table,
            id=r["id"],
            action="updated",
            by=describe(cause or user()),
        )
        return r

    async def _post_follows(
        self, sid: str, rid: str, changes: dict[str, Any], cause: Cause | None
    ) -> None:
        """A post's record kept in step with its page, moved or unpublished as a page; what it
        held when published is what it holds now, so it isn't marked changed for it."""
        try:
            r = await self._post_changed(rid, changes, cause)
        except Exception as e:  # the database gone a moment: the page has changed all the same
            self.log.warning(f"Couldn't change the post {rid} with its page: {e}", source="jig")
            return
        async with self._site_lock(sid):
            s = self.sites.get(sid)
            p = s.post_page(rid) if s else None
            if s is not None and p is not None:
                s.replace(p, hash=posts.post_hash(r))
                self.sites.put(s)

    def _template_key(self, r: dict[str, Any], s: sites.Site) -> str:
        """The key of the Web Template a post is drawn in now: its own, its tag's, its post
        type's or the site's (`posts.post_template`)."""
        t = s.type_for(r["id"]) or s.types()[0]
        key = posts.post_template(s, t, r)
        w = self.layouts.get(key) if key else None
        return w.key if w is not None else key

    def _post_info(
        self,
        s: sites.Site,
        r: dict[str, Any],
        looks: dict[str, Any] | None = None,
        body: bool = False,
        fields: bool = True,
    ) -> dict[str, Any]:
        """A post as List Posts gives it: its record's id, title, status, date and address,
        and where it's published, when, and whether it's changed since; whether it's
        unlisted, the Web Template it's drawn in, whether its page is `behind` it, and its tags;
        and its record's other fields by their names, one of the same name as these left out,
        and its Body unless `body` asks for it; without `fields`, none of its record's others."""
        page = s.post_page(r["id"])
        base = self._site_url(s)
        template = self._template_key(r, s)
        looks = {} if looks is None else looks
        behind = page is not None and self._behind(s, page, looks, template)
        info = {
            "id": r["id"],
            "title": r.get("title") or "",
            "status": posts.status(r),
            "date": r.get("date") or "",
            "address": page.address if page else str(r.get("address") or ""),
            "url": base + page.address if page and base else "",
            "published": page.published if page else "",
            "changed": bool(page) and page.hash != posts.post_hash(r),
            "unlisted": bool(r.get("unlisted")),
            "template": template,
            "behind": behind,
            "type": (s.type_for(r["id"]) or s.types()[0]).id,
            "tags": posts.tags_of(r),
            "language": translations.language_in(s, f"post:{r['id']}") or s.language,
        }
        if not fields:
            return info | ({"body": r["body"]} if body and "body" in r else {})
        # The editor's own names for a post (`PostInfo`), Move Post's `redirects_left` too.
        mine = {spans.plain(k) for k in (*info, "redirects_left", *([] if body else ["body"]))}
        other = {k: v for k, v in r.items() if not k.startswith("$") and spans.plain(k) not in mine}
        return info | other

    async def list_posts(
        self,
        site: str,
        start: int = 0,
        post_type: str = "",
        body: bool = False,
        fields: bool = True,
    ) -> dict[str, Any]:
        """A site's posts of one post type (Posts, given none), the latest first: each one's id,
        title, status (draft, scheduled or published), date and address, where it's published
        and whether it's changed since, and its record's other fields (its Body only with
        `body`, the rest only with `fields`); and how many there are."""
        s = self._site(site)
        t = self._post_type(s, post_type)
        if not t.table:
            return {"posts": [], "total": 0}
        with self._db():
            found, total = await self.database.list(
                t.table, order="date", desc=True, limit=MAX_POSTS, start=start
            )
        looks: dict[str, Any] = {}
        listed = [self._post_info(s, self._record(r), looks, body, fields) for r in found]
        return {"posts": listed, "total": total}

    def _post_type(self, s: sites.Site, ref: Any) -> post_types.PostType:
        """A post type of the site's, by id or name; Posts for none."""
        want = str(ref or "").strip()
        got = s.post_type(want) or next(
            (t for t in s.types() if t.name.casefold() == want.casefold()), None
        )
        if got is None:
            raise NotFound(
                "“{site}” has no post type {type}: its post types are {list}",
                site=s.name,
                type=repr(want),
                list=", ".join(t.id for t in s.types()),
            )
        return got

    async def publish_post(
        self, site: str, post: str, cause: Cause | None = None
    ) -> dict[str, Any]:
        """A post drawn in its Web Template (its own `template`, or the site's), the
        template's parameters given its fields by name (title, body, date, tags, address and
        any other), and published at its address, or with none the site's posts' address filled in
        (`/<year>/<its title>/` at first), clear of its pages and redirects. Again at another
        address, it's moved there, a redirect left. Its record is marked published, with its
        address, and today's date if it has none."""
        s = self._site(site)
        r = await self._post(s, post)
        rid = r["id"]
        kind = s.type_for(rid) or s.types()[0]
        key = posts.post_template(s, kind, r)
        if not key and kind.id != post_types.POSTS:
            raise Invalid(
                "“{type}” of “{site}” has no template for its posts: choose its Post Template in "
                "the Sites editor's Settings (Update Site's post_types)",
                type=kind.name,
                site=s.name,
            )
        if not key:
            raise Invalid(
                "“{site}” has no template for its posts: choose its Post Template in the Sites "
                "editor's Settings (Update Site's Template)",
                site=s.name,
            )
        if self.layouts.get(key) is None:
            raise Invalid(
                "The template “{site}”'s {type} are drawn in is gone: choose another in the Sites "
                "editor's Settings",
                site=s.name,
                type=kind.name,
            )
        t = self._post_template(key)
        now = datetime.now(UTC)
        current = s.post_page(rid)
        given = str(r.get("address") or "").strip()
        if given:
            at = self._placed_in(s, f"post:{rid}", s.known(_address(given)))
        elif current is not None:
            at = current.address
        else:
            taken = {p.address for p in s.pages} | set(s.redirects) | {d.address for d in s.drafts}
            # A language's home is its own: a post titled `fr` isn't at `/fr/`.
            taken |= {prefix(tag) for tag in s.languages}
            pattern = kind.address or s.post_address
            # Under its language's prefix (docs/library/sites/languages.md#addresses).
            pattern = translations.placed(s, translations.language_in(s, f"post:{rid}"), pattern)[0]
            at = posts.made_address(r, now, taken, pattern)
            at = self._placed_in(s, f"post:{rid}", at)
        other = s.page(at)
        if other is not None and other.post != rid:
            raise Invalid(
                "There's a page at {address} in “{site}” already", address=at, site=s.name
            )
        fields = {k: v for k, v in r.items() if not k.startswith("$")}
        fields |= {"address": at, "date": r.get("date") or _iso(now)}
        title = str(r.get("title") or "").strip() or t.name
        summary = str(r.get("summary") or "")
        spanned = spans.wanted(t.parameters, s=s)
        taken = [p for p in t.parameters if p.id not in spanned]
        listed, pictures = await self._listed_of(s, fields, taken)
        entry = spans.Entry(
            rid,
            title,
            at,
            posts.when(fields["date"]) or now,
            summary,
            spans.tag_list(r.get("tags")),
            unlisted=bool(r.get("unlisted")),
            type=kind.id,
            fields=listed,
        )
        # Its Date is its day, as the lists give it (docs/library/sites/posts.md#what-spans-pages).
        data = {**fields, "date": entry.day}
        # What JIG fills by name; the template's own parameters only by the field each has, so
        # one with none yet isn't given another's.
        theirs = {p.id for p in taken}
        own = {k: v for k, v in _item_values(data, t.parameters).items() if k not in theirs}
        own |= {pid: data[k] for pid, k in post_keys(data, taken).items() if k in data}
        # The templates it's drawn in
        # (docs/library/sites/building-a-site.md#templates-in-templates), each given its template's
        # values by name and what spans pages.
        chain = self._around(s, t)
        named, given = self._span_given(
            s, t.parameters, at, set(own), own=entry, chain=chain, within=[t, *chain]
        )
        [copy] = await self._filled(t, {**given, **own}, None, cause, chain=chain)
        # Its Body goes into the template's Content slot, when it has one
        # (docs/library/sites/building-a-site.md#slots); a component bound to Body shows it as
        # before.
        slots = {"Content": str(r.get("body") or "")} if t.has_slot() else {}
        copy["slots"] = slots
        mine = "" if kind.id == post_types.POSTS else kind.id
        me = sites.Published(address=at, layout=t.key, title=title, post=rid, post_type=mine)
        shot = await self._drawn(s, t, copy, chain, own=me)
        changes: dict[str, Any] = {"status": posts.PUBLISHED, "address": at}
        if not r.get("date"):
            changes["date"] = {"$datetime": _iso(now)}
        before = {k: r.get(k) for k in changes}
        updated = await self._post_changed(rid, changes, cause)
        # Its own share picture, over the site's
        # (docs/library/sites/publishing-basics.md#what-a-pages-head-says).
        image, picture = await self._post_picture(str(r.get("image") or ""))
        published, more = await self._listed_of(s, updated, taken)
        pictures += [*more, *([picture] if picture is not None else [])]
        record = sites.Published(
            address=at,
            layout=t.key,
            title=title,
            values=copy["values"],
            still=shot.still,
            post=rid,
            hash=posts.post_hash(updated),
            description=summary,
            date=_iso(entry.date or now),
            tags=entry.tags,
            spans=named,
            spanned=spans.given_hash(given) if named else "",
            unlisted=entry.unlisted,
            slots=slots,
            image=image,
            post_type=mine,
            fields=published,
        )
        message = f"Published the post “{title}” at {at} in “{s.name}”"
        moved_from = current.address if current is not None and current.address != at else ""
        try:
            s, target = await self._written(
                s.id, record, shot, summary, message, cause, moved_from, pictures=pictures
            )
        except BaseException:
            await self._post_changed(rid, before, cause)
            raise
        self._spread_soon(s.id)
        return {**self._post_info(s, updated), **self._page_done(s, record, target)}

    async def schedule_post(
        self, site: str, post: str, at: Any, cause: Cause | None = None
    ) -> dict[str, Any]:
        """A draft post published at `at`, a date and time (2026-12-01T09:00:00Z): its status
        scheduled and its date `at`, published by JIG when it comes, or at once if it's come.
        A published one is unpublished first."""
        s = self._site(site)
        r = await self._post(s, post)
        due = posts.when(at)
        if due is None:
            raise Invalid("{at} isn't a date and time", at=repr(at))
        if posts.status(r) == posts.PUBLISHED and s.post_page(r["id"]) is not None:
            raise Invalid(
                "“{title}” is published: Unpublish Post first", title=r.get("title") or r["id"]
            )
        r = await self._post_changed(
            r["id"], {"status": posts.SCHEDULED, "date": {"$datetime": _iso(due)}}, cause
        )
        title = r.get("title") or r["id"]
        self._done(
            f"Scheduled the post “{title}” in “{s.name}” for {_iso(due)}",
            cause,
            site={"key": s.key, "name": s.name},
        )
        if due <= datetime.now(UTC):
            return await self.publish_post(s.key, r["id"], cause)
        return self._post_info(s, r)

    async def unpublish_post(
        self, site: str, post: str, cause: Cause | None = None
    ) -> dict[str, Any]:
        """A post's page removed, or a scheduled one not published after all: a draft again."""
        s = self._site(site)
        r = await self._post(s, post)
        page = s.post_page(r["id"])
        if page is not None:
            await self.unpublish_page(s.key, page.address, cause)
            r = await self._post(s, r["id"])
        elif posts.status(r) != posts.DRAFT:
            r = await self._post_changed(r["id"], {"status": posts.DRAFT}, cause)
            self._done(
                f"Made the post “{r.get('title') or r['id']}” a draft in “{s.name}”",
                cause,
                site={"key": s.key, "name": s.name},
            )
        return self._post_info(self._site(s.id), r)

    async def move_post(
        self, site: str, post: str, to: str, cause: Cause | None = None
    ) -> dict[str, Any]:
        """A post given another address: a published one's page moved there, a redirect left
        at the old one; not onto another page."""
        s = self._site(site)
        r = await self._post(s, post)
        at = s.known(_address(to))
        page = s.post_page(r["id"])
        if page is not None:
            left = (await self.move_page(s.key, page.address, at, cause))["redirects_left"]
            r = await self._post(s, r["id"])
            return {**self._post_info(self._site(s.id), r), "redirects_left": left}
        else:
            at = self._placed_in(s, f"post:{r['id']}", at)
            if s.page(at) is not None:
                raise Invalid(
                    "There's a page at {address} in “{site}” already", address=at, site=s.name
                )
            r = await self._post_changed(r["id"], {"address": at}, cause)
            self._done(
                f"Gave the post “{r.get('title') or r['id']}” the address {at} in “{s.name}”",
                cause,
                site={"key": s.key, "name": s.name},
            )
        return self._post_info(self._site(s.id), r)
