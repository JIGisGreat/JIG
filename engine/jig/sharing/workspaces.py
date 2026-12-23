"""A workspace's layout as it's shared (docs/library/sharing/README.md,
docs/editors/window/README.md): a tiled workspace's area tree, `root`, or a canvas's windows, notes,
annotations and view, `canvas` (docs/editors/window/canvases.md)."""

from __future__ import annotations

import json
import math
import re
from typing import Any

from pydantic import ValidationError

from ..document import THEME_COLOUR, Asset, Stroke
from ..references import ID
from ..storage import ID_PATTERN
from .kinds import ICON, WORKSPACE, WORKSPACE_VERSION, PackageError
from .views import without_content

# A saved workspace's key (docs/library/assets.md#kinds): `workspace:<id>`, a document in
# `data/workspaces/`. Show's `workspace:<id or name>` names a tab of the window instead: a saved
# workspace's id is its own, but for the shipped ones', which their start-up tabs share.
WORKSPACE_PREFIX = "workspace:"


def _number(value: Any, default: float) -> float:
    ok = isinstance(value, int | float) and not isinstance(value, bool) and math.isfinite(value)
    return float(value) if ok else default


def _name(name: Any) -> dict[str, str]:
    """A window's name, when it has one."""
    return {"name": name.strip()[:200]} if isinstance(name, str) and name.strip() else {}


def _unique(items: Any) -> list[dict[str, Any]]:
    """The dicts of a list with an id, each id once (the first), as the window draws them by id."""
    seen: set[str] = set()
    return [
        x
        for x in (items if isinstance(items, list) else [])
        if isinstance(x, dict)
        and x.get("id")
        and not (str(x["id"]) in seen or seen.add(str(x["id"])))
    ]


# A note's words, a text's size (the editor's least to most) and a pen's thickness (Blender's
# annotation range), as far as an import takes them.
_TEXT_MAX = 100_000
_SIZE_MIN, _SIZE_MAX = 6.0, 2000.0
_THICKNESS_MIN, _THICKNESS_MAX = 1.0, 10.0


def _frame(value: Any) -> dict[str, str]:
    """The frame a window or a note is in (docs/editors/window/canvas-items.md#frames-on-a-canvas),
    when it names one; `_in_frames` keeps it only if that's a frame of the canvas."""
    return {"frame": value} if isinstance(value, str) and value else {}


def _in_frames(items: list[dict[str, Any]], frames: set[str]) -> None:
    """Leave out each one's frame that isn't a frame of the canvas, or is itself."""
    for x in items:
        if x.get("frame") not in frames or x.get("frame") == x["id"]:
            x.pop("frame", None)


def _word(value: Any) -> dict[str, str]:
    """A short name a note or a pen is coloured by (a palette's), when it has one."""
    return {"colour": value[:32]} if isinstance(value, str) and value else {}


def _note(n: dict[str, Any]) -> dict[str, Any] | None:
    """A note, a text, a picture or a frame (docs/editors/window/canvas-items.md#notes-on-a-canvas)
    with only what the window reads; a picture with no image's reference is none."""
    kind = n.get("kind") if n.get("kind") in ("text", "picture", "frame") else None
    image = n.get("image")
    has_image = isinstance(image, str) and image.startswith("image:") and ID.fullmatch(image[6:])
    if kind == "picture" and not has_image:
        return None
    size = _number(n.get("size"), 0)
    return {
        "id": str(n["id"]),
        "x": _number(n.get("x"), 0),
        "y": _number(n.get("y"), 0),
        "w": max(1.0, _number(n.get("w"), 200)),
        "h": max(1.0, _number(n.get("h"), 160)),
        "text": n["text"][:_TEXT_MAX] if isinstance(n.get("text"), str) else "",
        **_word(n.get("colour")),
        **({"kind": kind} if kind else {}),
        **({"image": image} if kind == "picture" else {}),
        **({"size": min(max(size, _SIZE_MIN), _SIZE_MAX)} if kind == "text" and size > 0 else {}),
        **({"fixed": True} if kind == "text" and n.get("fixed") is True else {}),
        **_frame(n.get("frame")),
    }


