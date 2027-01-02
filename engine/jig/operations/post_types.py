"""A site's post types and its tags' own templates (docs/library/sites/posts.md#post-types), as
Update Site and Create Site set them, checked here: each post type's id, table, templates and
addresses, and each tag's templates. `sites.py`'s `_site_fields` asks."""

from __future__ import annotations

import re
from typing import Any

from .. import database, layouts, sites
from ..messages import Wrong, msg
from ..sites import post_types, posts
from ..sites.store import INDEX_ADDRESS
from .base import Invalid, OperationsBase
from .site_tags import tag_checked


def _wrong(e: Wrong) -> Invalid:
    return Invalid(e.key, **e.values)


def _address(text: Any) -> str:
    try:
        return sites.address_of(text)
    except Wrong as e:
        raise _wrong(e) from e


def _pattern(text: Any) -> str:
    try:
        return posts.address_pattern(text)
    except Wrong as e:
        raise _wrong(e) from e


# What a site's list that isn't one is told, by the list: a sentence each, as translated.
NOT_A_LIST = {
    "post types": msg("A site's post types are a list of objects"),
    "tag templates": msg("A site's tag templates are a list of objects"),
}


def _items(value: Any, what: str) -> list[dict[str, Any]]:
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(v, dict) for v in value):
        raise Invalid(NOT_A_LIST[what])
    return value


