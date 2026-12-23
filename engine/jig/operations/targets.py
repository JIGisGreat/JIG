"""What automations and tasks run (docs/automation/automations.md#shape): a workflow asset with
input bindings, or an agent sent a message, its reply kept in a chat if the target says so."""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from .. import agents, automations
from .. import bindings as bindings_
from ..compiler import errors_in
from ..messages import Message, Value, reason, why_missing
from ..runs import Run
from .base import Invalid, NotFound, OperationsBase, Unavailable
from .turn_events import _heard, _quiet, _reply_node, _steps, _thinking, _written, kept_error


class TargetOps(OperationsBase):
    def target_info(self, key: str) -> dict[str, Any]:
        """What a workflow asset key runs, for an automation or a task: its name, workflow and
        Group Input sockets, or why it's missing."""
        try:
            wf = self.runnable(key)
        except (NotFound, Invalid) as e:
            return {"key": key, **why_missing(e)}
        saved = self.library.load(wf.id)
        resolved, _ = self.library.resolve_workflow(wf)
        return {
            "key": key,
            "name": wf.name,
            "workflow": {"id": wf.id, "name": saved.name if saved else wf.name},
            "inputs": [s.model_dump(mode="json") for s in wf.groups[wf.root].interface.inputs],
            # What it gives, for a dashboard's workflow form to show.
            "outputs": [s.model_dump(mode="json") for s in wf.groups[wf.root].interface.outputs],
            "usage": wf.groups[wf.root].usage,
            # How each input's widget looks, from what it's linked to inside.
            "hints": agents.input_hints(resolved, self.registry) if self.registry else {},
        }

    def agent_target_info(self, target: automations.Target) -> dict[str, Any]:
        """An agent an automation or a task runs, for the editor: its name, or why it's
        missing."""
        a = self.agents.get(target.agent or "")
        if a is None:
            return {
                "key": target.agent,
                "kind": "agent",
                **why_missing(Message("the agent is missing")),
            }
        return {"key": a.key, "kind": "agent", "name": a.name, "icon": a.icon, "inputs": []}

    def start_target(
        self,
        target: automations.Target | str | None,
        bindings: dict[str, bindings_.Binding],
        event: dict[str, Any],
        source: dict[str, Any],
        klass: str,
        place: Mapping[str, Any] | None = None,
        window: str | None = None,
    ) -> tuple[Run | None, Value | None]:
        """Run a workflow asset with input bindings (docs/automation/automations.md#inputs): a
        value, or a field of `event` (what fired it, or the task it does). Or send an agent its
        message, with the event's fields filled in, its reply going to a new chat if the target
        says so. Returns the run, or None and why it couldn't start. `window` as `start_run`'s.
        A task of a synced list starts read from outside: its words came from a server
        (docs/architecture/safeguards/untrusted-content.md#what-counts-as-outside)."""
        run, why = self._target_run(target, bindings, event, source, klass, place, window)
        task = run is not None and source.get("kind") == "task"
        if task and run and self._list_synced(str(source.get("list") or "")):
            self.note_run_read(run.id, [{"kind": "task", "title": str(source.get("title"))}])
        if task and run:  # its writer's reads, as an automation's runs start with
            self.note_run_read(run.id, self.untrusted.made(f"task:{source.get('id')}"))
        return run, why

    def _target_run(
        self,
        target: automations.Target | str | None,
        bindings: dict[str, bindings_.Binding],
        event: dict[str, Any],
        source: dict[str, Any],
        klass: str,
        place: Mapping[str, Any] | None,
        window: str | None,
    ) -> tuple[Run | None, Value | None]:
        if isinstance(target, automations.Target) and target.agent is not None:
            return self._start_agent_target(target, event, source, klass, place, window)
        key = target.workflow if isinstance(target, automations.Target) else target
        if not key:
            return None, Message("it doesn't say what to run")
        try:
            wf = self.runnable(key)
        except (NotFound, Invalid) as e:
            return None, reason(e)
        inputs = bindings_.unattended(bindings, event)
        run, issues = self.start_run(
            wf, inputs, source=source, klass=klass, place=place, window=window
        )
        if run is None:
            return None, errors_in(issues)
        return run, None

    def _start_agent_target(
        self,
        target: automations.Target,
        event: dict[str, Any],
        source: dict[str, Any],
        klass: str,
        place: Mapping[str, Any] | None = None,
        window: str | None = None,
    ) -> tuple[Run | None, Value | None]:
        if not target.agent:
            return None, Message("it doesn't say which agent to ask")
        a = self.agents.get(target.agent)
        if a is None:
            return None, Message("the agent it sends to is missing")
        try:
            wf, values = self.agent_inputs(a)
        except Invalid as e:
            return None, reason(e)
        message = automations.fill(target.message, event).strip()
        if not message:
            return None, Message("it doesn't say what to send the agent")
        inputs = {**values, "agent_message": message, "agent_temporary": False}
        src = {**source, "agent": {"key": a.key, "name": a.name}}
        run, issues = self.start_run(
            wf, inputs, source=src, klass=klass, place=place, window=window
        )
        if run is None:
            return None, errors_in(issues)
        if target.chat:
            title = str(source.get("title") or source.get("name") or a.name)
            run.on_done.append(lambda r: self._later(self._post_reply(r, a, title, message)))
        return run, None

    async def _post_reply(self, run: Run, a: agents.Agent, title: str, message: str) -> None:
        """Put what an automation or a task asked an agent, and its reply, in a new chat for the
        user to find (docs/automation/automations.md#shape)."""
        events = _heard(run.events, _quiet(run.plan))
        steps = _steps(events)
        thinking = _thinking(events)
        reply: dict[str, Any] = {
            "role": "assistant",
            "run": run.id,
            "activity": {
                "duration_ms": run.duration_ms,
                "steps": steps,
                **({"thinking": True} if thinking else {}),
            },
            **({"thinking": thinking} if thinking else {}),
        }
        if written := _written(events, _reply_node(run.plan)):
            reply["written"] = written
        if run.status == "succeeded":
            out = (run.outputs or {}).get("agent_reply")
            reply.update(content=out if isinstance(out, str) else json.dumps(out), status="done")
            own = agents.own_outputs(run.outputs, run.output_sockets)
            if own:
                reply["outputs"] = own
        else:
            error = run.error or {}
            reply.update(content="", status=run.status, error=error.get("message") or run.status)
            reply.update(kept_error(error))
        try:
            with self._db():
                chat = await self.chats.create(a.key, title, project=run.place.get("project"))
                said = [{"role": "user", "content": message}, reply]
                saved = await self.chats.append(chat["id"], said)
        except (NotFound, Unavailable, Invalid) as e:
            self.log.error(f"Couldn't keep {a.name}'s reply in a chat: {e}", run=run.id)
            return
        # What the run read is in the chat now: its agent's side effects there ask (untrusted.py).
        self.carry_reads(self.scope_for(run.id), f"chat:{chat['id']}")
        self.embed_soon([m["id"] for m in saved])
        self._join_made(run.place, keys=[f"chat:{chat['id']}"])
        self._chat_changed(chat["id"], "created", None, run=run.id)
        if run.source.get("kind") == "task" and run.source.get("id"):
            self._task_chat(str(run.source["id"]), run.id, chat["id"])
