"""Messages in their one form (Ollama's, `base.py`) made ready for services that pair a tool's
result with the call it answers by id, which Ollama's form doesn't carry, and that take a
message's pictures in a form of their own
(docs/ai/models/replies-and-embeddings.md#images-in-messages)."""

from __future__ import annotations

import json
from typing import Any


def paired(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Copies of the messages with an `id` on every assistant's tool call (its own, or one made
    up) and on every tool result, the id of the call it answers: its `tool_call_id`, else the
    first unanswered call with its tool's name, else the first unanswered. A result that
    answers no call becomes a user's message saying what it is, since services refuse it."""
    out: list[dict[str, Any]] = []
    waiting: list[dict[str, Any]] = []  # the last assistant's calls not yet answered
    made = 0
    for m in messages:
        m = dict(m)
        if m.get("role") == "assistant" and m.get("tool_calls"):
            calls = []
            for c in m["tool_calls"]:
                c = dict(c)
                if not c.get("id"):
                    made += 1
                    c["id"] = f"call_{made}"
                calls.append(c)
            m["tool_calls"] = calls
            waiting = list(calls)
        elif m.get("role") == "tool":
            name = m.get("tool_name") or ""
            answers = next((c for c in waiting if c["id"] == m.get("tool_call_id")), None)
            answers = answers or next((c for c in waiting if call_name(c) == name), None)
            answers = answers or (waiting[0] if waiting else None)
            if answers is None:
                label = f"The result of {name}" if name else "A tool's result"
                out.append({"role": "user", "content": f"{label}: {text(m.get('content'))}"})
                continue
            waiting.remove(answers)
            m["id"] = answers["id"]
            m["tool_name"] = name or call_name(answers)
        out.append(m)
    return out


def call_name(call: dict[str, Any]) -> str:
    return str((call.get("function") or {}).get("name") or "")


def arguments(call: dict[str, Any]) -> dict[str, Any]:
    """A call's arguments as an object (some models send them as a JSON string)."""
    args = (call.get("function") or {}).get("arguments")
    if isinstance(args, str):
        try:
            args = json.loads(args) if args.strip() else {}
        except ValueError:
            return {"arguments": args}
    return args if isinstance(args, dict) else {}


def parsed(text: str) -> Any:
    """Arguments streamed as JSON text, read once whole: an object, or the text when it isn't
    JSON, for the tool's checks to say so (`agents.json_args`)."""
    if not text.strip():
        return {}
    try:
        return json.loads(text)
    except ValueError:
        return text


def text(content: Any) -> str:
    return content if isinstance(content, str) else json.dumps(content, ensure_ascii=False)


def pictures(m: dict[str, Any]) -> list[tuple[str, str]]:
    """A message's pictures as they're sent, base64 (Ollama's `images`), each with its type: a
    PNG or a JPEG, as `images.for_model` makes them."""
    return [(mime(data), data) for data in m.get("images") or [] if isinstance(data, str)]


def mime(data: str) -> str:
    """The type of a picture in base64, by its first bytes."""
    return "image/png" if data.startswith("iVBORw0KGgo") else "image/jpeg"
