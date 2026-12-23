"""JIG as an MCP server (docs/ai/mcp/jig-as-a-server.md): what it offers other clients, picked in
Preferences › Connections › MCP as a `tools` value, listed to them as an agent's tools are named,
and each call made as an agent's is, by Use Tool in a run of its own: asked about when it changes
things, the question in Notifications while the client waits, and logged. What's offered is the
account's to choose, so it has no node, and an API token can't change it (`/api/account/`)."""

from __future__ import annotations

import functools
from typing import Any

import mcp_types as types

from .. import agents, images, mcp
from ..compiler import errors_in
from ..document import Workflow
from ..version import VERSION
from .base import Cause, Invalid, NotFound, OperationsBase

# The node each call runs as, and its outputs.
USE_TOOL = "agents.use_tool"
OUTPUTS = (("result", "Result", "json"), ("text", "Text", "string"), ("images", "Images", "image"))


def call_workflow(tools: list[Any], name: str, arguments: dict[str, Any]) -> Workflow:
    """A call as a workflow of one node: Use Tool, given what's offered, the tool's name and
    its arguments, its outputs to the Group Output."""
    nodes = [
        {
            "id": "use",
            "type": USE_TOOL,
            "values": {"tools": tools, "tool": name, "arguments": arguments},
        },
        {"id": "out", "type": "core.group_output"},
    ]
    links = [{"id": i, "from": ["use", i], "to": ["out", i]} for i, _, _ in OUTPUTS]
    iface = {"inputs": [], "outputs": [{"id": i, "name": n, "type": t} for i, n, t in OUTPUTS]}
    group = {"name": name, "interface": iface, "nodes": nodes, "links": links}
    return Workflow.model_validate(
        {"id": "mcp-call", "name": name, "root": "root", "groups": {"root": group}}
    )


class McpServingOps(OperationsBase):
    # ── JIG as an MCP server (docs/ai/mcp/jig-as-a-server.md) ────────────────

    @functools.cached_property
    def mcp_offer(self) -> mcp.Offer:
        return mcp.Offer(self.paths.settings)

    @functools.cached_property
    def mcp_serving(self) -> mcp.Serving:
        """The endpoint at `/mcp`, while the engine runs."""
        return mcp.Serving(
            lambda: self.mcp_offer.get()["on"], self.mcp_offered, self.serve_mcp_call, VERSION
        )

    def mcp_offer_info(self) -> dict[str, Any]:
        """Whether it's on, what's offered, and the path a client reaches."""
        return {**self.mcp_offer.get(), "path": mcp.PATH}

    def change_mcp_offer(self, changes: dict[str, Any], cause: Cause | None = None) -> dict:
        """Turn the server on or off (`on`), or change what it offers (`tools`)."""
        unknown = sorted(set(changes) - {"on", "tools"})
        if unknown:
            raise Invalid("Only on and tools can be changed, not {names}", names=", ".join(unknown))
        now = self.mcp_offer.get()
        on, tools = changes.get("on", now["on"]), changes.get("tools", now["tools"])
        if not isinstance(on, bool):
            raise Invalid("On is true or false")
        if not isinstance(tools, list):
            raise Invalid("Tools is a list of tool entries")
        kept = [e.model_dump(mode="json") for e in agents.entries(tools)]
        done = self.mcp_offer.put(on, kept)
        self._changed("mcp_offer")
        if on != now["on"]:
            self._done("Turned JIG's MCP server " + ("on" if on else "off"), cause)
        if "tools" in changes:
            self._done("Changed what JIG offers through MCP", cause)
        return {**done, "path": mcp.PATH}

    async def mcp_offered(self) -> list[types.Tool]:
        """What a client is offered: the tools the value resolves to that can be used, named as
        a model is given them, with their schemas; one that changes nothing hinted read-only."""
        tools = self.mcp_offer.get()["tools"]
        await self.reach_mcp(tools)
        out = []
        for t in self.resolve_tools(tools):
            if not t.available:
                continue
            fn = t.schema()["function"]
            hints = types.ToolAnnotations(title=t.label, read_only_hint=not t.side_effects)
            out.append(
                types.Tool(
                    name=t.name,
                    title=t.label,
                    description=fn["description"],
                    input_schema=fn["parameters"],
                    annotations=hints,
                )
            )
        return out

    async def serve_mcp_call(
        self, name: str, arguments: dict[str, Any], client: dict[str, Any]
    ) -> dict[str, Any]:
        """A client's call, made by Use Tool in a run whose source is the client, so it's asked
        about, queued and logged as an agent's call is. Waits for the run, the user's answer
        included."""
        if self.runs is None:
            raise RuntimeError("runs need the JIG engine")
        tools = self.mcp_offer.get()["tools"]
        source = {"kind": "mcp", "tool": name, "client": client.get("client") or "An MCP client"}
        if client.get("token"):
            source["token"] = client["token"]
        run, issues = self.start_run(call_workflow(tools, name, arguments), source=source)
        if run is None:
            return {"ok": False, "error": errors_in(issues)}
        try:
            await self.runs.wait_for(None, run)
        finally:
            # The client gave up (its request ended): the call is cancelled, its question too.
            if not run.finished:
                self.runs.cancel(run.id)
        if run.status != "succeeded":
            return {"ok": False, "error": (run.error or {}).get("message") or run.status}
        out = run.outputs or {}
        shown = self._served(out.get("images"), {"kind": "run", "run": run.id})
        return {"ok": True, "text": out.get("text") or "", "images": shown}

    def _served(self, refs: Any, cause: Cause) -> list[tuple[bytes, str]]:
        """The pictures a call gave, as a model is sent them; a path among JIG's own files, which
        the client's run can't read, left out."""
        found = []
        for ref in refs if isinstance(refs, list) else [refs] if refs else []:
            try:
                data = images.for_model(self.image_file(str(ref), cause=cause))
            except (Invalid, NotFound, OSError, images.NotAnImage):
                continue
            found.append((data, "image/png" if data.startswith(b"\x89PNG") else "image/jpeg"))
        return found
