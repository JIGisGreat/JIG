"""Dashboards (docs/editors/dashboard/README.md): a grid of placements, each a workflow form (a
workflow asset's inputs, a Run button and its outputs) and a widget (the Layout Editor's widgets);
and a background picture with dim, blur and a stack of effects over it.

A dashboard is a document in `data/dashboards/<id>.json`, key `dashboard:<id>`, with its pictures
in `data/dashboards/<id>/`. It doesn't have to be an asset to be used
(docs/library/assets.md#what-assets-are-for). `Operations` holds the operations over them; this
module holds the model and the store.
"""

from __future__ import annotations

import copy
import shutil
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

from . import revisions
from .bindings import Binding, only
from .dashboard_background import Background
from .dashboard_logic import LogicNode
from .dashboard_wires import Action, named, unwired, without_params
from .document import Asset
from .layout_interface import Parameter
from .messages import Message, Wrong
from .old_names import upgraded
from .storage import ID_PATTERN, copy_picture, picture_in, read_json, sweep_pictures, write_json

DASHBOARD_FORMAT = "jig.dashboard"
DASHBOARD_PREFIX = "dashboard:"

# Its pictures, files in the dashboard's own folder.
PICTURES = ("background",)

MAX_COLUMNS = 48
# The lowest row a placement may start on, and the most rows it may take: what's past them is
# brought back, so an agent's very tall placement can't make finding room walk millions of rows.
# One brought back onto another goes under it instead (`_below`).
MAX_ROW = 10_000
MAX_ROWS = 1_000
# An area widget's source: the placement holds an editor (`area`) instead of running something.
AREA_SOURCE = "area"
# A workflow form's height, in rows, when none is given: tall enough for a few fields and their
# results. The editor's placing.svelte.ts places one the same height (a test holds them together).
FORM_ROWS = 5
# How much an area widget's editor state may hold, as JSON, so view state can't bloat a dashboard.
MAX_AREA_BYTES = 256_000
# The shortest a timer may be, so a dashboard can't flood the queue.
MIN_EVERY = 10


def _short_id() -> str:
    return uuid.uuid4().hex[:8]


class PlacementArea(BaseModel):
    """An area widget's editor (docs/editors/dashboard/placements.md#area-widgets): the editor type
    and, as a layout's area keeps them, its state and Editor Settings per editor type. The editor
    owns what's inside them; the engine only keeps them."""

    type: str = "info"
    spaces: dict[str, dict[str, Any]] = Field(default_factory=dict)
    settings: dict[str, dict[str, Any]] = Field(default_factory=dict)

    @field_validator("type")
    @classmethod
    def _type(cls, v: str) -> str:
        if not v.isascii() or not v.isalpha() or not v.islower() or len(v) > 32:
            raise ValueError(f"invalid editor type {v!r}")
        return v

    @model_validator(mode="after")
    def _size(self) -> PlacementArea:
        if len(self.model_dump_json()) > MAX_AREA_BYTES:
            raise ValueError("an area widget's editor state is too large")
        return self


class Placement(BaseModel):
    """One thing on the grid: a workflow form (a workflow asset's key, `lib:<workflow>:<group>`),
    an area widget (`area`, with the editor in `area`) or a widget (`layout:<id>`),
    with where it is, in grid cells, and its own settings."""

    id: str = Field(default_factory=_short_id)
    source: str
    x: int = Field(default=0, ge=0)
    y: int = Field(default=0, ge=0)
    w: int = Field(default=4, ge=1)
    h: int = Field(default=3, ge=1)
    # Shown in its header; empty shows the source's name.
    title: str = ""
    # The workflow's Group Input values, by socket id.
    values: dict[str, Any] = Field(default_factory=dict)
    # A workflow form shows its inputs as fields; without, only its results and Run.
    inputs: bool = True
    # Its header (title, Run or Refresh) outside Edit mode; without, it sits on the dashboard as
    # an editor does, its right-click still offering them
    # (docs/editors/dashboard/dashboards.md#layout). An area widget's shows only with a title.
    header: bool = True
    # When it runs by itself (docs/editors/layout-editor/layout-document.md): only when asked,
    # when the dashboard is shown, or every `every` seconds while it's shown.
    update: Literal["manual", "load", "timer"] = "manual"
    every: int = Field(default=300, ge=MIN_EVERY)
    # Keep Results: a workflow form's last results kept past the session (`dashboard_results.py`).
    keep_results: bool = False
    # An area widget's editor; only with the `area` source.
    area: PlacementArea | None = None
    # Wires (docs/editors/dashboard/apps.md): its inputs bound to other
    # placements' outputs or the dashboard's parameters, by input socket id, over `values`; and
    # what its events do to others.
    bindings: dict[str, Binding] = Field(default_factory=dict)
    actions: list[Action] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def _form_height(cls, data: Any) -> Any:
        # Placed without a height, a workflow form gets a form's, not a widget's.
        if isinstance(data, dict) and "h" not in data:
            source = data.get("source")
            area = source == AREA_SOURCE or str(source).startswith("layout:")
            if isinstance(source, str) and not area:
                return {**data, "h": FORM_ROWS}
        return data

    @field_validator("id")
    @classmethod
    def _id(cls, v: str) -> str:
        if not ID_PATTERN.fullmatch(v):
            raise ValueError(f"invalid placement id {v!r}")
        return v

    @field_validator("bindings")
    @classmethod
    def _bindings(cls, v: dict[str, Binding]) -> dict[str, Binding]:
        only(v.values(), ("placement", "param"), Message("a placement's input"))
        return v

    @model_validator(mode="after")
    def _area(self) -> Placement:
        if self.source == AREA_SOURCE:
            self.area = self.area or PlacementArea()
        else:
            self.area = None
        if self.source == AREA_SOURCE or self.source.startswith("layout:"):
            self.keep_results = False  # a form's alone
        return self


