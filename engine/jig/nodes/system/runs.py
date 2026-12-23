"""The log, runs, the activity and the result cache."""

from typing import Any

from ...node import Input, Node, Output, node


@node("system.log", label="Log", category="System", cache=False)
class Log(Node):
    """Write a message to Info and the log files, naming this workflow and node. Passes the
    message through, so it can be linked on toward the Group Output (which is what makes it
    run)."""

    message = Input(str, multiline=True, description="What to write")
    level = Input(
        "enum",
        options=["info", "warning", "error"],
        default="info",
        description="How it shows in Info: information, a warning or an error",
    )
    out = Output(str, id="message", name="Message")

    def run(self, message: str, level: str) -> dict:
        self.ctx.ops.write_log(level, message, self.ctx.cause)
        return {"message": message}


@node("system.get_activity", label="Get Activity", category="System", cache=False)
class GetActivity(Node):
    """Recent activity records, newest first (docs/architecture/logging.md): runs, the nodes
    they ran with their inputs and outputs, changes to your data, and the log's messages."""

    kind = Input(
        "enum",
        options=[
            ("", "Any"),
            ("run", "Runs"),
            ("node", "Nodes"),
            ("operation", "Changes"),
            ("log", "Messages"),
        ],
        default="",
        description="Only records of this kind; Any for every kind",
    )
    level = Input(
        "enum",
        options=[("", "Any"), "info", "warning", "error", ("result", "Results")],
        default="",
        description="Only records at this level; Any for every level",
    )
    workflow = Input(str, suggest="workflows", description="A workflow's name or id")
    failures = Input(bool, default=False, description="Only failed runs and errors")
    limit = Input(int, default=50, min=1, max=1000, description="The most records to give")
    records = Output("json")
    count = Output(int)

    @classmethod
    def outside(cls, values: dict[str, Any], outputs: dict[str, Any] | None) -> list[dict]:
        """The runs and chats its records name, whose reads the engine carries into this one's,
        since their inputs and outputs are in them, a change made by a run (`by`) counted as that
        run's; what names none counts as activity read from outside
        (docs/architecture/safeguards/untrusted-content.md): a run's, node's or tool call's
        record, and any other that isn't the user's own and quotes words between “ and ”, as
        Notify's, a reminder's and a created automation's or task's do."""
        runs: set[str] = set()
        chats: set[str] = set()
        loose = False
        records = (outputs or {}).get("records")
        for r in records if isinstance(records, list) else []:
            if not isinstance(r, dict):
                continue
            source = r.get("source")
            if isinstance(source, dict) and source.get("kind") == "chat" and source.get("id"):
                chats.add(str(source["id"]))
            by: dict[str, Any] = r["by"] if isinstance(r.get("by"), dict) else {}
            named = {str(x) for x in (r.get("run"), by.get("run")) if x}
            runs |= named
            if named:
                continue
            quoting = by.get("kind") != "user" and "“" in str(r.get("message") or "")
            if r.get("kind") in ("node", "run", "tool_call", "approval") or quoting:
                loose = True
        if not (runs or chats or loose):
            return []
        return [
            {"check": "activity", "runs": ",".join(sorted(runs)), "chats": ",".join(sorted(chats)),
             "loose": "1" if loose else ""}
        ]  # fmt: skip

    def run(self, kind: str, level: str, workflow: str, failures: bool, limit: int) -> dict:
        found: list[Any] = self.ctx.ops.activity(kind, level, workflow, failures, limit)
        return {"records": found, "count": len(found)}


@node("system.list_runs", label="List Runs", category="System", cache=False)
class ListRuns(Node):
    """The runs in the queue and the recent finished ones, oldest first, as the queue pop-over
    shows them."""

    runs = Output("json")

    def run(self) -> dict:
        return {"runs": self.ctx.ops.list_runs()}


@node("system.cancel_run", label="Cancel Run", category="System", side_effects="Cancels a run")
class CancelRun(Node):
    """Take a waiting run off the queue, or stop a running one. With All, the runs queued with it
    by a Runs count too, as the queue's Cancel All does. Outputs the run's id and whether it
    did."""

    run_id = Input(str, id="run", name="Run", description="The run's id, from List Runs")
    batch = Input(
        bool,
        name="All",
        default=False,
        description="Cancel the runs queued with it too: those List Runs gives the same batch",
    )
    run_out = Output(str, id="run", name="Run")
    cancelled = Output(bool)

    def run(self, run: str, batch: bool = False) -> dict:
        run = run.strip()
        return {"run": run, "cancelled": self.ctx.ops.cancel_run(run, self.ctx.cause, batch)}


@node("system.run_next", label="Run Next", category="System", side_effects="Reorders the queue")
class RunNext(Node):
    """Put a waiting run at the front of the queue, once, as the queue's Run Next does
    (docs/graph/execution/run-queue.md#run-priority). Outputs the run's id and whether it was
    waiting."""

    run_id = Input(str, id="run", name="Run", description="The run's id, from List Runs")
    run_out = Output(str, id="run", name="Run")
    moved = Output(bool)

    def run(self, run: str) -> dict:
        run = run.strip()
        return {"run": run, "moved": self.ctx.ops.move_run_next(run, self.ctx.cause)}


@node(
    "system.clear_cache",
    label="Clear Cache",
    category="System",
    side_effects="Clears the result cache",
)
class ClearCache(Node):
    """Forget cached node results (docs/graph/execution/caching-and-live-runs.md#caching), so the
    node editor's next runs compute them again: every result, or those of one workflow, or of one of
    its nodes."""

    workflow = Input(
        str,
        suggest="workflows",
        description="A saved workflow's id, from List Workflows; empty clears everything",
    )
    node = Input(
        str,
        description="A node's path in that workflow (group instances first, joined by /); "
        "empty clears the whole workflow's results",
    )
    cleared = Output(bool)
    count = Output(int, description="How many results were forgotten")

    def run(self, workflow: str = "", node: str = "") -> dict:
        n = self.ctx.ops.clear_cache(workflow or None, node or None, self.ctx.cause)
        return {"cleared": True, "count": n}
