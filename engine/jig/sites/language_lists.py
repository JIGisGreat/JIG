"""What spans a site's pages, a language at a time (docs/library/sites/languages.md#lists): a page
is given the lists of its own language, never another's, so a French page's Latest, Related, Posts
lists, Pages and Breadcrumbs are of French pages, its menu each item's French version. The tag and
index pages, the feed and the search index stay the main language's."""

from __future__ import annotations

from typing import Any

from .language import prefix
from .links import menu_pages, with_own
from .spans import Entry, Lists, entries
from .spans import site_lists as one_language
from .store import Published, Site
from .translations import language_at, menu_in, pages_in
from .tree import parents_of


class ByLanguage(Lists):
    """The main language's lists, which the tag and index pages read, and each other language's,
    which `values` gives a page under its prefix."""

    def __init__(self, main: Lists, others: dict[str, Lists]):
        self.__dict__.update(main.__dict__)
        self.others = others

    def values(
        self, spans: dict[str, str], at: str, own: str = "", tag: str = "", kind: str = ""
    ) -> dict[str, Any]:
        low = at.casefold()
        mine = next((v for k, v in self.others.items() if low.startswith(k)), None)
        if mine is not None:
            return mine.values(spans, at, own, tag, kind)
        return super().values(spans, at, own, tag, kind)


def site_lists(s: Site, own: Entry | None = None, page: Published | None = None) -> Lists:
    """The lists for a site's pages, each language's of its own (`spans.site_lists` for a site in
    one): `own` a post being published, `page` a page, each in place of what's at its address."""
    if not s.languages:
        return one_language(s, own, page)
    pages = with_own(s.pages, page)
    names = {t.id: t.name for t in s.types()}
    parents = parents_of(s)
    mine = language_at(s, own.address) if own is not None else None

    def lists(language: str) -> Lists:
        theirs = pages_in(s, pages, language)
        listed = menu_pages(theirs, menu_in(s, language), parents, s.order)
        home = prefix(language) if language else "/"
        es = entries(theirs, own if mine == language else None)
        return Lists(es, listed, names, theirs, parents, home)

    return ByLanguage(lists(""), {prefix(t): lists(t) for t in s.languages})
