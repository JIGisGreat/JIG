"""Endpoints: saved workspaces (docs/library/assets.md#kinds), copies of the window's workspaces
kept as the `workspace` kind, which the window's + offers, the shipped ones among them. Thin
adapters over `Operations` (docs/architecture/operations/README.md)."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel, Field

from .common import Engine, op


class SaveWorkspace(BaseModel):
    # A workspace as the window holds it: its name, icon and area tree, or a canvas.
    workspace: dict[str, Any] = Field(default_factory=dict)
    # An id to save it under, to make one again when its delete is undone; else a new one.
    id: str = ""


class UpdateWorkspace(BaseModel):
    workspace: dict[str, Any] = Field(default_factory=dict)


def add(app: FastAPI, e: Engine) -> None:
    ops = e.ops

    @app.get("/api/workspaces")
    def workspaces() -> dict:
        """Every saved workspace, the shipped ones among them."""
        return {"workspaces": ops.list_workspaces()}

    @app.post("/api/workspaces")
    def save_workspace(body: SaveWorkspace) -> dict:
        """Save Workspace: a copy of one of the window's, as a new saved workspace."""
        return op(ops.save_workspace, body.workspace, ws_id=body.id)

    @app.get("/api/workspaces/{ws_id}")
    def get_workspace(ws_id: str) -> dict:
        return op(ops.get_workspace, ws_id)

    @app.put("/api/workspaces/{ws_id}")
    def update_saved_workspace(ws_id: str, body: UpdateWorkspace) -> dict:
        """Update Saved Workspace: its layout written again from the window's."""
        return op(ops.update_saved_workspace, ws_id, body.workspace)

    @app.patch("/api/workspaces/{ws_id}")
    def update_workspace(ws_id: str, body: dict[str, Any]) -> dict:
        """Rename it, or change its icon, description, catalogue or asset metadata."""
        return op(ops.update_workspace, ws_id, body)

    @app.delete("/api/workspaces/{ws_id}")
    def delete_workspace(ws_id: str) -> dict:
        return {"key": op(ops.delete_workspace, ws_id)}
