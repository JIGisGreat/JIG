"""The window's layout file (`layout.json`), read for the editor, and set aside, never silently
replaced, when it can't be used (docs/editors/window/workspaces.md#a-layout-that-cant-be-read)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from . import revisions
from .storage import write_json

# How deep the layout's JSON may nest. A tree of splits nests two levels a split, so this is
# about a hundred areas in a row, far past any window; past it the JSON can't be served on
# (Python's own limits stop at about 1,000) and the window never loads.
MAX_NESTING = 400


def nesting(doc: Any) -> int:
    """How deep `doc`'s lists and objects nest, counted with a stack."""
    deepest = 0
    stack: list[tuple[Any, int]] = [(doc, 1)]
    while stack:
        at, depth = stack.pop()
        if isinstance(at, dict):
            kids = at.values()
        elif isinstance(at, list):
            kids = at
        else:
            continue
        deepest = max(deepest, depth)
        stack.extend((k, depth + 1) for k in kids if isinstance(k, dict | list))
    return deepest


def set_aside(path: Path) -> str | None:
    """Copy the layout file to one beside it, `layout.json.bad`, then `.bad-2` and so on, so an
    earlier one is never written over. Returns the copy's name, None if there's no file."""
    if not path.is_file():
        return None
    copy = path.with_name(path.name + ".bad")
    n = 1
    while copy.exists():
        n += 1
        copy = path.with_name(f"{path.name}.bad-{n}")
    shutil.copy2(path, copy)
    return copy.name


def read(path: Path) -> dict[str, Any]:
    """The layout as the editor is given it: `{}` when there's none. A file that's there but
    isn't a JSON object (a half-written one from a crash, a hand edit gone wrong) is set aside
    and `{"set_aside": <the copy's name>}` says so, so the editor starts again from the startup
    layout and tells the user where theirs is."""
    try:
        text = path.read_text()
    except FileNotFoundError:
        return {}
    except OSError:
        return {}
    try:
        data = json.loads(text)
    except (ValueError, RecursionError):
        data = None
    if isinstance(data, dict) and nesting(data) <= MAX_NESTING:
        return data
    kept = set_aside(path)
    return {"set_aside": kept} if kept else {}


def write(path: Path, layout: dict[str, Any]) -> str:
    """Write the layout, under `revisions.held` as every whole document's write is
    (docs/architecture/operations/how-it-works.md#whole-document-writes). Its new revision."""
    with revisions.held:
        write_json(path, layout)
        return revisions.of_file(path)
