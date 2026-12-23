"""Runs and the result cache (docs/graph/execution/README.md)."""

from __future__ import annotations

import uuid
from collections.abc import Awaitable, Collection, Mapping, Sequence
from typing import TYPE_CHECKING, Any

from ..asset_libraries import parse_library_key
from ..compiler import compile_workflow, errors_in
from ..document import Group, LinkRef, Workflow
from ..library import is_linked
from ..runs import BACKGROUND, INTERACTIVE, Run
from ..seeds import move_seeds, own_seeds

if TYPE_CHECKING:
    from ..cache import CacheMode

from .base import (
    CLIENT,
    Cause,
    Invalid,
    NotFound,
    OperationsBase,
    user,
)


class RunOps(OperationsBase):
    # ── Runs and the cache ───────────────────────────────────────────────────

    def runnable(self, key: str) -> Workflow:
        """The workflow an asset key (or a bare workflow id) names, ready to run: its saved
        version, with that group as the root, so its Group Input sockets are the parameters. An
        asset library's group (`lib@<library>:…`) runs as it is there
        (docs/graph/execution/run-queue.md)."""
        if parse_library_key(key.strip()):
            return self._library_runnable(key.strip())
        wf_id, gid = self.asset_ref(key)
        wf = self.library.load(wf_id)
        if wf is None:
            raise NotFound("the workflow it runs is missing")
        group = wf.groups.get(gid)
        if group is None or group.link is not None:
            raise NotFound("“{name}” no longer has the group it runs", name=wf.name)
        name = wf.name if gid == wf.root else group.name
        return wf.model_copy(update={"root": gid, "name": name})

    def _library_runnable(self, key: str) -> Workflow:
        """A library's group made the root of its workflow, read only: its definition as a link
        to it gives it (`Shelves.linked`), so what it links inside is its library's, each a link
        entry the run resolves as any other."""
        ref = parse_library_key(key)
        shelves = self.library.shelves
        got, _ = shelves.linked(key) if shelves and ref and ref[0] == "workflows" else (None, None)
        src = shelves.workflow(ref[1], ref[2]) if got is not None and ref else None
        if got is None or src is None or ref is None:
            raise NotFound("no workflow {key} in its asset library", key=repr(key))
        root = got.model_copy(update={"link": None})
        entries = {n.group: Group(link=LinkRef()) for n in root.nodes if is_linked(n.group)}
        groups = {**entries, ref[3]: root}
        return src.model_copy(update={"root": ref[3], "name": root.name, "groups": groups})

    def inputs_by_name(self, wf: Workflow, inputs: Mapping[str, Any]) -> dict[str, Any]:
        """Group Input values given by socket name or id, by id: a name it hasn't is refused,
        saying which it has (Run Workflow's, and a run by key,
        docs/graph/execution/run-queue.md)."""
        root = wf.groups[wf.root]
        by_name = {s.name: s.id for s in root.interface.inputs}
        ids = set(by_name.values())
        values: dict[str, Any] = {}
        for k, v in (inputs or {}).items():
            sid = k if k in ids else by_name.get(k)
            if sid is None:
                known = ", ".join(by_name) or "none"
                raise Invalid(
                    "“{name}” has no input “{key}” (its inputs: {known})",
                    name=wf.name,
                    key=k,
                    known=known,
                )
            values[sid] = v
        return values

    def start_run(
        self,
        wf: Workflow,
        inputs: dict[str, Any] | None = None,
        *,
        viewer: str | None = None,
        cache: CacheMode = "off",
        source: dict[str, Any] | None = None,
        klass: str = INTERACTIVE,
        seeds: list[dict[str, Any]] | None = None,
        watch: Sequence[str] = (),
        secret: Collection[str] = (),
        place: Mapping[str, Any] | None = None,
        window: str | None = None,
    ) -> tuple[Run | None, list[dict[str, Any]]]:
        """Compile a workflow and queue a run (docs/graph/execution/run-queue.md), with linked
        groups from their sources as saved (docs/graph/groups.md#linked-workflows). Returns the
        run, or None when it has errors, and the issues found. Only node editor runs pass a
        `cache` mode; every other run starts fresh
        (docs/graph/execution/caching-and-live-runs.md#caching). Only they pass `seeds` too, a list
        the Seed nodes' moved seeds are added to, so the editor can write them back
        (docs/nodes/math.md#seed); elsewhere the workflow is left as it is. `watch`: nodes whose
        outputs the run sends too, where it reaches them
        (docs/graph/execution/running.md#run-to-here). `secret`: inputs whose values are kept out of
        the run's records and the log (a widget's password,
        docs/editors/layout-editor/running-and-rendering.md#running). `place`: what names the
        project it runs in and the collection what it makes joins, a cause or a {"project",
        "collection"} of keys; none, no project (docs/library/projects.md#runs-carry-their-project).
        `window`: the editor tab what it shows goes to, else the one whose request starts it; an
        automation's and a background run's have none
        (docs/architecture/operations/window.md#show)."""
        runs, issues = self.start_runs(
            wf,
            inputs,
            viewer=viewer,
            cache=cache,
            source=source,
            klass=klass,
            seeds=seeds,
            watch=watch,
            secret=secret,
            place=place,
            window=window,
        )
        return (runs[0] if runs else None), issues

    def start_runs(
        self,
        wf: Workflow,
        inputs: dict[str, Any] | None = None,
        *,
        count: int = 1,
        viewer: str | None = None,
        cache: CacheMode = "off",
        source: dict[str, Any] | None = None,
        klass: str = INTERACTIVE,
        seeds: list[dict[str, Any]] | None = None,
        watch: Sequence[str] = (),
        secret: Collection[str] = (),
        place: Mapping[str, Any] | None = None,
        window: str | None = None,
        live: str | None = None,
    ) -> tuple[list[Run], list[dict[str, Any]]]:
        """`start_run` `count` times, each run its own in the queue (ComfyUI's batch count,
        docs/graph/execution/run-queue.md): the workflow is checked once, and with `seeds` the
        Seed nodes move before each run from the seeds of the one before, `seeds` getting the
        last run's. None is queued when it has errors. `live`: a node editor area's live run
        (docs/graph/execution/caching-and-live-runs.md#live-runs), one, reusing results, moving and
        logging nothing."""
        if live:
            count, cache, seeds = 1, "reuse", None
        if self.runs is None or self.registry is None:
            raise RuntimeError("runs need the JIG engine")
        resolved, missing = self.library.resolve_workflow(wf)
        plan = compile_workflow(resolved, self.registry, viewer, missing, watch)
        plan.zones = self.zones_apart(wf)
        where = {"id": wf.id, "name": wf.name, "group": wf.root}
        for issue in [] if live else plan.issues:
            self.log.add(
                issue.severity, f"“{wf.name}”: {issue.message}", workflow=where, node=issue.path
            )
        issues = [i.to_dict() for i in plan.issues]
        if not plan.ok:
            return [], issues
        root = resolved.groups.get(resolved.root)
        outputs = (
            [{"id": s.id, "name": s.name, "type": s.type} for s in root.interface.outputs]
            if root
            else []
        )
        used: dict[tuple[str, str], int] = {}
        moved: list[dict[str, Any]] = []
        runs: list[Run] = []
        batch = uuid.uuid4().hex if count > 1 else None
        placed = self._place(place)
        if window is None and klass != BACKGROUND and (source or {}).get("kind") != "automation":
            window = CLIENT.get()
        for _ in range(count):
            # Moving seeds changes the plan, so each run has its own Seed nodes.
            own = own_seeds(plan) if count > 1 else plan
            if seeds is not None:
                moved = move_seeds(wf, own, used)
            runs.append(
                self.runs.submit(
                    own,
                    inputs or {},
                    cache_mode=cache,
                    workflow=where,
                    outputs=outputs,
                    source=source or {"kind": "user"},
                    klass=klass,
                    batch=batch,
                    secret=secret,
                    place=placed,
                    window=window,
                    live=f"{window or ''}:{live}" if live else None,  # the area, in its tab
                )
            )
        if seeds is not None:
            seeds.extend(moved)
        return runs, issues

    async def run_workflow(
        self,
        key: str,
        inputs: dict[str, Any],
        *,
        wait: bool,
        cause: Cause | None = None,
    ) -> Run:
        """Start a workflow asset as a separate run (the Run Workflow node), with Group Input
        values by socket name or id. With `wait`, the run calling it lends its turn
        (docs/graph/execution/run-queue.md#run-priority) and this returns once the new run has
        finished."""
        assert self.runs is not None
        wf = self.runnable(key)
        cause = cause or user()
        parent = self.runs.get(cause.get("run") or "")
        for r in self.runs.ancestry(parent.id if parent else None):
            if (r.workflow.get("id"), r.workflow.get("group")) == (wf.id, wf.root):
                raise Invalid("“{name}” would start a run of itself", name=wf.name)
        values = self.inputs_by_name(wf, inputs)
        source = {k: v for k, v in cause.items() if k != "text"}
        # A run started from a node editor run reuses results as that run does.
        run, issues = self.start_run(
            wf,
            values,
            source=source,
            klass=parent.klass if parent else INTERACTIVE,
            cache=parent.cache_mode if parent else "off",
            place=parent.place if parent else cause,
            window=parent.window if parent else None,
        )
        if run is None:
            errors = errors_in(issues)
            raise Invalid("“{name}” can't run: {errors}", name=wf.name, errors=errors)
        if wait:
            await self.runs.wait_for(parent.id if parent else None, run)
        return run

    async def wait_aside[T](self, waiting: Awaitable[T], what: str, cause: Cause) -> T:
        """Wait inside the run `cause` names without holding the queue (Wait For's timed waits):
        it lends its turn as a run waiting for another does
        (docs/graph/execution/run-queue.md#run-priority). `what` is what it's waiting for, for the
        queue view."""
        if self.runs is None:
            return await waiting
        return await self.runs.step_aside(cause.get("run"), waiting, what)

    def list_runs(self) -> list[dict[str, Any]]:
        return self.runs.summaries() if self.runs else []

    def cancel_run(self, run_id: str, cause: Cause | None = None, batch: bool = False) -> bool:
        """Stop a run, or take it off the queue; with `batch`, the runs one Run queued with it
        too (Cancel All, docs/graph/execution/run-queue.md)."""
        return bool(self.runs and self.runs.cancel(run_id, batch))

    def move_run_next(self, run_id: str, cause: Cause | None = None) -> bool:
        """Run Next: a waiting run goes first, once
        (docs/graph/execution/run-queue.md#run-priority)."""
        if not (self.runs and self.runs.move_next(run_id)):
            return False
        run = self.runs.get(run_id)
        self._done(f"Moved “{run.name if run else run_id}” to the front of the queue", cause)
        return True

    def cache_info(self, workflow: str | None = None) -> dict[str, Any]:
        """The cache's size, and how many entries a workflow's nodes stored or reused."""
        c = self.cache
        if c is None:
            return {"entries": 0, "bytes": 0, "max_bytes": 0}
        info: dict[str, Any] = {"entries": len(c), "bytes": c.size, "max_bytes": c.max_bytes}
        if workflow:
            info["workflow_entries"] = c.count(workflow)
        return info

    def clear_cache(
        self, workflow: str | None = None, node: str | None = None, cause: Cause | None = None
    ) -> int:
        """Forget cached results: all of them, a workflow's, or one node's (by engine path; a
        group instance's include the nodes inside it). Returns how many were dropped."""
        n = self.cache.clear(workflow or None, node or None) if self.cache is not None else 0
        if not workflow:
            what = "the result cache"
        else:
            wf = self.library.load(workflow)
            name = f"“{wf.name}”" if wf else "a workflow"
            what = f"the cached result of a node in {name}" if node else f"{name}'s cached results"
        self._done(f"Cleared {what} ({n} {'entry' if n == 1 else 'entries'})", cause)
        return n
