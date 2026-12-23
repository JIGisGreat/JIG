"""Endpoints: Find Anything (docs/architecture/operations/window.md#find-anything), what the command
palette finds. A thin adapter over `Operations` (docs/architecture/operations/README.md)."""

from __future__ import annotations

from fastapi import FastAPI

from .common import Engine, aop


def add(app: FastAPI, engine: Engine) -> None:
    ops = engine.ops

    # `kinds` is a comma-separated list; the project is the window's unless one is given.
    @app.get("/api/search")
    async def find_anything(
        q: str = "", kinds: str = "", project: str = "", all_projects: bool = False, limit: int = 10
    ) -> dict:
        return await aop(ops.find_anything, q, kinds, project, all_projects, limit)
