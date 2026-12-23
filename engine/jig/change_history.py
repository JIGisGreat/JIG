"""A change in a record's history in words, as tasks', events' and contacts' keep them
(docs/automation/tasks.md#model, docs/communication/calendar.md#events): each a message the
editor translates (docs/architecture/i18n/engine.md#the-engines-messages), kept beside its
English."""

from __future__ import annotations

from typing import Any

from .messages import Listed, Message


def entry(at: float, by: dict[str, Any] | None, said: Message) -> dict[str, Any]:
    """A change's entry in a history: its English, and its message for the editor."""
    return {"at": at, "by": by, "text": str(said), "said": said.said()}


def changed(words: dict[str, str], old: Any, new: Any) -> Message | None:
    """ "Changed the title and the time": each field's words (`msg()`), once, for the fields
    that differ between `old` and `new` (records, read with `get`, or objects)."""

    def read(x: Any, k: str) -> Any:
        return x.get(k) if isinstance(x, dict) else getattr(x, k)

    fields = list(dict.fromkeys(w for k, w in words.items() if read(old, k) != read(new, k)))
    if not fields:
        return None
    return Message("Changed {fields}", fields=Listed(Message(f) for f in fields))


def then(done: Message, more: Message | None) -> Message:
    """Two changes in one: "Moved to “Work”, changed the title", "Marked done, assigned to you"."""
    if more is None:
        return done
    if more.key == "Changed {fields}":
        return Message("{done}, changed {fields}", done=done, fields=more.values["fields"])
    return Message("{done}, {then}", done=done, then=more)


def not_sent(history: list[dict[str, Any]], what: str) -> Message:
    """A change both here and on the server, the server's copy kept: with the change that wasn't
    sent, the latest in the history, when it was a change rather than a deletion."""
    last = history[0] if history and what == "changed" else None
    if not last or not last.get("text"):
        return Message("Not sent: it changed on the server too, whose copy was kept")
    return Message(
        "Not sent ({change}): it changed on the server too, whose copy was kept",
        change=Message.taken(str(last["text"]), last.get("said")),
    )
