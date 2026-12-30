"""Layouts (docs/editors/layout-editor/README.md): interfaces built from design-system components, a
document each, by type. A **widget** is the one type made yet: a small interface placed on
dashboards, a definition with an interface as a group is, its parameters set per placement. It
does no work itself: what it shows comes from static values, its parameters or its **data
sources** (each a workflow run), and what its controls do is run data sources. A **Layout** is a
document of fixed-size pages (`pages`, F28b), each its own components, notes and Document
Template; a **Document Template**'s components are drawn under the pages based on it; a Page is
F34's, and a **Web Template** what a site's posts and tag pages are drawn in. A Layout, a Page and
a Document Template may have a **page size**, a fixed-size page whose components are placed on it
by position (`box`); a Document Template always has one, and a Web Template never.

A layout is a document in `data/layouts/<id>.json`, key `layout:<id>`; before F20d it was a
widget's, in `data/widgets/`, key `widget:<id>`, read up as `old_names.py` has it. It doesn't
have to be an asset to be used (docs/library/assets.md#what-assets-are-for). The component types
and their properties are the editor's (component descriptors, docs/editors/layout-editor/README.md#
component-descriptors): the engine keeps the tree's shape sound and leaves what's in it to the
editor. `Operations` holds the operations over layouts; this module holds the model and the store.
"""

from __future__ import annotations

import copy
import uuid
from pathlib import Path
from typing import Any, Literal

from pydantic import (
    BaseModel,
    Field,
    ValidationError,
    ValidationInfo,
    field_validator,
    model_validator,
)

from .bindings import Binding, only
from .document import Asset
from .layout_components import (
    LAYOUT_PREFIX,
    SECRET_CONTROLS,
    SLOT,
    Component,
    Page,
    layout_id,
)
from .layout_components import WIDGET_COMPONENTS as WIDGET_COMPONENTS
from .layout_interface import Event, Output, Parameter, check_id
from .layout_pages import PageSize, tree_sound
from .layout_sources import DataSource
from .layout_versions import upgraded
from .messages import Message, Wrong
from .old_names import OLD_FORMAT
from .projects import project_key
from .storage import ID_PATTERN, read_json, write_json
from .themes.store import THEME_PREFIX, theme_id

LAYOUT_FORMAT = "jig.layout"
# The format's version: 2 since a Text's Bold is a Weight and its Size the type scale (E53), 3
# since a component's Width and Height are Hug, Fill or Fixed (2dd6) and a layout has a type, 4
# since a widget has outputs and events (F21a), 5 since a Layout's components are on its pages
# (F28b), 6 since a template is a Web Template, for a site's flowing pages, or a Document
# Template, for fixed-size pages (b82b), 7 since a Page is drawn in a Web Template and its own
# components name the slot they fill (E123), 8 since a component's look left to the theme is Theme
# and its None is none (E131), and a Web Template may be drawn in another, its parent, as a Page is
# (E140; additive, so still 8: one without a parent is drawn alone, as before).
LAYOUT_VERSION: Literal[9] = 9
# A layout's type: what it's for. A Layout's components are on its pages; the others' are its own.
# A Web Template (`web_template`) is what a site's posts and tag pages are drawn in, and flows; a
# Document Template (`page_template`, its id from before b82b) is what a Layout's fixed-size pages
# are based on, and has a page size.
LayoutType = Literal["widget", "layout", "page", "web_template", "page_template"]
TYPE_NAMES: dict[str, str] = {
    "widget": "Widget",
    "layout": "Layout",
    "page": "Page",
    "web_template": "Web Template",
    "page_template": "Document Template",
}
# The size a Document Template is given when it's made or made one without a size: Slides 16:9,
# as the editor's new Layout.
NEW_PAGE: dict[str, float] = {"w": 1280, "h": 720}
# A Page's `template` that's none, drawn alone even in a site with a Page Template (E125).
NO_TEMPLATE = "none"
# How much a layout may hold, as JSON.
MAX_LAYOUT_BYTES = 512_000


