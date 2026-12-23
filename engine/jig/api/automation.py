"""Endpoints: automations and tasks (docs/automation/). Thin adapters over `Operations`
(docs/architecture/operations/README.md)."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI

from ..operations import user
from .common import Engine, aop, op


def add(app: FastAPI, e: Engine) -> None:
    ops = e.ops

    # Changes are made on the event loop, where the scheduler and the queue live.

    @app.get("/api/automations")
    def list_automations() -> dict:
        return ops.list_automations()

    @app.get("/api/automations/{auto_id}")
    def get_automation(auto_id: str) -> dict:
        return op(ops.get_automation, auto_id)

    @app.post("/api/automations")
    async def create_automation(body: dict[str, Any]) -> dict:
        return op(ops.create_automation, body)

    @app.patch("/api/automations/{auto_id}")
    async def update_automation(auto_id: str, body: dict[str, Any]) -> dict:
        return op(ops.update_automation, auto_id, body)

    @app.delete("/api/automations/{auto_id}")
    async def delete_automation(auto_id: str) -> dict:
        return {"id": op(ops.delete_automation, auto_id)}

    @app.post("/api/automations/{auto_id}/run")
    async def run_automation(auto_id: str) -> dict:
        """Run Now: an interactive run, enabled or not."""
        return op(ops.run_automation, auto_id, user())

    # ── Tasks (docs/automation/tasks.md) ──────────────────────────────────────

    # Changes are made on the event loop, like automations', so they never interleave.

    @app.get("/api/tasks")
    def list_tasks() -> dict:
        return ops.list_tasks()

    @app.get("/api/tasks/{task_id}")
    def get_task(task_id: str) -> dict:
        return op(ops.get_task, task_id)

    @app.post("/api/tasks")
    async def create_task(body: dict[str, Any] | list[dict[str, Any]]) -> dict | list:
        """One task, or a list of them made at once."""
        if isinstance(body, list):
            return op(ops.create_tasks, body)
        return op(ops.create_task, body)

    @app.patch("/api/tasks")
    async def update_tasks(body: list[dict[str, Any]]) -> list:
        """Changes to many tasks, each with its task's `id`: one write per list."""
        return op(ops.update_tasks, body)

    @app.delete("/api/tasks")
    async def delete_tasks(body: list[str]) -> dict:
        """Many tasks deleted, with their subtasks: one write per list."""
        return {"ids": op(ops.delete_tasks, body)}

    @app.patch("/api/tasks/{task_id}")
    async def update_task(task_id: str, body: dict[str, Any]) -> dict:
        return op(ops.update_task, task_id, body)

    @app.delete("/api/tasks/{task_id}")
    async def delete_task(task_id: str) -> dict:
        return {"ids": op(ops.delete_task, task_id)}

    @app.post("/api/tasks/{task_id}/run")
    async def run_task(task_id: str) -> dict:
        """Run the workflow that does the task."""
        return op(ops.run_task, task_id, user())

    @app.post("/api/task-lists")
    async def create_task_list(body: dict[str, Any]) -> dict:
        return op(ops.create_task_list, body)

    @app.patch("/api/task-lists/{list_id}")
    async def update_task_list(list_id: str, body: dict[str, Any]) -> dict:
        return op(ops.update_task_list, list_id, body)

    @app.post("/api/task-lists/{list_id}/sync")
    async def sync_task_list(list_id: str) -> dict:
        return await aop(ops.sync_task_list, list_id)

    @app.delete("/api/task-lists/{list_id}")
    async def delete_task_list(list_id: str, discard: bool = False) -> dict:
        return {"id": await aop(ops.delete_task_list, list_id, discard=discard)}
