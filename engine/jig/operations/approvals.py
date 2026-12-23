"""Approving an agent's side effects (docs/ai/tools/approving.md)."""

from __future__ import annotations

import asyncio
import json
import time
import uuid
from typing import TYPE_CHECKING, Any

from .. import agents
from ..context import CALLING
from ..passed import Resolved, capped

if TYPE_CHECKING:
    from ..context import NodeContext

from .base import (
    Cause,
    Failed,
    Invalid,
    NotFound,
    OperationsBase,
)


class ApprovalOps(OperationsBase):
    # ── Approvals (docs/ai/tools/approving.md) ──────────────────

    def _turn_context(
        self, run_id: str | None, ctx: NodeContext
    ) -> tuple[str | None, dict[str, Any] | None, dict[str, Any]]:
        """The chat a run belongs to, the agent making the call, and what started it all,
        following runs that started others. The agent is the call's own (`ctx.agent`): one asked
        by another runs inside the asker's run, and its calls are its own, not the asker's."""
        chat, agent, root = None, None, {"kind": "user"}
        for r in self.runs.ancestry(run_id) if self.runs else []:
            src = r.source or {}
            if src.get("kind") == "chat" and chat is None:
                chat = src.get("id")
            if agent is None and isinstance(src.get("agent"), dict):
                agent = src["agent"]
            root = src
        key = ctx.agent
        if key and (agent or {}).get("key") != key:
            a = self.agents.get(key)
            agent = {"key": key, "name": a.name if a else key}
        return chat, agent, root

    async def approve(
        self,
        tool: agents.Tool,
        args: dict[str, Any],
        ctx: NodeContext,
        call: str,
        reaches: list[dict[str, str]] | None = None,
        sends: list[dict[str, str]] | None = None,
        places_only: bool = False,
        sender: str | None = None,
        limit: dict[str, str] | None = None,
    ) -> tuple[bool, str]:
        """Whether a tool call may go ahead, asking the user if its setting says so, and how
        that was decided: "no side effects", "never ask", "allowed for this chat", or the
        user's answer ("once", "chat", "always", "deny"), or "timeout". With `limit`, a limit
        on what goes out the call would pass (an agent's mail to many,
        docs/architecture/safeguards/what-goes-out.md#mail), it always asks. With `reaches`, what
        the call would read outside the files folder or a secret it would be given, asked about
        as a side effect is (docs/ai/tools/asking-before-reading.md). Once the chat or run has
        read something from outside, it asks whatever the setting, and an Allow for This Chat
        holds only until more is read; with `sends`, places it would send to that the agent
        (`sender`, else the call's) hasn't before, it always asks
        (docs/architecture/safeguards/untrusted-content.md). `places_only`: the call itself was
        let go ahead, and only the places are asked about, so Allow for This Chat allows them
        alone, never the tool."""
        run_id = ctx.run.get("id")
        chat, agent, root = self._turn_context(run_id, ctx)
        scope = self.scope_for(run_id)
        read, count = self.untrusted.read(scope)
        setting = self._approval_setting(tool, (agent or {}).get("key", ""))
        if places_only or (not tool.side_effects and not reaches):
            asks = False
        elif not read:
            # The user's Allow for This Chat holds whatever the setting (1f98).
            asks = setting != "never" and (scope, tool.key) not in self.allowed
        else:
            asks = self.allowed_read.get((scope, tool.key), -1) < count
        if not asks and not sends and not limit:
            if not tool.side_effects and not reaches:
                return True, "no side effects"
            return True, "never ask" if not read and setting == "never" else "allowed for this chat"
        answer, asked = await self.ask(tool, args, ctx, call, reaches, read, sends, limit)
        # A question only about places allows them, never the tool for the chat.
        if answer == "chat" and asks:
            self.allowed.add((scope, tool.key))
            if read:
                self.allowed_read[(scope, tool.key)] = count
        if sends and answer in agents.USER_ANSWERS:
            self.untrusted.use(sender or self._sender(agent, root, ctx), sends)
        self.log.record(
            "approval",
            run=run_id,
            node=ctx.node,
            call=call,
            tool={"key": tool.key, "label": tool.label},
            setting=setting,
            answer=answer,
            asked=asked,
            answered=time.time(),
            **({"reaches": reaches} if reaches else {}),
            **({"read": read} if read else {}),
            **({"sends": sends} if sends else {}),
            **({"limit": limit} if limit else {}),
        )
        return answer in ("once", "chat", "always"), answer

    async def ask(
        self,
        tool: agents.Tool,
        args: dict[str, Any],
        ctx: NodeContext,
        call: str,
        reaches: list[dict[str, str]] | None = None,
        read: list[dict[str, str]] | None = None,
        sends: list[dict[str, str]] | None = None,
        limit: dict[str, str] | None = None,
        consent: dict[str, str] | None = None,
    ) -> tuple[str, float]:
        """Ask the user about a call, or a run paused at a limit on what goes out (`limit`,
        docs/architecture/safeguards/what-goes-out.md), and wait for the answer: "once",
        "chat", "always", "deny", or "timeout" after the approval timeout, and when it was
        asked. Asked where every approval is: the event, the log (a warning to answer in
        Notifications when nobody's watching, or for a paused run), the queue's list."""
        run_id = ctx.run.get("id")
        chat, agent, root = self._turn_context(run_id, ctx)
        settings = self.settings()
        loop = asyncio.get_running_loop()
        approval = agents.Approval(
            id=uuid.uuid4().hex,
            run=run_id,
            node=ctx.node,
            call=call,
            tool=tool,
            # Whole, never cut short: what's allowed is what's shown.
            arguments=json.loads(json.dumps(args, default=str)),
            chat=chat,
            agent=agent,
            source=root,
            reaches=list(reaches or []),
            read=list(read or []),
            sends=list(sends or []),
            limit=limit,
            consent=consent,
            timeout=settings.approval_timeout,
            answer=loop.create_future(),
        )
        self.approvals[approval.id] = approval
        ctx.event("approval", call=call, approval=approval.info())
        who = (agent or {}).get("name") or "An agent"
        # An MCP client's call waits for an answer in Notifications as an automation's does
        # (docs/ai/mcp/jig-as-a-server.md).
        paused = tool.kind in ("limit", "consent")
        unattended = paused or root.get("kind") in ("automation", "task", "mcp")
        where = {"run": run_id, "approval": approval.id}
        if tool.kind == "consent":
            asked = f"{tool.label} asks whether a real person in a picture agreed to it"
        elif paused:
            asked = f"{tool.label} paused its run at a limit on what goes out"
        elif root.get("kind") == "mcp":
            asked = f"{root.get('client')} wants to use {tool.label} through MCP"
        else:
            asked = f"{who} wants to use {tool.label}"
        self.log.add(
            "warning" if unattended else "info",
            asked + (": answer it in Notifications" if unattended else ""),
            **where,
            **({"notify": True} if unattended else {}),
        )
        self._changed("approvals", id=approval.id, action="asked")
        assert approval.answer is not None
        try:
            waiting = asyncio.wait_for(approval.answer, approval.timeout)
            answer = await (
                self.runs.step_aside(run_id, waiting, "approval") if self.runs else waiting
            )
        except TimeoutError:
            answer = "timeout"
        finally:
            self.approvals.pop(approval.id, None)
            self._changed("approvals", id=approval.id, action="answered")
        ctx.event("approval_answered", call=call, approval=approval.id, answer=answer)
        return answer, approval.asked

    async def ask_to_reach(self, node: Any, spec: Any, kwargs: dict[str, Any], ctx: NodeContext):
        """Before a node runs inside a model's tool call that hasn't been let go ahead already:
        when it would read outside the files folder, or give the model a secret variable's value,
        ask about the call as for a side effect, under the tool's setting, and refuse the node if
        the user doesn't allow it (docs/ai/tools/asking-before-reading.md)."""
        if (calling := CALLING.get()) is not None and not calling.cleared:
            await self._ask_reaching(agents.reaches(node, spec, kwargs, ctx.path("")), ctx)

    async def ask_to_read(self, value: Any, ctx: NodeContext) -> None:
        """Before a model's argument of a kind read from a file (an image) is read into the cache
        for its tool, as `ask_to_reach` asks before a node reads one."""
        calling: agents.Calling | None = CALLING.get()
        if calling is None or calling.cleared:
            return
        paths = agents.read_outside(value, ctx.path(""))
        await self._ask_reaching([{"kind": "path", "path": p} for p in paths], ctx)

    async def ask_to_reach_address(self, url: str, where: str, ctx: NodeContext) -> None:
        """Before a Web node inside a model's tool call reads an address on this machine or the
        local network (`where`: machine or network), as `ask_to_reach` asks before a path
        outside the files folder (docs/nodes/web.md#this-machine-and-the-local-network)."""
        calling: agents.Calling | None = CALLING.get()
        if calling is None or calling.cleared:
            return
        await self._ask_reaching([{"kind": "address", "url": url, "where": where}], ctx)

    async def _ask_reaching(self, found: list[dict[str, str]], ctx: NodeContext) -> None:
        calling: agents.Calling | None = CALLING.get()
        if not found or calling is None:
            return
        allowed, how = await self.approve(
            calling.tool, calling.arguments, ctx, ctx.nested_id(), found
        )
        if not allowed:
            raise Failed(
                "the user didn't allow reading this"
                if how != "timeout"
                else "nobody answered in time, so it wasn't read"
            )
        calling.cleared = True  # asked once for the call: the rest of it goes ahead

    def capped_agent(self, new: agents.Agent, before: agents.Agent | None) -> agents.Agent:
        """An agent as a model's call made or changed it: what it changed asks at least once per
        chat where it would otherwise go unasked (`passed.capped`); outside one, as given."""
        if CALLING.get() is None:
            return new
        tools = new.values.get("agent_tools")
        had = (
            (list(before.values.get("agent_tools") or []), before.tool_approval)
            if before is not None
            else None
        )
        given = list(tools) if isinstance(tools, list) else []

        def resolve(entries: list[Any]) -> Resolved:
            return {
                t.key: (t.approval, {"kind": t.kind, "ref": t.ref})
                for t in self.resolve_tools(entries)
                if t.available
            }

        out, approval = capped(
            had, given, new.tool_approval, self.settings().tool_approval, resolve
        )
        if out == given and approval == new.tool_approval:
            return new
        values = {**new.values, **({"agent_tools": out} if isinstance(tools, list) else {})}
        return new.model_copy(update={"values": values, "tool_approval": approval})

    def capped_skill_tools(self, had: Any, given: list[agents.ToolEntry]) -> list[agents.ToolEntry]:
        """A skill's tool entries as a model's call writes them: one it added, or whose approval
        it changed, asks once per chat unless it asks always, since the tools a skill lends are
        approved as the agent that loads it approves its own, which may be Never Ask, and no
        skill's entry is the user's to have left unasked; outside a model's call, as given
        (docs/ai/tools/approving.md#never-ask-by-any-route)."""
        if CALLING.get() is None:
            return given
        was = {(e.kind, e.ref): e.approval for e in agents.entries(had)}
        return [
            e.model_copy(update={"approval": "once"})
            if e.approval in ("default", "never") and was.get((e.kind, e.ref)) != e.approval
            else e
            for e in given
        ]

    def _approval_setting(self, tool: agents.Tool, agent: str) -> str:
        """How a tool asks before a call with side effects: its own setting, else its agent's,
        else Preferences'. A behaviour's own tools follow its agent too (6a83)."""
        setting = tool.approval
        if setting == "default":
            a = self.agents.get(agent)
            setting = a.tool_approval if a and a.tool_approval != "default" else "default"
        return self.settings().tool_approval if setting == "default" else setting

    def runs_unasked(self, agent: str, chat: str, workflow: str) -> bool:
        """Whether an agent could run a workflow as its tool in a chat without asking the user:
        it's among the agent's own tools, and has no side effects, or they're set to Never Ask or
        allowed for this chat; once the chat has read from outside, only allowed since
        (docs/editors/chat/widgets.md#what-a-widget-runs)."""
        a = self.agents.get(agent)
        if a is None:
            return False
        # Only the entries that could name it, so a long list isn't resolved whole.
        named = [
            e
            for e in agents.entries(a.values.get("agent_tools"))
            if e.kind == "catalogue" or (e.kind == "workflow" and e.ref == workflow)
        ]
        key = f"workflow:{workflow}"
        tool = next((t for t in self.resolve_tools(named) if t.key == key and t.available), None)
        if tool is None:
            return False
        scope = agents.scope_of(chat, None)
        if not tool.side_effects:
            return True
        if (read := self.untrusted.read(scope))[0]:  # what was read asks: untrusted-content.md
            return self.allowed_read.get((scope, key), -1) >= read[1]
        return self._approval_setting(tool, agent) == "never" or (scope, key) in self.allowed

    def list_approvals(self) -> list[dict[str, Any]]:
        """Tool calls waiting for the user, oldest first."""
        return [a.info() for a in sorted(self.approvals.values(), key=lambda a: a.asked)]

    def answer_approval(self, approval_id: str, answer: str, cause: Cause | None = None) -> dict:
        """Answer a waiting tool call: once, chat (allow it for the rest of the chat), always
        (the agent never asks about this tool again) or deny."""
        a = self.approvals.get(approval_id)
        if a is None or a.answer is None or a.answer.done():
            raise NotFound("that question has been answered, or it timed out")
        if answer not in agents.ANSWERS:
            raise Invalid("an answer is one of {list}", list=", ".join(agents.ANSWERS))
        if a.limit and answer not in ("once", "deny"):
            # A limit is passed once, or not: never for the chat, nor always.
            raise Invalid("a limit on what goes out is passed once, or not at all")
        if a.consent and answer not in ("once", "deny"):
            raise Invalid("consent is given for this picture, or not")
        if answer == "always":
            if a.read or a.sends:
                raise Invalid(
                    "Always Allow isn't offered once the chat has read from outside, or when it "
                    "sends somewhere new"
                )
            if not a.agent:
                raise Invalid("Always Allow needs an agent to remember it")
            if a.tool.lent_by:
                raise Invalid(
                    "“{label}” is {lent_by}'s, lent for the turn",
                    label=a.tool.label,
                    lent_by=a.tool.lent_by,
                )
            self._always_allow(a.agent.get("key", ""), a.tool, cause)
        a.answer.set_result(answer)
        if a.tool.kind == "consent":
            verb = "Stopped" if answer == "deny" else "Went on with"
            self._done(f"{verb} a picture of a person, asked about consent", cause, run=a.run)
            return {"id": a.id, "answer": answer}
        if a.tool.kind == "limit":
            verb = "Stopped" if answer == "deny" else "Went on with"
            self._done(f"{verb} a run paused at a limit on what goes out", cause, run=a.run)
            return {"id": a.id, "answer": answer}
        verb = "Denied" if answer == "deny" else "Allowed"
        who = (a.agent or {}).get("name") or a.source.get("client") or "an agent"
        self._done(f"{verb} {a.tool.label} for {who} ({answer})", cause, run=a.run)
        return {"id": a.id, "answer": answer}

    def _always_allow(self, key: str, tool: agents.Tool, cause: Cause | None) -> None:
        """Set a tool to Never Ask in an agent's Tools, adding an entry for it if it came from a
        category or catalogue."""
        a = self.agents.get(key)
        if a is None:
            return
        listed = list(a.values.get("agent_tools") or [])
        for e in listed:
            if isinstance(e, dict) and e.get("kind") == tool.kind and e.get("ref") == tool.ref:
                e["approval"] = "never"
                break
        else:
            listed.insert(0, {"kind": tool.kind, "ref": tool.ref, "approval": "never"})
        self.update_agent(a.key, {"values": {"agent_tools": listed}}, cause)
