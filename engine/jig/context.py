"""What a running node can reach through ``self.ctx``
(docs/graph/nodes/writing-nodes.md#run-context)."""

from __future__ import annotations

import tempfile
from contextvars import ContextVar
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any

from . import files
from .messages import Message
from .settings import Settings

if TYPE_CHECKING:
    from .compiler import Plan
    from .executor import Emit, Record
    from .operations import Operations
    from .zone_state import RunState


# The project, and the active collection, a request's window is in (its `x-jig-project` and
# `x-jig-collection` headers), or a run is in, set as it starts: what's made joins them, and the
# settings read are the project's (docs/library/projects.md#runs-carry-their-project).
PLACE: ContextVar[dict[str, str] | None] = ContextVar("place", default=None)

# The editor tab a request came from (its `x-jig-client` header), so a tab can tell its own
# changes from others' when they're announced, and what a run shows goes to its window
# (docs/architecture/operations/window.md#show). None inside a run, which carries its own.
CLIENT: ContextVar[str | None] = ContextVar("client", default=None)

# A request made with an API token (`token`) or the print page's pass (`print`), which the gate
# sets: kept out of JIG's own files as runs and agents are (`operations/own_files.py`,
# docs/architecture/sign-in/account.md#operations). None for a signed-in browser's.
HELD: ContextVar[str | None] = ContextVar("held", default=None)

# The agent another agent asked, while its turn runs inside the asking agent's run
# (docs/ai/tools/workflows-as-tools.md); `NodeContext.agent` reads it first.
ASKED_AGENT: ContextVar[str | None] = ContextVar("asked_agent", default=None)

# A model's tool call while its tool runs (`agents.Calling`), so what it reads outside the files
# folder, or a secret it's given, is asked about first (docs/ai/tools/asking-before-reading.md).
# None outside one, and inside an agent another asked, whose own calls set it again.
CALLING: ContextVar[Any] = ContextVar("calling", default=None)

# The node running, its `NodeContext`, so an operation it calls can ask the user about a place
# to send to from it (docs/architecture/safeguards/untrusted-content.md#new-places-ask).
RUNNING: ContextVar[Any] = ContextVar("running", default=None)


@dataclass
class RunEnv:
    """Shared by every node in a run."""

    # base for relative paths (docs/architecture/deployment/running.md#files-and-storage)
    files: Path
    settings: Settings
    # Parent of this run's scratch folder; the folder is made on first use.
    tmp_root: Path | None = None
    # The engine's operations (docs/architecture/operations/README.md), for operation nodes.
    ops: Operations | None = None
    # The run: {"id", "root", "workflow": {"id", "name"}, "source", "place", "window"}, for the
    # causes of its operations and where what it shows goes; `root` the run that started it all.
    run: dict[str, Any] | None = None
    # What its State zones read and keep (docs/graph/zones/kinds.md#state); None: nothing
    # is kept, each run starting from the starting values.
    state: RunState | None = None
    # What goes out counted for a context with no run's id (`OutgoingOps._watch`), its own.
    watch: Any = field(default=None, init=False)
    _tmp: Path | None = field(default=None, init=False)

    @property
    def tmp(self) -> Path:
        if self._tmp is None:
            if self.tmp_root is not None:
                self.tmp_root.mkdir(parents=True, exist_ok=True)
            self._tmp = Path(tempfile.mkdtemp(prefix="run-", dir=self.tmp_root))
        return self._tmp

    @property
    def tmp_used(self) -> Path | None:
        return self._tmp


