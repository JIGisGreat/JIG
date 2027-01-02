"""A site's Pages as a tree (docs/library/sites/a-site.md#subpages): each Page may name a parent
Page of the same site, kept in the site's `parents` by layout key. Depth is unlimited, so every walk
here is a loop with what it has seen, never recursion, and a loop that came some other way ends
where it repeats. A parent that's no longer one of the site's Pages (deleted, or given to another
site) is passed over to its own parent, so its children are its parent's."""

from __future__ import annotations

from .store import Published, Site


def is_page(p: Published) -> bool:
    """Whether a published page is a Page's, not a post's, a tag page or an index page."""
    return not (p.post or p.tag or p.index)


def members(s: Site) -> set[str]:
    """The site's Pages, by layout key: its drafts and the Pages it has published."""
    return {d.layout for d in s.drafts} | {p.layout for p in s.pages if is_page(p)}


def effective(raw: dict[str, str], pages: set[str]) -> dict[str, str]:
    """Each of `pages`' parent among them, its kept parent or, for one that isn't a Page here, that
    one's parent and on outward; those with none left out."""
    out: dict[str, str] = {}
    for key in pages:
        seen = {key}
        up = raw.get(key, "")
        while up and up not in pages:
            if up in seen:
                up = ""
                break
            seen.add(up)
            up = raw.get(up, "")
        if up and up != key:
            out[key] = up
    return out


def parents_of(s: Site, pages: set[str] | None = None) -> dict[str, str]:
    """The site's Pages' parents among its Pages (`pages`, or every one it has)."""
    return effective(s.parents, members(s) if pages is None else pages)


def ancestors(key: str, parents: dict[str, str]) -> list[str]:
    """A Page's parent, its parent's and on to the top, nearest first; a loop ends it."""
    out: list[str] = []
    seen = {key}
    up = parents.get(key, "")
    while up and up not in seen:
        out.append(up)
        seen.add(up)
        up = parents.get(up, "")
    return out


def descendants(key: str, parents: dict[str, str]) -> list[str]:
    """A Page's children, theirs and on, each once, walked with a stack."""
    children: dict[str, list[str]] = {}
    for child, parent in parents.items():
        children.setdefault(parent, []).append(child)
    out: list[str] = []
    seen = {key}
    stack = list(children.get(key, []))
    while stack:
        k = stack.pop()
        if k in seen:
            continue
        seen.add(k)
        out.append(k)
        stack.extend(children.get(k, []))
    return out


def address_in(s: Site, key: str) -> str:
    """Where a Page of the site is: its draft address, else the first it's published at, else
    ''."""
    d = s.draft(key)
    if d is not None:
        return d.address
    found = sorted(p.address for p in s.pages if p.layout == key and is_page(p))
    return found[0] if found else ""


def last_part(address: str) -> str:
    """An address's last part, its own slug: `team` of `/about/team/`; '' for the home page."""
    parts = [p for p in address.split("/") if p]
    return parts[-1] if parts else ""


def under(parent: str, part: str) -> str:
    """The address `part` has under a parent at `parent` (`/` for the top)."""
    return f"{parent or '/'}{part}/"


def moved(address: str, old: str, new: str) -> str:
    """Where `address` goes when what it's under moves from `old` to `new`; '' for one that isn't
    under `old` (an address of its own, typed elsewhere, stays where it is)."""
    if address == old or not address.startswith(old):
        return ""
    return new + address[len(old) :]


def crumbs(
    at: str, pages: list[Published], parents: dict[str, str], home_at: str = "/"
) -> list[tuple[str, str]]:
    """Breadcrumbs for the page at `at`, each a title and an address, from the site's home (at
    `home_at`, a language's `/fr/`) to the page; none for a page with no parent Page. An ancestor
    that isn't published is left out."""
    first: dict[str, Published] = {}
    me: Published | None = None
    for p in sorted(pages, key=lambda p: p.address):
        if is_page(p):
            first.setdefault(p.layout, p)
        if p.address == at:
            me = p
    if me is None or not is_page(me):
        return []
    chain = ancestors(me.layout, parents)
    if not chain:
        return []
    out = [(first[k].title, first[k].address) for k in reversed(chain) if k in first]
    home = first.get(next((p.layout for p in pages if p.address == home_at and is_page(p)), ""))
    if home is not None and home.layout not in chain and home.address != at:
        out.insert(0, (home.title, home.address))
    out.append((me.title, me.address))
    return out