def _stroke(s: dict[str, Any]) -> dict[str, Any] | None:
    """An annotation (docs/editors/annotations.md), as the Node Editor's are kept."""
    try:
        stroke = Stroke.model_validate(s)
    except ValidationError:
        return None
    if len(stroke.points) % 2 or not all(math.isfinite(p) for p in stroke.points):
        return None
    return stroke.model_dump(mode="json", exclude_none=True)


def _pen(pen: Any) -> dict[str, Any]:
    """What new strokes are drawn with, when it isn't the default."""
    if not isinstance(pen, dict):
        return {}
    thickness = _number(pen.get("thickness"), 0)
    kept = min(max(thickness, _THICKNESS_MIN), _THICKNESS_MAX)
    out = {**_word(pen.get("colour")), **({"thickness": kept} if thickness > 0 else {})}
    return {"pen": out} if out else {}


def _order(order: Any, ids: set[str]) -> list[str]:
    """The stack's order (docs/editors/window/canvas-items.md#order-on-a-canvas): the ids of windows
    and notes kept, each once, back to front."""
    seen: set[str] = set()
    return [
        x
        for x in (order if isinstance(order, list) else [])
        if isinstance(x, str) and x in ids and not (x in seen or seen.add(x))
    ]


def _area(leaf: Any) -> dict[str, Any]:
    """The canvas's own area (its header, Editor Settings and view options), when it is one."""
    if not isinstance(leaf, dict) or leaf.get("kind") != "area" or leaf.get("type") != "canvas":
        return {}
    if not isinstance(leaf.get("id"), str):
        return {}
    return {"area": leaf}


def _canvas(canvas: Any) -> dict[str, Any] | None:
    """A canvas with only what the window reads: windows with an id, a rectangle, an area tree
    and maybe a name each (and `widget`, a widget placed on the plane), its notes, the frame
    each is in, the order
    they're stacked in, its annotations and their pen, its own area (a `canvas` one),
    and the view. A window, note or stroke whose id another before it has is left out, since
    the window draws them by id. One with nothing on it is still a canvas (c858). None if it
    isn't one."""
    if not isinstance(canvas, dict) or not isinstance(canvas.get("windows"), list):
        return None
    windows = [
        {
            "id": str(w["id"]),
            "x": _number(w.get("x"), 0),
            "y": _number(w.get("y"), 0),
            "w": max(1.0, _number(w.get("w"), 800)),
            "h": max(1.0, _number(w.get("h"), 600)),
            "root": w["root"],
            **_name(w.get("name")),
            **({"widget": True} if w.get("widget") is True else {}),
            **_frame(w.get("frame")),
        }
        for w in _unique(
            [
                w
                for w in canvas["windows"]
                if isinstance(w, dict) and isinstance(w.get("root"), dict)
            ]
        )
    ]
    notes = [x for n in _unique(canvas.get("notes")) if (x := _note(n))]
    _in_frames([*windows, *notes], {n["id"] for n in notes if n.get("kind") == "frame"})
    strokes = [x for s in _unique(canvas.get("strokes")) if (x := _stroke(s))]
    order = _order(canvas.get("order"), {x["id"] for x in [*windows, *notes]})
    view = canvas.get("view")
    if not isinstance(view, dict):
        view = {}
    return {
        "windows": windows,
        **({"notes": notes} if notes else {}),
        **({"strokes": strokes} if strokes else {}),
        **({"order": order} if order else {}),
        **_pen(canvas.get("pen")),
        **_area(canvas.get("area")),
        "view": {
            "x": _number(view.get("x"), 0),
            "y": _number(view.get("y"), 0),
            "zoom": min(4.0, max(0.05, _number(view.get("zoom"), 1))),
        },
    }


def workspace_layout(ws: dict[str, Any]) -> dict[str, Any]:
    """`{"root": …}` or `{"canvas": …}`: what a workspace is laid out as. Raises if neither."""
    canvas = _canvas(ws.get("canvas"))
    if canvas is not None:
        return {"canvas": canvas}
    if isinstance(ws.get("root"), dict):
        return {"root": ws["root"]}
    raise PackageError("a workspace needs an id and areas")


