"""MCP tools listed and called (docs/ai/mcp/call-mcp-tool.md): a call's arguments checked
against the tool's input schema first, asked about when an agent makes it unless the user has
marked the tool Read Only, and what it gives back made JIG's values (`mcp/calls.py`)."""

from __future__ import annotations

import asyncio
import difflib
import functools
import hashlib
import json
from typing import TYPE_CHECKING, Any

from mcp_types import Tool

from .. import agents, mcp
from ..agents.mcp_tools import split
from ..compiler import compile_workflow, errors_in
from ..mcp import McpServer
from ..messages import Message, Value, reason
from .base import Invalid, NotFound, OperationsBase
from .errors import Failed
from .mcp import _tool

if TYPE_CHECKING:
    from ..context import NodeContext

CALL_NODE = "agents.call_mcp_tool"


class McpCallOps(OperationsBase):
    # ── MCP tools (docs/ai/mcp/call-mcp-tool.md) ─────────────────────────────

    @functools.cached_property
    def mcp_clips(self) -> mcp.Clips:
        """The audio tools gave, in the cache, swept as images are."""
        return mcp.Clips(self.paths.cache / "mcp-audio")

    async def list_mcp_tools(self, id: str, fresh: bool = False) -> list[dict[str, Any]]:
        """A server's tools, its session opened if it isn't: each one's name, title,
        description, hints, whether it's Read Only, and its input and output schemas."""
        s = self._mcp_server(id)
        return [
            {
                **_tool(t, s.read_only),
                "input_schema": t.input_schema,
                "output_schema": t.output_schema,
            }
            for t in await self.mcp_tools(id, fresh)
        ]

    def mcp_tool_suggestions(self) -> list[dict[str, Any]]:
        """The tools of the servers listed since they last changed, by server, starting none."""
        out = []
        for s in self.mcp_servers.items:
            for t in self.mcp_sessions.listed.get(s.id, []):
                out.append(
                    {
                        "value": t.name,
                        "label": t.title or t.name,
                        "detail": t.description or "",
                        "group": s.name,
                    }
                )
        return out

    async def _mcp_tool(self, s: McpServer, name: str) -> Tool:
        """The tool of that name, its list read again once if it isn't there (the server may
        have added it)."""
        for fresh in (False, True):
            found = await self.mcp_tools(s.id, fresh)
            tool = next((t for t in found if t.name == name), None)
            if tool is not None:
                return tool
        names = [t.name for t in found]
        near = difflib.get_close_matches(name, names, 1, 0.6)
        if near:
            raise Invalid(
                "“{server}” has no tool {name}: did you mean {near}?",
                server=s.name,
                name=repr(name),
                near=repr(near[0]),
            )
        raise Invalid(
            "“{server}” has no tool {name}: List MCP Tools has its tools",
            server=s.name,
            name=repr(name),
        )

    async def call_mcp_tool(
        self, id: str, tool: str, arguments: Any = None, ctx: NodeContext | None = None
    ) -> dict[str, Any]:
        """Call a server's tool: Result (its structured content, else every item it gave),
        Text, Images (image references) and Audio (Media). Arguments that don't fit its schema
        are refused before it's called, and a tool's failure is a `Failed`."""
        s = self._mcp_server(id)
        name = tool.strip()
        if not name:
            raise Invalid("Give the tool's name: List MCP Tools has them")
        args = mcp.arguments_of(arguments)
        if isinstance(args, Message):
            raise Invalid(args)
        found = await self._mcp_tool(s, name)
        if (why := mcp.unfit(found, args)) is not None:
            raise Invalid(why)
        if ctx is not None:
            await self._mcp_approved(s, found, args, ctx)
            if not s.trusted:
                # Whatever it gives, an error too, is the server's, unless the user trusts it:
                # an agent's side effects in this chat or run ask from now on
                # (docs/architecture/safeguards/untrusted-content.md).
                self.note_read([{"kind": "mcp", "server": s.name, "tool": name}], ctx)
        try:
            result = await self.mcp_sessions.call(id, self._mcp_spec(s), name, args)
        except mcp.McpError as e:
            raise Invalid(self._mcp_failure(s, e)) from e
        if result.is_error:
            raise Failed("{tool} failed: {error}", tool=name, error=mcp.failure(result))
        outcome = mcp.Outcome(lambda raw: self.keep_image(raw, name), self.mcp_clips)
        return outcome.outputs(result)

    async def _mcp_approved(
        self, s: McpServer, t: Tool, args: dict[str, Any], ctx: NodeContext
    ) -> None:
        """When an agent's tool makes the call, it's asked about as that server's tool, with its
        own approval setting in the agent's tools or Call MCP Tool's: unless it's Read Only."""
        offered = agents.CURRENT_TOOLS.get()
        if offered is None or t.name in s.read_only:
            return
        key = f"mcp:{s.id}/{t.name}"
        mine = next((x for x in offered if x.key == key), None) or next(
            (x for x in offered if x.key == f"node:{CALL_NODE}"), None
        )
        spec = self.registry.nodes.get(CALL_NODE) if self.registry else None
        tool = agents.Tool(
            key=key,
            kind="mcp",
            ref=f"{s.id}/{t.name}",
            label=f"{t.title or t.name} ({s.name})",
            side_effects=[spec.side_effects] if spec and spec.side_effects else [key],
            approval=mine.approval if mine else "default",
        )
        allowed, how = await self.approve(tool, args, ctx, ctx.nested_id())
        if not allowed:
            raise Failed(
                "the user didn't allow it"
                if how != "timeout"
                else "nobody answered in time, so it didn't run"
            )

    # ── MCP tools for agents (docs/ai/mcp/agent-tools.md) ───────────

    def note_mcp_offered(self, tools: list[agents.Tool], ctx: NodeContext) -> None:
        """An untrusted server's tools offered to a model over HTTP: their descriptions and
        schemas are the server's words, sent with every turn, so the chat or run counts as having
        read them, once for each list as it's offered, and again when it changes. A stdio server
        is a program the user runs on this machine, which could do anything it asked for
        without a model, so its list doesn't count
        (docs/architecture/safeguards/untrusted-content.md#what-counts-as-outside)."""
        offered: dict[str, list[agents.Tool]] = {}
        for t in tools:
            if t.kind == "mcp" and t.available:
                offered.setdefault(split(t.ref)[0], []).append(t)
        found = []
        for server, listed in offered.items():
            try:
                s = self._mcp_server(server)
            except NotFound:
                continue
            if s.trusted or s.transport == "stdio":
                continue
            words = json.dumps(
                sorted([t.ref, t.description, t.parameters] for t in listed),
                default=str,
                sort_keys=True,
            )
            digest = hashlib.sha256(words.encode()).hexdigest()[:12]
            found.append({"kind": "mcp_tools", "server": s.name, "list": digest})
        if found:
            self.note_read(found, ctx)

    @functools.cached_property
    def mcp_unreached(self) -> dict[str, Value]:
        """Why each server an agent's tools named couldn't be reached, the last time it
        couldn't."""
        return {}

    async def reach_mcp(self, *values: Any) -> None:
        """The servers that `tools` values name listed, those that aren't yet, side by side, so
        their tools resolve; why one couldn't be reached is kept, to say so."""
        ids = {split(e.ref)[0] for v in values for e in agents.entries(v) if e.kind == "mcp"}

        async def reach(id: str) -> None:
            try:
                await self.mcp_tools(id)
                self.mcp_unreached.pop(id, None)
            except (Invalid, NotFound) as e:
                self.mcp_unreached[id] = reason(e)

        known = {s.id for s in self.mcp_servers.items}
        missing = [i for i in ids if i in known and i not in self.mcp_sessions.listed]
        await asyncio.gather(*(reach(i) for i in missing))

    def mcp_entry_tools(self, e: agents.ToolEntry) -> list[agents.Tool]:
        """The tools an `mcp` entry names, from its server's last list: one, or every one of a
        server. One that can't be resolved is a tool that isn't available, saying why."""
        server, name = split(e.ref)
        key = f"mcp:{e.ref}"

        def off(label: str, why: Message) -> list[agents.Tool]:
            return [agents.Tool(key, "mcp", e.ref, label, available=False, why=why, entry=e)]

        try:
            s = self._mcp_server(server)
        except NotFound:
            return off(name or server, Message("there's no MCP server {server}", server=server))
        label = f"{name} ({s.name})" if name else s.name
        listed = self.mcp_sessions.listed.get(s.id)
        if listed is None:
            why = self.mcp_unreached.get(s.id)
            if why is not None:
                return off(
                    label, Message("“{server}” can't be reached: {error}", server=s.name, error=why)
                )
            return off(label, Message("“{server}” hasn't been reached yet", server=s.name))
        spec = self.registry.nodes.get(CALL_NODE) if self.registry else None
        changes = (spec.side_effects if spec else "") or CALL_NODE
        if not name:
            return [
                agents.mcp_tool(
                    s.id,
                    s.name,
                    t,
                    t.name in s.read_only,
                    changes,
                    agents.ToolEntry(kind="mcp", ref=f"{s.id}/{t.name}", approval=e.approval),
                )
                for t in listed
            ]
        t = next((t for t in listed if t.name == name), None)
        if t is None:
            return off(label, Message("“{server}” has no tool {name}", server=s.name, name=name))
        return [agents.mcp_tool(s.id, s.name, t, t.name in s.read_only, changes, e)]

    async def run_mcp_tool(
        self, tool: agents.Tool, args: dict[str, Any], ctx: NodeContext, prefix: str
    ) -> dict[str, Any]:
        """An agent's MCP tool run as a workflow of Call MCP Tool, given its server, its name,
        and the set arguments with the model's (a null one left out, as a model leaves one
        out). Returns its result, and its pictures and sound when it gave them."""
        assert self.registry is not None
        server, name = split(tool.ref)
        spec = self.registry.nodes[CALL_NODE]
        call = agents.node_tool(
            spec,
            self.registry,
            agents.ToolEntry(kind="node", ref=CALL_NODE, set={"server": server, "tool": name}),
        )
        wf = agents.node_workflow(call)
        given = {**tool.set, **{k: v for k, v in args.items() if v is not None}}
        plan = compile_workflow(wf, self.registry)
        if not plan.ok:
            errors = errors_in(plan.issues)
            raise Invalid("“{label}” can't run: {errors}", label=tool.label, errors=errors)
        got = await ctx.run_nested(plan, {"arguments": given}, prefix, wf.id)
        out: dict[str, Any] = {"result": got.get("result")}
        if got.get("images"):
            out["images"] = got["images"]
        if got.get("audio"):
            out["audio"] = got["audio"]
        return out

    async def sweep_mcp_audio(self) -> int:
        """Delete the audio tools gave that nothing has used for an hour."""
        return await self._sweep_unused(self.mcp_clips, mcp.AUDIO_PREFIX)
