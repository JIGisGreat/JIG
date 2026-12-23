"""What an area widget takes, gives and does on a dashboard: each editor type's descriptor
(docs/editors/dashboard/apps.md), by socket id and socket type, which wires
between placements are checked against (F21c). The editor's `src/lib/app/editor-sockets.ts` is
its twin, which also sets and reads each one in the editor's state;
`engine/tests/test_editor_sockets.py` keeps the two the same. An editor type that isn't here
takes and gives nothing, but for the Dashboard's, whose inputs are the shown dashboard's
parameters (`Operations.placement_sockets`)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

Side = Literal["inputs", "outputs", "actions"]


@dataclass(frozen=True)
class EditorSockets:
    # Socket id to socket type.
    inputs: dict[str, str] = field(default_factory=dict)
    outputs: dict[str, str] = field(default_factory=dict)
    # What a wire can ask it to do.
    actions: tuple[str, ...] = ()


EDITOR_SOCKETS: dict[str, EditorSockets] = {
    "files": EditorSockets(
        inputs={"folder": "string", "show_file": "string"},
        outputs={"folder": "string", "file": "string"},
    ),
    "tasks": EditorSockets(
        inputs={"list": "string", "search": "string", "tag": "string"},
        outputs={"task": "string"},
    ),
    "chat": EditorSockets(
        inputs={"agent": "string", "message": "string"},
        actions=("send",),
    ),
    # Editors that show content take it, as their own Open shows it.
    "text": EditorSockets(inputs={"file": "string", "text": "string"}),
    "image": EditorSockets(inputs={"image": "image"}),
    "video": EditorSockets(inputs={"media": "media"}),
    "document": EditorSockets(inputs={"file": "string"}),
    "spreadsheet": EditorSockets(inputs={"file": "string"}),
    "view3d": EditorSockets(inputs={"geometry": "geometry"}),
}


def socket_type(editor: str, side: Literal["inputs", "outputs"], socket: str) -> str | None:
    """The type of an area widget's input or output, or None when its editor has no such socket."""
    d = EDITOR_SOCKETS.get(editor)
    return getattr(d, side).get(socket) if d else None


def has_action(editor: str, action: str) -> bool:
    d = EDITOR_SOCKETS.get(editor)
    return bool(d and action in d.actions)
