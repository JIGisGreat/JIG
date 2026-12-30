"""Endpoints: dashboards and layouts (docs/editors/dashboard/README.md,
docs/editors/layout-editor/README.md). Thin adapters over `Operations`
(docs/architecture/operations/README.md)."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from .. import agents
from ..account.gate import token
from .common import Engine, aop, op


class Render(BaseModel):
    # The file to write: a PDF, or a PNG per page, numbered when there's more than one.
    path: str
    # The layout's parameters' values, by id or name.
    values: dict[str, Any] = Field(default_factory=dict)
    # pdf or png; empty, the file's extension's.
    format: str = ""
    # A mail merge: the pages once for each item, each setting the parameters it names.
    items: list[Any] | None = None
    # A picture's scale, as a screen's pixel ratio.
    scale: float = 2.0
    # What's done when a file is there: error, overwrite or number.
    if_exists: str = "error"


class FieldRename(BaseModel):
    # The List parameter, by id or name, and its field's name before and after.
    parameter: str
    old: str = Field(alias="from")
    new: str = Field(alias="to")
    # The editor's unsaved layouts, by key (their parameters, components and pages), renamed too.
    drafts: dict[str, dict[str, Any]] = Field(default_factory=dict)


class PostFieldRename(BaseModel):
    # A Web Template's parameter, by id or name, its new name, and the name the posts' fields
    # were written for when it isn't the parameter's now.
    parameter: str
    to: str
    old: str = Field(default="", alias="from")
    # Only these posts, for undoing a rename; by id, each with the field to write.
    posts: list[str] | dict[str, str] | None = None


class DashboardPicture(BaseModel):
    # A picture file to copy into the dashboard's folder; null removes it.
    path: str | None = None


class PlacementRun(BaseModel):
    # Values over the saved ones (a form being typed in).
    inputs: dict[str, Any] = Field(default_factory=dict)
    # By hand (an interactive run), or by its update mode (a background one).
    manual: bool = True
    # A placed widget's data source to run.
    source: str | None = None
    # Its inputs given a password's value, kept out of the run's records and the log.
    secret: list[str] = Field(default_factory=list)
    # For a widget shown inside the placed one: the Widget components down to it.
    path: list[str] = Field(default_factory=list)


class SourceRun(BaseModel):
    # What the data source's bindings give, by Group Input socket id.
    inputs: dict[str, Any] = Field(default_factory=dict)
    manual: bool = True
    # The data source as the Layout Editor has it, unsaved, run in place of the saved one.
    source: dict[str, Any] | None = None
    # Its inputs given a password's value, kept out of the run's records and the log.
    secret: list[str] = Field(default_factory=list)


def add(app: FastAPI, e: Engine) -> None:
    ops = e.ops

    @app.get("/api/dashboards")
    def list_dashboards() -> dict:
        return {"dashboards": ops.list_dashboards()}

    @app.get("/api/dashboards/{dashboard_id}")
    def get_dashboard(dashboard_id: str) -> dict:
        return op(ops.get_dashboard, dashboard_id)

    @app.get("/api/dashboards/{dashboard_id}/wires")
    def check_dashboard_wires(dashboard_id: str) -> dict:
        return op(ops.check_dashboard_wires, dashboard_id)

    @app.post("/api/dashboards")
    def create_dashboard(body: dict[str, Any]) -> dict:
        return op(ops.create_dashboard, body)

    @app.patch("/api/dashboards/{dashboard_id}")
    def update_dashboard(dashboard_id: str, body: dict[str, Any]) -> dict:
        return op(ops.update_dashboard, dashboard_id, body)

    @app.delete("/api/dashboards/{dashboard_id}")
    def delete_dashboard(dashboard_id: str) -> dict:
        return {"key": op(ops.delete_dashboard, dashboard_id)}

    @app.put("/api/dashboards/{dashboard_id}/picture")
    def set_dashboard_picture(dashboard_id: str, body: DashboardPicture) -> dict:
        return op(ops.set_dashboard_picture, dashboard_id, body.path)

    @app.get("/api/dashboards/{dashboard_id}/pictures/{name}")
    def dashboard_picture(dashboard_id: str, name: str) -> Response:
        path = op(ops.dashboard_picture, dashboard_id, name)
        return Response(
            path.read_bytes(),
            media_type=agents.PICTURE_TYPES.get(path.suffix.lower(), "application/octet-stream"),
            headers={"cache-control": "private, max-age=31536000, immutable"},
        )

    @app.put("/api/dashboards/{dashboard_id}/placements/{placement_id}/area")
    def set_placement_area(dashboard_id: str, placement_id: str, body: dict[str, Any]) -> dict:
        """An area widget's editor, as it changes
        (docs/editors/dashboard/placements.md#area-widgets)."""
        return op(ops.set_placement_area, dashboard_id, placement_id, body)

    @app.post("/api/dashboards/{dashboard_id}/placements/{placement_id}/run")
    async def run_placement(dashboard_id: str, placement_id: str, body: PlacementRun) -> dict:
        """A workflow form's Run, or its update mode (docs/editors/dashboard/dashboards.md#layout);
        or a placed widget's data source."""
        run_id = op(
            ops.run_placement,
            dashboard_id,
            placement_id,
            body.inputs,
            body.manual,
            body.source,
            body.secret,
            body.path,
        )
        return {"run": run_id}

    # ── Layouts (docs/editors/layout-editor/README.md) ──────────────────────────────

    @app.get("/api/layouts")
    def list_layouts() -> dict:
        return {"layouts": ops.list_layouts()}

    @app.get("/api/layouts/{layout_id}")
    def get_layout(layout_id: str) -> dict:
        return op(ops.get_layout, layout_id)

    @app.post("/api/layouts")
    def create_layout(body: dict[str, Any]) -> dict:
        return op(ops.create_layout, body)

    @app.patch("/api/layouts/{layout_id}")
    def update_layout(layout_id: str, body: dict[str, Any], expect: str | None = None) -> dict:
        return op(ops.update_layout, layout_id, body, expect=expect)

    @app.delete("/api/layouts/{layout_id}")
    def delete_layout(layout_id: str) -> dict:
        return {"key": op(ops.delete_layout, layout_id)}

    @app.post("/api/layouts/{layout_id}/item-fields/rename")
    async def rename_item_field(layout_id: str, body: FieldRename) -> dict:
        """A List parameter's Item Field renamed, and in every value given it
        (docs/editors/layout-editor/interface-and-bindings.md#renaming-an-item-field)."""
        return await aop(
            ops.rename_item_field,
            layout_id,
            body.parameter,
            body.old,
            body.new,
            drafts=body.drafts,
        )

    @app.get("/api/layouts/{layout_id}/post-fields/rename")
    async def post_field_renames(
        layout_id: str, parameter: str, to: str, old: str = Query(default="", alias="from")
    ) -> dict:
        """What renaming a Web Template's parameter would rename in its posts
        (docs/editors/sites/list-and-sidebar.md#renaming-a-parameter)."""
        return await aop(ops.post_field_renames, layout_id, parameter, to, old)

    @app.post("/api/layouts/{layout_id}/post-fields/rename")
    async def rename_post_field(layout_id: str, body: PostFieldRename) -> dict:
        """A Web Template's parameter renamed, and its field in every post drawn in it."""
        return await aop(
            ops.rename_post_field, layout_id, body.parameter, body.to, body.old, body.posts
        )

    @app.post("/api/layouts/{layout_id}/render")
    async def render_layout(layout_id: str, body: Render) -> dict:
        """A layout's pages drawn to a PDF or pictures
        (docs/editors/layout-editor/running-and-rendering.md#rendering)."""
        done = await aop(
            ops.render_layout,
            layout_id,
            body.path,
            body.values,
            body.format,
            body.items,
            body.scale,
            if_exists=body.if_exists,
        )
        return {"paths": [str(p) for p in done.paths], "skipped": done.skipped}

    @app.get("/api/print")
    def print_job(request: Request) -> dict:
        """What the print page draws, for the one-time pass it was opened with."""
        return op(ops.print_job, token(request.scope))

    @app.post("/api/layouts/{layout_id}/sources/{source_id}/run")
    async def run_layout_source(layout_id: str, source_id: str, body: SourceRun) -> dict:
        """A data source run from the Layout Editor's canvas."""
        return {
            "run": op(
                ops.run_layout_source,
                layout_id,
                source_id,
                body.inputs,
                body.manual,
                body.source,
                body.secret,
            )
        }