class PostTypeOps(OperationsBase):
    def _chosen_template(self, value: Any, was: str | None) -> str | None:
        """A Web Template chosen for a post type or a tag, by key; one kept as it was needn't be
        chosen again, as a site's own templates (`_site_fields`)."""
        ref = str(value or "").strip()
        if not ref:
            return None
        kept = layouts.key_of(ref) == was
        if kept and self.layouts.get(ref) is None:
            return None  # one deleted since it was chosen: none now
        return self._post_template(ref, chosen=not kept).key

    def _post_types_of(self, data: dict[str, Any], value: Any) -> list[dict[str, Any]]:
        """A site's post types as Update Site sets them, all of them at once, Posts aside: each
        its `name`, and its `id` (its name made an address's part, at first), `table` (its id,
        or `<id>_2` and on when another has it), `template`, `address` (`/<id>/{slug}/` at
        first), `index_template` and `index_address` (`/<id>/`). One whose posts are published
        can't be taken away, nor its id changed: they're unpublished first."""
        was = {t["id"]: t for t in data.get("post_types") or []}
        taken_tables = {
            t.table
            for other in self.sites.list()
            if other.id != data.get("id")
            for t in other.types()
        } | {str(data.get("posts") or ""), str(data.get("submissions") or "")}
        ids: set[str] = {post_types.POSTS}
        reserved = {post_types.POSTS, post_types.ALL}
        out: list[dict[str, Any]] = []
        for item in _items(value, "post types"):
            name = " ".join(str(item.get("name") or "").split())
            if not name:
                raise Invalid("A post type needs a name: Projects, say")
            tid = str(item.get("id") or "").strip() or posts.slug(name)[:40].strip("-")
            if not re.fullmatch(post_types.TYPE_ID, tid):
                raise Invalid(
                    "A post type's id is lowercase letters, digits and -, not {id}", id=tid
                )
            if tid in reserved or tid in ids:
                raise Invalid("There's a post type {id} already", id=tid)
            ids.add(tid)
            before = was.get(tid, {})
            table = str(item.get("table") or "").strip()
            try:
                table = database.table_name(table) if table else ""
            except database.DatabaseError as e:
                raise Invalid(str(e)) from e
            if not table:
                table = before.get("table") or sites.free_table(tid.replace("-", "_"), taken_tables)
            if table in taken_tables:
                raise Invalid("The table {table} is another post type's", table=table)
            taken_tables.add(table)
            out.append(
                {
                    "id": tid,
                    "name": name,
                    "table": table,
                    "template": self._chosen_template(item.get("template"), before.get("template")),
                    "address": _pattern(item.get("address") or f"/{tid}/{{slug}}/"),
                    "index_template": self._chosen_template(
                        item.get("index_template"), before.get("index_template")
                    ),
                    "index_address": _address(item.get("index_address") or f"/{tid}/"),
                }
            )
        gone = set(was) - ids
        published = {
            p.get("post_type")
            for p in data.get("pages") or []
            if p.get("post") and p.get("post_type") in gone
        }
        if published:
            name = was[sorted(published)[0]].get("name", "")
            raise Invalid(
                "“{type}” has posts published: unpublish them before taking it away", type=name
            )
        return out

    def _tag_templates_of(self, data: dict[str, Any], value: Any) -> list[dict[str, Any]]:
        """A site's tags' own templates as Update Site sets them, all at once: each a `tag`, and
        the Web Template its page is drawn in (`template`), its posts' (`post_template`), or
        both; one with neither is left out."""
        was = {posts.tag_key(t["tag"]): t for t in data.get("tag_templates") or []}
        seen: set[str] = set()
        out: list[dict[str, Any]] = []
        for item in _items(value, "tag templates"):
            tag = tag_checked(item.get("tag"))
            if not tag:
                raise Invalid("A tag template needs its tag")
            key = posts.tag_key(tag)
            if key in seen:
                raise Invalid("The tag {tag} has its templates already", tag=tag)
            seen.add(key)
            before = was.get(key, {})
            template = self._chosen_template(item.get("template"), before.get("template"))
            post = self._chosen_template(item.get("post_template"), before.get("post_template"))
            if template or post:
                out.append({"tag": tag, "template": template, "post_template": post})
        return out

    def _type_names_of(self, data: dict[str, Any], changes: dict[str, Any]) -> dict[str, Any]:
        """Post types' names in each language, as Update Site sets them, all at once: by type id,
        each a name by the tag of one of the site's languages; an empty name is left out. Only
        Posts has one in the main Language: another type's is its Name."""
        value = changes["type_names"]
        if value is None:
            return {}
        if not isinstance(value, dict) or not all(isinstance(v, dict) for v in value.values()):
            raise Invalid("A site's type names are an object of objects")
        kinds = changes.get("post_types", data.get("post_types")) or []
        types = {post_types.POSTS, *(t["id"] for t in kinds)}
        main = changes.get("language", data.get("language")) or ""
        languages = {main, *(changes.get("languages", data.get("languages")) or [])} - {""}
        out: dict[str, dict[str, str]] = {}
        for tid, names in value.items():
            if tid not in types:
                raise Invalid("There's no post type {id}", id=tid)
            mine = {}
            for tag, name in names.items():
                try:
                    tag = sites.language_of(tag)
                except Wrong as e:
                    raise _wrong(e) from e
                name = " ".join(str(name or "").split())
                if not tag or not name:
                    continue
                if tag not in languages:
                    raise Invalid("{tag} isn't one of the site's languages", tag=tag)
                if tag == main and tid != post_types.POSTS:
                    raise Invalid(
                        "Only Posts is named for the main Language: another post type's name "
                        "there is its Name"
                    )
                mine[tag] = name
            if mine:
                out[tid] = mine
        return out

    def _type_names_fit(
        self, data: dict[str, Any], made: sites.Site, changes: dict[str, Any]
    ) -> sites.Site:
        """A site's type names kept to the types and languages it has, `data` as it was: when
        the main Language changes, the old one's names go with it to the new tag (unless it has
        names of its own, or the old tag stays as another language)."""
        names = {tid: dict(by) for tid, by in made.type_names.items()}
        was, main = str(data.get("language") or ""), made.language
        moved = was and main and was != main and was not in made.languages
        if moved and "type_names" not in changes:
            for by in names.values():
                if old := by.pop(was, None):
                    by.setdefault(main, old)
        ids = {t.id for t in made.types()}
        languages = {main, *made.languages} - {""}
        kept = {
            tid: {
                tag: name
                for tag, name in by.items()
                if tag in languages and (tid == post_types.POSTS or tag != main)
            }
            for tid, by in names.items()
            if tid in ids
        }
        made.type_names = {tid: by for tid, by in kept.items() if by}
        return made

    def _index_address_of(self, value: Any) -> str:
        """Posts' Index Address, `/posts/` for none."""
        return _address(value or INDEX_ADDRESS)

    def _indexes_apart(self, s: sites.Site) -> None:
        """No two post types' index pages at one address."""
        seen: dict[str, str] = {}
        for t in s.types():
            if not t.index_template:
                continue
            if t.index_address in seen:
                raise Invalid(
                    "“{one}” and “{other}” have their index pages at {address}",
                    one=seen[t.index_address],
                    other=t.name,
                    address=t.index_address,
                )
            seen[t.index_address] = t.name
