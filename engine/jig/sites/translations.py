"""A site in more than one language (docs/library/sites/languages.md): its main language at its
top, each other one under a prefix of its tag (`/fr/`), and its Pages' and posts' translations,
each its own Page or post in a language, linked to its original as one group. A page's language
is where it's published: an address under a language's prefix is that language's, any other the
main one's, which the operations keep true as they publish and move (`SiteLanguageOps`)."""

from __future__ import annotations

from .language import prefix
from .store import Published, Site


def language_at(s: Site, address: str) -> str:
    """The other language whose pages `address` is among, by its tag; '' for the main one."""
    low = address.casefold()
    return next((tag for tag in s.languages if low.startswith(prefix(tag))), "")


def lang_of(s: Site, address: str) -> str:
    """What the page at `address` says it's written in: its language's tag, or the site's
    Language for the main one ('' for none)."""
    return language_at(s, address) or s.language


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
    an original with no entry is in the main language."""
    out: dict[tuple[str, str], str] = {}
    for t, tr in s.translations.items():
        if tr.of:
            out.setdefault((tr.of, tr.language), t)
    for t, tr in s.translations.items():
        out.setdefault((t, tr.language), t)
    return out


def version_in(s: Site, target: str, language: str, known: dict | None = None) -> str:
    """`target`'s version in `language` ('' the main one): itself when it's in it, else its group's
    member in it; '' for none. `known` is `versions(s)`, worked out once for many."""
    if language_in(s, target) == language:
        return target
    first = original(s, target)
    if language_in(s, first) == language and first != target:
        return first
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
    """An address with its language's prefix taken off: `/fr/about/` is `/about/`."""
    there = language_at(s, address)
    return "/" + address[len(prefix(there)) :] if there else address
