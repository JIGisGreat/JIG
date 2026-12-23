"""Runs and the run queue (docs/graph/execution/run-queue.md).

A run is one execution of a compiled plan, with an event log that WebSocket clients replay
and then follow live. Runs are queued and executed one at a time, so two workflows never compete
for a model or the GPU; which waiting run goes next is `choose`, a policy kept apart from running
so it can be tested on its own (docs/graph/execution/run-queue.md#run-priority). Beside that main
slot, light runs (nothing slow in them) may run while a slow one holds it. Each run keeps a summary
(status, progress, the node running) for the queue view and the status bar, and an activity record
of every node it ran (docs/architecture/logging.md#activity-records), also written to the log
files."""

from .choosing import Choice, QueueRules, choose
from .manager import RunManager
from .run import BACKGROUND, DURATIONS_KEPT, INTERACTIVE, MAX_KEPT_RUNS, QUICK_SECONDS, Run

__all__ = [
    "BACKGROUND",
    "Choice",
    "DURATIONS_KEPT",
    "INTERACTIVE",
    "MAX_KEPT_RUNS",
    "QUICK_SECONDS",
    "QueueRules",
    "Run",
    "RunManager",
    "choose",
]
