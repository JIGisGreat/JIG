"""A site's Pages' and posts' translations (docs/library/sites/languages.md#translations): one
made as a copy in another language (New Translation), or a Page's or post's language and original
set (Set Translation), and their entries dropped when what they name is deleted. The site's
languages are `site_language_settings.py`'s."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .. import database, sites
from ..sites import links, translations, tree
from ..sites.language import Translation
from .base import Cause, Invalid
from .site_language_settings import PAGE, SiteLanguageSettingsOps

POST = "post:"


class SiteLanguageOps(SiteLanguageSettingsOps):
    # ── Its pages' and posts' targets ────────────────────────────────────────────

    async def _translatable(self, s: sites.Site, ref: Any) -> tuple[str, str]:
        """A Page of the site's or a post of its, as a target (`page:<key>`, `post:<id>`), from
        either or a Page's key or a post's id; and its name."""
        text = str(ref or "").strip()
        page = text.startswith((PAGE, "layout:")) or self.layouts.get(text) is not None
        if not page:
            r = await self._post(s, text.removeprefix(POST))
            return f"{POST}{r['id']}", str(r.get("title") or r["id"])
        w = self._layout(text.removeprefix(PAGE))
        if w.key not in tree.members(s):
            raise Invalid("“{page}” isn't a Page of “{site}”", page=w.name, site=s.name)
        return f"{PAGE}{w.key}", w.name

    async def _alive(self, s: sites.Site, target: str) -> bool:
        """Whether a Page or post is still the site's: a layout that's there and the site's, or a
        record that's there."""
        if target.startswith(PAGE):
            key = target.removeprefix(PAGE)
            return key in tree.members(s) and self.layouts.get(key) is not None
        with self._db():
            return await self.database.get(database.parse_id(target.removeprefix(POST))) is not None

    async def _called(self, s: sites.Site, target: str) -> str:
        """A Page's or a post's name as a message says it: its layout's, or its title."""
        if target.startswith(PAGE):
            w = self.layouts.get(target.removeprefix(PAGE))
            return w.name if w is not None else target.removeprefix(PAGE)
        r = await self._post(s, target.removeprefix(POST))
        return str(r.get("title") or r["id"])

    def _original_name(self, first: str, source: str, named: str) -> str:
        """The name a translation's is made from: its group's original's, or, for one deleted,
        the copied Page's without the language it was named with."""
        w = self.layouts.get(first.removeprefix(PAGE)) if first.startswith(PAGE) else None
        if w is not None:
            return w.name
        return source.removesuffix(f" ({named})")

    async def _taken_in(self, s: sites.Site, first: str, language: str, but: str) -> str:
        """The group's member in `language` other than `but` that's still there, '' for none."""
        for t in translations.group(s, first):
            if t != but and translations.language_in(s, t) == language and await self._alive(s, t):
                return t
        return ""

    def _free_at(self, s: sites.Site, at: str) -> str:
        """`at`, or with `-2` and on after its last part when a page, redirect or draft has it."""
        taken = {p.address for p in s.pages} | set(s.redirects) | {d.address for d in s.drafts}
        taken = {t.casefold() for t in taken}
        base = at.rstrip("/") if tree.last_part(at) else at + "home"
        got, n = at, 1
        while got.casefold() in taken:
            n += 1
            got = f"{base}-{n}/"
        return got

    # ── New Translation and Set Translation (#translations) ──────────────────────

    async def new_translation(
        self, site: str, of: Any, language: Any, cause: Cause | None = None
    ) -> dict[str, Any]:
        """A translation of a Page or a post of the site (`of`, its key, id or target) in one
        of its languages (a tag; the main one's too): a copy of it, a draft, in its group, the
        original's. A Page's is a new Page named with its language, at the original's address
        under the language's prefix (`/fr/about/`), under its parent's translation there; a
        post's a new record in its table, with the original's address under the prefix. Its
        target, key or id, language, original and address."""
        s = self._site(site)
        target, name = await self._translatable(s, of)
        language = self._language_named(s, language)
        if translations.language_in(s, target) == language:
            said = self._language_said(s, language)
            raise Invalid("“{name}” is in {language} already", name=name, language=said)
        first = translations.original(s, target)
        if other := await self._taken_in(s, first, language, ""):
            raise Invalid(
                "“{name}” has a translation in {language} already: “{other}”",
                name=name,
                language=self._language_said(s, language),
                other=await self._called(s, other),
            )
        if target.startswith(POST):
            return await self._post_translation(s, target, first, language, cause)
        w = self._layout(target.removeprefix(PAGE))
        data = w.model_dump(mode="json", exclude={"id", "key", "asset"})
        copied = translations.language_in(s, target) or s.language
        base_name = self._original_name(first, w.name, copied)
        data["name"] = f"{base_name} ({language or s.language})"
        made = self.create_layout(data, cause)
        mine = f"{PAGE}{made['key']}"
        async with self._site_lock(s.id):
            s = self._site(s.id)
            base = translations.unprefixed(s, tree.address_in(s, w.key) or "/")
            at = self._free_at(s, translations.placed(s, language, base)[0])
            up = tree.parents_of(s).get(w.key, "")
            theirs = translations.version_in(s, f"{PAGE}{up}", language) if up else ""
            s.drafts = [*s.drafts, sites.Draft(layout=made["key"], address=at)]
            if theirs:
                s.parents = {**s.parents, made["key"]: theirs.removeprefix(PAGE)}
            if w.key in s.order:
                s.order = {**s.order, made["key"]: s.order[w.key]}
            s.translations = {**s.translations, mine: Translation(language=language, of=first)}
            message = f"Made “{made['name']}”, a translation of “{w.name}”, a draft of “{s.name}”"
            self._site_saved(s, f"{message} at {at}", cause, "updated")
        return self._translation_done(s, mine, first, language, at, layout=made["key"])

    async def _post_translation(
        self, s: sites.Site, target: str, first: str, language: str, cause: Cause | None
    ) -> dict[str, Any]:
        """A post's translation: a copy of its record, a draft, its address under the language's
        prefix when it has one and it's free."""
        r = await self._post(s, target.removeprefix(POST))
        fields = {k: v for k, v in r.items() if k not in ("id", "status", "date")}
        fields = {k: v for k, v in fields.items() if not k.startswith("$")}
        at = ""
        if given := str(r.get("address") or "").strip():
            at = translations.placed(s, language, translations.unprefixed(s, given))[0]
            at = at if self._free_at(s, at) == at else ""
        fields = {k: v for k, v in fields.items() if k != "address"} | {"status": "draft"}
        fields |= {"address": at} if at else {}
        made = await self.create_record(r["id"].split(":", 1)[0], fields, cause=cause)
        mine = f"{POST}{made['id']}"
        async with self._site_lock(s.id):
            s = self._site(s.id)
            s.translations = {**s.translations, mine: Translation(language=language, of=first)}
            title = r.get("title") or r["id"]
            self._site_saved(s, f"Made a translation of “{title}” in “{s.name}”", cause, "updated")
        return self._translation_done(s, mine, first, language, at, post=made["id"])

    def _translation_done(
        self, s: sites.Site, target: str, first: str, language: str, at: str, **made: str
    ) -> dict[str, Any]:
        return {
            "target": target,
            **made,
            "language": language or s.language,
            "of": first,
            "address": at,
            "site": s.key,
        }

    async def set_translation(
        self, site: str, target: Any, language: Any, of: Any = "", cause: Cause | None = None
    ) -> dict[str, Any]:
        """A Page's or a post's language (a tag of the site's; empty, or the main one's, the main
        language) and the original it's a translation of (`of`; empty, none, a page of its own):
        a draft Page's address moves under its language's prefix. Refused for one published,
        whose language is where it is (unpublish it first), one with translations of its own
        made another's, and a group with one in that language already."""
        s = self._site(site)
        mine, name = await self._translatable(s, target)
        language = self._language_named(s, language)
        first = translations.original(s, (await self._translatable(s, of))[0]) if of else ""
        if first == mine:
            raise Invalid("“{name}” can't be a translation of itself", name=name)
        theirs = [t for t in translations.group(s, mine) if t != mine]
        if first and translations.original(s, mine) == mine and theirs:
            raise Invalid(
                "“{name}” has translations of its own: make one of theirs another's first",
                name=name,
            )
        if first and (other := await self._taken_in(s, first, language, mine)):
            said = self._language_said(s, language)
            if other == first:
                raise Invalid(
                    "The original, “{other}”, is in {language}: a group has one of each language",
                    other=await self._called(s, other),
                    language=said,
                )
            raise Invalid(
                "That original has a translation in {language} already: “{other}”",
                language=said,
                other=await self._called(s, other),
            )
        # An original keeps its group, so it can't take a language the group has.
        keeps = not first and translations.original(s, mine) == mine
        if keeps and (other := await self._taken_in(s, mine, language, mine)):
            raise Invalid(
                "“{name}” has a translation in {language} already: “{other}”",
                name=name,
                language=self._language_said(s, language),
                other=await self._called(s, other),
            )
        now = translations.language_in(s, mine)
        # What it was a translation of, or, for a page of its own made one now, is.
        was_first = translations.original(s, mine)
        was_first = first or mine if was_first == mine else was_first
        page = next((p for p in s.pages if links.target_of(p) == mine), None)
        if page is not None and now != language:
            raise Invalid(
                "“{name}” is published at {address}: unpublish it first, as its language is where "
                "it's published",
                name=name,
                address=page.address,
            )
        key = mine.removeprefix(PAGE)
        if now != language and mine.startswith(PAGE) and tree.descendants(key, tree.parents_of(s)):
            raise Invalid(
                "“{name}” has subpages: give them a parent in {language} first, or take them from "
                "under it",
                name=name,
                language=self._language_said(s, language),
            )
        async with self._site_lock(s.id):
            s = self._site(s.id)
            before = translations.group(s, mine)
            kept = {k: v for k, v in s.translations.items() if k != mine}
            if language or first:
                kept[mine] = Translation(language=language, of=first)
            s.translations = kept
            if now != language and mine.startswith(PAGE):
                self._parent_in(s, key, language)
            group = {*before, *translations.group(s, mine)}
            published = any(links.target_of(p) in group for p in s.pages)
            said = self._language_said(s, language)
            self._site_saved(
                s, f"Set “{name}”'s language to {said} in “{s.name}”", cause, "updated"
            )
        at = await self._translation_moved(s, mine, now, language, cause)
        if now != language and mine.startswith(PAGE):
            self._suffix_follows(s, key, was_first, now, language, cause)
        if published:
            self._spread_soon(s.id)  # their heads, switchers and links name the group
        return self._translation_done(s, mine, first or mine, language, at)

    def _suffix_follows(
        self, s: sites.Site, key: str, first: str, was: str, now: str, cause: Cause | None
    ) -> None:
        """A Page's name ending with its old language, as New Translation named it, ends with
        its new one; a name given since is kept."""
        w = self.layouts.get(key)
        if w is None:
            return
        old, new = was or s.language, now or s.language
        base = self._original_name(first, w.name, old)
        if w.name == f"{base} ({old})":
            self.update_layout(w.key, {"name": f"{base} ({new})"}, cause)

    def _suffix_dropped(self, s: sites.Site, key: str, tongue: str, cause: Cause | None) -> str:
        """A translation leaving `s` for another site, a page of its own there: a name ending
        with its language, as New Translation named it, loses that ending, or takes `tongue`'s
        where its address puts it in one. Its name before, '' when it's kept."""
        target = f"{PAGE}{key}"
        first = translations.original(s, target)
        w = self.layouts.get(key)
        if w is None or first == target:
            return ""
        old = translations.language_in(s, target) or s.language
        base = self._original_name(first, w.name, old)
        new = f"{base} ({tongue})" if tongue else base
        if w.name != f"{base} ({old})" or new == w.name:
            return ""
        self.update_layout(w.key, {"name": new}, cause)
        return w.name

    def _parent_in(self, s: sites.Site, key: str, language: str) -> None:
        """A draft Page's parent kept in its own language: its parent's version in `language`,
        or none (the top of the language) when there's none; `s` changed in place."""
        up = s.parents.get(key, "")
        if not up or translations.language_in(s, f"{PAGE}{up}") == language:
            return
        theirs = translations.version_in(s, f"{PAGE}{up}", language).removeprefix(PAGE)
        s.parents = {k: v for k, v in s.parents.items() if k != key}
        if theirs and theirs != key and theirs in tree.members(s):
            s.parents = {**s.parents, key: theirs}

    async def _translation_moved(
        self, s: sites.Site, target: str, was: str, now: str, cause: Cause | None
    ) -> str:
        """A draft's address under its new language's prefix: a Page's draft address, or a post's
        record's; where it is now."""
        if target.startswith(POST):
            r = await self._post(s, target.removeprefix(POST))
            given = str(r.get("address") or "").strip()
            if not given or was == now:
                return given
            at = self._free_at(s, translations.placed(s, now, translations.unprefixed(s, given))[0])
            await self._post_changed(r["id"], {"address": at}, cause)
            return at
        d = s.draft(target.removeprefix(PAGE))
        if d is None or was == now:
            return d.address if d is not None else ""
        at = translations.placed(s, now, translations.unprefixed(s, d.address))[0]
        return (await self.set_page_site(d.layout, s.key, self._free_at(s, at), cause))["address"]

    # ── When what it names is deleted (#when-an-original-goes) ───────────────────

    async def _translations_gone(self, gone: Callable[[str], bool], cause: Cause | None) -> None:
        """The entries of the deleted Pages or posts `gone` names dropped from every site. An
        original other members name keeps its own, so its group stays one; a page still at an
        address (published, or a Page's draft) keeps its language, out of its group."""
        for found in self.sites.list():
            if not any(gone(t) for t in found.translations):
                continue
            async with self._site_lock(found.id):
                s = self._site(found.id)
                was = dict(s.translations)
                for target in [t for t in s.translations if gone(t)]:
                    first = translations.original(s, target)
                    self._entry_gone(s, target)
                    # The last member of a deleted original's group takes its entry with it.
                    if first != target and not await self._alive(s, first):
                        self._entry_gone(s, first)
                if s.translations == was:
                    continue
                self._site_saved(s, f"Dropped deleted translations in “{s.name}”", cause, "updated")
            if found.pages:
                self._spread_soon(found.id)

    def _entry_gone(self, s: sites.Site, target: str) -> None:
        """One deleted Page's or post's entry dropped, or kept as `_translations_gone` says; `s`
        changed in place."""
        got = s.translations.get(target)
        if got is None or any(t.of == target for t in s.translations.values()):
            return
        here = any(links.target_of(p) == target for p in s.pages)
        here = here or (target.startswith(PAGE) and s.draft(target.removeprefix(PAGE)) is not None)
        rest = {k: v for k, v in s.translations.items() if k != target}
        if got.language and here:
            rest[target] = Translation(language=got.language)
        s.translations = rest
