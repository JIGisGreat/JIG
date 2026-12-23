"""A run: one execution of a compiled plan, its events, its summary and its activity record
(docs/architecture/logging.md#activity-records)."""

from __future__ import annotations

import asyncio
import shutil
import time
import uuid
from collections.abc import Callable, Collection
from typing import Any

from ..cache import CacheMode, ResultCache
from ..compiler import Plan
from ..context import RunEnv
from ..database import DatabaseError
from ..executor import Executor, Held, NodeError
from ..log import HIDDEN, SHORTEST_SECRET, EngineLog, HiddenLog, hide
from ..messages import Message, msg
from ..zone_state import RunState
from .outcome import log_outcome, record_run

MAX_KEPT_RUNS = 50
UNSAVED = msg("The zone state couldn't be kept: {error}")

INTERACTIVE = "interactive"
BACKGROUND = "background"
# A run expected to take less than this is quick (docs/graph/execution/run-queue.md#run-priority).
QUICK_SECONDS = 5.0
# Durations kept per workflow, for its median.
DURATIONS_KEPT = 10


class Run:
    def __init__(
        self,
        plan: Plan,
        inputs: dict[str, Any],
        env: RunEnv | None = None,
        cache: ResultCache | None = None,
        cache_mode: CacheMode = "off",
        workflow: dict[str, Any] | None = None,
        outputs: list[dict[str, Any]] | None = None,
        log: EngineLog | None = None,
        on_change: Callable[[], None] | None = None,
        source: dict[str, Any] | None = None,
        klass: str = INTERACTIVE,
        batch: str | None = None,
        secret: Collection[str] = (),
        place: dict[str, str] | None = None,
        window: str | None = None,
        live: str | None = None,
    ):
        self.id = uuid.uuid4().hex
        # The run that started it all, fixed as it's queued (`RunManager.submit`): its parent's
        # root, or itself. What goes out is counted by it, however long ago that run was trimmed.
        self.root = self.id
        # A live run's area, which its newer live runs replace
        # (docs/graph/execution/caching-and-live-runs.md#live-runs): it never starts a slow or
        # side-effect node, and leaves no log or records, but one line in Info when it ends with
        # no Viewer to show what it gave (`outcome.log_live`).
        self.live = live
        self.live_log = log if live else None
        if live:  # nor does the queue's list change as it goes
            log = on_change = None
        self.plan = plan
        self.inputs = inputs
        self.env = env
        self.cache = cache
        # Whether it reuses and stores results: only node editor runs do
        # (docs/graph/execution/caching-and-live-runs.md#caching).
        self.cache_mode: CacheMode = cache_mode
        # {"id", "name"} of the workflow, for the queue and the log.
        self.workflow = workflow or {"id": None, "name": "Workflow"}
        # The root interface outputs, {"id", "name", "type"}, to log results by name.
        self.output_sockets = outputs or []
        # The values of the inputs named `secret` (a widget's password), kept out of its records
        # and the log, all but the shortest
        # (docs/editors/layout-editor/running-and-rendering.md#running).
        self.hidden = [
            v for k in secret if isinstance(v := inputs.get(k), str) and len(v) >= SHORTEST_SECRET
        ]
        self.log = HiddenLog(log, self.hidden) if log and self.hidden else log
        self.on_change = on_change
        self.status = "queued"  # queued | running | succeeded | failed | cancelled | held
        self.events: list[dict[str, Any]] = []
        self.subscribers: set[asyncio.Queue] = set()
        self.task: asyncio.Task | None = None
        self.queued_at = time.time()
        self.started_at: float | None = None
        self.duration_ms: float | None = None
        self.done: set[str] = set()
        # What a node counts for in `total`: one, or for a zone its body's nodes, its passes
        # filling them (docs/graph/zones/inspecting-and-editing.md#events-and-progress).
        self.weights = {
            path: max(1, sum(n.zone is None for n in node.zone.body.every_node()))
            for path, node in plan.nodes.items()
            if node.zone is not None
        }
        # Nodes a lazy input left out (docs/graph/execution/running.md#lazy-inputs).
        self.skipped: list[str] = []
        self.cached = 0
        self.active: dict[str, dict[str, Any]] = {}  # running node path -> progress
        self.error: dict[str, Any] | None = None
        self.viewer_value: Any = None
        # Who asked for it (docs/automation/triggers.md#sources): the user, an automation, or
        # another run's node.
        self.source = source or {"kind": "user"}
        # Its project and collection, as keys (docs/library/projects.md#runs-carry-their-project).
        self.place = place or {}
        # The editor tab it's from, which what it shows goes to (operations.md#show); not recorded.
        self.window = window
        # The runs one Run queued together share this (a Runs count,
        # docs/graph/execution/run-queue.md), so Cancel All can stop them all.
        self.batch = batch
        # Each node's record, in the order they finished.
        self.activity: list[dict[str, Any]] = []
        # The queue (docs/graph/execution/run-queue.md#run-priority): interactive or background;
        # light when nothing in it is slow and nothing changes anything outside the run, so it may
        # run beside a slow run. Runs with side effects keep to the main slot, so they never
        # overlap.
        self.klass = klass if klass in (INTERACTIVE, BACKGROUND) else INTERACTIVE
        # A live run holds what it would have to run that's slow or has side effects, so it's
        # always light.
        self.slow = plan.slow and not live
        self.light = bool(live) or not plan.slow and not plan.side_effects
        self.quick = not self.slow
        self.slot: str | None = None  # "main" | "light" while it holds one
        self.reason: dict[str, Any] = {}  # why it was moved ahead, if it was: `reason(_said)`
        self.passed = 0  # times quick runs have gone before it
        self.run_next = False  # Run Next: first, once
        self.needed_by: Run | None = None  # a run waiting for this one
        self.waiting = 0  # runs this one is waiting for, having lent its turn
        self.waiting_for: str | None = None
        self.finished_event = asyncio.Event()
        # Called with the run once it has finished, however it ended.
        self.on_done: list[Callable[[Run], None]] = []
        # Which outcomes show as a toast: never | failures | always (an automation's runs).
        self.notify = "never"
        # The root Group Output values, by output id, once it has succeeded.
        self.outputs: dict[str, Any] | None = None
        # Names of nodes that aren't in the plan: those of tools run inside it.
        self.labels: dict[str, str] = {}
        # The node type's id of each that started, for the label's context in the editor.
        self.types: dict[str, str] = {}

    @property
    def finished(self) -> bool:
        return self.status not in ("queued", "running")

    @property
    def name(self) -> str:
        return self.workflow.get("name") or "Workflow"

    def emit(self, event: dict[str, Any]) -> None:
        event = {"seq": len(self.events), **event}
        self.events.append(event)
        for q in self.subscribers:
            q.put_nowait(event)
        self._track(event)

    def _track(self, event: dict[str, Any]) -> None:
        kind = event["type"]
        node = event.get("node", "")
        if kind == "node_started":
            self.active[node] = {"fraction": None}
            if event.get("label"):
                self.labels[node] = event["label"]
            if event.get("node_type"):
                self.types[node] = event["node_type"]
        elif kind == "node_finished":
            self.active.pop(node, None)
            if node in self.plan.nodes:  # counted against `total`, which a tool's nodes aren't in
                self.done.add(node)
                self.cached += bool(event.get("cached"))
        elif kind == "nodes_skipped":
            self.skipped += event["nodes"]  # a tool's run inside this one sends its own
            return
        elif kind == "node_progress":
            self.active[node] = {k: event.get(k) for k in ("fraction", "message", "said")}
        elif kind == "zone_pass":  # docs/graph/zones/inspecting-and-editing.md#events-and-progress
            n, words = event["pass"], {k: event.get(k) for k in ("message", "said")}
            self.active[node] = {"fraction": n / event["passes"], **words, "pass": n + 1}
        elif kind == "node_log" and self.log:
            self.log.add(
                event["level"], event["message"], **self.where(node), run=self.id, node=node
            )
            return
        elif kind == "preview" and node == self.plan.viewer:
            self.viewer_value = event["value"]
            return
        elif kind == "node_outputs" and node == self.plan.viewer:
            self.viewer_value = event["outputs"]
            return
        else:
            return
        self.changed()

    def changed(self) -> None:
        if self.on_change:
            self.on_change()

    def where(self, node: str | None = None) -> dict[str, Any]:
        label = self.label(node) if node else None
        where: dict[str, Any] = {"workflow": self.workflow, "label": label}
        if self.source.get("kind") != "user":
            where["origin"] = self.source  # what started it (`source` is the logger's name)
        return where

    def label(self, node: str) -> str:
        n = self.plan.nodes.get(node)
        if n is None and node == self.plan.viewer and self.plan.viewer_label:
            return self.plan.viewer_label
        return n.label if n else self.labels.get(node, node)

    def summary(self) -> dict[str, Any]:
        """What the queue view shows."""
        current = None
        if self.active:
            path, progress = next(iter(self.active.items()))
            kind = self.types.get(path)
            current = {
                "node": path,
                "label": self.label(path),
                **({"node_type": kind} if kind else {}),
                **progress,
            }
        total, done, progress = self.counts()
        return {
            "id": self.id,
            "workflow": self.workflow,
            "status": self.status,
            "viewer": self.plan.viewer is not None,
            "cache": self.cache_mode,
            "queued_at": self.queued_at,
            "started_at": self.started_at,
            "duration_ms": self.duration_ms,
            "total": total,
            "done": done,
            "progress": progress,
            "cached": self.cached,
            "current": current,
            "source": self.source,
            **({"place": self.place} if self.place else {}),
            "class": self.klass,
            "light": self.light,
            "slot": self.slot,
            **({"live": True} if self.live else {}),
            **({"batch": self.batch} if self.batch else {}),
            **self.reason,
            **({"waiting_for": self.waiting_for} if self.waiting else {}),
            **({"error": self.error} if self.error else {}),
        }

    def counts(self) -> tuple[int, int, float]:
        """The nodes it runs, how many are done, and how far it is, from 0 to 1: each node
        counted by its weight, a running zone's done as far as its passes are, and the
        running nodes' progress in the fraction."""
        weight = self.weights.get
        skipped = [p for p in self.skipped if p in self.plan.nodes]
        total = sum(weight(p, 1) for p in self.plan.order) - sum(weight(p, 1) for p in skipped)
        done = sum(weight(p, 1) for p in self.done)
        running = [(p, weight(p, 1) * (a["fraction"] or 0)) for p, a in self.active.items()]
        running = [(p, part) for p, part in running if p in self.plan.nodes]
        zones = sum(int(part) for p, part in running if p in self.weights)
        progress = min(1.0, (done + sum(part for _, part in running)) / total) if total else 0.0
        return total, done + zones, progress

    def record_node(self, rec: dict[str, Any]) -> None:
        self.activity.append(hide(rec, self.hidden) if self.hidden else rec)
        if self.log:
            self.log.record("node", run=self.id, workflow=self.workflow, **rec)

    async def execute(self) -> None:
        if self.hidden:  # for what its nodes have written for them, too
            HIDDEN.set((*HIDDEN.get(), *self.hidden))
        self.status = "running"
        self.started_at = time.time()
        started = time.perf_counter()
        self.changed()
        self.emit({"type": "run_started", "run": self.id, "nodes": self.plan.order})
        error: dict[str, Any] | None = None
        outputs: dict[str, Any] | None = None
        state = self._state()
        try:
            outputs = await Executor(
                self.plan,
                self.emit,
                self.inputs,
                self.env,
                self.cache,
                self.cache_mode,
                self.record_node,
                self.workflow.get("id"),
                bool(self.live),
            ).run()
            if state is not None:  # once it hasn't failed (docs/graph/zones/kinds.md#state)
                await state.save()
            self.status = "succeeded"
        except NodeError as e:
            error = {"node": e.path, "message": e.message, "said": e.said()}  # i18n.md
            if e.detail:  # Python's own words, for the log's details
                error["detail"] = e.detail
            self.emit({"type": "node_error", **error})
            self.status = "failed"
        except Held:  # a live run's slow or side-effect nodes, each marked as it was reached
            self.status = "held"
        except asyncio.CancelledError:
            self.status = "cancelled"
        except DatabaseError as e:  # its zone state, which wasn't kept
            self.status = "failed"
            said = Message(UNSAVED, error=str(e))
            error = {"message": str(said), "said": said.said()}
        except Exception as e:  # an engine bug: report it rather than losing the run
            self.status = "failed"
            error = {"message": f"{type(e).__name__}: {e}"}
        finally:
            if state is not None:
                state.release()
            if self.env and self.env.tmp_used:
                shutil.rmtree(self.env.tmp_used, ignore_errors=True)
        self.duration_ms = round((time.perf_counter() - started) * 1000, 2)
        self.error = error
        self.outputs = outputs
        self.active.clear()
        self.emit(
            {
                "type": "done",
                "status": self.status,
                "duration_ms": self.duration_ms,
                **({"error": error} if error else {}),
            }
        )
        log_outcome(self, outputs)
        record_run(self)
        self._finish()

    def _state(self) -> RunState | None:
        """What its State zones read and keep, kept only by a run that isn't a viewer's or a
        live one, and only with the engine's operations, which keep it."""
        if self.env is None or self.env.ops is None:
            return None
        cause = {"kind": "run", "run": self.id, "workflow": (self.env.run or {}).get("workflow")}
        keep = self.plan.viewer is None and not self.live
        self.env.state = RunState(self.env.ops, self.id, keep, cause)
        return self.env.state

    def _finish(self) -> None:
        self.finished_event.set()
        self.changed()
        for fn in self.on_done:
            try:
                fn(self)
            except Exception:  # a listener's bug mustn't stop the queue
                if self.log:
                    self.log.error(f"After “{self.name}” finished: a listener failed")

    def fail_to_start(self, message: str) -> None:
        self.status = "failed"
        self.error = {"message": message}
        self.duration_ms = 0
        self.emit({"type": "done", "status": "failed", "duration_ms": 0, "error": self.error})
        log_outcome(self, None)
        record_run(self)
        self._finish()

    def cancel_queued(self) -> None:
        """Take a run that hasn't started off the queue."""
        self.status = "cancelled"
        self.emit({"type": "done", "status": "cancelled", "duration_ms": 0})
        if self.log:
            self.log.info(f"Removed “{self.name}” from the queue", **self.where(), run=self.id)
        self._finish()
