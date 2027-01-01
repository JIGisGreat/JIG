"""A site in more than one language (docs/library/sites/languages.md): its other languages set by
Update Site, each under a prefix of its tag; a Page's or a post's translation made as a copy of it
in another language (New Translation), or a Page's or post's language and original set (Set
Translation); and every address a page is given kept under its language's prefix."""

from __future__ import annotations

from typing import Any

from .. import database, sites
from ..messages import Wrong
from ..sites import links, translations, tree
from ..sites.language import LANGUAGES_MOST, Translation, prefix
from .base import Cause, Invalid, OperationsBase

PAGE, POST = "page:", "post:"
# A language's own files beside its pages, under its prefix: its feeds and search index
# (docs/library/sites/languages.md#published-in-each-language).
LANGUAGE_FILES = ("feed.xml", "feeds", "search.json")


def _tags(value: Any) -> list[str]:
    """Languages as Update Site is given them: a list, or text separated by commas or spaces."""
    raw = value if isinstance(value, list) else str(value or "").replace(",", " ").split()
    return [str(v or "").strip() for v in raw if str(v or "").strip()]


class SiteLanguageOps(OperationsBase):
    # ── The site's languages (docs/library/sites/languages.md#a-sites-languages) ──

    def _languages_tidied(self, changes: dict[str, Any]) -> None:
        """Update Site's `language` and `languages`, when it's given them, as they're kept."""
        if "language" in changes:
            try:
                changes["language"] = sites.language_of(changes["language"])
            except Wrong as e:
                raise Invalid(e.key, **e.values) from e
        if "languages" in changes:
            changes["languages"] = self._languages_of(changes["languages"])

    def _languages_of(self, value: Any) -> list[str]:
        """A site's other languages as they're kept: each a language tag, tidied, once."""
        out: list[str] = []
        for raw in _tags(value):
            try:
                tag = sites.language_of(raw)
            except Wrong as e:
                raise Invalid(e.key, **e.values) from e
            if prefix(tag) not in {prefix(t) for t in out}:
                out.append(tag)
        if len(out) > LANGUAGES_MOST:
            raise Invalid("A site has at most {n} other languages", n=LANGUAGES_MOST)
        return out

    def _languages_fit(self, data: dict[str, Any], made: sites.Site) -> sites.Site:
        """A site's languages checked against what it has, `data` as it was: the main Language
        needed beside others and not among them, and unchanged once a page is published in
        another; a language added with no page of the main one under its prefix, and one removed
        with none of its own (its posts not yet published are the main language's again)."""
        if made.languages and not made.language:
            raise Invalid("A site in more than one language needs its main Language first")
        if made.language and prefix(made.language) in {prefix(t) for t in made.languages}:
            raise Invalid(
                "{tag} is the site's main Language: its other languages are beside it",
                tag=made.language,
            )
        was = sites.Site.model_validate({"id": made.id, "languages": data.get("languages") or []})
        main = str(data.get("language") or "")
        others = [p for p in made.pages if translations.language_at(was, p.address)]
        if main.casefold() != made.language.casefold() and others:
            raise Invalid(
                "The site's main Language can't change once a page is published in another: "
                "{address} is",
                address=others[0].address,
            )
        kept = {prefix(t) for t in made.languages}
        for tag in was.languages:
            if prefix(tag) in kept:
                continue
            mine = [p.address for p in made.pages if p.address.casefold().startswith(prefix(tag))]
            mine += [
                d.address
                for d in made.drafts
                if translations.language_in(made, f"{PAGE}{d.layout}") == tag
            ]
            if mine:
                raise Invalid(
                    "{tag} has pages, {address} among them: unpublish them or give them another "
                    "language first (Set Translation)",
                    tag=tag,
                    address=mine[0],
                )
            made.translations = {k: v for k, v in made.translations.items() if v.language != tag}
        added = [t for t in made.languages if prefix(t) not in {prefix(w) for w in was.languages}]
        for tag in added:
            at = prefix(tag)
            there = [p.address for p in made.pages] + [d.address for d in made.drafts]
            clash = next((a for a in there if a.casefold().startswith(at)), None)
            if clash is not None:
                raise Invalid(
                    "There's a page at {address} already: a site's {tag} pages are under {prefix}",
                    address=clash,
                    tag=tag,
                    prefix=at,
                )
        return made

    def _language_named(self, s: sites.Site, language: Any) -> str:
        """One of the site's languages by its tag, '' for the main one."""
        raw = str(language or "").strip()
        try:
            tag = sites.language_of(raw) if raw else ""
        except Wrong as e:
            raise Invalid(e.key, **e.values) from e
        if not tag or (s.language and prefix(tag) == prefix(s.language)):
            return ""
        got = next((t for t in s.languages if prefix(t) == prefix(tag)), None)
        if got is None:
            raise Invalid(
                "“{site}” isn't in {tag}: add it to its Languages first (Update Site's languages)",
                site=s.name,
                tag=tag,
            )
        return got

    def _language_said(self, s: sites.Site, language: str) -> str:
        """A language as a message names it: its tag, or the main one's."""
        return language or s.language or "the main language"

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

    async def _taken_in(self, s: sites.Site, first: str, language: str, but: str) -> str:
        """The group's member in `language` other than `but` that's still there, '' for none."""
        for t in translations.group(s, first):
            if t != but and translations.language_in(s, t) == language and await self._alive(s, t):
                return t
        return ""

    def _placed_in(self, s: sites.Site, target: str, at: str) -> str:
        """The address a page of `target` is given, under its language's prefix (`/about/` is
        `/fr/about/` for a French one); one under another language's is refused."""
        language = translations.language_in(s, target)
        got, there = translations.placed(s, language, at)
        if there:
            raise Invalid(
                "{address} is under {prefix}, where “{site}”'s {tag} pages are: this one is in "
                "{language}",
                address=at,
                prefix=prefix(there),
                site=s.name,
                tag=there,
                language=self._language_said(s, language),
            )
        inside = translations.unprefixed(s, got).strip("/").split("/")[0].lower()
        if language and inside in LANGUAGE_FILES:
            raise Invalid(
                "An address can't start with /{part}/: the site's own files are there",
                part=prefix(language).strip("/") + "/" + inside,
            )
        return s.known(got)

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
                "“{name}” has a translation in {language} already: {other}",
                name=name,
                language=self._language_said(s, language),
                other=other,
            )
        if target.startswith(POST):
            return await self._post_translation(s, target, first, language, cause)
        w = self._layout(target.removeprefix(PAGE))
        data = w.model_dump(mode="json", exclude={"id", "key", "asset"})
        data["name"] = f"{w.name} ({language or s.language})"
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
            raise Invalid(
                "That original has a translation in {language} already: {other}",
                language=self._language_said(s, language),
                other=other,
            )
        now = translations.language_in(s, mine)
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
            kept = {k: v for k, v in s.translations.items() if k != mine}
            if language or first:
                kept[mine] = Translation(language=language, of=first)
            s.translations = kept
            said = self._language_said(s, language)
            self._site_saved(
                s, f"Set “{name}”'s language to {said} in “{s.name}”", cause, "updated"
            )
        at = await self._translation_moved(s, mine, now, language, cause)
        return self._translation_done(s, mine, first or mine, language, at)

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
