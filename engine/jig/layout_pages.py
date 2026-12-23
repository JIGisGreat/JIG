"""Fixed-size pages (docs/editors/layout-editor/pages.md#fixed-size-pages): a page's size, a
component's place on one, and a component tree's soundness, which a page's components and a
layout's own each keep."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from pydantic import BaseModel, Field

# The most a page's side, or a place on it, measures, in pixels.
MAX_PAGE = 20_000


class Placed(Protocol):
    @property
    def id(self) -> str: ...
    @property
    def parent(self) -> str | None: ...


class PageSize(BaseModel):
    """A fixed-size page's size, in CSS pixels (96 to the inch): A4 is 794 by 1123."""

    w: float = Field(gt=0, le=MAX_PAGE)
    h: float = Field(gt=0, le=MAX_PAGE)


class Box(BaseModel):
    """Where a component is on a fixed-size page: its top left corner (`x`, `y`, which may be
    off the page, as a bleed is) and its width and height, in the page's pixels."""

    x: float = Field(ge=-MAX_PAGE, le=MAX_PAGE)
    y: float = Field(ge=-MAX_PAGE, le=MAX_PAGE)
    w: float = Field(gt=0, le=MAX_PAGE)
    h: float = Field(gt=0, le=MAX_PAGE)


def tree_sound(components: Sequence[Placed]) -> None:
    """Every parent is a component of the same list (a page's are on that page), and following
    parents never comes back around."""
    parents = {c.id: c.parent for c in components}
    for c in components:
        if c.parent is not None and c.parent not in parents:
            raise ValueError(f"component {c.id!r} is in {c.parent!r}, which isn't there")
        seen = {c.id}
        at = c.parent
        while at is not None:
            if at in seen:
                raise ValueError(f"component {c.id!r} is inside itself")
            seen.add(at)
            at = parents[at]
