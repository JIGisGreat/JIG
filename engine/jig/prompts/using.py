"""Using a prompt: filling it in, and its linked group."""

from __future__ import annotations

from typing import Any

from ..document import Group, Interface, InterfaceSocket, Item, Link, LinkRef, NodeInstance
from ..messages import msg
from ..types import coerce
from .files import EMPTY, ICON, Prompt, format_text


def fill(prompt: Prompt, values: dict[str, Any]) -> str:
    """The template filled in: each variable from `values` (by name or id), else its default,
    else its type's empty value."""
    if prompt.problem:
        raise ValueError(f"the prompt “{prompt.name}” can't be filled: {prompt.problem}")
    filled: dict[str, Any] = {}
    for v in prompt.variables:
        value = values.get(v.name, values.get(v.id))
        if value is None:
            value = v.default if v.default is not None else EMPTY.get(v.type)
        filled[v.name] = coerce(value, v.type)
    return format_text(prompt.template, filled)


def interface(prompt: Prompt) -> Interface:
    """The interface of the prompt's linked group: its variables in, the text out."""
    inputs = [
        InterfaceSocket(
            id=v.id, name=v.name, type=v.type, default=v.default, description=v.description
        )
        for v in prompt.variables
    ]
    output = InterfaceSocket(
        id="text", name=msg("Text"), type="string", description=msg("The filled-in prompt")
    )
    return Interface(inputs=inputs, outputs=[output])


def as_group(prompt: Prompt) -> Group:
    """The prompt as a linked group's definition: its variables in, the text out."""
    items = [Item(id=v.id, name=v.name, type=v.type) for v in prompt.variables]
    links = [
        Link.model_validate({"id": f"in_{v.id}", "from": ["input", v.id], "to": ["format", v.id]})
        for v in prompt.variables
    ]
    links.append(
        Link.model_validate({"id": "out", "from": ["format", "string"], "to": ["output", "text"]})
    )
    return Group(
        name=prompt.name,
        interface=interface(prompt),
        nodes=[
            NodeInstance(id="input", type="core.group_input", position=(-340.0, 0.0)),
            NodeInstance(
                id="format",
                type="text.format",
                position=(0.0, 0.0),
                values={"format": prompt.template},
                items={"items": items},
            ),
            NodeInstance(id="output", type="core.group_output", position=(340.0, 0.0)),
        ],
        links=links,
        icon=ICON,
        link=LinkRef(prompt=prompt.id),
    )
