"""What a run leaves when it ends: its outcome in the log, with its results, and its activity
record (docs/architecture/logging.md#activity-records)."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from ..event_values import jsonable

if TYPE_CHECKING:
    from .run import Run


def record_run(run: Run) -> None:
    """The run's activity record, with its inputs summarized."""
    if not run.log:
        return
    from ..activity import summarize

    run.log.record(
        "run",
        run=run.id,
        workflow=run.workflow,
        source=run.source,
        **({"place": run.place} if run.place else {}),
        klass=run.klass,
        **run.reason,
        status=run.status,
        viewer=run.plan.viewer is not None,
        inputs={k: summarize(v) for k, v in run.inputs.items()},
        queued_at=run.queued_at,
        started_at=run.started_at,
        duration_ms=run.duration_ms,
        nodes=len(run.done),
        cached=run.cached,
        **({"error": run.error} if run.error else {}),
    )


def _viewer_type(run: Run) -> str | None:
    """The type of the value a Preview or Viewer showed: its source's output socket type, or
    None when it can't be told (a constant, or a node inside a zone's body)."""
    src = run.plan.viewer_source
    if src is None or src.kind != "ref":
        return None
    node = run.plan.nodes.get(src.node)
    return node.outputs.get(src.output) if node else None


# A live run reruns as a value is dragged, so its line waits for the area to settle: only the last
# of a burst of runs, once none has followed for this long, is written.
QUIET = 1.0
# The line each area's workflow is waiting to write, with what writes it, by area and workflow, so
# switching an area to another workflow doesn't drop the first's.
_waiting: dict[tuple[str, str], tuple[asyncio.TimerHandle, Callable[[], None]]] = {}


def log_live(run: Run, outputs: dict[str, Any] | None) -> None:
    """A live run with no Viewer leaves one line in Info, that it ran and what it gave, so
    "did anything happen?" has an answer (docs/graph/execution/caching-and-live-runs.md#live-runs).
    A Viewer shows its own values, and a held or failed run is said on its nodes. A burst of
    runs of one area's workflow, one after another, leaves one line, the last's, written once
    it's quiet; if the last didn't succeed or had a Viewer, none."""
    if not run.live_log:
        return
    key = (run.live or run.id, run.workflow.get("id") or "")
    if (earlier := _waiting.pop(key, None)) is not None:
        earlier[0].cancel()
    if run.status != "succeeded" or run.plan.viewer or outputs is None:
        return
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return _write_live(run, outputs)

    def settle() -> None:
        _waiting.pop(key, None)
        _write_live(run, outputs)

    _waiting[key] = (loop.call_later(QUIET, settle), settle)


def flush_live() -> None:
    """Writes the lines still waiting, as the engine stops."""
    for handle, settle in list(_waiting.values()):
        handle.cancel()
        settle()


def _write_live(run: Run, outputs: dict[str, Any] | None) -> None:
    log = run.live_log
    if not log or outputs is None:
        return
    from ..activity import summarize

    gave = ", ".join(
        f"{s['name']} = {_brief(summarize(outputs[s['id']], 60))}"
        for s in run.output_sockets
        if s["id"] in outputs
    )
    secs = f"{(run.duration_ms or 0) / 1000:.2f} s"
    log.info(
        f"Live run of “{run.name}” finished in {secs}" + (f": {gave}" if gave else ""),
        **run.where(),
        run=run.id,
    )


def _brief(value: Any) -> str:
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


def log_outcome(run: Run, outputs: dict[str, Any] | None) -> None:
    """How the run ended, in the log: a toast too if its `notify` says so, and its results, a
    viewer's or a probe's value."""
    if not run.log:
        log_live(run, outputs)
        return
    what = f"“{run.name}”"
    if run.plan.probes:
        what = f"“{run.name}” up to {run.label(run.plan.viewer or '')}"
    elif run.plan.viewer:
        what = f"Viewer of “{run.name}”"
    secs = f"{(run.duration_ms or 0) / 1000:.2f} s"
    where = {**run.where(), "run": run.id}
    outcome: dict[str, Any] = {"outcome": run.status}  # Info can show the run's nodes
    if run.notify == "always" or (run.notify == "failures" and run.status == "failed"):
        outcome["notify"] = True  # the editor shows it as a toast
    if run.status == "succeeded":
        cached = f", {run.cached} of {len(run.done)} nodes cached" if run.cached else ""
        run.log.info(f"{what} finished in {secs}{cached}", **where, **outcome)
        if run.plan.probes:
            values = run.viewer_value or {}
            run.log.add(
                "result",
                f"{run.label(run.plan.viewer or '')} in “{run.name}”",
                **where,
                outputs=[
                    {"id": p.id, "name": p.name, "type": p.type, "value": values.get(p.id)}
                    for p in run.plan.probes
                ],
            )
        elif run.plan.viewer:
            run.log.add(
                "result",
                f"Viewer of “{run.name}”",
                **where,
                outputs=[
                    {
                        "id": "viewer",
                        "name": "Viewer",
                        "type": _viewer_type(run),
                        "value": run.viewer_value,
                    }
                ],
            )
        elif outputs is not None:
            run.log.add(
                "result",
                f"Results of “{run.name}”",
                **where,
                **({"no_output_node": True} if run.plan.no_output else {}),
                outputs=[
                    {**s, "value": jsonable(outputs.get(s["id"]))}
                    for s in run.output_sockets
                    if s["id"] in outputs
                ],
            )
    elif run.status == "cancelled":
        run.log.warning(f"{what} was cancelled after {secs}", **where, **outcome)
    elif run.error and run.error.get("node"):
        node = run.error["node"]
        run.log.error(
            f"{what} failed: {run.label(node)}: {run.error['message']}",
            **run.where(node),
            run=run.id,
            node=node,
            detail=run.error.get("detail"),
            **outcome,
        )
    else:
        message = run.error["message"] if run.error else "unknown error"
        run.log.error(f"{what} failed: {message}", **where, **outcome)
