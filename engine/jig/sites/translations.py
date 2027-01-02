"""A site in more than one language (docs/library/sites/languages.md): its main language at its
top, each other one under a prefix of its tag (`/fr/`), and its Pages' and posts' translations,
each its own Page or post in a language, linked to its original as one group. A page's language
is where it's published: an address under a language's prefix is that language's, any other the
main one's, which the operations keep true as they publish and move (`SiteLanguageOps`)."""

from __future__ import annotations

from . import links
from .language import prefix
from .post_types import PostType
from .store import Published, Site


def language_at(s: Site, address: str) -> str:
    """The other language whose pages `address` is among, by its tag; '' for the main one."""
    low = address.casefold()
    return next((tag for tag in s.languages if low.startswith(prefix(tag))), "")


def lang_of(s: Site, address: str) -> str:
    """What the page at `address` says it's written in: its language's tag, or the site's
    Language for the main one ('' for none)."""
    return language_at(s, address) or s.language


def type_name(s: Site, t: PostType, language: str = "") -> str:
    """What a post type is called on the pages of a language ('' the main one)."""
    return s.type_names.get(t.id, {}).get(language or s.language) or t.name


def is_home(s: Site, address: str) -> bool:
    """Whether `address` is the site's home, or a language's (`/fr/`)."""
    return address == "/" or any(address.casefold() == prefix(t) for t in s.languages)


def language_in(s: Site, target: str) -> str:
    """A Page's or a post's language, by target: one of the site's others, or '' for the main
    one."""
    got = s.translations.get(target)
    return got.language if got is not None else ""


def original(s: Site, target: str) -> str:
    """The original of the group `target` is in: what it's a translation of, or itself."""
    got = s.translations.get(target)
    return got.of if got is not None and got.of else target


def group(s: Site, target: str) -> list[str]:
    """The targets of the group `target` is in, its original first (though it may be gone)."""
    first = original(s, target)
    return [first, *(t for t, tr in s.translations.items() if tr.of == first and t != first)]


def versions(s: Site) -> dict[tuple[str, str], str]:
    """Each group's member in each language, by its original and the language ('' the main one);
    an original with no entry is in the main language. Of two in one language (one deleted, its
    entry kept), one published in it is chosen, else a draft Page, else the first."""
    published = {(links.target_of(p), language_at(s, p.address)) for p in s.pages}
    drafts = {f"page:{d.layout}" for d in s.drafts}
    members = [(tr.of, tr.language, t) for t, tr in s.translations.items() if tr.of]
    members += [(t, tr.language, t) for t, tr in s.translations.items() if not tr.of]
    # Each original with no entry, named by its translations: the main language's.
    members += [(of, "", of) for of, _, _ in members if of not in s.translations]
    out: dict[tuple[str, str], str] = {}
    ranks: dict[tuple[str, str], int] = {}
    for first, language, t in members:
        rank = 0 if (t, language) in published else 1 if t in drafts else 2
        if rank < ranks.get((first, language), 3):
            out[(first, language)], ranks[(first, language)] = t, rank
    return out


def version_in(s: Site, target: str, language: str, known: dict | None = None) -> str:
    """`target`'s version in `language` ('' the main one): itself when it's in it, else its group's
    member in it; '' for none. `known` is `versions(s)`, worked out once for many."""
    if language_in(s, target) == language:
        return target
    first = original(s, target)
    return (versions(s) if known is None else known).get((first, language), "")


def menu_in(s: Site, language: str) -> list[str]:
    """The site's Menu as a language's pages show it: each item's version in it, in order, one
    with none left out."""
    known = versions(s)
    out: list[str] = []
    for t in s.menu:
        mine = version_in(s, t, language, known) if t.startswith(("page:", "post:")) else t
        if mine and mine not in out:
            out.append(mine)
    return out


def pages_in(s: Site, pages: list[Published], language: str) -> list[Published]:
    """The pages of one language ('' the main one), by where they're published."""
    if not s.languages:
        return pages if not language else []
    return [p for p in pages if language_at(s, p.address) == language]


def placed(s: Site, language: str, address: str) -> tuple[str, str]:
    """Where a page in `language` goes when given `address`: under its prefix (`/about/` is
    `/fr/about/`), or as it is for the main language; and the other language whose prefix the
    address was given under, when that isn't `language`'s, which it can't be, else ''."""
    there = language_at(s, address)
    if not language:
        return address, there
    if there == language:
        return address, ""
    if there:
        return address, there
    return prefix(language).rstrip("/") + address, ""


def unprefixed(s: Site, address: str) -> str:
    """An address with every language's prefix taken off its front: `/fr/about/` is `/about/`,
    and a French page's `/fr/de/x/` is `/x/`."""
    while there := language_at(s, address):
        address = "/" + address[len(prefix(there)) :]
    return address
