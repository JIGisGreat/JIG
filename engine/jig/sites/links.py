"""Links to a site's own pages (docs/library/sites/publishing.md#links-to-the-sites-pages): kept by
what they go to, never by address, so a page moved is followed. A link value is a **target**:
`page:<layout key>` a Page, `post:<record id>` a post, `tag:<tag>` a tag page, `index:<post
type>` a post type's index page (docs/library/sites/posts.md#post-types). Each is
resolved when a page is drawn, to the address it's published at now, made relative to the page
it's on; one that isn't published resolves to nothing. And the site's **Pages**, the list a menu
is bound to: its Menu's targets in their order, or with none, every top Page by Order then title."""

from __future__ import annotations

import re
from typing import Any

from .store import Published

# A target, as a link value names it.
TARGET = re.compile(r"^(page|post|tag|index):\S.*$")


def is_target(value: Any) -> bool:
    return isinstance(value, str) and bool(TARGET.match(value))


def target_of(p: Published) -> str:
    """What a published page is linked to by: a tag page by its tag, a post by its record, a Page
    by its layout."""
    if p.tag:
        return f"tag:{p.tag}"
    if p.index:
        return f"index:{p.index}"
    if p.post:
        return f"post:{p.post}"
    return f"page:{p.layout}"


def with_own(pages: list[Published], own: Published | None) -> list[Published]:
    """A site's pages with `own`, the page being drawn, in place of what's at its address, as it
    will be once it's written."""
    if own is None:
        return pages
    return [p for p in pages if p.address != own.address] + [own]


def targets(pages: list[Published]) -> dict[str, str]:
    """Every target the site's pages answer to, each at its address: a Page published at two,
    at the first of them by address."""
    out: dict[str, str] = {}
    for p in sorted(pages, key=lambda p: p.address):
        out.setdefault(target_of(p), p.address)
    return out


def resolved(used: list[str], known: dict[str, str]) -> dict[str, str]:
    """What the targets a page used resolve to now: each its address, or '' for one that isn't
    published."""
    return {t: known.get(t, "") for t in used if is_target(t)}


def menu_targets(value: Any) -> list[str]:
    """A site's Menu as it's kept: its targets, each once, in order; a list or text separated by
    commas or lines."""
    raw = value if isinstance(value, list) else re.split(r"[,\n]", str(value or ""))
    out: list[str] = []
    for v in raw:
        text = str(v or "").strip()
        if text and text not in out:
            out.append(text)
    return out


def menu_pages(
    pages: list[Published],
    menu: list[str],
    parents: dict[str, str] | None = None,
    order: dict[str, int] | None = None,
) -> list[Published]:
    """The pages a site's Pages list holds: its Menu's that are published, in its order; with no
    Menu, every Page that isn't unlisted and has no parent Page (`parents`, by layout key), a page
    each, by their Order (`order`, by layout key) then title
    (docs/library/sites/a-site.md#order)."""
    first: dict[str, Published] = {}
    for p in sorted(pages, key=lambda p: p.address):
        first.setdefault(target_of(p), p)
    if menu:
        return [first[t] for t in menu if t in first]
    top = parents or {}
    listed = [
        p
        for t, p in first.items()
        if t.startswith("page:") and not p.unlisted and p.layout not in top
    ]
    return sorted(listed, key=lambda p: ordered(p.layout, p.title, p.address, order))


def ordered(
    layout: str, title: str, address: str, order: dict[str, int] | None
) -> tuple[int, str, str]:
    """Where a Page goes among others: by its Order, then its title, then its address."""
    return ((order or {}).get(layout, 0), title.casefold(), address)
