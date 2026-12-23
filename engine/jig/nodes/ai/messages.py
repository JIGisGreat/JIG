"""Back-end-neutral AI nodes (docs/ai/models/README.md), and the nodes that build and cut histories,
so a behaviour can choose what's sent (docs/ai/context.md#message-nodes)."""

import json
from typing import Any

from ... import agents
from ...node import Input, Node, Output, node
from ...providers import memory

ROLES = [("user", "User"), ("assistant", "Assistant"), ("system", "System")]
SPLITS = [
    ("last_messages", "Last Messages"),
    ("last_tokens", "Last Tokens"),
    ("at_summary", "At the Last Summary"),
    ("after_summary", "After the Last Summary"),
]
NAMES = {"user": "User", "assistant": "Assistant", "system": "System", "tool": "Tool"}
# What a summary's content starts with, so a model reads it as one (docs/ai/context.md#summaries).
SUMMARY = "A summary of the conversation so far:"

History = list[dict[str, Any]]


def is_summary(m: dict[str, Any]) -> bool:
    return isinstance(m.get("summary"), dict)


def entries(history: Any) -> History:
    return [m for m in history or [] if isinstance(m, dict)]


def called(call: dict[str, Any]) -> str:
    fn = call.get("function") or {}
    arguments = fn.get("arguments") or {}
    if not isinstance(arguments, str):
        arguments = json.dumps(arguments, ensure_ascii=False)
    return f"Called {fn.get('name') or '?'} with {arguments}"


@node("ai.message", label="Message", category="AI")
class Message(Node):
    """Append a message to a chat history, for building conversations by hand."""

    history = Input("messages", hide_value=True)
    role = Input("enum", options=ROLES, description="Who the message is from")
    content = Input(str, multiline=True, description="The message's text")
    messages = Output("messages")

    def run(self, history: History, role: str, content: str) -> dict:
        return {"messages": [*(history or []), {"role": role, "content": content}]}


@node("ai.last_message", label="Last Message", category="AI")
class LastMessage(Node):
    """The content and role of the last message in a history."""

    history = Input("messages", hide_value=True)
    content = Output(str)
    role = Output(str)

    def run(self, history: History) -> dict:
        last = history[-1] if history else {}
        return {"content": last.get("content", ""), "role": last.get("role", "")}


@node("ai.join_messages", label="Join Messages", category="AI", search=("merge", "concatenate"))
class JoinMessages(Node):
    """Histories joined into one, in their links' order. A message already in it (by its id, as
    a chat's History gives them) is left out, so the same message joined twice is sent once."""

    histories = Input("messages", multi=True)
    history = Output("messages")

    def run(self, histories: list[History]) -> dict:
        seen: set[str] = set()
        joined: History = []
        for m in (m for h in histories for m in entries(h)):
            if (key := m.get("id")) is not None:
                if key in seen:
                    continue
                seen.add(key)
            joined.append(m)
        return {"history": joined}


@node("ai.split_history", label="Split History", category="AI", search=("cut", "trim"))
class SplitHistory(Node):
    """A history cut in two: Older and Recent. The cut is only ever before a user's message, so a
    tool call is never parted from its result, and Recent keeps more than Keep rather than less.
    Summary is the history's last summary, as a history of one, or empty."""

    history = Input("messages", hide_value=True)
    split = Input(
        "enum",
        options=SPLITS,
        description="Where to cut: to keep the last Keep messages, the last Keep tokens, or "
        "at the last summary, Recent starting with it or after it (all of it Recent when "
        "there's none)",
    )
    keep = Input(
        int,
        default=10,
        min=0,
        soft_max=100,
        description="How many messages, or tokens, Recent keeps at least",
        usage_by_menu=("split", ["last_messages", "last_tokens"]),
    )
    older = Output("messages")
    recent = Output("messages")
    summary = Output("messages")

    def run(self, history: History, split: str, keep: int) -> dict:
        h = entries(history)
        if split in ("at_summary", "after_summary"):
            at = next((i for i in range(len(h) - 1, -1, -1) if is_summary(h[i])), None)
            start = 0 if at is None else at + (split == "after_summary")
        elif split == "last_tokens":
            start, total = len(h), 0
            while start > 0 and total < keep:
                start -= 1
                total += memory.prompt_tokens([h[start]])
        else:
            start = max(0, len(h) - max(0, keep))
        while 0 < start < len(h) and h[start].get("role") != "user":
            start -= 1
        last = next((m for m in reversed(h) if is_summary(m)), None)
        return {"older": h[:start], "recent": h[start:], "summary": [last] if last else []}


@node("ai.count_tokens", label="Count Tokens", category="AI", cache=False)
class CountTokens(Node):
    """Roughly how many tokens a model is sent for a history, with its system prompt, tools and
    skills: the estimate the Agent node checks against the window, at about four characters a
    token and a fixed figure a picture (docs/ai/models/replies-and-embeddings.md#context-length)."""

    history = Input("messages", hide_value=True)
    system = Input(str, multiline=True, name="System Prompt", description="Instructions sent first")
    tools = Input("tools")
    skills = Input("skills")
    tokens = Output(int)

    def run(self, history: History, system: str, tools: list[Any], skills: list[Any]) -> dict:
        ops = self.ctx.ops
        schemas = [t.schema() for t in ops.resolve_tools(tools) if t.available]
        # As the Agent sends them: the skills listed after the prompt, and a tool to load one.
        if known := ops.resolve_skills(skills):
            system = "\n\n".join(p for p in (system, agents.skills_prompt(known)) if p)
            schemas.append(agents.load_skill_schema(known))
        prompted = [{"role": "system", "content": system}] if system else []
        return {"tokens": memory.prompt_tokens(prompted + entries(history), schemas or None)}


@node("ai.history_to_text", label="History to Text", category="AI", search=("transcript",))
class HistoryToText(Node):
    """A history as text, each message under its role's name, as a summarizer's prompt takes it.
    Pictures are noted, not described."""

    history = Input("messages", hide_value=True)
    traffic = Input(
        bool,
        default=False,
        name="Tool Traffic",
        description="Include the tool calls and their results",
    )
    text = Output(str)

    def run(self, history: History, traffic: bool) -> dict:
        blocks = []
        for m in entries(history):
            role = str(m.get("role") or "")
            if role == "tool" and not traffic:
                continue
            name = "Summary" if is_summary(m) else NAMES.get(role, role.title())
            if role == "tool" and m.get("tool_name"):
                name = f"Tool ({m['tool_name']})"
            lines = [content] if (content := str(m.get("content") or "").strip()) else []
            if traffic:
                lines += [called(c) for c in m.get("tool_calls") or [] if isinstance(c, dict)]
            if n := len(m.get("images") or []):
                lines.append(f"({n} picture{'s' if n > 1 else ''})")
            if lines:
                blocks.append(f"{name}: " + "\n".join(lines))
        return {"text": "\n\n".join(blocks)}


@node("ai.summary_message", label="Summary Message", category="AI")
class SummaryMessage(Node):
    """A summary standing for Covers' messages, as a history of one entry: sent as a user's
    message saying it summarizes the conversation so far, and kept by a chat with links to the
    messages it covers (docs/ai/context.md#summaries)."""

    text = Input(str, multiline=True, description="The summary")
    covers = Input("messages", hide_value=True)
    history = Output("messages")

    def run(self, text: str, covers: History) -> dict:
        ids = [m["id"] for m in entries(covers) if m.get("id") is not None]
        content = f"{SUMMARY}\n\n{text.strip()}"
        return {"history": [{"role": "user", "content": content, "summary": {"covers": ids}}]}
