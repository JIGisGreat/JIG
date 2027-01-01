"""A site's pages in each of its languages, linked
(docs/library/sites/languages.md#published-in-each-language): a link to another of its pages goes
to that page's version in the language of the page it's on, where one is published; each page's
versions, which its head names by `hreflang`, the sitemap beside its address, and a Language
Switcher links. Worked out once for many pages (`Versions`)."""

from __future__ import annotations

import hashlib

from . import links
from .language import prefix
from .store import Published, Site
from .translations import language_at, pages_in, version_in, versions

# What a page that draws a Language Switcher is given its versions as, among its links, so it's
# drawn again once one is published, moved or unpublished.
VERSIONS = "versions"
# Where a search engine is sent when none of a page's versions is in its reader's language.
X_DEFAULT = "x-default"
# The targets that have versions in other languages: a Page's and a post's.
TRANSLATED = ("page:", "post:")


def home_of(s: Site, address: str) -> str:
    """The home of the language the page at `address` is in: `/`, or its prefix (`/fr/`)."""
    there = language_at(s, address)
    return prefix(there) if there else "/"


def folder_of(language: str) -> str:
    """Where a language's own files are, beside its pages: '' for the main one, `fr/`."""
    return prefix(language).lstrip("/") if language else ""


class Versions:
    """Where each page of a site is in each of its languages."""

    def __init__(self, s: Site, pages: list[Published] | None = None):
        self.s = s
        self.pages = s.pages if pages is None else pages
        self.languages = ["", *s.languages]
        self.known = versions(s) if s.languages else {}
        self.by_language = {
            lang: links.targets(pages_in(s, self.pages, lang)) for lang in self.languages
        }
        # Every target at an address, the main language's first, then each other's in turn.
        self.every: dict[str, str] = {}
        for lang in self.languages:
            for t, at in self.by_language[lang].items():
                self.every.setdefault(t, at)
        self.hidden = {q.address for q in self.pages if q.unlisted}
        self._targets: dict[str, dict[str, str]] = {}

    def tag(self, language: str) -> str:
        """The tag a language is said by: its own, or the site's Language for the main one."""
        return language or self.s.language

    def targets(self, language: str) -> dict[str, str]:
        """Where each target a link names goes from a page in `language` ('' the main one): a
        Page's or a post's version in it where one is published, else the page itself; a tag's
        or a post type's index page in it, else the main language's."""
        got = self._targets.get(language)
        if got is not None:
            return got
        if not self.s.languages:
            got = self.by_language[""]
        else:
            mine = self.by_language[language]
            got = {**self.every, **mine}
            for t in self.every:
                if t.startswith(TRANSLATED):
                    v = version_in(self.s, t, language, self.known)
                    if v and v != t and v in mine:
                        got[t] = mine[v]
        self._targets[language] = got
        return got

    def for_page(self, address: str) -> dict[str, str]:
        """Where each target goes from the page at `address`."""
        return self.targets(language_at(self.s, address) if self.s.languages else "")

    def of(self, p: Published, listed_only: bool = False) -> dict[str, str]:
        """A page's versions, its own among them, each language's tag to its address, in the
        site's order of languages; none for a site in one language. `listed_only` leaves out an
        unlisted one, as a search engine is told of none."""
        if not self.s.languages:
            return {}
        t = links.target_of(p)
        out: dict[str, str] = {}
        for lang in self.languages:
            mine = self.by_language[lang]
            v = version_in(self.s, t, lang, self.known) if t.startswith(TRANSLATED) else t
            at = mine.get(v) if v else None
            if at is None and language_at(self.s, p.address) == lang:
                at = p.address
            if at is not None:
                out[self.tag(lang)] = at
        if listed_only:
            out = {k: v for k, v in out.items() if v not in self.hidden}
        return out

    def alternates(self, p: Published) -> dict[str, str]:
        """What a page's head and the sitemap name as its versions, by `hreflang`: each listed
        one's address, and `x-default` the main language's; none for a page with no other, or
        one unlisted."""
        if p.unlisted:
            return {}
        got = self.of(p, listed_only=True)
        if len(got) < 2:
            return {}
        main = got.get(self.tag(""))
        return {**got, X_DEFAULT: main} if main else got


def versions_said(found: dict[str, str]) -> str:
    """A page's versions as its links keep them, to tell when they change: `en-CA=/about/
    fr=/fr/about/`."""
    return " ".join(f"{k}={v}" for k, v in found.items())


def alternates_hash(found: dict[str, str]) -> str:
    """What a page's head names as its versions, as a hash; '' for none."""
    if not found:
        return ""
    return hashlib.sha256(versions_said(found).encode()).hexdigest()[:16]


def resolved(used: list[str], known: dict[str, str], found: dict[str, str]) -> dict[str, str]:
    """What the targets a page used resolve to now (`links.resolved`), and its versions when it
    draws a Language Switcher."""
    got = links.resolved(used, known)
    if VERSIONS in used:
        got[VERSIONS] = versions_said(found)
    return got