class Dashboard(BaseModel):
    format: Literal["jig.dashboard"] = DASHBOARD_FORMAT
    version: Literal[1] = 1
    id: str = Field(default_factory=lambda: uuid.uuid4().hex)
    name: str = "Dashboard"
    description: str = ""
    # The catalogue it's filed in, asset or not (docs/library/assets.md#catalogues).
    catalogue: str | None = None
    icon: str | None = None
    # The grid: how many columns share its width, how tall a row is and the space between
    # placements, in pixels.
    columns: int = Field(default=12, ge=1, le=MAX_COLUMNS)
    row_height: int = Field(default=64, ge=24, le=400)
    gap: int = Field(default=8, ge=0, le=64)
    placements: list[Placement] = Field(default_factory=list)
    background: Background = Field(default_factory=Background)
    # Keep Author's State: what a viewer changes (area widgets' editors, forms' typed values)
    # lasts their session, and only Edit mode and Save as Author's State save it
    # (docs/editors/dashboard/apps.md#the-authors-state).
    keep_author: bool = False
    # Its interface (docs/editors/dashboard/apps.md#a-dashboards-parameters): parameters, as a
    # widget's, that its placements' inputs are bound to, given where it's shown.
    parameters: list[Parameter] = Field(default_factory=list)
    # Its wiring's logic nodes (docs/editors/dashboard/wiring.md#logic-in-the-wiring), between its
    # placements, by ids they share with the placements.
    logic: list[LogicNode] = Field(default_factory=list)
    # The rest of the asset metadata while it's an asset; None when it isn't. Its description and
    # catalogue are its own, above, as an agent's are.
    asset: Asset | None = None

    @model_validator(mode="before")
    @classmethod
    def _old_names(cls, v: Any) -> Any:
        # A widget's key and the Layout Editor's areas from before F20d (`old_names.py`).
        return upgraded(copy.deepcopy(v)) if isinstance(v, dict) else v

    @field_validator("id")
    @classmethod
    def _id(cls, v: str) -> str:
        if not ID_PATTERN.fullmatch(v):
            raise ValueError(f"invalid dashboard id {v!r}")
        return v

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        return v.strip() or "Dashboard"

    @model_validator(mode="after")
    def _fit(self) -> Dashboard:
        # Every placement inside the grid's width and its rows, and ids unique.
        seen: set[str] = set()
        brought: list[Placement] = []
        for p in self.placements:
            p.w = min(p.w, self.columns)
            p.x = min(p.x, self.columns - p.w)
            p.h = min(p.h, MAX_ROWS)
            if p.y > MAX_ROW:
                p.y = MAX_ROW
                brought.append(p)
            while p.id in seen:
                p.id = _short_id()
            seen.add(p.id)
        for p in brought:
            _below(p, self.placements)
        for n in self.logic:
            while n.id in seen:
                n.id = _short_id()
            seen.add(n.id)
        if self.asset is not None and (self.asset.description or self.asset.catalogue):
            self.asset = self.asset.model_copy(update={"description": "", "catalogue": None})
        return self

    @model_validator(mode="after")
    def _wired(self, info: ValidationInfo) -> Dashboard:
        # Wires to placements or parameters removed (`removed` and `removed_parameters` in the
        # context, as Update Dashboard gives them) go with them; any other to a placement or a
        # parameter that isn't here is refused.
        context = info.context or {}
        gone: set[str] = set(context.get("removed") or ())
        dropped: set[str] = set(context.get("removed_parameters") or ())
        placed = {p.id for p in self.placements}
        here = placed | {n.id for n in self.logic}
        params = [q.id for q in self.parameters]
        if len(set(params)) < len(params):
            raise Wrong("two of its parameters have the same id")
        for n in self.logic:
            if gone:
                n.bindings, _ = unwired(n.bindings, [], gone)
            if dropped:
                n.bindings, _ = without_params(n.bindings, [], dropped)
        for p in [*self.placements, *self.logic]:
            if isinstance(p, Placement):
                if gone:
                    p.bindings, p.actions = unwired(p.bindings, p.actions, gone)
                if dropped:
                    p.bindings, p.actions = without_params(p.bindings, p.actions, dropped)
                for a in p.actions:
                    if a.placement not in placed and a.placement in here:
                        raise Wrong("an event acts on placements, not on a logic node")
            for pid in sorted(named(p.bindings, p.actions) - here):
                raise Wrong("a wire names {placement}, which isn't on the dashboard", placement=pid)
            for q in sorted(named(p.bindings, p.actions, "param") - set(params)):
                raise Wrong(
                    "a wire names the parameter {param}, which the dashboard hasn't", param=q
                )
        return self

    @property
    def key(self) -> str:
        return f"{DASHBOARD_PREFIX}{self.id}"

    def placement(self, pid: str) -> Placement | None:
        return next((p for p in self.placements if p.id == pid), None)

    def wired(self) -> list[Placement | LogicNode]:
        """What wires join: its placements and its logic nodes."""
        return [*self.placements, *self.logic]


