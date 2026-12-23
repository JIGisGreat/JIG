"""The `Scheduler`: storage, and when each schedule is due, kept across restarts and fired."""

from __future__ import annotations

import asyncio
import contextlib
import json
import time
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from ..messages import Message, Value, message_of, reason
from ..storage import ID_PATTERN, read_json, write_atomic, write_json
from .documents import Automation, Trigger, validation_message
from .due import next_after

# How late a schedule may fire while the engine runs (a busy loop, a short suspend) before it
# counts as missed.
GRACE_SECONDS = 120
# The scheduler looks again at least this often, so a changed clock is noticed.
MAX_SLEEP = 30.0
# Runs kept in each automation's history.
HISTORY_KEPT = 20


def iso(t: float) -> str:
    return datetime.fromtimestamp(t).astimezone().isoformat(timespec="seconds")


# ── Storage and the schedule ─────────────────────────────────────────────────


class Scheduler:
    """The automations, and when each schedule is next due. `fire(automation, trigger, event)`
    starts a run; the loop calls it for schedules, `startup()` for start-up triggers and missed
    schedules."""

    def __init__(
        self,
        folder: Path,
        state_path: Path,
        fire: Callable[..., None],
        clock: Callable[[], float] = time.time,
        on_missed: Callable[[Automation, Trigger, float], None] | None = None,
    ):
        self.folder = folder
        self.state_path = state_path
        self.fire = fire
        self.clock = clock
        self.on_missed = on_missed
        self.items: dict[str, Automation] = {}
        self.broken: dict[str, Value] = {}  # files that can't be read: id -> why
        self.state: dict[str, Any] = {}
        self.last_seen = 0.0  # the clock when the schedules were last looked at
        self.wake = asyncio.Event()
        self.task: asyncio.Task | None = None
        self._holding = 0  # inside `saving_once`
        self._unsaved = False
        self.load()

    # ── Files ────────────────────────────────────────────────────────────────

    def _path(self, auto_id: str) -> Path:
        if not ID_PATTERN.fullmatch(auto_id):
            raise ValueError(f"invalid automation id {auto_id!r}")
        return self.folder / f"{auto_id}.json"

    def load(self) -> None:
        self.items.clear()
        self.broken.clear()
        if self.folder.is_dir():
            for path in sorted(self.folder.glob("*.json")):
                try:
                    a = Automation.model_validate({**json.loads(path.read_text()), "id": path.stem})
                except (OSError, ValueError) as e:
                    why = validation_message(e) if isinstance(e, ValidationError) else reason(e)
                    self.broken[path.stem] = why
                    continue
                self.items[a.id] = a
        self.state = read_json(self.state_path)

    def save_state(self) -> None:
        if self._holding:
            self._unsaved = True
            return
        self._unsaved = False
        # A full disk costs missed-schedule tracking, not the engine.
        with contextlib.suppress(OSError):
            write_json(self.state_path, self.state)

    @contextlib.contextmanager
    def saving_once(self) -> Iterator[None]:
        """The state written once at the end of what's done inside, if anything changed it,
        rather than at each change: start-up with thousands of automations rewrote the file
        for each (QA-156)."""
        self._holding += 1
        try:
            yield
        finally:
            self._holding -= 1
            if not self._holding and self._unsaved:
                self.save_state()

    def put(self, a: Automation) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        path = self._path(a.id)
        write_atomic(path, json.dumps(a.dump(), indent=2, ensure_ascii=False))
        enabled_before = (old := self.items.get(a.id)) is not None and old.enabled
        self.items[a.id] = a
        self.broken.pop(a.id, None)
        # Enabling starts its schedules from now, rather than catching up.
        self.reschedule(a, force=a.enabled and not enabled_before)

    def delete(self, auto_id: str) -> bool:
        path = self._path(auto_id)
        existed = auto_id in self.items or path.exists()
        path.unlink(missing_ok=True)
        self.items.pop(auto_id, None)
        self.broken.pop(auto_id, None)
        if self.state.pop(auto_id, None) is not None:
            self.save_state()
        return existed

    def get(self, auto_id: str) -> Automation | None:
        return self.items.get(auto_id)

    # ── State ────────────────────────────────────────────────────────────────

    def _entry(self, auto_id: str) -> dict[str, Any]:
        return self.state.setdefault(auto_id, {"triggers": {}, "history": []})

    def next_due(self, auto_id: str, trigger_id: str) -> float | None:
        st = self.state.get(auto_id, {}).get("triggers", {}).get(trigger_id)
        return st.get("next") if st else None

    def history(self, auto_id: str) -> list[dict[str, Any]]:
        return list(self.state.get(auto_id, {}).get("history", []))

    def record(self, auto_id: str, entry: dict[str, Any]) -> None:
        """Add a run to the automation's history, or update it (by `run`)."""
        if auto_id not in self.items:
            return
        history = self._entry(auto_id)["history"]
        run = entry.get("run")
        for i, old in enumerate(history):
            if run and old.get("run") == run:
                history[i] = {**old, **entry}
                break
        else:
            history.insert(0, entry)
            del history[HISTORY_KEPT:]
        self.save_state()

    def reschedule(self, a: Automation, force: bool = False) -> None:
        """Work out when each schedule is next due, for triggers that are new or changed (or all,
        with `force`); forget triggers that are gone."""
        entry = self._entry(a.id)
        known = entry["triggers"]
        now = datetime.fromtimestamp(self.clock(), UTC)
        keep: dict[str, Any] = {}
        for t in a.triggers:
            if t.kind != "schedule":
                continue
            spec = json.dumps(t.dump(), sort_keys=True)
            old = known.get(t.id)
            if old and old.get("spec") == spec and not force:
                keep[t.id] = old
                continue
            due = next_after(t, now)
            keep[t.id] = {"spec": spec, "next": due.timestamp() if due else None}
        entry["triggers"] = keep
        self.save_state()
        self.wake.set()

    # ── Firing ───────────────────────────────────────────────────────────────

    def startup(self) -> None:
        """JIG has started: start-up triggers fire, and schedules due while it was down are
        skipped or run once, as each says."""
        now = self.clock()
        with self.saving_once():
            for a in list(self.items.values()):
                try:
                    self.reschedule(a)  # new automations, or files changed while it was down
                except Exception as e:  # one that can't be scheduled mustn't stop the engine
                    self._break(a, e)
                    continue
                self._realign(a, now)
                if not a.enabled:
                    continue
                for t in a.triggers:
                    if t.kind == "startup":
                        self.fire_safely(a, t, {"time": iso(now)})
                self._due(a, now, missed=True)
            self.save_state()

    def tick(self) -> float:
        """Fire the schedules that are due; returns how long to sleep before looking again."""
        now = self.clock()
        # A clock set back leaves times worked out by the later one: work them out again.
        back = now < self.last_seen - 1
        self.last_seen = now
        soonest: float | None = None
        with self.saving_once():
            for a in list(self.items.values()):
                if back:
                    self._realign(a, now)
                if not a.enabled:
                    continue
                self._due(a, now)
                for t in a.triggers:
                    due = self.next_due(a.id, t.id)
                    if due is not None and (soonest is None or due < soonest):
                        soonest = due
        wait = MAX_SLEEP if soonest is None else soonest - self.clock()
        return min(max(wait, 0.05), MAX_SLEEP)

    def _realign(self, a: Automation, now: float) -> None:
        """Bring forward a schedule whose stored time is later than the next one from `now`:
        the clock was ahead when it was worked out (QA-101)."""
        moved = False
        for t in a.triggers:
            stored = self.next_due(a.id, t.id)
            if t.kind != "schedule" or stored is None or stored <= now:
                continue
            try:
                fresh = next_after(t, datetime.fromtimestamp(now, UTC))
            except (OverflowError, ValueError):
                continue
            if fresh is not None and fresh.timestamp() < stored - 1:
                self._entry(a.id)["triggers"][t.id]["next"] = fresh.timestamp()
                moved = True
        if moved:
            self.save_state()

    def _due(self, a: Automation, now: float, missed: bool = False) -> None:
        """Fire `a`'s schedules that are due by `now`, and move them on. With `missed` (at
        start-up), every due one was missed; otherwise only ones later than the grace period."""
        changed = False
        for t in a.triggers:
            due = self.next_due(a.id, t.id)
            if t.kind != "schedule" or due is None or due > now:
                continue
            late = missed or now - due > GRACE_SECONDS
            if not late or t.missed == "run_once":
                self.fire_safely(a, t, {"time": iso(now), "scheduled": iso(due)})
            elif self.on_missed:
                self.on_missed(a, t, due)
            try:
                following = next_after(t, datetime.fromtimestamp(now, UTC))
            except (OverflowError, ValueError):
                following = None
            # A schedule always moves on: a time that isn't later than now would fire (or be
            # missed) again at once, for ever.
            if following is not None and following.timestamp() <= now:
                following = None
            self._entry(a.id)["triggers"].setdefault(t.id, {})["next"] = (
                following.timestamp() if following else None
            )
            changed = True
        if changed:
            self.save_state()

    def _break(self, a: Automation, e: Exception) -> None:
        """An automation whose schedule can't be worked out is set aside as broken, as a file
        that can't be read is, and the rest go on."""
        self.items.pop(a.id, None)
        self.broken[a.id] = Message("its schedule can't be worked out: {why}", why=reason(e))

    def fire_safely(self, a: Automation, t: Trigger, event: dict[str, Any], **kw: Any) -> None:
        """Fire a trigger, a failure recorded in the automation's history rather than raised;
        `kw` as `Operations.fire_automation` takes them."""
        try:
            self.fire(a, t, event, **kw)
        except Exception as e:  # one automation's failure mustn't stop the others
            self.record(
                a.id,
                {
                    "at": self.clock(),
                    "status": "failed",
                    "trigger": t.kind,
                    "error": str(e),
                    "error_said": message_of(e),
                },
            )

    async def loop(self) -> None:
        while True:
            self.wake.clear()
            wait = self.tick()
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self.wake.wait(), wait)

    def start(self) -> None:
        self.startup()
        self.task = asyncio.create_task(self.loop())

    async def stop(self) -> None:
        if self.task:
            self.task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self.task
            self.task = None
