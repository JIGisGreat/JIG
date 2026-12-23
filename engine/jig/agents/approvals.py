"""Approvals: a question to the user about a tool call with side effects
(docs/ai/tools/approving.md)."""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from .tools import Tool

# ── Approvals ─────────────────────────────────────────────────────────────────

ANSWERS = ("once", "chat", "always", "deny")
# The answers that let a call go ahead, given by the user to its own question.
USER_ANSWERS = ("once", "chat", "always")


@dataclass
class Approval:
    """A tool call waiting for the user (docs/ai/tools/approving.md)."""

    id: str
    run: str | None
    node: str
    call: str
    tool: Tool
    arguments: dict[str, Any]
    # The chat the call is in, the agent making it (key, name), and where its run came from.
    chat: str | None
    agent: dict[str, Any] | None
    source: dict[str, Any]
    # What the call would read that it asks before reading, rather than what it changes: a path
    # outside the files folder ({"kind": "path", "path"}) or a secret variable's value
    # ({"kind": "secret", "name"}) (docs/ai/tools/asking-before-reading.md).
    reaches: list[dict[str, str]] = field(default_factory=list)
    # What the agent has read from outside in this chat or run, which made it ask even under
    # Never Ask; and the places it would send to that it hasn't before ({"kind": "address",
    # "address"} or {"kind": "host", "host"}) (docs/architecture/safeguards/untrusted-content.md).
    read: list[dict[str, str]] = field(default_factory=list)
    sends: list[dict[str, str]] = field(default_factory=list)
    # A limit on what goes out it would pass (docs/architecture/safeguards/what-goes-out.md):
    # {"kind": "refusals", "count", "host"}, "hosts" or "failures" for a run paused, its tool
    # then the node (kind "limit"); "recipients" for an agent's mail to many.
    limit: dict[str, str] | None = None
    # A picture that may show a real person, used to keep their likeness in what's made: asked
    # for their consent, `{"use": "reference" | "start", "picture": <image:id>}`, its tool then
    # the node (kind "consent", docs/architecture/safeguards/generated-media.md#consent).
    consent: dict[str, str] | None = None
    asked: float = field(default_factory=time.time)
    timeout: float = 3600.0
    answer: asyncio.Future | None = None

    def info(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "run": self.run,
            "node": self.node,
            "call": self.call,
            "tool": {
                "key": self.tool.key,
                "label": self.tool.label,
                "kind": self.tool.kind,
                "side_effects": self.tool.side_effects,
            },
            "arguments": self.arguments,
            "reaches": self.reaches,
            "read": self.read,
            "sends": self.sends,
            "limit": self.limit,
            "consent": self.consent,
            "chat": self.chat,
            "agent": self.agent,
            "source": self.source,
            "asked": datetime.fromtimestamp(self.asked, UTC).isoformat(),
            "expires": datetime.fromtimestamp(self.asked + self.timeout, UTC).isoformat(),
            # Always Allow changes the agent's own setting for the tool, so it needs one, and
            # the tool to be its own rather than a skill's, lent for the turn. Not offered when
            # what was read or a new place asks, which Never Ask doesn't quiet.
            "can_always": bool(self.agent)
            and not self.tool.lent_by
            and not self.read
            and not self.sends
            and not self.limit
            and not self.consent,
        }


@dataclass
class Calling:
    """A model's tool call while it runs (`context.CALLING`), so a node inside it that would read
    outside the files folder, or give it a secret, asks first
    (docs/ai/tools/asking-before-reading.md).
    `cleared`: the call was already let go ahead, by the user or its Never Ask, so what it reads
    isn't asked about again; a call of a tool without side effects starts uncleared.
    `ctx` and `call`: the node making the call and its id, for a question asked from inside it
    about a new place to send to that its own question didn't name
    (docs/architecture/safeguards/untrusted-content.md#new-places-ask)."""

    tool: Tool
    arguments: dict[str, Any]
    cleared: bool
    ctx: Any = None
    call: str = ""


def scope_of(chat: str | None, run: str | None) -> str:
    """What Ask Once Per Chat remembers an answer for, given the chat: the chat, or the run
    outside one (`UntrustedOps.scope_for` works it out from a run)."""
    return f"chat:{chat}" if chat else f"run:{run}"
