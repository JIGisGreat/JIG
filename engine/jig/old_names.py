"""Names from before a rename, read up wherever they're read, so nothing saved or shared before
it stops working (F20d: the Widget Editor became the Layout Editor, and a widget a layout).

- A widget's key, `widget:<id>`, is a layout's, `layout:<id>`, and an asset library's
  `widget@<library>:<id>` is `layout@<library>:<id>`.
- A widget's format, `jig.widget`, is a layout's, `jig.layout`, and a package's `widgets` are its
  `layouts`.
- The Widget Editor's areas, editor type `widget`, are the Layout Editor's, `layout`, with their
  state's `widget` (what it shows) its `layout`, and their sidebar's Widget tab its Layout tab.

`upgraded` reads them up in any document, a key anywhere as a whole string; each store calls it
as it reads what may hold one. Any string that is exactly an old key is read up, a user's text
too (a String value or a note of just `widget:abc`); none is likely, so it isn't limited to the
fields that hold keys. Workflows' Widget nodes are read up as a format version
(`layout_nodes`)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

OLD_FORMAT = "jig.widget"
OLD_KIND = "widgets"
OLD_EDITOR = "widget"
_OLD_KEY = re.compile(r"^widget((?:@[a-z0-9][a-z0-9-]{0,31})?:[A-Za-z0-9_-]{1,64})$")


def moved(old: Path, new: Path) -> None:
    """A folder from before the rename moved to its new name, unless that's there already."""
    if old.is_dir() and not new.exists():
        old.rename(new)


def upgraded_key(value: str) -> str:
    """A widget's key as a layout's; anything else as it is."""
    m = _OLD_KEY.match(value)
    return f"layout{m.group(1)}" if m else value


def _area(d: dict[str, Any]) -> None:
    """An area, a layout's or a dashboard's area widget's, showing the Widget Editor, as one
    showing the Layout Editor."""
    if d.get("type") == OLD_EDITOR:
        d["type"] = "layout"
    for field in ("spaces", "settings"):
        held = d.get(field)
        if isinstance(held, dict) and OLD_EDITOR in held and "layout" not in held:
            held["layout"] = held.pop(OLD_EDITOR)
    space = (d.get("spaces") or {}).get("layout")
    if isinstance(space, dict):
        if "widget" in space and "layout" not in space:
            space["layout"] = space.pop("widget")
        if space.get("tab") == "widget":
            space["tab"] = "layout"
    # The Resource Manager's kinds hidden: widgets were a kind of their own.
    assets = (d.get("spaces") or {}).get("assets")
    if isinstance(assets, dict) and isinstance(assets.get("kinds_hidden"), list):
        assets["kinds_hidden"] = [
            "layout" if k == OLD_EDITOR else k for k in assets["kinds_hidden"]
        ]


def upgraded(doc: Any) -> Any:
    """`doc` with every old name read up, changed in place and returned. Walked with a stack, as
    a canvas's strokes nest deep."""
    stack = [doc]
    while stack:
        at = stack.pop()
        if isinstance(at, dict):
            if isinstance(at.get("spaces"), dict) and isinstance(at.get("type"), str):
                _area(at)
            for k, v in at.items():
                if isinstance(v, str):
                    if v.startswith("widget"):
                        at[k] = upgraded_key(v)
                elif isinstance(v, (dict, list)):
                    stack.append(v)
        elif isinstance(at, list):
            for i, v in enumerate(at):
                if isinstance(v, str):
                    if v.startswith("widget"):
                        at[i] = upgraded_key(v)
                elif isinstance(v, (dict, list)):
                    stack.append(v)
    return doc


def layout_nodes(doc: dict[str, Any]) -> dict[str, Any]:
    """Workflow format version 12 (`migrate.py`): the Widget nodes are the Layout nodes
    (`widgets.*` → `layouts.*`, docs/editors/layout-editor/the-editor.md#nodes), their Widget
    sockets Layout, List's Widgets Layouts and Update's Layout field Surface, and a widget's key
    anywhere in a node's values a layout's."""
    for group in (doc.get("groups") or {}).values():
        renamed: set[str] = set()
        for n in group.get("nodes") or []:
            if isinstance(n.get("values"), dict):
                upgraded(n["values"])
            if not str(n.get("type") or "").startswith("widgets."):
                continue
            n["type"] = "layouts." + n["type"].removeprefix("widgets.")
            renamed.add(n.get("id"))
            if isinstance(n.get("values"), dict):
                n["values"] = {_LAYOUT_SOCKETS.get(k, k): v for k, v in n["values"].items()}
            for f in (n.get("items") or {}).get("fields") or []:
                if isinstance(f, dict) and f.get("id") == "layout":
                    f["id"], f["name"] = "surface", "Surface"
        for lk in group.get("links") or []:
            for end in ("from", "to"):
                nid, sid = (lk.get(end) or [None, None])[:2]
                if nid in renamed and isinstance(sid, str) and sid in _LAYOUT_SOCKETS:
                    lk[end] = [nid, _LAYOUT_SOCKETS[sid]]
    return doc


_LAYOUT_SOCKETS = {"widget": "layout", "widgets": "layouts", "layout": "surface"}
