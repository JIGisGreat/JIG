"""A layout's components and a Layout's pages (docs/editors/layout-editor/layout-document.md):
the tree's nodes as the engine keeps them, sound, kept flat with `parent`. The component types
and their properties are the editor's, but for those the engine knows: a Password's value kept
out of the record, a Widget's and a Repeat's widget, and a Web Template's Slot (`layouts.py`
holds the layout itself)."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, field_validator, model_serializer, model_validator

from .bindings import Binding
from .layout_interface import NAME_PATTERN, ItemId, check_id, short_id
from .layout_pages import Box
from .messages import Wrong
from .old_names import upgraded_key

LAYOUT_PREFIX = "layout:"


def layout_id(key: str) -> str:
    """The id a layout key (`layout:<id>`, or a widget's from before F20d) or a bare id names."""
    return upgraded_key(key.strip()).removeprefix(LAYOUT_PREFIX)


# The controls whose value is kept out of a run's record and the log: the one component type the
# engine knows, so a secret stays hidden whatever the editor sends
# (docs/editors/layout-editor/README.md# running).
SECRET_CONTROLS = frozenset({"password"})
# The components that show another widget
# (docs/editors/layout-editor/interface-and-bindings.md#a-widget-in-a-widget): a Widget, once, and a
# Repeat, once for each item of a list (#one-for-each-item). The other component types the engine
# knows, since it follows what they hold.
WIDGET_COMPONENTS = frozenset({"widget", "repeat"})
# A Web Template's Slot (docs/library/sites/building-a-site.md#slots): where a Page's own
# components, or a post's Body, go. The engine knows it to give a post's Body only to a template
# that has one.
SLOT = "slot"
# How long a slot's name may be.
MAX_SLOT_NAME = 64


class Action(BaseModel):
    """What a control's event does: run data sources, by id."""

    run: list[str] = Field(default_factory=list)


class Component(BaseModel):
    """One component of the tree: its type (a component descriptor's), the container it's in
    (`parent`; none is the widget's own column), its properties' bindings and its events'
    actions, and on a fixed-size page its place (`box`). A Widget or a Repeat component shows
    another widget (`widget`, its key), its parameters bound in `params`. The tree is kept flat, in
    order, so it's walked without recursion."""

    id: ItemId = Field(default_factory=short_id)
    type: str
    parent: str | None = None
    props: dict[str, Binding] = Field(default_factory=dict)
    on: dict[str, Action] = Field(default_factory=dict)
    # Its place on a fixed-size page, for a component on the page itself; inside it, what it
    # holds is laid out as a widget's is. None, and left out of the file, everywhere else.
    box: Box | None = None
    # A Widget or a Repeat component's widget, by key (none chosen yet: None), and its
    # parameters' bindings, by the parameter's id. Left out of the file for every other component.
    widget: str | None = None
    params: dict[str, Binding] = Field(default_factory=dict)
    # On a Page's own: the slot of its Web Template it fills, by name (docs/library/sites/README.md#
    # slots); None fills Content, or the template's first slot. Left out of the file when None.
    slot: str | None = None

    @model_serializer(mode="wrap")
    def _dump(self, handler: Any) -> dict[str, Any]:
        out = handler(self)
        for k in ("box", "widget", "slot"):
            if getattr(self, k) is None:
                out.pop(k, None)
        if not self.params:
            out.pop("params", None)
        return out

    @field_validator("widget")
    @classmethod
    def _widget(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        return f"{LAYOUT_PREFIX}{check_id(layout_id(v))}"

    @field_validator("slot")
    @classmethod
    def _slot(cls, v: str | None) -> str | None:
        text = " ".join((v or "").split())
        if len(text) > MAX_SLOT_NAME:
            raise ValueError(f"a slot's name is {MAX_SLOT_NAME} characters at most")
        return text or None

    @model_validator(mode="after")
    def _shows(self) -> Component:
        if self.type not in WIDGET_COMPONENTS and (self.widget is not None or self.params):
            raise Wrong(
                "component {id} shows a widget, but isn't a Widget or a Repeat", id=repr(self.id)
            )
        return self

    @field_validator("type")
    @classmethod
    def _type(cls, v: str) -> str:
        if not NAME_PATTERN.match(v):
            raise ValueError(f"invalid component type {v!r}")
        return v


class Page(BaseModel):
    """One page of a Layout (docs/editors/layout-editor/pages.md#pages): its components, placed as a
    fixed-size page's are, its notes (the speaker's, for presenting), and the Document Template
    it's based on (a key; None for none), whose components are drawn under its own."""

    id: ItemId = Field(default_factory=short_id)
    components: list[Component] = Field(default_factory=list)
    notes: str = ""
    template: str | None = None

    @field_validator("template")
    @classmethod
    def _template(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        return f"{LAYOUT_PREFIX}{check_id(layout_id(v))}"
