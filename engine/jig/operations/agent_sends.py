"""Send to Agent: an agent's behaviour run for one message, in a chat as a turn of it or on its
own, waiting for the reply (docs/ai/agents/chats.md#nodes)."""

from __future__ import annotations

from typing import Any

from .. import agents
from ..compiler import errors_in
from ..messages import Message, msg
from ..runs import INTERACTIVE, Run
from .attachments import with_files
from .base import Cause, Invalid, OperationsBase, user

# How the agent's run ended, when it didn't succeed: a sentence each, as translated.
AGENT_ENDED = {
    "failed": msg("the agent failed: {why}"),
    "cancelled": msg("the agent was cancelled: {why}"),
    "held": msg("the agent was held: {why}"),
}
# And when the run gave no reason.
AGENT_ENDED_BARE = {
    "failed": msg("the agent failed"),
    "cancelled": msg("the agent was cancelled"),
    "held": msg("the agent was held"),
}


class AgentSendOps(OperationsBase):
    async def send_to_agent(
        self,
        agent: str,
        message: str,
        chat: str = "",
        cause: Cause | None = None,
        images: list[str] | None = None,
        files: list[str] | None = None,
    ) -> dict[str, Any]:
        """Run an agent's behaviour for one message, its pictures and files attached to it (the
        Send to Agent node):
        in a chat, as a turn of it, or on its own. Waits for the reply, lending this run's turn
        meanwhile."""
        assert self.runs is not None
        cause = cause or user()
        parent = self.runs.get(cause.get("run") or "")
        if chat:
            # What this run read is in the chat's turn, and what the turn reads comes back in
            # its reply (docs/architecture/safeguards/untrusted-content.md#how-long-it-counts).
            mine = self.scope_for(parent.id) if parent else None
            there = f"chat:{chat.strip().removeprefix('chat:')}"
            if mine:
                self.carry_reads(mine, there)
            sent = await self.send_message(chat, message, cause=cause, images=images, files=files)
            run = self.runs.get(sent["run"])
            assert run is not None
            await self.runs.wait_for(parent.id if parent else None, run)
            await self.settled()
            if mine:
                self.carry_reads(there, mine)
            return self._reply(run)
        a = self._agent(agent)
        wf, values = self.agent_inputs(a)
        inputs = {
            **values,
            "agent_message": with_files(message, self.attached_files(files, cause)),
            "agent_images": images or [],
            "agent_temporary": True,
        }
        source = {
            **{k: v for k, v in cause.items() if k != "text"},
            "agent": {"key": a.key, "name": a.name},
        }
        run, issues = self.start_run(
            wf,
            inputs,
            source=source,
            klass=parent.klass if parent else INTERACTIVE,
            place=parent.place if parent else cause,
            window=self._window_of(cause),
        )
        if run is None:
            errors = errors_in(issues)
            raise Invalid("“{name}” can't run: {errors}", name=a.name, errors=errors)
        await self.runs.wait_for(parent.id if parent else None, run)
        return self._reply(run)

    @staticmethod
    def _reply(run: Run) -> dict[str, Any]:
        if run.status != "succeeded":
            error = run.error or {}
            if not error.get("message"):
                raise Invalid(AGENT_ENDED_BARE.get(run.status, AGENT_ENDED_BARE["failed"]))
            why = Message.taken(error["message"], error.get("said"))
            raise Invalid(AGENT_ENDED.get(run.status, AGENT_ENDED["failed"]), why=why)
        out = run.outputs or {}
        return {
            "reply": out.get("agent_reply", ""),
            "history": out.get("agent_history") or [],
            "outputs": agents.by_name(agents.own_outputs(out, run.output_sockets)),
            "run": run.id,
        }
