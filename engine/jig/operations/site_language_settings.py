"""A site's other languages (docs/library/sites/languages.md#a-sites-languages): set by Update
Site and checked against what the site has, each under a prefix of its tag, which every address a
page is given is kept under. Translations are `site_languages.py`'s."""

from __future__ import annotations

from typing import Any

from .. import sites
from ..messages import Wrong
from ..sites import translations
from ..sites.language import LANGUAGES_MOST, prefix
from .base import Invalid, OperationsBase

PAGE = "page:"
# A language's own files beside its pages, under its prefix: its feeds and search index
# (docs/library/sites/languages.md#published-in-each-language).
LANGUAGE_FILES = ("feed.xml", "feeds", "search.json")


def _tags(value: Any) -> list[str]:
    """Languages as Update Site is given them: a list, or text separated by commas or spaces."""
    raw = value if isinstance(value, list) else str(value or "").replace(",", " ").split()
    return [str(v or "").strip() for v in raw if str(v or "").strip()]


class SiteLanguageSettingsOps(OperationsBase):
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
                raise Invalid(
                    "Other Languages are language tags, fr or pt-BR, not {tag}", **e.values
                ) from e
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
                "The site's main Language can't change while a page is published in another "
                "language: {address} is one",
                address=others[0].address,
            )
        kept = {prefix(t) for t in made.languages}
        for tag in was.languages:
            if prefix(tag) in kept:
                continue
            published = [
                p.address for p in made.pages if p.address.casefold().startswith(prefix(tag))
            ]
            # A draft whose layout is deleted is no page, and can't be given another language.
            theirs = [
                d for d in made.drafts if translations.language_in(made, f"{PAGE}{d.layout}") == tag
            ]
            drafts = [d.address for d in theirs if self.layouts.get(d.layout) is not None]
            if published:
                raise Invalid(
                    "{tag} has a published page, {address}: unpublish it first",
                    tag=tag,
                    address=published[0],
                )
            if drafts:
                raise Invalid(
                    "{tag} has a draft Page, {address}: delete it, or choose another Language "
                    "for it",
                    tag=tag,
                    address=drafts[0],
                )
            made.drafts = [d for d in made.drafts if d not in theirs]
            gone = {k for k, v in made.translations.items() if v.language == tag}
            made.translations = {k: v for k, v in made.translations.items() if k not in gone}
            # A dropped original is the main language's again, so its translation into that
            # one can't stay in its group: it's a page of its own.
            made.translations = {
                k: v
                for k, v in made.translations.items()
                if v.language or (v.of and v.of not in gone)
            }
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
        self._patterns_apart(made)
        return made

    def _patterns_apart(self, s: sites.Site) -> None:
        """No post or index address of the site's under a language's prefix: they're the main
        language's, and each other's are the same under its prefix."""
        for t in s.types():
            for address in (t.address, t.index_address):
                if there := translations.language_at(s, address):
                    raise Invalid(
                        "{address} is under {prefix}, where {tag} pages are: post and index "
                        "addresses are the main language's, and each other language's are "
                        "under its prefix",
                        address=address,
                        prefix=prefix(there),
                        tag=there,
                    )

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

    def _languages_said(self, s: sites.Site, out: dict[str, Any]) -> None:
        """The language each page, Page's draft and redirect is in, added to a site as Get Site
        gives it (`out`, its pages in the site's order)."""
        for p in out["pages"]:
            p["language"] = translations.lang_of(s, p["address"])
        for d in out["drafts"]:
            d["language"] = translations.language_in(s, f"{PAGE}{d['layout']}") or s.language
        out["redirect_languages"] = {at: translations.lang_of(s, at) for at in s.redirects}

    def _language_said(self, s: sites.Site, language: str) -> str:
        """A language as a message names it: its tag, or the main one's."""
        return language or s.language or "the main language"

    # ── Addresses (#addresses) ─────────────────────────────────────────────────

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