class Layout(BaseModel):
    format: Literal["jig.layout"] = LAYOUT_FORMAT
    version: Literal[9] = LAYOUT_VERSION
    id: str = Field(default_factory=lambda: uuid.uuid4().hex)
    type: LayoutType = "widget"
    # Its name; without one, its type's (Widget, Page…).
    name: str = Field(default="", validate_default=True)
    description: str = ""
    # The catalogue it's filed in, asset or not (docs/library/assets.md#catalogues).
    catalogue: str | None = None
    icon: str | None = None
    # The size it's placed at, in a dashboard's grid cells: its width, and its height as Fit
    # (the rows its content needs at that width, measured where it's placed) or `h` rows.
    w: int = Field(default=4, ge=1, le=48)
    h: int = Field(default=3, ge=1, le=48)
    fit: bool = True
    # A fixed-size page's size (print, a PDF, slides), its components placed on it by `box`;
    # None for a layout that flows where it's shown, as a widget always does.
    page: PageSize | None = None
    # The theme it's drawn in, by key, and its side (docs/editors/layout-editor/pages.md#its-theme):
    # None is JIG Default's, a Document Template's the page's, or a Web Template's the site's.
    # Never a widget's, which is drawn in the window's.
    theme: str | None = None
    side: Literal["light", "dark"] = "light"
    # Its interface (`layout_interface.py`): parameters set where it's placed, and the values
    # and events it gives there.
    parameters: list[Parameter] = Field(default_factory=list)
    outputs: list[Output] = Field(default_factory=list)
    events: list[Event] = Field(default_factory=list)
    sources: list[DataSource] = Field(default_factory=list)
    components: list[Component] = Field(default_factory=list)
    # A Layout's pages, all its page size, each with its own components; none for another type.
    pages: list[Page] = Field(default_factory=list)
    # A Page's Web Template, by key, drawn around it, its own components in the template's slots
    # (docs/library/sites/building-a-site.md#slots); None is its site's Page Template, and `none`
    # (NO_TEMPLATE) none, drawn alone even when its site has one. A Web Template's is its parent,
    # drawn around it in the same way
    # (docs/library/sites/building-a-site.md#templates-in-templates); None is none. Never another
    # type's.
    template: str | None = None
    # Its own surface (its Background and Padding; `layout` before F20d), bound as a component's
    # properties are: to a value, or to a parameter for one per placement.
    surface: dict[str, Binding] = Field(default_factory=dict)
    # The rest of the asset metadata while it's an asset; None when it isn't. Its description and
    # catalogue are its own, above, as a dashboard's are.
    asset: Asset | None = None
    # The key of the project its data sources run in; None for none
    # (docs/library/projects.md#runs-carry-their-project).
    project: str | None = None

    @model_validator(mode="before")
    @classmethod
    def _migrate(cls, v: Any) -> Any:
        # Without a version is as the editor sends one: this version. A widget's format, from
        # before F20d, is a layout's of type Widget.
        if not isinstance(v, dict):
            return v
        if v.get("format") == OLD_FORMAT:
            v = {**v, "format": LAYOUT_FORMAT}
        if "layout" in v and "surface" not in v:
            v = {**v, "surface": v["layout"]}  # its Background and Padding, before F20d
            del v["layout"]
        if v.get("version") not in (1, 2, 3, 4, 5, 6, 7, 8):
            return v
        return upgraded(copy.deepcopy(v))

    @field_validator("id")
    @classmethod
    def _id(cls, v: str) -> str:
        return check_id(v)

    @field_validator("template")
    @classmethod
    def _template(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        if v.strip().lower() == NO_TEMPLATE:
            return NO_TEMPLATE
        return f"{LAYOUT_PREFIX}{check_id(layout_id(v))}"

    @field_validator("theme")
    @classmethod
    def _theme(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        return f"{THEME_PREFIX}{check_id(theme_id(v))}"

    @field_validator("project", mode="before")
    @classmethod
    def _project(cls, v: Any) -> str | None:
        return project_key(v)

    @field_validator("name")
    @classmethod
    def _name(cls, v: str, info: ValidationInfo) -> str:
        return v.strip() or TYPE_NAMES.get(info.data.get("type", "widget"), "Widget")

    @model_validator(mode="after")
    def _sound(self) -> Layout:
        if self.pages and self.type != "layout":
            raise Wrong("only a Layout has pages")
        if self.components and self.type == "layout":
            raise Wrong("a Layout's components are on its pages")
        self._slotted()
        kinds = ("static", "param", "output", "control")
        # What's shown may list a data source's menu options; a data source's input takes values.
        given = (*kinds, "options")
        # A component inside a Repeat may show the item it's drawn for; elsewhere it's empty.
        shown = (*given, "item")
        for c in self.every_component():
            only(c.props.values(), shown, Message("a component"))
            only(c.params.values(), shown, Message("a widget's parameter"))
        for s in self.sources:
            only(s.inputs.values(), kinds, Message("a data source"))
        only(self.surface.values(), ("static", "param"), Message("its Background and Padding"))
        only((o.value for o in self.outputs if o.value), given, Message("an output"))
        for what, items in (
            ("parameter", self.parameters),
            ("output", self.outputs),
            ("event", self.events),
            ("data source", self.sources),
            ("page", self.pages),
            ("component", self.every_component()),
        ):
            seen: set[str] = set()
            for item in items:
                if item.id in seen:
                    raise ValueError(f"two of its {what}s have the id {item.id!r}")
                seen.add(item.id)
        for components in (self.components, *(p.components for p in self.pages)):
            self._placed(components)
            tree_sound(components)
        if self.asset is not None and (self.asset.description or self.asset.catalogue):
            self.asset = self.asset.model_copy(update={"description": "", "catalogue": None})
        if len(self.model_dump_json()) > MAX_LAYOUT_BYTES:
            raise ValueError("the layout is too large")
        return self

    def _slotted(self) -> None:
        """A Web Template only around a Page that flows or another Web Template, as a template
        does, and a slot named only by their own components, those on the page itself."""
        drawn_in = ("page", "web_template")
        if self.template is not None and self.type not in drawn_in:
            raise Wrong("only a Page or a Web Template is drawn in a Web Template")
        if self.type == "web_template" and self.template == NO_TEMPLATE:
            self.template = None  # a Web Template's none is no parent at all
        if self.template is not None and self.page is not None:
            raise Wrong("a Page with a page size isn't drawn in a Web Template, which flows")
        if self.template == self.key:
            raise Wrong("a layout isn't drawn in itself")
        for c in self.every_component():
            if c.slot is None:
                continue
            if self.type not in drawn_in:
                raise Wrong(
                    "component {id} names a slot, but only a Page's or a Web Template's fill a "
                    "template's",
                    id=repr(c.id),
                )
            if c.parent is not None:
                raise Wrong(
                    "component {id} names a slot, but only what's on the page itself fills one",
                    id=repr(c.id),
                )

    def has_slot(self) -> bool:
        """Whether it has a Slot, where a page's own components or a post's Body go."""
        return any(c.type == SLOT for c in self.every_component())

    def _placed(self, components: list[Component]) -> None:
        """A page size only for what isn't a widget, and a place only on a page, for a component
        on the page itself."""
        if self.page is not None and self.type == "widget":
            raise Wrong("a widget has no page size: it flows where it's placed")
        if self.page is not None and self.type == "web_template":
            raise Wrong("a Web Template has no page size: it flows, as a site's pages do")
        if self.page is None and self.type == "page_template":
            raise Wrong("a Document Template has a page size, as the pages based on it have")
        if (self.theme is not None or self.side != "light") and self.type == "widget":
            raise Wrong("a widget has no theme of its own: it's drawn in the window's")
        for c in components:
            if c.box is None:
                continue
            if self.page is None:
                raise Wrong("component {id} has a place, but there's no page size", id=repr(c.id))
            if c.parent is not None:
                raise Wrong(
                    "component {id} has a place, but only what's on the page itself is placed",
                    id=repr(c.id),
                )

    @property
    def key(self) -> str:
        return f"{LAYOUT_PREFIX}{self.id}"

    def source(self, sid: str) -> DataSource | None:
        return next((s for s in self.sources if s.id == sid), None)

    def every_component(self) -> list[Component]:
        """Its own components and its pages', in order: ids are unique across them all, so a
        binding to a control names one wherever it is."""
        if not self.pages:
            return self.components
        return [*self.components, *(c for p in self.pages for c in p.components)]

    def holds(self) -> list[tuple[Component, str]]:
        """Its Widget and Repeat components that show a widget, each with that widget's key."""
        return [(c, c.widget) for c in self.every_component() if c.widget is not None]

    def templates(self) -> list[str]:
        """The Document Templates its pages are based on, by key, each once, in order."""
        return list(dict.fromkeys(p.template for p in self.pages if p.template))

    def secret_inputs(self, s: DataSource) -> set[str]:
        """The inputs of a data source that take a password control's value."""
        secret = {c.id for c in self.every_component() if c.type in SECRET_CONTROLS}
        return {k for k, b in s.inputs.items() if b.kind == "control" and b.component in secret}


def key_of(ref: str) -> str:
    """The layout key (`layout:<id>`) a key or a bare id names."""
    return f"{LAYOUT_PREFIX}{layout_id(ref)}"


class LayoutStore:
    """Layouts, one file each in `data/layouts/`."""

    def __init__(self, folder: Path):
        self.folder = folder

    def path(self, wid: str) -> Path:
        """Where the layout `wid` is kept, there or not."""
        return self._path(layout_id(wid))

    def _path(self, wid: str) -> Path:
        if not ID_PATTERN.fullmatch(wid):
            raise ValueError(f"invalid layout id {wid!r}")
        return self.folder / f"{wid}.json"

    def list(self) -> list[tuple[Layout, float]]:
        """Every readable layout, with when its file last changed."""
        out: list[tuple[Layout, float]] = []
        if not self.folder.is_dir():
            return out
        for path in sorted(self.folder.glob("*.json")):
            try:
                out.append((Layout.model_validate(read_json(path)), path.stat().st_mtime))
            except (ValidationError, OSError, ValueError):
                continue
        return out

    def get(self, wid: str) -> Layout | None:
        try:
            path = self._path(layout_id(wid))
        except ValueError:
            return None
        if not path.is_file():
            return None
        try:
            return Layout.model_validate(read_json(path))
        except (ValidationError, ValueError):
            return None

    def updated(self, wid: str) -> float | None:
        try:
            return self._path(layout_id(wid)).stat().st_mtime
        except (OSError, ValueError):
            return None

    def put(self, w: Layout) -> None:
        write_json(self._path(w.id), w.model_dump(mode="json"))

    def delete(self, wid: str) -> bool:
        path = self._path(layout_id(wid))
        if not path.is_file():
            return False
        path.unlink()
        return True


def info(w: Layout) -> dict[str, Any]:
    """A layout's fields as the editor and nodes see them (without what Operations adds)."""
    return w.model_dump(mode="json", exclude={"format", "version"})
