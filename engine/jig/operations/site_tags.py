"""A site's tags (docs/library/sites/posts.md#tags): what its posts' records name, each with a tag
page while it has a Tag Template. Rename Tag renames one in every post of the site that has it, its
own templates and the site's Menu with it, and publishes again the posts that were published as
they are, so their tag pages follow; Delete Tag takes one off them all, and its page down."""

from __future__ import annotations

from typing import Any

from .. import sites
from ..sites import links, posts
from .base import Cause, Invalid, NotFound, OperationsBase
from .posts import MAX_POSTS

# How long a tag can be.
TAG_MOST = 100


def _name_of(t: Any) -> str:
    return str(t.get("text") or t.get("name") or "" if isinstance(t, dict) else t or "")


def tag_checked(tag: Any) -> str:
    """A tag's name with its spaces tidied, refused when it has a comma, which tags are
    separated by: it would be taken for two."""
    name = " ".join(str(tag or "").split())
    if "," in name:
        raise Invalid(
            "A tag's name can't have a comma, as tags are separated by commas: {tag}", tag=name
        )
    return name


def _renamed(raw: Any, mine: str, to: str) -> list[Any] | str:
    """A record's tags with each that's `mine` (by `posts.tag_key`) made `to`, kept as they
    were kept: a list, or text separated by commas."""
    if isinstance(raw, list):
        out: list[Any] = []
        for t in raw:
            got = to if posts.tag_key(_name_of(t)) == mine else t
            if got not in out:
                out.append(got)
        return out
    names = [to if posts.tag_key(t) == mine else t for t in posts.tags_of({"tags": raw})]
    return ", ".join(dict.fromkeys(names))


def _without(raw: Any, mine: str) -> list[Any] | str:
    """A record's tags without each that's `mine`, kept as they were kept: a list, or text
    separated by commas."""
    if isinstance(raw, list):
        return [t for t in raw if posts.tag_key(_name_of(t)) != mine]
    return ", ".join(t for t in posts.tags_of({"tags": raw}) if posts.tag_key(t) != mine)


