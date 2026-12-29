"""Posts lists (docs/library/sites/building-a-site.md#posts-lists): the lists of a page, its Web
Templates and the widgets their Widget components show whose Source is Posts, found when it's drawn
so what spans pages fills them (`spans.py`) and draws the page again when they'd differ; and
Published Posts, what one would list, for the Layout Editor's canvas and for a node."""

from __future__ import annotations

from typing import Any

from .. import layouts
from ..sites import post_lists, spans
from .base import OperationsBase
from .layout_filling import MOST_INNER


class PostListOps(OperationsBase):
    def _lists_in(self, within: list[layouts.Layout]) -> dict[str, str]:
        """The Posts lists of `within` (a page and the templates around it), each named
        `list/<layout id>/<path>` by the layout it's in and the components down to it, what it
        lists by its settings; those inside a Widget component's widget, however deep, a level at
        a time, up to `MOST_INNER` widgets."""
        named: dict[str, str] = {}
        seen = 0
        for w in within:
            todo: list[tuple[str, layouts.Layout]] = [("", w)]
            while todo and seen < MOST_INNER:
                path, at = todo.pop()
                seen += 1
                for c in at.every_component():
                    q = post_lists.settings(c, at.parameters)
                    if q is not None:
                        named[post_lists.named(w.id, f"{path}{c.id}")] = post_lists.what(q)
                    elif c.type == "widget" and c.widget:
                        inner = self.layouts.get(c.widget)
                        if inner is not None and inner.type == "widget":
                            todo.append((f"{path}{c.id}/", inner))
        return named

    def published_posts(
        self,
        site: str,
        type: str = "",
        tag: str = "",
        count: Any = post_lists.COUNT,
        order: str = "newest",
    ) -> dict[str, Any]:
        """The published posts a Posts list with these settings shows, as it gives them: each
        a Title, Link (from the site's home), Date, Summary, Tags, Address and Type, and the
        record fields its template takes, by its parameters' names; of a post type by its id or
        name, or every type's; with a tag, or any; newest, oldest or by title; 5 at first, 100 at
        most."""
        s = self._site(site)
        q = post_lists.query(type, tag, count, order, False)
        return {"posts": [spans.item(e, "/") for e in spans.site_lists(s).query(q)]}
