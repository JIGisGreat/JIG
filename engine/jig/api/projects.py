"""Endpoints: projects and collections (docs/library/projects.md#operations-and-nodes). Thin
adapters over `Operations` (docs/architecture/operations/README.md)."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel, Field

from .common import Engine, op


class Pointers(BaseModel):
    # Resources' keys, and files' and folders' paths (relative ones start in the files folder).
    keys: list[str] = Field(default_factory=list)
    paths: list[str] = Field(default_factory=list)


def add(app: FastAPI, engine: Engine) -> None:
    ops = engine.ops

    @app.get("/api/projects")
    def list_projects(kind: str = "project", parent: str = "") -> dict:
        return {"projects": op(ops.list_projects, kind, parent)}

    @app.get("/api/projects/{project_id}")
    def get_project(project_id: str) -> dict:
        return op(ops.get_project, project_id)

    @app.get("/api/projects/{project_id}/items")
    def list_project_items(project_id: str, kind: str = "") -> dict:
        return {"items": op(ops.list_project_items, project_id, kind)}

    @app.post("/api/projects")
    def create_project(body: dict[str, Any]) -> dict:
        return op(ops.create_project, body)

    @app.patch("/api/projects/{project_id}")
    def update_project(project_id: str, body: dict[str, Any]) -> dict:
        return op(ops.update_project, project_id, body)

    @app.delete("/api/projects/{project_id}")
    def delete_project(project_id: str) -> dict:
        return op(ops.delete_project_undoably, project_id)

    @app.post("/api/projects/{project_id}/items")
    def add_to_project(project_id: str, body: Pointers) -> dict:
        return op(ops.add_to_project, project_id, body.keys, body.paths)

    @app.post("/api/projects/{project_id}/items/remove")
    def remove_from_project(project_id: str, body: Pointers) -> dict:
        return op(ops.remove_from_project, project_id, body.keys, body.paths)
