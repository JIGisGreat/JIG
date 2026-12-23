"""Choosing the next run, a policy kept apart from running so it can be tested on its own
(docs/graph/execution/run-queue.md#run-priority)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from ..messages import Message
from .run import BACKGROUND, INTERACTIVE, Run


@dataclass(frozen=True)
class QueueRules:
    """The queue's settings: how long a background run may wait before it goes ahead of
    interactive ones, how often a slow run may be passed by quick ones, and how many light runs
    may run beside a slow one."""

    max_wait: float = 300.0
    pass_limit: int = 3
    light_slots: int = 1


@dataclass
class Choice:
    run: Run
    reason: Message | None = None
    # Slow runs the chosen one went before, which count it.
    passed: list[Run] = field(default_factory=list)


def _waited(seconds: float) -> Message:
    m = max(1, round(seconds / 60))
    return Message("has waited {n} min", n=m)


def choose(waiting: Sequence[Run], now: float, rules: QueueRules) -> Choice | None:
    """The waiting run to start next, and why it goes before older ones. Pure: it changes nothing,
    so it can be tested with made-up runs and a made-up clock. `waiting` is in submit order."""
    if not waiting:
        return None
    # 1. A run another run is waiting for: that one lent its turn.
    for r in waiting:
        if r.needed_by is not None:
            return Choice(r, Message("needed by “{name}”", name=r.needed_by.name))
    # Run Next: the user put it first, once.
    for r in waiting:
        if r.run_next:
            return Choice(r, Message("moved up"))
    # 2. A background run that has waited too long.
    for r in waiting:
        waited = now - r.queued_at
        if r.klass == BACKGROUND and waited >= rules.max_wait:
            return Choice(r, _waited(waited))
    # 3. Interactive runs, then 4–5. background ones, quick ones passing slow ones a few times.
    for klass in (INTERACTIVE, BACKGROUND):
        runs = [r for r in waiting if r.klass == klass]
        if runs:
            return _quick_first(runs, now, rules)
    return Choice(waiting[0])


def _quick_first(runs: list[Run], now: float, rules: QueueRules) -> Choice:
    """The oldest run, unless a quick one behind slow ones may pass them: each slow run can be
    passed `pass_limit` times, or for `max_wait`, whichever comes first."""
    for i, r in enumerate(runs):
        if r.quick:
            return Choice(r, Message("quick") if i else None, runs[:i])
        if r.passed >= rules.pass_limit or now - r.queued_at >= rules.max_wait:
            break
    return Choice(runs[0])


# ── The queue ────────────────────────────────────────────────────────────────
