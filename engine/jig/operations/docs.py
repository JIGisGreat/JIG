"""JIG's own docs (docs/editors/docs.md#the-docs): the map of every page, and a page or one of
its sections, for the Docs editor and for agents learning how JIG works. Read-only, and the
same for every user, so nothing is logged or announced."""

from __future__ import annotations

from typing import Any

from .. import doc_set
from .base import NotFound, OperationsBase


class DocOps(OperationsBase):
    def doc_map(self) -> dict[str, Any]:
        """Every page, in the map's groups: each page's path, title, what it covers and its
        status, as the map gives them."""
        return {"groups": doc_set.JIG.groups()}

    def read_doc(
        self, page: str = "", heading: str = "", subsections: bool = True
    ) -> dict[str, Any]:
        """A page, or the section under one of its headings (to the next as high), as Markdown
        with its links made paths in the set. `page` is its path, with or without `docs/` and
        `.md`, and an anchor after it names the heading when `heading` doesn't; empty is the
        map. `heading` is its anchor or its words, in any case. Without `subsections`, only the
        section's own text, to the next heading of any depth (the page alone, its opening, to
        the first heading after its title), and `headings` the whole page's, to choose the next
        (docs/editors/docs.md#nodes)."""
        docs = doc_set.JIG
        path = docs.find(page) if page.strip() else doc_set.MAP
        if path is None:
            raise NotFound("No page {page} in JIG's docs", page=page)
        found = docs.page(path)
        wanted = (heading or page.partition("#")[2]).strip().lstrip("#")
        lines, headings = list(found.lines), list(found.headings)
        at = ""
        if not subsections:
            title = next((h.line for h in headings if h.depth == 1), -1)
            start = _find(headings, wanted, path) if wanted else None
            begin = start.line if start else 0
            after = [h for h in headings if h.line > max(begin, title)]
            end = after[0].line if after else len(lines)
            lines = lines[begin:end]
            at = start.anchor if start else ""
        elif wanted:
            start = _find(headings, wanted, path)
            after = [h for h in headings if h.line > start.line and h.depth <= start.depth]
            end = after[0].line if after else len(lines)
            lines = lines[start.line : end]
            headings = [h for h in headings if start.line <= h.line < end]
            at = start.anchor
        return {
            "page": path,
            "title": found.title,
            "heading": at,
            "text": "\n".join(lines).strip() + "\n",
            "headings": [h.plain() for h in headings],
        }


def _find(headings: list[doc_set.Heading], wanted: str, path: str) -> doc_set.Heading:
    """The heading `wanted` names by its anchor or its words, in any case."""
    key = wanted.casefold()
    found = next((h for h in headings if key in (h.anchor.casefold(), h.text.casefold())), None)
    if found is None:
        raise NotFound("No heading {heading} in {page}", heading=wanted, page=path)
    return found