def _below(p: Placement, placements: list[Placement]) -> None:
    """A placement brought back to `MAX_ROW` that lands on another goes down to the first row
    there it lands on nothing: the rows the others in its columns take, in order, walked once,
    never the grid's rows one by one."""
    taken = sorted(
        (q.y, q.y + q.h) for q in placements if q is not p and q.x < p.x + p.w and p.x < q.x + q.w
    )
    for top, bottom in taken:
        if bottom <= p.y:
            continue
        if top >= p.y + p.h:
            break
        p.y = bottom


def dashboard_id(key: str) -> str:
    """The id a dashboard key (`dashboard:<id>`) or a bare id names."""
    return key.strip().removeprefix(DASHBOARD_PREFIX)


class DashboardStore:
    """Dashboards, one file each in `data/dashboards/`, and a folder each beside it for their
    pictures. A deleted dashboard's folder is kept in `.deleted/` until the engine restarts, so
    undoing the delete brings its picture back, as with agents."""

    def __init__(self, folder: Path):
        self.folder = folder

    def _path(self, did: str) -> Path:
        if not ID_PATTERN.fullmatch(did):
            raise ValueError(f"invalid dashboard id {did!r}")
        return self.folder / f"{did}.json"

    def path(self, did: str) -> Path:
        """Where the dashboard's document is, saved or not."""
        return self._path(dashboard_id(did))

    def files(self, did: str) -> Path:
        """The dashboard's own folder, for its pictures."""
        return self._path(dashboard_id(did)).with_suffix("")

    def _deleted(self, did: str) -> Path:
        return self.folder / ".deleted" / did

    def list(self) -> list[tuple[Dashboard, float]]:
        """Every readable dashboard, with when its file last changed."""
        out: list[tuple[Dashboard, float]] = []
        if not self.folder.is_dir():
            return out
        for path in sorted(self.folder.glob("*.json")):
            try:
                out.append((Dashboard.model_validate(read_json(path)), path.stat().st_mtime))
            except (ValidationError, OSError):
                continue
        return out

    def get(self, did: str) -> Dashboard | None:
        try:
            path = self._path(dashboard_id(did))
        except ValueError:
            return None
        if not path.is_file():
            return None
        try:
            return Dashboard.model_validate(read_json(path))
        except ValidationError:
            return None

    def updated(self, did: str) -> float | None:
        try:
            return self._path(dashboard_id(did)).stat().st_mtime
        except (OSError, ValueError):
            return None

    def revision(self, did: str) -> str:
        """The saved document's revision (`revisions.py`), `""` if there's none."""
        try:
            return revisions.of_file(self._path(dashboard_id(did)))
        except ValueError:
            return ""

    def put(self, d: Dashboard) -> None:
        # Under `held`, as every write is, so none lands between another's revision check and its
        # write (docs/architecture/operations/how-it-works.md#whole-document-writes).
        path = self._path(d.id)
        kept = self._deleted(d.id)
        with revisions.held:
            if not path.exists() and kept.is_dir() and not self.files(d.id).exists():
                kept.rename(self.files(d.id))
            write_json(path, d.model_dump(mode="json"))

    def delete(self, did: str) -> bool:
        did = dashboard_id(did)
        path = self._path(did)
        with revisions.held:
            if not path.is_file():
                return False
            path.unlink()
        own = self.files(did)
        if own.is_dir():
            kept = self._deleted(did)
            shutil.rmtree(kept, ignore_errors=True)
            kept.parent.mkdir(parents=True, exist_ok=True)
            own.rename(kept)
        return True

    def add_picture(self, did: str, source: Path) -> str:
        return copy_picture(self.files(did), "background", source)

    def picture(self, did: str, name: str) -> Path | None:
        return picture_in(self.files(did), name)

    def sweep(self) -> None:
        """At start-up: forget deleted dashboards' folders and pictures none shows any more."""
        shutil.rmtree(self.folder / ".deleted", ignore_errors=True)
        for d, _ in self.list():
            sweep_pictures(self.files(d.id), PICTURES, {d.background.picture})


def info(d: Dashboard) -> dict[str, Any]:
    """A dashboard's fields as the editor and nodes see them (without what Operations adds)."""
    return d.model_dump(mode="json", exclude={"format", "version"})
