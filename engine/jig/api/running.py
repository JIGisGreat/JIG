"""Endpoints: validation, runs, the cache and the queue (docs/graph/execution/README.md). Thin
adapters over `Operations` (docs/architecture/operations/README.md)."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import FastAPI, WebSocket
from fastapi import HTTPException as APIError
from pydantic import BaseModel, Field

from ..cache import CacheMode
from ..document import Workflow
from ..operations import user
from .common import Engine, op, while_open

# The most runs one request queues, as the node editor's count goes up to.
MAX_COUNT = 100


class RunRequest(BaseModel):
    # The workflow to run, or `key`: a saved workflow's or an asset library's group, run as it's
    # saved, its `inputs` by socket name or id (docs/graph/execution/run-queue.md).
    workflow: Workflow | None = None
    key: str | None = Field(None, max_length=500)
    inputs: dict[str, Any] = Field(default_factory=dict)
    # Evaluate up to this Preview node (an engine path) instead of the Group Output.
    viewer: str | None = None
    # Only the node editor's runs use the cache
    # (docs/graph/execution/caching-and-live-runs.md#caching): `reuse`, or `refresh` to run every
    # node and store the new results. Anything else runs fresh.
    cache: CacheMode = "off"
    # The node editor's runs move the Seed nodes' seeds first and get the new values back
    # (docs/nodes/math.md#seed).
    move_seeds: bool = False
    # Nodes the editor shows Run to Here's outputs on: their outputs are sent again where the
    # run reaches them (docs/graph/execution/running.md#run-to-here).
    watch: list[str] = Field(default_factory=list)
    # How many runs to queue, each its own (docs/graph/execution/run-queue.md).
    count: int = Field(1, ge=1, le=MAX_COUNT)
    # A live run from this node editor area
    # (docs/graph/execution/caching-and-live-runs.md#live-runs): it replaces the area's live run
    # before it, reuses cached results and never starts a slow or side-effect node.
    live: str | None = Field(None, max_length=200)


def add(app: FastAPI, e: Engine) -> None:
    ops = e.ops
    runs = e.runs

    @app.post("/api/validate")
    def validate(workflow: Workflow) -> dict:
        plan = ops.validate_workflow(workflow)
        return {"ok": plan.ok, "issues": [i.to_dict() for i in plan.issues], "nodes": plan.order}

    @app.post("/api/run")
    async def run(req: RunRequest) -> dict:
        """Compile and queue a run, or `count` of them (docs/graph/execution/run-queue.md)."""
        seeds: list[dict[str, Any]] | None = [] if req.move_seeds else None
        if (req.workflow is None) == (req.key is None):
            raise APIError(422, "give a workflow or a key")
        wf, inputs = req.workflow, req.inputs
        if req.key is not None:
            wf = op(ops.runnable, req.key)
            inputs = op(ops.inputs_by_name, wf, inputs)
        assert wf is not None
        queued, issues = ops.start_runs(
            wf,
            inputs,
            count=req.count,
            viewer=req.viewer,
            cache=req.cache,
            seeds=seeds,
            watch=req.watch,
            live=req.live or None,
            # In the window's project (docs/library/projects.md#runs-carry-their-project).
            place=user(),
        )
        if not queued:
            return {"ok": False, "issues": issues}
        ids = [r.id for r in queued]
        return {"ok": True, "run": ids[0], "runs": ids, "issues": issues, "seeds": seeds or []}

    @app.get("/api/cache")
    def cache_info(workflow: str | None = None) -> dict:
        return ops.cache_info(workflow)

    @app.delete("/api/cache")
    def clear_cache(workflow: str | None = None, node: str | None = None) -> dict:
        return {"ok": True, "cleared": ops.clear_cache(workflow, node, user())}

    @app.post("/api/runs/{run_id}/cancel")
    async def cancel(run_id: str, batch: bool = False) -> dict:
        """Stop a run; with `batch`, the runs queued with it too (Cancel All)."""
        return {"ok": ops.cancel_run(run_id, batch=batch)}

    @app.post("/api/runs/{run_id}/next")
    async def run_next(run_id: str) -> dict:
        """Run Next: the waiting run goes first, once
        (docs/graph/execution/run-queue.md#run-priority)."""
        return {"ok": ops.move_run_next(run_id)}

    @app.get("/api/runs/{run_id}/activity")
    def run_activity(run_id: str) -> dict:
        """What each node of a recent run did (docs/architecture/logging.md#in-info)."""
        r = runs.get(run_id)
        if r is None:
            raise APIError(404, "run not found, or too old to be kept")
        return {"run": r.summary(), "nodes": r.activity}

    @app.get("/api/queue")
    def queue() -> dict:
        return {"runs": ops.list_runs()}

    @app.delete("/api/queue")
    async def clear_queue() -> dict:
        """Forget finished runs. Queued and running ones stay."""
        runs.clear_finished()
        return {"ok": True}

    @app.websocket("/api/runs/{run_id}")
    async def run_events(ws: WebSocket, run_id: str) -> None:
        r = runs.get(run_id)
        await ws.accept()
        if r is None:
            await ws.close(code=4404, reason="run not found")
            return
        # Subscribe before replaying, so no event falls between backlog and live.
        queue: asyncio.Queue = asyncio.Queue()
        r.subscribers.add(queue)

        async def send() -> None:
            backlog = list(r.events)
            for event in backlog:
                await ws.send_json(event)
            last = backlog[-1]["seq"] if backlog else -1
            while not (backlog and backlog[-1]["type"] == "done"):
                event = await queue.get()
                if event["seq"] <= last:
                    continue
                await ws.send_json(event)
                last = event["seq"]
                if event["type"] == "done":
                    break
            await ws.close()

        try:
            await while_open(ws, send())
        finally:
            r.subscribers.discard(queue)
