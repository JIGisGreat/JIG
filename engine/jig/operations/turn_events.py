"""What a chat's turn did, read from its run's events: the reply's node and what it wrote, the
other nodes' text, the thinking and the tool calls (docs/editors/chat/chat-editor.md#activity)."""

from __future__ import annotations

from collections import deque
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from ..compiler import Plan


# JIG's own naming call, which the default behaviours make after a chat's first reply: what it
# does isn't the reply's, so a turn leaves it out of its steps, thinking and what was written
# (docs/ai/agents/chats.md).
NAME_CHAT = "lib:default-name-chat:root"


def _quiet(plan: Plan) -> list[str]:
    """The paths of the Name Chat instances a behaviour's plan runs."""
    return sorted(path for path, group in plan.instances.items() if group == NAME_CHAT)


def _heard(events: list[dict[str, Any]], quiet: list[str]) -> list[dict[str, Any]]:
    """A run's events without those of nodes inside the `quiet` paths."""
    if not quiet:
        return events
    inside = tuple(f"{q}/" for q in quiet)
    return [e for e in events if not str(e.get("node", "")).startswith(inside)]


def _reply_node(plan: Plan) -> str | None:
    """The node whose text is a behaviour's reply: the nearest upstream of its Reply whose text is
    a model's answer (a Chat or an Agent), so a Reply passed through a Format String still shows
    the agent's text as it's written, and an earlier model's text isn't shown in its place
    (docs/editors/chat/chat-editor.md#activity). A zone's nodes are its body's, then those its step
    takes."""
    src = plan.outputs.get("agent_reply")
    if src is None or src.kind != "ref":
        return None
    nodes = {n.path: n for n in plan.every_node()}
    seen = {src.node}
    queue = deque([src.node])
    while queue:
        node = nodes.get(queue.popleft())
        if node is None:
            continue
        if node.spec.replies:
            return node.path
        body = list(node.zone.body.outputs.values()) if node.zone else []
        for s in [*body, *node.inputs.values()]:
            if s.kind == "ref" and s.node not in seen:
                seen.add(s.node)
                queue.append(s.node)
    return None


def _texts(events: list[dict[str, Any]]) -> dict[str, str]:
    """What each node streamed as text in a run, by path."""
    texts: dict[str, str] = {}
    for ev in events:
        if ev["type"] == "node_stream" and ev.get("channel", "text") == "text":
            node = ev.get("node", "")
            texts[node] = texts.get(node, "") + ev.get("text", "")
    return texts


def _reply_text(events: list[dict[str, Any]], node: str | None) -> str:
    """What the reply's node wrote since its last tool call: a stopped turn's reply so far (an
    agent's text before a call isn't its reply)."""
    text = ""
    for ev in events:
        if ev.get("node") != node:
            continue
        if ev["type"] == "tool_call":
            text = ""
        elif ev["type"] == "node_stream" and ev.get("channel", "text") == "text":
            text += ev.get("text", "")
    return text


def _written(events: list[dict[str, Any]], node: str | None) -> str:
    """What the turn's other nodes wrote (a planning Chat, an agent used as a tool), each under
    its name, for the sidebar with the thinking rather than in the chat
    (docs/editors/chat/chat-editor.md#activity). The editor's live turn writes it the same way."""
    parts = {n: t for n, t in _texts(events).items() if n != node and t.strip()}
    labels = _labels(events)
    return "\n\n".join(f"**{labels.get(n, n)}**\n\n{text}" for n, text in parts.items())


def _labels(events: list[dict[str, Any]]) -> dict[str, str]:
    """What each node that started in a run is called, nested tool runs' nodes included."""
    return {
        ev["node"]: ev["label"] for ev in events if ev["type"] == "node_started" and "label" in ev
    }


def _thinking(events: list[dict[str, Any]]) -> str:
    """Everything streamed on the thinking channel in a run, by any node (an Agent, a chat node
    with thinking on, an agent used as a tool); under each node's name when there's more than one
    (docs/editors/chat/chat-editor.md#activity). The editor's live turn writes it the same way."""
    parts: dict[str, str] = {}
    for ev in events:
        if ev["type"] == "node_stream" and ev.get("channel") == "thinking":
            node = ev.get("node", "")
            parts[node] = parts.get(node, "") + ev.get("text", "")
    if len(parts) <= 1:
        return next(iter(parts.values()), "")
    labels = _labels(events)
    return "\n\n".join(f"**{labels.get(n, n)}**\n\n{text}" for n, text in parts.items())


def kept_error(error: dict[str, Any]) -> dict[str, Any]:
    """A failed run's error as a chat's message keeps it: its English and its message."""
    if not error.get("message"):
        return {}
    return {
        "error": error["message"],
        **({"error_said": error["said"]} if error.get("said") else {}),
    }


def _steps(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """A turn's tool calls, in order, with how each ended, for the chat's activity
    (docs/editors/chat/chat-editor.md#activity)."""
    steps: dict[tuple[str, str], dict[str, Any]] = {}
    labels = _labels(events)
    for ev in events:
        kind = ev["type"]
        if kind not in ("tool_call", "tool_result", "approval", "approval_answered"):
            continue
        key = (ev.get("node", ""), ev.get("call", ""))
        if kind == "tool_call":
            steps[key] = {
                "node": ev.get("node"),
                # Who called it, for a behaviour with several agents.
                "node_label": labels.get(ev.get("node", "")),
                "call": ev.get("call"),
                "tool": ev.get("tool"),
                "label": ev.get("label"),
                **({"label_said": ev["label_said"]} if ev.get("label_said") else {}),
                "kind": ev.get("kind"),
                "arguments": ev.get("arguments"),
                "side_effects": ev.get("side_effects") or [],
            }
        elif key in steps and kind == "tool_result":
            steps[key].update(
                {
                    k: ev[k]
                    for k in ("ok", "error", "error_said", "denied", "result", "duration_ms")
                    if k in ev
                }
            )
        elif key in steps and kind == "approval_answered":
            steps[key]["approval"] = ev.get("answer")
    return list(steps.values())