def layout_without_content(ws: dict[str, Any]) -> dict[str, Any]:
    """The workspace's layout without its editors' content view state, each window's too
    (docs/library/sharing/exporting.md#what-exports-leave-out)."""
    shape = workspace_layout(ws)
    if "root" in shape:
        return {"root": without_content(shape["root"])}
    canvas = shape["canvas"]
    windows = [{**w, "root": without_content(w["root"])} for w in canvas["windows"]]
    area = {"area": without_content(canvas["area"])} if "area" in canvas else {}
    return {"canvas": {**canvas, "windows": windows, **area}}


def _meta(ws: dict[str, Any]) -> dict[str, Any]:
    """A saved workspace's description and catalogue, its own asset or not, and the rest of
    its asset metadata while it's an asset (docs/library/assets.md#kinds), as a layout keeps
    them: only what it has, so a workspace from the window has none."""
    out: dict[str, Any] = {}
    if isinstance(ws.get("description"), str) and ws["description"]:
        out["description"] = ws["description"]
    if isinstance(ws.get("catalogue"), str) and ws["catalogue"]:
        out["catalogue"] = ws["catalogue"]
    if isinstance(ws.get("asset"), dict):
        try:
            asset = Asset.model_validate(ws["asset"]).model_dump(mode="json")
        except ValidationError:
            asset = Asset().model_dump(mode="json")
        # Its description and catalogue are its own, above.
        for k in ("description", "catalogue"):
            if (v := asset.pop(k)) and k not in out:
                out[k] = v
        out["asset"] = asset
    return out


def workspace_document(ws: dict[str, Any]) -> dict[str, Any]:
    """A workspace as a document: its name, icon and area tree, or a canvas's windows
    (docs/library/sharing/README.md), and a saved one's description, catalogue and asset
    metadata."""
    if not ws.get("id"):
        raise PackageError("a workspace needs an id and areas")
    shape = workspace_layout(ws)
    icon = ws.get("icon")
    colour = ws.get("icon_colour")
    return {
        "format": WORKSPACE,
        "version": WORKSPACE_VERSION,
        "id": str(ws["id"]),
        "name": str(ws.get("name") or "Workspace"),
        **({"icon": icon} if isinstance(icon, str) and ICON.fullmatch(icon) else {}),
        **(
            {"icon_colour": colour}
            if isinstance(colour, str) and re.fullmatch(THEME_COLOUR, colour)
            else {}
        ),
        **_meta(ws),
        **shape,
    }


def workspace_workflows(doc: Any) -> set[tuple[str, str]]:
    """The saved workflows a workspace's node editors show, as (kind, id), as Export Workspace
    carries them: a node editor names its workflow by its id alone, not by key. Walked with a
    stack, the canvas's windows too."""
    found: set[tuple[str, str]] = set()
    stack = [doc]
    while stack:
        v = stack.pop()
        if isinstance(v, dict):
            if v.get("kind") == "area" and v.get("type") == "node":
                space = (v.get("spaces") or {}).get("node")
                wid = space.get("workflow") if isinstance(space, dict) else None
                if isinstance(wid, str) and ID_PATTERN.fullmatch(wid):
                    found.add(("workflows", wid))
            stack.extend(v.values())
        elif isinstance(v, list):
            stack.extend(v)
    return found


def live_editors(doc: Any) -> list[dict[str, Any]]:
    """The node editors' states in a workspace (or a window's layout) with Live on, which runs
    the workflow they show as soon as they're shown
    (docs/graph/execution/caching-and-live-runs.md#live-runs), whichever editor their area shows
    now. Walked with a stack."""
    found: list[dict[str, Any]] = []
    stack = [doc]
    while stack:
        v = stack.pop()
        if isinstance(v, dict):
            spaces = v.get("spaces")
            node = spaces.get("node") if isinstance(spaces, dict) else None
            if isinstance(node, dict) and node.get("live"):
                found.append(node)
            stack.extend(v.values())
        elif isinstance(v, list):
            stack.extend(v)
    return found


def without_live(doc: Any) -> tuple[Any, int]:
    """A workspace or layout as it arrives, its node editors' Live off, and how many were on."""
    if not live_editors(doc):
        return doc, 0
    doc = json.loads(json.dumps(doc))
    found = live_editors(doc)
    for space in found:
        space["live"] = False
    return doc, len(found)
