"""Saved workspaces (docs/library/assets.md#kinds): copies of the window's workspaces, tiled or
canvases, kept in `data/workspaces/` as the `workspace` kind, the shipped ones among them, which the
window's + offers. A saved workspace is data, not the window: nothing here changes the window's own
workspaces, which are its layout (docs/library/sharing/nodes-and-api.md#nodes)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from .. import saved_workspaces, sharing
from ..document import Asset
from ..names import clean_name, unique_name
from ..storage import ID_PATTERN, read_json
from .base import Cause, Invalid, NotFound, OperationsBase, describe, user
from .meta import own_meta

PREFIX = sharing.WORKSPACE_PREFIX
# What a saved workspace's own change may set, besides its asset metadata.
FIELDS = ("name", "icon", "icon_colour")


def _key(ws_id: str) -> str:
    return f"{PREFIX}{ws_id}"


class WorkspaceOps(OperationsBase):
    # ── Reading ───────────────────────────────────────────────────────────────

    def _saved_workspace(self, ref: str) -> dict[str, Any]:
        doc = self.workspaces.get(str(ref or ""))
        if doc is None:
            raise NotFound("no saved workspace {ref}", ref=repr(str(ref or "").strip()))
        return doc

    def workspace_info(self, doc: dict[str, Any]) -> dict[str, Any]:
        """A saved workspace's document as the window and nodes see it, with its key and when it
        last changed."""
        t = self.workspaces.updated(doc["id"]) or datetime.now(UTC).timestamp()
        return {
            **doc,
            "key": _key(doc["id"]),
            "updated": datetime.fromtimestamp(t, UTC).isoformat(),
        }

    def list_workspaces(self) -> list[dict[str, Any]]:
        """Workspaces to add to the window: every saved workspace, asset or not, the shipped ones
        seeded as workspace assets and imported ones too. Each is a workspace document with its
        `key`, `catalogue`, `description` and `asset` (the metadata, or null), and a canvas
        `canvas`."""
        return [
            {"catalogue": None, "description": "", "asset": None, **self.workspace_info(doc)}
            for doc, _ in self.workspaces.list()
        ]

    def get_workspace(self, ref: str) -> dict[str, Any]:
        return self.workspace_info(self._saved_workspace(ref))

    def workspace_assets(self) -> list[dict[str, Any]]:
        """Saved workspaces as the asset library and the Resource Manager list them, without
        their layout: each with `canvas`, whether it's a canvas."""
        out = []
        for doc, t in self.workspaces.list():
            out.append(
                {
                    "key": _key(doc["id"]),
                    "type": "workspace",
                    "id": doc["id"],
                    "name": doc["name"],
                    "icon": doc.get("icon") or "",
                    "canvas": saved_workspaces.is_canvas(doc),
                    **own_meta(doc),
                    "updated": datetime.fromtimestamp(t, UTC).isoformat(),
                }
            )
        return out

    def list_saved_workspaces(self) -> list[dict[str, Any]]:
        """Every saved workspace, by name, as `workspace_assets` lists them."""
        return sorted(self.workspace_assets(), key=lambda w: w["name"].lower())

    def workspace_meta(self, ref: str) -> Asset | None:
        """A saved workspace's asset metadata, its description and catalogue in it; None when it
        isn't an asset."""
        doc = self._saved_workspace(ref)
        if doc.get("asset") is None:
            return None
        own = {"description": doc.get("description") or "", "catalogue": doc.get("catalogue")}
        return Asset.model_validate({**doc["asset"], **own})

    # ── Saving ────────────────────────────────────────────────────────────────

    def _workspace_saved(
        self, doc: dict[str, Any], message: str, cause: Cause | None, action: str
    ) -> dict[str, Any]:
        try:
            kept = self.workspaces.put(doc)
        except sharing.PackageError as e:
            raise Invalid(str(e)) from e
        self._done(message, cause, workspace={"key": _key(kept["id"]), "name": kept["name"]})
        by = describe(cause or user())
        self._changed("workspaces", key=_key(kept["id"]), action=action, by=by)
        self._changed("assets")
        return self.workspace_info(kept)

    def _free_name(self, name: str, ws_id: str) -> str:
        """A name kept apart from the other saved workspaces' (Blender's `.001`), as an import's
        is."""
        taken = {d["name"] for d, _ in self.workspaces.list() if d["id"] != ws_id}
        return unique_name(name, taken)

    def save_workspace(
        self, workspace: dict[str, Any], cause: Cause | None = None, ws_id: str = ""
    ) -> dict[str, Any]:
        """Save a copy of a workspace, as the window holds it (its name, icon and area tree, or a
        canvas), as a new saved workspace, without its editors' content view state, as an export
        leaves it out (docs/library/sharing/exporting.md#what-exports-leave-out). Its description,
        catalogue and asset metadata are kept when given. With `ws_id`, it's saved under that id,
        to make one again when its delete is undone; otherwise it gets a new one. Returns it,
        with its key."""
        given = dict(workspace or {})
        if ws_id:
            if not ID_PATTERN.fullmatch(ws_id):
                raise Invalid("{id} isn't a workspace's id", id=repr(ws_id))
            if self.workspaces.get(ws_id) is not None:
                raise Invalid("there's a saved workspace {id} already", id=repr(ws_id))
        else:
            ws_id = self._new_workspace_id()
        try:
            shape = sharing.layout_without_content(given)
        except sharing.PackageError as e:
            raise Invalid(str(e)) from e
        name = self._free_name(clean_name(str(given.get("name") or ""), "Workspace"), ws_id)
        if given.get("asset"):
            given["asset"] = self._marked(None, given["asset"])
        doc = {**given, "id": ws_id, "name": name, **shape}
        doc.pop("root" if "canvas" in shape else "canvas", None)
        done = self._workspace_saved(doc, f"Saved the workspace “{name}”", cause, "created")
        self._join_made(cause, keys=[done["key"]])
        return done

    def _new_workspace_id(self) -> str:
        while True:
            new = f"ws_{uuid.uuid4().hex[:8]}"
            if self.workspaces.get(new) is None:
                return new

    def update_saved_workspace(
        self, ref: str, workspace: dict[str, Any], cause: Cause | None = None
    ) -> dict[str, Any]:
        """Write a saved workspace again from a workspace as the window holds it (Update Saved
        Workspace): its area tree or canvas and its icon replace the saved one's, without their
        content view state; its name, description, catalogue and asset metadata are kept."""
        was = self._saved_workspace(ref)
        given = dict(workspace or {})
        try:
            shape = sharing.layout_without_content(given)
        except sharing.PackageError as e:
            raise Invalid(str(e)) from e
        doc = {k: v for k, v in was.items() if k not in ("root", "canvas", *FIELDS[1:])}
        doc |= {k: given[k] for k in FIELDS[1:] if given.get(k)} | shape
        if sharing.workspace_document(doc) == was:
            return self.workspace_info(was)  # nothing changed, so nothing is recorded
        message = f"Updated the saved workspace “{was['name']}”"
        return self._workspace_saved(doc, message, cause, "updated")

    def update_workspace(
        self, ref: str, changes: dict[str, Any], cause: Cause | None = None
    ) -> dict[str, Any]:
        """Change a saved workspace: its `name` (Rename), `icon`, `icon_colour`, `description`,
        `catalogue`, or asset metadata (`asset`: false clears it, true or an object marks it,
        and its other fields change it while it's one), as a layout's are changed. Its layout
        changes only by Update Saved Workspace."""
        was = self._saved_workspace(ref)
        doc = dict(was)
        changes = dict(changes or {})
        if "asset" in changes:
            doc["asset"] = self._marked(doc.get("asset"), changes.pop("asset"))
        meta = {k: changes.pop(k) for k in list(changes) if k in Asset.model_fields}
        for k in ("description", "catalogue"):
            if k in meta:
                doc[k] = meta.pop(k)
        if meta and isinstance(asset := doc.get("asset"), dict):
            doc["asset"] = {**asset, **meta}
        for k in FIELDS:
            if k in changes:
                doc[k] = changes.pop(k)
        if changes:
            raise Invalid("a saved workspace has no {list}", list=", ".join(sorted(changes)))
        if "name" in doc and doc["name"] != was["name"]:
            name = clean_name(str(doc["name"] or ""))
            if not name:
                raise Invalid("a workspace needs a name")
            doc["name"] = self._free_name(name, was["id"])
        for k in ("icon", "icon_colour", "description", "catalogue"):
            if doc.get(k) in (None, ""):
                doc.pop(k, None)
        if doc.get("asset") is None:
            doc.pop("asset", None)
        if sharing.workspace_document(doc) == was:
            return self.workspace_info(was)
        renamed = doc["name"] != was["name"]
        message = (
            f"Renamed the saved workspace “{was['name']}” to “{doc['name']}”"
            if renamed
            else f"Changed the saved workspace “{doc['name']}”"
        )
        return self._workspace_saved(doc, message, cause, "updated")

    def delete_workspace(self, ref: str, cause: Cause | None = None) -> str:
        """Delete a saved workspace. The window's own workspaces stay as they are. Returns its
        key."""
        doc = self._saved_workspace(ref)
        self.workspaces.delete(doc["id"])
        key = _key(doc["id"])
        self._done(
            f"Deleted the saved workspace “{doc['name']}”",
            cause,
            workspace={"key": key, "name": doc["name"]},
        )
        self._changed("workspaces", key=key, action="deleted", by=describe(cause or user()))
        self._changed("assets")
        self._forget(key, cause=cause)
        return key

    # ── The window's workspaces, read from its saved layout ──────────────────

    def window_layout_saved(self, revision: str) -> None:
        """Announce that a window saved the layout (`api/window.py`), with its revision, so the
        other windows take it up before their next save
        (docs/editors/window/saving-and-undo.md#saving). View state: never in the log."""
        self._changed("window", action="saved", revision=revision, by=describe(user()))

    def _window_workspaces(self) -> list[dict[str, Any]]:
        spaces = read_json(self.paths.layout).get("workspaces")
        return [w for w in (spaces if isinstance(spaces, list) else []) if isinstance(w, dict)]

    def window_workspace_names(self) -> list[str]:
        """The names of the window's workspaces, as its saved layout has them, in order."""
        return [str(w["name"]) for w in self._window_workspaces() if w.get("name")]

    def _window_workspace(self, ref: str) -> dict[str, Any]:
        """One of the window's workspaces as its saved layout has it, by its id or its name in
        any case, as Show finds one."""
        ref = ref.strip()
        for ws in self._window_workspaces():
            wid, name = str(ws.get("id") or ""), str(ws.get("name") or "")
            if ref and (ref == wid or ref.casefold() == name.casefold()):
                return ws
        raise NotFound("the window has no workspace {ref}", ref=repr(ref))

    def save_window_workspace(
        self, ref: str, into: str = "", cause: Cause | None = None
    ) -> dict[str, Any]:
        """A copy of one of the window's workspaces, by its name or id, from the saved layout:
        saved as a new saved workspace, or with `into`, a saved one's key, written over that
        one as Update Saved Workspace does."""
        ws = self._window_workspace(ref)
        if into.strip():
            return self.update_saved_workspace(into, ws, cause)
        return self.save_workspace(ws, cause)
