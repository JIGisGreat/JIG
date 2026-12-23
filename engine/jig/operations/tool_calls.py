"""Agents' tool calls carried out (docs/ai/tools/approving.md): asked about when
they have side effects, run, recorded, and their results made what the model is told."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING, Any

from .. import agents, images
from ..context import CALLING
from ..executor import NodeError
from ..messages import Message, message_of
from .base import Failed, Invalid, NotFound, OperationsBase

if TYPE_CHECKING:
    from ..context import NodeContext


class ToolCallOps(OperationsBase):
    # ── Tool calls (docs/ai/tools/approving.md) ─────────────────

    async def use_tool(
        self,
        tools: list[agents.Tool],
        name: str,
        arguments: Any,
        ctx: NodeContext,
        skills: list[agents.Skill] | None = None,
    ) -> dict[str, Any]:
        """Carry out a model's tool call from an Agent node: ask first if it has side effects and
        its setting says so, run it, and record it. Returns the call as the node reports it, with
        `content`, what the model is told."""
        from ..activity import summarize

        args = agents.json_args(arguments)
        call = ctx.nested_id()
        started = time.perf_counter()
        if name == agents.LOAD_SKILL and skills:
            return self._load_skill(tools, args, ctx, call, skills)
        tool = next((t for t in tools if t.name == name and t.available), None)
        if tool is None:
            names = ", ".join(t.name for t in tools if t.available)
            said = (
                Message(
                    "There's no tool called {name}. The tools are: {names}.",
                    name=repr(name),
                    names=names,
                )
                if names
                else Message(
                    "There's no tool called {name}, and there are no tools.", name=repr(name)
                )
            )
            content = str(said)
            ctx.event(
                "tool_call",
                call=call,
                tool=name,
                label=name,
                kind="unknown",
                arguments=summarize(args),
                side_effects=[],
            )
            ctx.event(
                "tool_result",
                call=call,
                ok=False,
                error=content,
                error_said=said.said(),
                duration_ms=0,
            )
            return {
                "call": call,
                "tool": name,
                "label": name,
                "ok": False,
                "arguments": args,
                "error": content,
                "content": content,
            }
        args = agents.plural_arguments(tool, args)
        checked = tool.kind == "mcp"  # against its server's schema, as Call MCP Tool runs
        said = agents.broken_arguments(arguments) or (
            None
            if checked
            else agents.unknown_arguments(tool, args) or agents.missing_arguments(tool, args)
        )
        if said is None and not checked:
            args, said = agents.typed_arguments(tool, args)
        ctx.event(
            "tool_call",
            call=call,
            tool=tool.name,
            key=tool.key,
            label=tool.label,
            kind=tool.kind,
            arguments=self._tool_args(tool, args),
            side_effects=tool.side_effects,
        )
        if said:
            wrong = str(said)
            ctx.event(
                "tool_result",
                call=call,
                ok=False,
                error=wrong,
                error_said=said.said(),
                duration_ms=0,
            )
            return {
                "call": call,
                "tool": tool.name,
                "key": tool.key,
                "label": tool.label,
                "ok": False,
                "arguments": args,
                "error": wrong,
                "content": wrong,
            }
        # Call MCP Tool asks about an MCP tool itself, by the same key, as Run Node does.
        if checked:
            allowed, how = True, "asked as it runs"
        else:  # its question names the new places it sends to (untrusted_places.py)
            values = self._call_values(tool, args)
            sends = await self.call_places(self._node_spec(tool), values, ctx)
            allowed, how = await self.approve(tool, args, ctx, call, sends=sends)
        result: dict[str, Any] = {
            "call": call,
            "tool": tool.name,
            "key": tool.key,
            "label": tool.label,
            "arguments": args,
            "approval": how,
        }
        error_said: dict[str, Any] | None = None
        if not allowed:
            denied = (
                Message("Nobody answered in time, so the call wasn't made.")
                if how == "timeout"
                else Message("The user didn't allow this call.")
            )
            content, error_said = str(denied), denied.said()
            result.update(ok=False, denied=True, error=content, content=content)
        else:
            offered = agents.CURRENT_TOOLS.set(tools)
            # What it reads outside the files folder, or a secret, is asked about as it runs,
            # unless the call was let go ahead already (docs/ai/tools/asking-before-reading.md).
            calling = CALLING.set(agents.Calling(tool, args, how != "no side effects", ctx, call))
            try:
                outputs = self._referred(tool, await self.run_tool(tool, args, ctx, call))
                result.update(ok=True, result=outputs, content=agents.result_text(outputs))
                if shown := self._pictures(tool, outputs):
                    result["images"] = shown
            except NodeError as e:
                error, error_said = f"{e.message}", e.said()
                result.update(ok=False, error=error, content=f"The tool failed: {error}")
            except (NotFound, Invalid, Failed, ValueError) as e:
                error_said = message_of(e)
                result.update(ok=False, error=str(e), content=f"The tool failed: {e}")
            finally:
                CALLING.reset(calling)
                agents.CURRENT_TOOLS.reset(offered)
        duration = round((time.perf_counter() - started) * 1000, 2)
        ctx.event(
            "tool_result",
            call=call,
            ok=result["ok"],
            duration_ms=duration,
            **({"result": summarize(result["result"])} if result.get("ok") else {}),
            **({"error": result["error"]} if not result["ok"] else {}),
            **({"error_said": error_said} if error_said and not result["ok"] else {}),
            **({"denied": True} if result.get("denied") else {}),
        )
        run = ctx.run
        self.log.record(
            "tool_call",
            run=run.get("id"),
            workflow=run.get("workflow"),
            node=ctx.node,
            call=call,
            tool={"key": tool.key, "label": tool.label},
            arguments=self._tool_args(tool, args),
            approval=how,
            ok=result["ok"],
            duration_ms=duration,
            **({"error": result["error"]} if not result["ok"] else {}),
            **({"error_said": error_said} if error_said and not result["ok"] else {}),
        )
        return result

    def _node_spec(self, tool: agents.Tool) -> Any:
        """A node tool's node type; None for any other tool."""
        return self.registry.nodes.get(tool.ref) if tool.kind == "node" and self.registry else None

    @staticmethod
    def _call_values(tool: agents.Tool, args: dict[str, Any]) -> dict[str, Any]:
        """A call's values by input id, as its node is given them (`run_tool`)."""
        given = {p.socket: args[p.name] for p in tool.params if args.get(p.name) is not None}
        return {**tool.set, **given}

    def _referred(self, tool: agents.Tool, outputs: dict[str, Any]) -> dict[str, Any]:
        """A tool's outputs with its Media as references, as the model is given them
        (docs/graph/images/image-values.md#media-as-references)."""
        media = {name for _, name, t in tool.outputs if t == "media"}
        return {
            k: self.media_reference(v) if k in media and isinstance(v, dict) else v
            for k, v in outputs.items()
        }

    def _pictures(self, tool: agents.Tool, outputs: dict[str, Any]) -> list[str]:
        """The image references a tool's Image outputs gave, one or a list, to show a model that
        can see (docs/ai/models/replies-and-embeddings.md#images-in-messages)."""
        found: list[str] = []
        for _, name, t in tool.outputs:
            value = outputs.get(name) if t == "image" else None
            for v in value if isinstance(value, list) else [value]:
                if isinstance(v, str) and images.image_id(v) is not None and v not in found:
                    found.append(v)
        return found

    def _tool_args(self, tool: agents.Tool, args: dict[str, Any]) -> dict[str, Any]:
        from ..activity import summarize

        return {k: summarize(v) for k, v in args.items()}
