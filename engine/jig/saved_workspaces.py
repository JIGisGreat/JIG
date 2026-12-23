"""Saved workspaces (docs/library/assets.md#kinds): copies of the window's workspaces, tiled or
canvases, one document each in `data/workspaces/`, key `workspace:<id>`, asset or not. A saved
one is a copy, not the tab: the window's workspaces are its layout (`config/layout.json`), which
nothing here changes. Imported workspaces are saved ones too.

A document is a workspace document as a package carries it (`sharing.workspace_document`): its
id, name, icon and area tree or canvas, with its description and catalogue, and `asset` while
it's an asset, as a layout keeps them."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from . import old_names, sharing
from .storage import read_json, safe_name, write_json


def file_name(ws_id: str) -> str:
    """The file a workspace is kept in, by its id, as imports have always named it."""
    return f"{safe_name(ws_id)}.json"


def workspace_id(ref: str) -> str:
    """The id a key (`workspace:<id>`) or a bare id names."""
    return ref.strip().removeprefix(sharing.WORKSPACE_PREFIX)


def read(path: Path) -> dict[str, Any] | None:
    """A saved workspace's document as it's kept, or None if it isn't one."""
    doc = read_json(path)
    if doc.get("format") != sharing.WORKSPACE or not doc.get("id"):
        return None
    try:
        return sharing.workspace_document(old_names.upgraded(doc))
    except (sharing.PackageError, ValueError, TypeError):
        return None


class WorkspaceStore:
    """Saved workspaces, one file each in `data/workspaces/`."""

    def __init__(self, folder: Path):
        self.folder = folder

    def _path(self, ws_id: str) -> Path:
        return self.folder / file_name(workspace_id(ws_id))

    def list(self) -> list[tuple[dict[str, Any], float]]:
        """Every readable saved workspace, with when its file last changed."""
        out: list[tuple[dict[str, Any], float]] = []
        if not self.folder.is_dir():
            return out
        for path in sorted(self.folder.glob("*.json")):
            try:
                doc = read(path)
                if doc is not None:
                    out.append((doc, path.stat().st_mtime))
            except (OSError, ValueError):
                continue
        return out

    def get(self, ref: str) -> dict[str, Any] | None:
        if not workspace_id(ref):
            return None
        path = self._path(ref)
        return read(path) if path.is_file() else None

    def updated(self, ref: str) -> float | None:
        try:
            return self._path(ref).stat().st_mtime
        except OSError:
            return None

    def put(self, doc: dict[str, Any]) -> dict[str, Any]:
        """Write a workspace, made a document as a package carries it. Returns what's kept."""
        kept = sharing.workspace_document(doc)
        write_json(self._path(kept["id"]), kept)
        return kept

    def delete(self, ref: str) -> bool:
        path = self._path(ref)
        if not path.is_file():
            return False
        path.unlink()
        return True


def is_canvas(doc: dict[str, Any]) -> bool:
    """Whether a workspace is a canvas (docs/editors/window/canvases.md) rather than
    tiled: one kind, told apart by its document."""
    return isinstance(doc.get("canvas"), dict)
