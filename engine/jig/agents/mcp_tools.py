"""MCP tools as an agent's tools (docs/ai/mcp/agent-tools.md): a server's tool, named
for the model after its server, its parameters the server's own input schema less the inputs
the user set, and run as Call MCP Tool."""

from __future__ import annotations

import copy
import re
from typing import Any

from mcp_types import Tool as McpTool

from .params import snake
from .tools import Tool, ToolEntry

# A tool's name for a model is at most 64 characters, of these; room is left for a number added
# to tell two apart.
NAME_LIMIT = 60
_NAME_CHARS = re.compile(r"[^A-Za-z0-9_-]+")

# JSON Schema's types as the socket types the picker draws a set input with.
_TYPES = {"string": "string", "integer": "int", "number": "float", "boolean": "bool"}

# What the model is given back: the result (structured content, else every item), and any
# pictures and sound. Text isn't repeated, as the items (or the structured content a tool also
# gives as text) have it.
OUTPUTS = [("result", "result", "json"), ("images", "images", "image"), ("audio", "audio", "media")]


def model_name(server: str, tool: str) -> str:
    """`<server>_<tool>`: where it comes from in its name, as Claude Code's `mcp__…` are, so two
    servers' tools never clash."""
    name = f"{snake(server, 'mcp')}_{_NAME_CHARS.sub('_', tool).strip('_') or 'tool'}"
    return name[:NAME_LIMIT]


def _type(schema: dict[str, Any]) -> str:
    kind = schema.get("type")
    if isinstance(kind, list):
        kind = next((k for k in kind if k != "null"), None)
    return _TYPES.get(kind, "json") if isinstance(kind, str) else "json"


def schema_inputs(schema: dict[str, Any]) -> list[dict[str, Any]]:
    """A tool's arguments as the picker lists inputs to set: each property of its schema."""
    props = schema.get("properties")
    out = []
    for prop, sub in (props if isinstance(props, dict) else {}).items():
        sub = sub if isinstance(sub, dict) else {}
        enum = sub.get("enum")
        options = [o for o in enum if isinstance(o, str)] if isinstance(enum, list) else []
        out.append(
            {
                "socket": prop,
                "name": str(sub.get("title") or prop),
                "type": "enum" if options and len(options) == len(enum or []) else _type(sub),
                "description": str(sub.get("description") or ""),
                "default": sub.get("default"),
                **({"options": options} if options else {}),
            }
        )
    return out


def without(schema: dict[str, Any], given: dict[str, Any]) -> dict[str, Any]:
    """The schema a model is sent: the server's, less the arguments the user set."""
    out = copy.deepcopy(schema) if isinstance(schema, dict) else {}
    out.setdefault("type", "object")
    props = out.get("properties")
    out["properties"] = {
        k: v for k, v in (props if isinstance(props, dict) else {}).items() if k not in given
    }
    if isinstance(out.get("required"), list):
        out["required"] = [k for k in out["required"] if k not in given]
    return out


def mcp_tool(
    server: str,
    server_name: str,
    t: McpTool,
    read_only: bool,
    side_effects: str,
    entry: ToolEntry | None = None,
) -> Tool:
    """A server's tool as an agent's: Read Only, it changes nothing; otherwise it's asked about
    as Call MCP Tool runs it (`operations/mcp_calls.py`)."""
    ref = f"{server}/{t.name}"
    entry = entry or ToolEntry(kind="mcp", ref=ref)
    given = dict(entry.set)
    schema = t.input_schema if isinstance(t.input_schema, dict) else {}
    return Tool(
        key=f"mcp:{ref}",
        kind="mcp",
        ref=ref,
        label=f"{t.title or t.name} ({server_name})",
        description=t.description or "",
        name=model_name(server_name, t.name),
        set=given,
        approval=entry.approval,
        side_effects=[] if read_only else [side_effects],
        entry=entry,
        inputs=schema_inputs(schema),
        outputs=list(OUTPUTS),
        parameters=without(schema, given),
    )


def split(ref: str) -> tuple[str, str]:
    """An `mcp` entry's server and tool, the tool empty for every tool of the server."""
    server, _, tool = ref.partition("/")
    return server, tool