class SiteTagOps(OperationsBase):
    async def _tagged(self, s: sites.Site) -> list[dict[str, Any]]:
        """Every post of the site's, of each post type, that names a tag."""
        found: list[dict[str, Any]] = []
        for t in s.types():
            if not t.table:
                continue
            with self._db():
                got, _ = await self.database.list(t.table, limit=MAX_POSTS)
            found += [r for r in map(self._record, got) if posts.tags_of(r)]
        return found

    def _unable(self, s: sites.Site, rs: list[dict[str, Any]], what: str) -> None:
        """Refused when a post of `rs` couldn't be published again, as `what` changes it: it has
        no Web Template to be drawn in (`publish_post` says so after the fact, with the records
        changed already)."""
        for r in rs:
            kind = s.type_for(r["id"]) or s.types()[0]
            key = posts.post_template(s, kind, r)
            if not key or self.layouts.get(key) is None:
                raise Invalid(
                    "{what} would publish “{title}” again, but “{site}” has no template to draw "
                    "its posts in: choose its Post Template in the Sites editor's Settings",
                    what=what,
                    title=r.get("title") or r["id"],
                    site=s.name,
                )

    async def rename_tag(
        self, site: str, tag: str, to: str, cause: Cause | None = None
    ) -> dict[str, Any]:
        """A tag renamed in every post of the site that has it (tags are one when `posts.tag_key`
        says: `Cats` and `cats`), in its own templates and in the site's Menu. Each post that was
        published as it is is published again in the background, so its tag pages follow; one
        changed since keeps its changes to publish. Refused when the site has the new name
        already as another tag, or a post couldn't be published again. Gives the tag, what it
        was, the posts it renamed it in, those published again, and the tags of those whose
        spelling of it wasn't `tag`'s, for undoing it."""
        s = self._site(site)
        old, new = tag_checked(tag), tag_checked(to)
        if not old or not new:
            raise Invalid("Rename Tag needs the tag and its new name")
        if len(new) > TAG_MOST:
            raise Invalid("A tag is at most {n} characters", n=TAG_MOST)
        mine, theirs = posts.tag_key(old), posts.tag_key(new)
        tagged = await self._tagged(s)
        having = [r for r in tagged if any(posts.tag_key(t) == mine for t in posts.tags_of(r))]
        own = posts.tag_own(s, old)
        if not having and own is None:
            raise NotFound("“{site}” has no tag {tag}", site=s.name, tag=old)
        if theirs != mine and (
            posts.tag_own(s, new) is not None
            or any(posts.tag_key(t) == theirs for r in tagged for t in posts.tags_of(r))
        ):
            raise Invalid("“{site}” has a tag {tag} already", site=s.name, tag=new)
        if new == old:
            return {"tag": new, "was": old, "posts": [], "published": [], "spelled": []}
        again: list[dict[str, Any]] = []
        for r in having:
            page = s.post_page(r["id"])
            if (
                page is not None
                and page.hash == posts.post_hash(r)
                and (posts.status(r) == posts.PUBLISHED)
            ):
                again.append({**r, "tags": _renamed(r.get("tags"), mine, new)})
        # Its own templates follow, so a post is checked as it will be drawn.
        templates = [
            t.model_copy(update={"tag": new}) if posts.tag_key(t.tag) == mine else t
            for t in s.tag_templates
        ]
        self._unable(s.model_copy(update={"tag_templates": templates}), again, "Renaming the tag")
        spelled: list[dict[str, Any]] = []
        for r in having:
            if any(posts.tag_key(t) == mine and t != old for t in posts.tags_of(r)):
                spelled.append({"id": r["id"], "tags": r.get("tags")})
            await self._post_changed(r["id"], {"tags": _renamed(r.get("tags"), mine, new)}, cause)
        ids = [r["id"] for r in again]
        try:
            async with self._site_lock(s.id):
                s = self._site(s.id)
                templates = [
                    t.model_copy(update={"tag": new}) if posts.tag_key(t.tag) == mine else t
                    for t in s.tag_templates
                ]
                menu = [
                    f"tag:{new}" if m.startswith("tag:") and posts.tag_key(m[4:]) == mine else m
                    for m in s.menu
                ]
                if templates != s.tag_templates or menu != s.menu:
                    s.tag_templates, s.menu = templates, links.menu_targets(menu)
                    said = f"Renamed the tag “{old}” to “{new}” in “{s.name}”"
                    self._site_saved(s, said, cause, "updated")
        finally:
            self._posts_again(s.id, ids, cause)
        n = len(having)
        self._done(
            f"Renamed the tag “{old}” to “{new}” in {n} post{'s' if n != 1 else ''} of “{s.name}”",
            cause,
            site={"key": s.key, "name": s.name},
        )
        return {
            "tag": new,
            "was": old,
            "posts": [r["id"] for r in having],
            "published": ids,
            "spelled": spelled,
        }

    async def delete_tag(self, site: str, tag: str, cause: Cause | None = None) -> dict[str, Any]:
        """A tag taken off every post of the site that has it, of every post type (tags are one
        when `posts.tag_key` says), each record's tags kept as they were kept; its own templates
        and the site's Menu entries for its page removed. Each post that was published as it is
        is published again in the background; one changed since keeps its changes to publish,
        and its published page as it is, as Rename Tag leaves it, with the tag on it until it's
        published. Its tag page goes once no published post has it. Refused when a post couldn't
        be published again. Gives the tag, the posts it was on with their tags as they were, the
        posts published again, and the tags' templates and Menu as they were when they changed,
        for undoing it."""
        s = self._site(site)
        old = tag_checked(tag)
        if not old:
            raise Invalid("Delete Tag needs the tag")
        mine = posts.tag_key(old)
        having = [
            r
            for r in await self._tagged(s)
            if any(posts.tag_key(t) == mine for t in posts.tags_of(r))
        ]
        menu_has = any(m.startswith("tag:") and posts.tag_key(m[4:]) == mine for m in s.menu)
        if not having and posts.tag_own(s, old) is None and not menu_has:
            raise NotFound("“{site}” has no tag {tag}", site=s.name, tag=old)
        again: list[dict[str, Any]] = []
        for r in having:
            page = s.post_page(r["id"])
            if (
                page is not None
                and page.hash == posts.post_hash(r)
                and (posts.status(r) == posts.PUBLISHED)
            ):
                again.append({**r, "tags": _without(r.get("tags"), mine)})
        left = [t for t in s.tag_templates if posts.tag_key(t.tag) != mine]
        self._unable(s.model_copy(update={"tag_templates": left}), again, "Deleting the tag")
        was = [{"id": r["id"], "tags": r.get("tags")} for r in having]
        for r in having:
            await self._post_changed(r["id"], {"tags": _without(r.get("tags"), mine)}, cause)
        ids = [r["id"] for r in again]
        undo: dict[str, Any] = {}
        try:
            async with self._site_lock(s.id):
                s = self._site(s.id)
                templates = [t for t in s.tag_templates if posts.tag_key(t.tag) != mine]
                menu = [
                    m for m in s.menu if not (m.startswith("tag:") and posts.tag_key(m[4:]) == mine)
                ]
                if templates != s.tag_templates:
                    undo["tag_templates"] = [t.model_dump(mode="json") for t in s.tag_templates]
                if menu != s.menu:
                    undo["menu"] = list(s.menu)
                if undo:
                    s.tag_templates, s.menu = templates, menu
                    said = f"Deleted the tag “{old}” in “{s.name}”"
                    self._site_saved(s, said, cause, "updated")
        finally:
            self._posts_again(s.id, ids, cause)
        n = len(having)
        self._done(
            f"Deleted the tag “{old}” from {n} post{'s' if n != 1 else ''} of “{s.name}”",
            cause,
            site={"key": s.key, "name": s.name},
        )
        return {"tag": old, "posts": was, "published": ids, **undo}
