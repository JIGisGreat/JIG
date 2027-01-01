"""Endpoints: workflows, assets, catalogues and links. Thin adapters over `Operations`
(docs/architecture/operations/README.md)."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi import HTTPException as APIError
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel

from .. import revisions
from ..document import Asset, Workflow
from ..library import parse_key
from ..operations import CLIENT, unlock_workflow
from ..storage import InvalidId
from .common import Engine, aop, op, the_users_only


class UnlockRequest(BaseModel):
    # Set by the editor once the user has confirmed.
    confirm: bool = False


class StateReset(BaseModel):
    """Which of a workflow's zone states to reset: a zone's (its Output's path), one
    key's, or null for every one (docs/graph/zones/kinds.md#the-state-kept)."""

    zone: str | None = None
    key: str | None = None


class PreviewPicture(BaseModel):
    # A picture file, relative to the files folder, or an image reference.
    path: str


class LinkRequest(BaseModel):
    # The workflow the links are used in: a key back into it is its own local group.
    workflow: str
    keys: list[str]


class AssetDescribe(BaseModel):
    key: str
    # The editor's unsaved document: a workflow's whole, or another kind's changed fields.
    draft: dict[str, Any] | None = None


class ResourceCatalogue(BaseModel):
    key: str
    catalogue: str | None = None


class NewCatalogue(BaseModel):
    path: str
    # Pick a free name ("Catalogue.001") if the path is taken, rather than returning that one.
    unique: bool = False
    # Make it with this id: bringing back a deleted catalogue (undo), so its assets find it again.
    id: str | None = None


class CataloguePatch(BaseModel):
    """Rename a catalogue, or move it (`parent`: a catalogue id, or null for the top)."""

    name: str | None = None
    parent: str | None = None


class GroupPatch(BaseModel):
    """Changes to a group of a saved workflow: a name, or its asset
    metadata (null clears the asset). Only the fields sent change."""

    name: str | None = None
    asset: Asset | None = None


class GroupMove(BaseModel):
    """Move to New Workflow: the new workflow's name (empty: the group's) and its asset metadata."""

    name: str = ""
    asset: Asset | None = None


def add(app: FastAPI, e: Engine) -> None:
    ops = e.ops
    library = e.library

    @app.get("/api/workflows")
    def list_workflows() -> list[dict]:
        return ops.list_workflows()

    @app.get("/api/workflows/{wf_id}")
    def get_workflow(wf_id: str, response: Response) -> dict:
        # Its revision, which a save sends back as `expect`, taken before the read so a write
        # between the two only makes the next save ask. A header, so the document is still what
        # a save takes.
        response.headers["x-revision"] = ops.store.revision(wf_id)
        return op(ops.get_workflow, wf_id)

    @app.get("/api/targets/{key}")
    def get_target(key: str) -> dict:
        """What a workflow key runs: its name, inputs and outputs, or why it's missing; a node's
        too, as `node:<type>`. For an unsaved widget's data source
        (docs/editors/layout-editor/the-editor.md#saving)."""
        return ops.source_target(key)

    @app.put("/api/workflows/{wf_id}")
    def put_workflow(wf_id: str, workflow: Workflow, expect: str | None = None) -> dict:
        if workflow.id != wf_id:
            raise APIError(400, "workflow id does not match the URL")
        # False: it was saved already, so nothing was written (docs/architecture/logging.md#saves).
        # The revision is read before the lock is let go, so it's this save's, never a later one's.
        with revisions.held:
            saved = op(ops.save_workflow, workflow, expect=expect)
            return {"ok": True, "saved": saved, "revision": ops.store.revision(wf_id)}

    @app.delete("/api/workflows/{wf_id}")
    def delete_workflow(wf_id: str) -> dict:
        op(ops.delete_workflow, wf_id)
        return {"ok": True}

    @app.post("/api/workflows/{wf_id}/lock")
    def lock_workflow(wf_id: str) -> dict:
        with revisions.held:
            changed = op(ops.lock_workflow, wf_id)
            return {"ok": True, "changed": changed, "revision": ops.store.revision(wf_id)}

    @app.get("/api/workflows/{wf_id}/zone-state")
    async def list_zone_state(
        wf_id: str, zone: str | None = None, limit: int | None = None, start: int = 0
    ) -> dict:
        return await aop(ops.list_zone_state, wf_id, zone, limit, start)

    @app.post("/api/workflows/{wf_id}/zone-state/reset")
    async def reset_zone_state(wf_id: str, body: StateReset) -> dict:
        reset = await aop(ops.reset_zone_state, wf_id, body.zone, body.key)
        return {"ok": True, "reset": reset}

    @app.post("/api/workflows/{wf_id}/unlock")
    def unlock(wf_id: str, body: UnlockRequest, request: Request) -> dict:
        """Only the editor's Unlock, signed in, after asking the user
        (docs/graph/model.md#locked-workflows)."""
        the_users_only(request, "unlock a workflow")
        if not body.confirm or CLIENT.get() is None:
            raise APIError(400, "unlocking needs the editor's confirmation")
        with revisions.held:
            changed = op(unlock_workflow, ops, wf_id)
            return {"ok": True, "changed": changed, "revision": ops.store.revision(wf_id)}

    # ── Assets and links (docs/graph/groups.md#linked-workflows, docs/library/assets.md) ──

    @app.get("/api/assets")
    def assets() -> dict:
        return {"assets": ops.list_assets(), "catalogues": ops.list_catalogues()}

    @app.post("/api/assets/describe")
    async def describe_asset(body: AssetDescribe) -> dict:
        """Describe Asset run over an asset, its draft given back unsaved
        (docs/library/assets.md#drafting-a-description)."""
        return await aop(ops.describe_asset, body.key, body.draft)

    @app.post("/api/previews")
    async def add_preview(body: PreviewPicture) -> dict:
        """A picture kept as an asset's preview, for its metadata to name
        (docs/library/assets.md#previews)."""
        return await aop(ops.add_preview, body.path)

    @app.post("/api/previews/upload")
    async def upload_preview(request: Request) -> dict:
        """Generate Preview's drawing: the body is its bytes."""
        return await aop(ops.add_preview_bytes, await request.body())

    @app.get("/api/previews/{name}")
    def preview_picture(name: str) -> FileResponse:
        return FileResponse(
            op(ops.preview_picture, name),
            media_type="image/webp",
            headers={"cache-control": "private, max-age=31536000, immutable"},
        )

    @app.get("/api/resources")
    def resources() -> dict:
        """Everything the user has made, asset or not (docs/editors/resource-manager.md)."""
        return {"resources": ops.list_resources(), "catalogues": ops.list_catalogues()}

    @app.put("/api/resources/catalogue")
    def resource_catalogue(body: ResourceCatalogue) -> dict:
        """A workflow's answer has the revision it replaced and the one it has now, which a
        window with it open takes (docs/editors/window/saving-and-undo.md#saving)."""
        wf_id = (parse_key(body.key) or (body.key.strip(), ""))[0]
        with revisions.held:
            try:
                was = ops.store.revision(wf_id)
            except InvalidId:  # another kind's key
                was = ""
            key = op(ops.set_catalogue, body.key, body.catalogue)
            if (parse_key(key) or ("", ""))[0] != wf_id:
                return {"key": key}
            return {"key": key, "was": was, "revision": ops.store.revision(wf_id)}

    @app.post("/api/catalogues")
    def add_catalogue(body: NewCatalogue) -> dict:
        cat = op(ops.add_catalogue, body.path, body.unique, cat_id=body.id)
        return {"catalogue": cat, "catalogues": ops.list_catalogues()}

    @app.patch("/api/catalogues/{cat_id}")
    def patch_catalogue(cat_id: str, patch: CataloguePatch) -> dict:
        cat = None
        if "parent" in patch.model_fields_set:
            cat = op(ops.move_catalogue, cat_id, patch.parent)
        if patch.name is not None:
            cat = op(ops.rename_catalogue, cat_id, patch.name)
        return {"catalogue": cat, "catalogues": ops.list_catalogues()}

    @app.delete("/api/catalogues/{cat_id}")
    def delete_catalogue(cat_id: str) -> dict:
        op(ops.delete_catalogue, cat_id)
        return {"catalogues": ops.list_catalogues()}

    @app.post("/api/links")
    def links(req: LinkRequest) -> dict:
        """Definitions for linked groups (and the linked groups nested in them), from the
        saved workflows they come from."""
        found, missing = library.resolve(req.workflow, req.keys)
        return {
            "groups": {k: g.model_dump(by_alias=True, mode="json") for k, g in found.items()},
            "missing": {k: str(why) for k, why in missing.items()},
            "missing_said": {k: why.said() for k, why in missing.items()},
        }

    @app.patch("/api/workflows/{wf_id}/groups/{group_id}")
    def patch_group(wf_id: str, group_id: str, patch: GroupPatch) -> dict:
        sent = patch.model_fields_set
        with revisions.held:  # the revisions either side of it, as `resource_catalogue`'s
            was = op(ops.store.revision, wf_id)
            wf = op(
                ops.update_group,
                wf_id,
                group_id,
                name=patch.name if "name" in sent else None,
                asset=patch.asset,
                set_asset="asset" in sent,
            )
            name = wf.name if group_id == wf.root else wf.groups[group_id].name
            return {"ok": True, "was": was, "revision": ops.store.revision(wf_id), "name": name}

    @app.post("/api/workflows/{wf_id}/groups/{group_id}/move")
    def move_group(wf_id: str, group_id: str, move: GroupMove) -> dict:
        with revisions.held:
            moved = op(ops.move_to_new_workflow, wf_id, group_id, name=move.name, asset=move.asset)
            return {**moved, "revision": ops.store.revision(wf_id)}
