"""The queue: waiting runs started as slots free up, runs waiting for others, and the list of
recent runs (docs/graph/execution/run-queue.md)."""

from __future__ import annotations

import asyncio
import statistics
import time
from collections import OrderedDict, deque
from collections.abc import Awaitable, Callable, Collection
from typing import Any

from ..cache import CacheMode, ResultCache
from ..compiler import Plan
from ..context import CALLING, CLIENT, PLACE, RunEnv
from ..log import EngineLog
from .choosing import Choice, QueueRules, choose
from .run import DURATIONS_KEPT, INTERACTIVE, MAX_KEPT_RUNS, QUICK_SECONDS, Run

# Live runs kept once finished, for an event stream opened after one ended.
MAX_KEPT_LIVE = 20


class RunManager:
    """Keeps the queue and the recent runs, and starts waiting runs as slots free up: one main
    slot, and light slots for runs with nothing slow in them while a slow run holds it."""

    def __init__(
        self,
        env: Callable[[], RunEnv] | None = None,
        cache: ResultCache | None = None,
        log: EngineLog | None = None,
        rules: Callable[[], QueueRules] | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.runs: OrderedDict[str, Run] = OrderedDict()
        # Live runs (docs/graph/execution/caching-and-live-runs.md#live-runs), apart, so the queue's
        # list never has them.
        self.lives: OrderedDict[str, Run] = OrderedDict()
        self.pending: list[Run] = []
        self.env = env  # makes the environment for each run
        # shared by every run (docs/graph/execution/caching-and-live-runs.md#caching)
        self.cache = cache
        self.log = log
        self.rules = rules or QueueRules
        self.clock = clock
        self.listeners: set[Callable[[], None]] = set()
        self.main: Run | None = None
        self.light: set[Run] = set()
        # Runs that lent their turn and whose wait is over, for a slot back, ahead of the rest.
        self.resuming: deque[tuple[Run, asyncio.Future]] = deque()
        self.tasks: set[asyncio.Task] = set()
        # Recent durations by workflow, to tell quick runs from slow ones.
        self.durations: dict[tuple[Any, bool], deque[float]] = {}

    def submit(
        self,
        plan: Plan,
        inputs: dict[str, Any] | None = None,
        cache_mode: CacheMode = "off",
        workflow: dict[str, Any] | None = None,
        outputs: list[dict[str, Any]] | None = None,
        source: dict[str, Any] | None = None,
        klass: str = INTERACTIVE,
        batch: str | None = None,
        secret: Collection[str] = (),
        place: dict[str, str] | None = None,
        window: str | None = None,
        live: str | None = None,
    ) -> Run:
        """Queue a run. `live`: the area a live run is from, whose waiting live run it replaces
        and whose running one it stops (docs/graph/execution/caching-and-live-runs.md#live-runs)."""
        if live:
            self._replace_live(live)
        run = Run(
            plan,
            inputs or {},
            None,  # made when it starts, so it sees the settings of that moment
            self.cache,
            cache_mode,
            workflow,
            outputs,
            self.log,
            self.changed,
            source,
            klass,
            batch,
            secret,
            place,
            window,
            live,
        )
        run.queued_at = self.clock()
        if parent_id := parent_of(run.source):
            parent = self.get(parent_id)
            run.root = parent.root if parent is not None else parent_id
        history = self.durations.get(self._key(run))
        if history and not live:
            run.quick = statistics.median(history) < QUICK_SECONDS
        (self.lives if live else self.runs)[run.id] = run
        self.pending.append(run)
        self._trim()
        self._schedule()
        self.changed()
        return run

    # Kept for callers that don't care about queueing.
    start = submit

    @staticmethod
    def _key(run: Run) -> tuple[Any, bool]:
        return (run.workflow.get("id"), run.plan.viewer is not None)

    # ── Slots ────────────────────────────────────────────────────────────────

    def _schedule(self) -> None:
        """Fill the free slots: the main one with a run lending back its turn or the next run
        `choose` picks; light ones with light runs while a slow run holds the main slot."""
        rules = self.rules()
        now = self.clock()
        while self.main is None:
            if self.resuming:
                self._resume(self.resuming.popleft(), "main")
                continue
            choice = choose(self.pending, now, rules)
            if choice is None:
                break
            self._start(choice, "main")
        while (
            self.main is not None and self.main.slow and len(self.light) < max(0, rules.light_slots)
        ):
            back = next((x for x in self.resuming if x[0].light), None)
            if back is not None:
                self.resuming.remove(back)
                self._resume(back, "light")
                continue
            choice = choose([r for r in self.pending if r.light], now, rules)
            if choice is None:
                break
            self._start(choice, "light")

    def _take(self, run: Run, slot: str) -> None:
        run.slot = slot
        if slot == "main":
            self.main = run
        else:
            self.light.add(run)

    def _release(self, run: Run) -> None:
        if self.main is run:
            self.main = None
        self.light.discard(run)
        run.slot = None

    def _resume(self, entry: tuple[Run, asyncio.Future], slot: str) -> None:
        run, fut = entry
        self._take(run, slot)
        if not fut.done():
            fut.set_result(None)

    def _start(self, choice: Choice, slot: str) -> None:
        run = choice.run
        self.pending.remove(run)
        for r in choice.passed:
            r.passed += 1
        why = choice.reason
        run.reason = {"reason": str(why), "reason_said": why.said()} if why else {}
        run.run_next = False
        self._take(run, slot)
        task = asyncio.create_task(self._execute(run))
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)

    async def _execute(self, run: Run) -> None:
        try:
            # In this task, and so the run's: what it reads and makes is its project's.
            PLACE.set(dict(run.place))
            # Not the tab whose request queued it, which a task copies: a run has its own window.
            CLIENT.set(None)
            # Nor the model's call that started it, which a task copies too (Run Workflow inside
            # one): a run is a separate run, its reads its workflow's as the user set it up.
            CALLING.set(None)
            try:
                run.env = self.env() if self.env else None
                if run.env is not None:
                    run.env.run = {
                        "id": run.id,
                        "root": run.root,
                        "workflow": run.workflow,
                        "source": run.source,
                        "place": run.place,
                        "window": run.window,
                    }
            except Exception as e:  # an engine bug: fail this run, keep the queue going
                run.fail_to_start(f"{type(e).__name__}: {e}")
                return
            run.task = asyncio.create_task(run.execute())
            try:
                await run.task
            except asyncio.CancelledError:
                if not run.task.done():  # the engine is stopping
                    run.task.cancel()
                    raise
            if run.status == "succeeded" and not run.live:
                kept = self.durations.setdefault(self._key(run), deque(maxlen=DURATIONS_KEPT))
                kept.append((run.duration_ms or 0) / 1000)
        finally:
            self._release(run)
            self._schedule()
            self.changed()

    async def idle(self) -> None:
        """Wait until nothing is running or waiting (tests)."""
        while self.tasks or self.pending:
            if self.tasks:
                await asyncio.gather(*list(self.tasks), return_exceptions=True)
            else:
                await asyncio.sleep(0)

    # ── Waiting for another run ──────────────────────────────────────────────

    def ancestry(self, run_id: str | None) -> list[Run]:
        """The run, the run that started it, and so on, as far as they're kept."""
        out: list[Run] = []
        seen: set[str] = set()
        while run_id and run_id not in seen:
            seen.add(run_id)
            run = self.runs.get(run_id)
            if run is None:
                break
            out.append(run)
            run_id = parent_of(run.source)
        return out

    async def wait_for(self, waiter_id: str | None, target: Run) -> None:
        """Wait for `target` to finish from a run (a Run Workflow node set to wait). The waiting
        run lends its turn: it gives up its slot, `target` goes next, and the waiter takes a slot
        back ahead of everything else when it's done."""
        waiter = self.runs.get(waiter_id or "")
        if waiter is not None and not target.finished and target.status == "queued":
            target.needed_by = waiter
        try:
            await self.step_aside(waiter_id, target.finished_event.wait(), target.id)
        except asyncio.CancelledError:
            if waiter is not None and target.needed_by is waiter:
                target.needed_by = None
            raise

    async def step_aside(self, waiter_id: str | None, waiting: Awaitable[Any], what: str) -> Any:
        """Wait for something from inside a run (another run, the user's answer to a question)
        without holding the queue: the run gives up its slot while it waits, and takes one back
        ahead of everything else when it's done (docs/graph/execution/run-queue.md#run-priority).
        `what` is what it's waiting for, for the queue view. Returns what `waiting` gives."""
        waiter = self.runs.get(waiter_id or "")
        if waiter is None or waiter.slot is None and not waiter.waiting:
            return await waiting
        waiter.waiting += 1
        waiter.waiting_for = what
        if waiter.waiting == 1:
            self._release(waiter)
            self._schedule()
        self.changed()
        try:
            result = await waiting
        except asyncio.CancelledError:  # the run is stopping: it needs no slot
            waiter.waiting -= 1
            raise
        except BaseException:
            waiter.waiting -= 1
            if not waiter.waiting:
                waiter.waiting_for = None
                await self._take_back(waiter)
            raise
        waiter.waiting -= 1
        if waiter.waiting:
            return result
        waiter.waiting_for = None
        await self._take_back(waiter)
        return result

    async def _take_back(self, waiter: Run) -> None:
        """A slot for a run whose wait is over, ahead of everything else."""
        fut = asyncio.get_running_loop().create_future()
        entry = (waiter, fut)
        self.resuming.append(entry)
        self._schedule()
        self.changed()
        try:
            await fut
        except asyncio.CancelledError:
            if entry in self.resuming:
                self.resuming.remove(entry)
            raise

    # ── The list ─────────────────────────────────────────────────────────────

    def _trim(self) -> None:
        for runs, most in ((self.runs, MAX_KEPT_RUNS), (self.lives, MAX_KEPT_LIVE)):
            while len(runs) > most:
                oldest = next((r for r in runs.values() if r.finished), None)
                if oldest is None:
                    break
                del runs[oldest.id]

    def _replace_live(self, live: str) -> None:
        """The newest change wins: the area's waiting live run goes, and its running one stops."""
        for run in [r for r in self.lives.values() if r.live == live and not r.finished]:
            self.cancel(run.id)

    def get(self, run_id: str) -> Run | None:
        return self.runs.get(run_id) or self.lives.get(run_id)

    def cancel(self, run_id: str, batch: bool = False) -> bool:
        """Stop a running run, or take a queued one off the queue. With `batch`, the runs queued
        with it too (Cancel All), the waiting ones first so none starts in its place."""
        run = self.get(run_id)
        if run is None or run.finished:
            return False
        if batch and run.batch:
            together = [r for r in self.runs.values() if r.batch == run.batch and not r.finished]
            together.sort(key=lambda r: r.status != "queued")
            return any([self.cancel(r.id) for r in together])
        if run.status == "queued":
            if run in self.pending:
                self.pending.remove(run)
            run.cancel_queued()
            self._schedule()
            return True
        if run.task is None:
            return False
        run.task.cancel()
        return True

    def move_next(self, run_id: str) -> bool:
        """Run Next: the waiting run goes first, once."""
        run = self.runs.get(run_id)
        if run is None or run not in self.pending:
            return False
        for r in self.pending:
            r.run_next = r is run
        self._schedule()
        self.changed()
        return True

    def clear_finished(self) -> None:
        for run_id in [r.id for r in self.runs.values() if r.finished]:
            del self.runs[run_id]
        self.changed()

    def summaries(self) -> list[dict[str, Any]]:
        """Every kept run, oldest first."""
        return [r.summary() for r in self.runs.values()]

    def changed(self) -> None:
        for listener in list(self.listeners):
            listener()


def parent_of(source: dict[str, Any]) -> str | None:
    """A run's parent, from its source: the run that started it, or `via` for an automation's or
    a task's."""
    parent = source.get("run") if source.get("kind") == "run" else source.get("via")
    return parent if isinstance(parent, str) and parent else None
