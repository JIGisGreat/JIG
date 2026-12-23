"""Endpoints: themes (docs/library/themes.md). Thin adapters over `Operations`
(docs/architecture/operations/README.md)."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI

from .common import Engine, op


def add(app: FastAPI, engine: Engine) -> None:
    ops = engine.ops

    @app.get("/api/themes")
    def list_themes() -> dict:
        return {"themes": ops.list_themes()}

    @app.get("/api/themes/{theme_id}")
    def get_theme(theme_id: str) -> dict:
        return op(ops.get_theme, theme_id)

    @app.post("/api/themes")
    def create_theme(body: dict[str, Any]) -> dict:
        return op(ops.create_theme, body)

    @app.patch("/api/themes/{theme_id}")
    def update_theme(theme_id: str, body: dict[str, Any]) -> dict:
        return op(ops.update_theme, theme_id, body)

    @app.delete("/api/themes/{theme_id}")
    def delete_theme(theme_id: str) -> dict:
        return {"key": op(ops.delete_theme, theme_id)}
