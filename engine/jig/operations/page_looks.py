"""What a site's page is drawn from (docs/library/sites/publishing.md#visibility, Behind): a Page's
Web Template now (docs/library/sites/building-a-site.md#slots) and the templates around it
(docs/library/sites/building-a-site.md#templates-in-templates), what it's drawn from as a hash, and
whether it's `behind` that. `site_pages.py`'s publishing and Get Site ask them."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from typing import Any

from .. import layouts, sites
from ..sites import posts
from .base import OperationsBase

# A layout by key, or None.
Got = Callable[[str | None], "layouts.Layout | None"]


class PageLookOps(OperationsBase):
    def _got(self, looks: dict[str, Any] | None = None) -> Got:
        """Layouts by key, each read once for one listing when it gives `looks`."""
        if looks is None:
            return lambda key: self.layouts.get(key) if key else None
        seen: dict[str, layouts.Layout | None] = looks.setdefault("\0layouts", {})

        def got(key: str | None) -> layouts.Layout | None:
            if not key:
                return None
            if key not in seen:
                seen[key] = self.layouts.get(key)
            return seen[key]

        return got

    def _page_template(
        self, s: sites.Site, w: layouts.Layout | None, got: Got | None = None
    ) -> layouts.Layout | None:
        """The Web Template a Page is drawn in now (docs/library/sites/building-a-site.md#slots):
        its own, or else its site's Page Template; none for a Page with a page size, or for one
        that's missing or isn't a Web Template, which is drawn alone."""
        if w is None or w.type != "page" or w.page is not None:
            return None
        key = w.template or s.page_template
        t = (got or self._got())(key) if key and key != layouts.NO_TEMPLATE else None
        return t if t is not None and t.type == "web_template" else None

    def _template_chain(
        self, t: layouts.Layout | None, got: Got | None = None
    ) -> list[layouts.Layout]:
        """A Web Template and the templates it's drawn in, innermost first: its parent, that
        one's, and on, however many, followed with a loop rather than recursion. It ends at one
        with none, one that's missing or isn't a Web Template, or one already in it, a loop
        (which saving refuses, `LayoutOps._no_template_loop`)."""
        get = got or self._got()
        out: list[layouts.Layout] = []
        seen: set[str] = set()
        while t is not None and t.type == "web_template" and t.key not in seen:
            out.append(t)
            seen.add(t.key)
            t = get(t.template)
        return out

    def _around(
        self, s: sites.Site, w: layouts.Layout | None, got: Got | None = None
    ) -> list[layouts.Layout]:
        """The Web Templates drawn around a layout as a site's page, innermost first: a Page's
        own or its site's and theirs, or a post's, tag page's or index page's template's
        parents."""
        if w is None:
            return []
        if w.type == "page":
            return self._template_chain(self._page_template(s, w, got), got)
        if w.type == "web_template":
            return self._template_chain(w, got)[1:]
        return []

    def _drawn_from(
        self, s: sites.Site, key: str, template: str = "", looks: dict[str, Any] | None = None
    ) -> str:
        """What a page drawn from the layout `key` in `s` is drawn from now, as a hash: the
        layout, every Web Template it's drawn in (a Page's `template` and those around it, or a
        template's parents), and the theme and side it's drawn in, the innermost's of those that
        set one, else the site's. With `looks`, each template's chain is worked out once for
        one listing."""
        got = self._got(looks)
        w = got(key)
        if w is None:
            return ""
        chains: dict[str, Any] = {} if looks is None else looks.setdefault("\0chains", {})
        at = template or f"of {key}"
        if at not in chains:
            under = got(template)
            chain = (
                self._template_chain(under, got) if under is not None else self._around(s, w, got)
            )
            if under is not None and not chain:
                chain = [under]  # a template it was drawn in that isn't a Web Template now
            themed = next((x for x in chain if x.theme), None)
            chains[at] = ([x.model_dump(mode="json") for x in chain], themed)
        dumps, themed = chains[at]
        own = w if w.theme else themed
        theme, side = (own.theme, own.side) if own is not None else (s.theme, s.side)
        t = self.themes.get(theme) if theme else None
        made = [w.model_dump(mode="json"), t.model_dump(mode="json") if t else None, side]
        made += dumps
        text = json.dumps(made, sort_keys=True, ensure_ascii=False, default=str)
        return hashlib.sha256(text.encode()).hexdigest()[:16]

    def _drawn_in(self, s: sites.Site, p: sites.Published) -> str:
        """The layout a page would be drawn in now, but for a post's, which its record says: a
        tag page's its tag's template or the site's, an index page's its post type's Index
        Template, and any other its own layout."""
        if p.tag:
            return posts.tag_page_template(s, p.tag)
        if p.index:
            t = s.post_type(p.index)
            return (t.index_template if t is not None else None) or ""
        return p.layout

    def _behind(
        self, s: sites.Site, p: sites.Published, looks: dict[str, Any], template: str = ""
    ) -> bool:
        """Whether a page is drawn from what's changed since: its layout or theme (`looks`
        keeps each layout's for one listing), or `template`, the one it'd be drawn in now. One
        published before JIG kept what it was drawn from isn't."""
        layout = template or self._drawn_in(s, p)
        if layout and layout != p.layout:
            return True
        if not (p.post or p.tag or p.index):
            if f"T{p.layout}" not in looks:
                got = self._got(looks)
                t = self._page_template(s, got(p.layout), got)
                looks[f"T{p.layout}"] = t.key if t is not None else ""
            if looks[f"T{p.layout}"] != p.template:
                return True
        if not p.drawn:
            return False
        made = f"{p.layout}|{p.template}"
        if made not in looks:
            looks[made] = self._drawn_from(s, p.layout, p.template, looks)
        return looks[made] != p.drawn