class NodeContext:
    def __init__(
        self,
        path: str,
        env: RunEnv,
        emit: Emit,
        label: str | None = None,
        required: frozenset[str] | None = None,
        record: Record | None = None,
    ):
        self.node = path
        self.label = label
        self._env = env
        self._emit = emit
        self._record = record
        self._nested = 0
        # The outputs something in this run uses; None: all of them.
        self._required = required
        # Everything streamed, by channel, so a cached result can show it again.
        self.streams: dict[str, str] = {}

    @property
    def run(self) -> dict[str, Any]:
        """The run this node is in: {"id", "workflow", "source"}."""
        return self._env.run or {}

    @property
    def agent(self) -> str | None:
        """The agent this node runs for (`agent:<id>`): the one whose turn it is, or the one it
        asked when one agent asks another. None outside an agent's run."""
        if asked := ASKED_AGENT.get():
            return asked
        agent = ((self._env.run or {}).get("source") or {}).get("agent")
        return agent.get("key") if isinstance(agent, dict) else None

    @property
    def chat(self) -> str | None:
        """The chat this run is a turn of (the one an agent asked from it is in too). None
        outside a chat's turn."""
        source = (self._env.run or {}).get("source") or {}
        return source.get("id") if source.get("kind") == "chat" else None

    @property
    def project(self) -> str | None:
        """The key of the project this run is in, None outside any
        (docs/library/projects.md#runs-carry-their-project)."""
        return ((self._env.run or {}).get("place") or {}).get("project")

    @property
    def settings(self) -> Settings:
        return self._env.settings

    @property
    def ops(self) -> Operations:
        """The engine's operations: what the UI can do, for nodes to do the same way
        (docs/architecture/operations/README.md). Pass `self.ctx.cause` to the ones that change
        data."""
        if self._env.ops is None:
            raise RuntimeError("this node needs the JIG engine, which this run doesn't have")
        return self._env.ops

    @property
    def cause(self) -> dict[str, Any]:
        """This node, in this run, as the cause of an operation (docs/architecture/logging.md)."""
        run = self._env.run or {}
        source = run.get("source") or {}
        return {
            "kind": "run",
            "run": run.get("id"),
            "workflow": run.get("workflow"),
            "node": self.node,
            "label": self.label,
            # What started the run, when it wasn't the user: an automation, another run.
            **({"source": source} if source and source.get("kind") != "user" else {}),
            # Its project and collection, which what it makes joins.
            **(run.get("place") or {}),
        }

    @property
    def tmp(self) -> Path:
        """This run's scratch folder, removed when the run ends."""
        return self._env.tmp

    def path(self, p: str) -> Path:
        """A user-given path: `~` expanded, relative paths taken from the files folder."""
        return files.resolve(self._env.files, p)

    def output_required(self, output: str) -> bool:
        """Whether anything in this run may use an output: a link from it to a node that runs or
        may still run, the Group Output, or a Preview (Blender's `output_is_required`). An output
        declared `on_demand` can be left as None when it isn't
        (docs/graph/nodes/special-sockets.md#on-demand-outputs)."""
        return self._required is None or output in self._required

    def stream(self, text: str, channel: str = "text") -> None:
        """Append to the node's live text (for example LLM tokens). `channel` separates
        kinds of text, such as a model's "thinking" from its answer."""
        if text:
            self.streams[channel] = self.streams.get(channel, "") + text
            self._emit({"type": "node_stream", "node": self.node, "channel": channel, "text": text})

    def log(self, message: str, level: str = "info") -> None:
        """Add a line to the Info log (docs/editors/info.md): `info`, `warning` or `error`."""
        if level not in ("info", "warning", "error"):
            raise ValueError(f"unknown log level {level!r}")
        self._emit({"type": "node_log", "node": self.node, "level": level, "message": message})

    def event(self, event_type: str, /, **fields: Any) -> None:
        """Add an event of this node's to the run's stream, such as an agent's tool calls
        (docs/editors/chat/chat-editor.md#activity)."""
        self._emit({"type": event_type, "node": self.node, **fields})

    def nested_id(self) -> str:
        """A fresh name for something this node runs inside the run (a tool call)."""
        self._nested += 1
        return f"call{self._nested}"

    async def run_nested(
        self, plan: Plan, inputs: dict[str, Any], prefix: str, workflow: str | None = None
    ) -> dict[str, Any]:
        """Run a compiled plan inside this run, as a tool runs inside the agent that called it
        (docs/ai/agents/behaviours.md): its nodes show under `<this node>/<prefix>/`, as a
        group instance's do, and go in the run's activity; nothing is cached. Returns its
        outputs by id; a failing node raises `NodeError` with its nested path. `workflow`: the
        workflow's id, whose zone state it keeps with this run's."""
        from .executor import Executor  # the executor imports this module

        base = f"{self.node}/{prefix}"

        def emit(event: dict[str, Any]) -> None:
            if event["type"] in ("result", "node_outputs"):  # the caller reports what it got
                return
            if "node" in event:
                node = event["node"]
                event = {**event, "node": f"{base}/{node}"}
            if event["type"] == "nodes_skipped":
                nodes, through = ([f"{base}/{n}" for n in event[k]] for k in ("nodes", "through"))
                event = {**event, "nodes": nodes, "through": through}
            self._emit(event)

        def record(rec: dict[str, Any]) -> None:
            if self._record:
                self._record({**rec, "node": f"{base}/{rec['node']}"})

        return await Executor(plan, emit, inputs, self._env, None, "off", record, workflow).run()

    def progress(self, fraction: float | None, message: str | Message | None = None) -> None:
        """How far the node has got, and what it's doing: the engine's words as a `Message`,
        sent as `said` beside them; a program's (Git's, FFmpeg's) as they came."""
        event: dict[str, Any] = {"type": "node_progress", "node": self.node, "fraction": fraction}
        if message:
            event["message"] = str(message)
            if isinstance(message, Message):
                event["said"] = message.said()
        self._emit(event)
