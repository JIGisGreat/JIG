"""Suggestion sources (docs/graph/nodes/input-widgets.md#suggested-values): values an input's widget
offers, such as the models installed in Ollama. The input stays a free text field; suggestions are
only a help.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from .messages import Message

# Called with the current settings (`Settings`) and the engine's operations (`Operations`, for
# sources that list the user's data, such as assets). Each suggestion: {"value": str, "label":
# str, "detail"?: str, "group"?: str}, those with a group listed under its heading. A label,
# detail or group in the engine's words is given as a `Message`, and sent as its English with its
# message beside it, `label_said`, `detail_said` or `group_said` (`sent_items`,
# docs/architecture/i18n/engine.md#the-engines-messages);
# `"node": True` says the label and detail are the nodes' own text (a node's name, a category).
# A source registered with `by=True` is also given another input's value, which the input names
# with `suggest_by` (a Profile's Model, docs/graph/nodes/input-widgets.md#suggested-values), or None
# when that isn't known (linked).
Source = Callable[..., Awaitable[list[dict[str, Any]]]]

SOURCES: dict[str, Source] = {}
# The sources given another input's value.
BY: set[str] = set()


def suggestions(id: str, by: bool = False) -> Callable[[Source], Source]:
    """Register an async function returning suggestions under ``id``; with ``by``, it takes a
    third argument, the value of the input its input names in ``suggest_by``."""

    def wrap(fn: Source) -> Source:
        if id in SOURCES and SOURCES[id] is not fn:
            raise ValueError(f"duplicate suggestion source {id!r}")
        SOURCES[id] = fn
        if by:
            BY.add(id)
        return fn

    return wrap


async def ask(source: str, settings: Any, ops: Any, by: str | None) -> list[dict[str, Any]]:
    """A source's suggestions; one that takes another input's value is given `by`."""
    fn = SOURCES[source]
    return await (fn(settings, ops, by) if source in BY else fn(settings, ops))


def sent_items(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Suggestions as the API sends them: a field that's a ``Message`` as its English, its
    message beside it as ``<field>_said``."""
    out = []
    for item in items:
        sent: dict[str, Any] = {}
        for k, v in item.items():
            if isinstance(v, Message):
                sent[k], sent[f"{k}_said"] = str(v), v.said()
            else:
                sent[k] = v
        out.append(sent)
    return out
