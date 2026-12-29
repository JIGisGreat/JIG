"""What a window says on its events socket: the editor tab it is, which what its runs show goes to
(docs/architecture/operations/window.md#show), the folders and files it shows, to be watched for
changes made outside JIG (docs/architecture/file-watching.md#whats-watched), and the workflows
it has open with unsaved changes, which runs can't save over
(docs/ai/building-workflows.md#open-workflows), and whether it has a Containers editor open with
the containers whose stats it shows (docs/editors/containers/editor.md#kept-live), those whose
output its Info editors show (docs/editors/containers/logs-and-console.md#logs), and when it's
used, for an automation's Play Media (docs/architecture/operations/window.md#play-media)."""

from __future__ import annotations

import json
from collections.abc import Callable, Coroutine
from typing import Any

from fastapi import WebSocket

from ..operations import Operations
from .common import while_open

# The longest message a window sends, and the most workflows it names.
MAX_MESSAGE = 256 * 1024
MAX_WORKFLOWS = 256


def window(ws: WebSocket) -> str:
    """The window an events socket is, as long as it's open."""
    return f"{id(ws):x}"


def received(ops: Operations, ws: WebSocket) -> Callable[[str], None]:
    """What handles a window's messages, each in place of the last of its type, kept until the
    socket closes (`while_watching`): `{"type": "watch", "paths": [...]}` and
    `{"type": "unsaved", "workflows": [...]}` and
    `{"type": "containers", "open": true, "stats": [...], "logs": [...]}`, and
    `{"type": "used"}`, the tab focused (docs/architecture/operations/window.md#play-media).
    Anything else is ignored."""

    def handle(text: str) -> None:
        if len(text) > MAX_MESSAGE:
            return
        try:
            message = json.loads(text)
        except ValueError:
            return
        if not isinstance(message, dict):
            return
        if message.get("type") == "watch":
            paths = message.get("paths")
            if isinstance(paths, list):
                ops.watch_shown(window(ws), [p for p in paths if isinstance(p, str) and p])
        elif message.get("type") == "unsaved":
            ids = message.get("workflows")
            if isinstance(ids, list):
                ids = [i for i in ids if isinstance(i, str) and i][:MAX_WORKFLOWS]
                ops.unsaved_shown(window(ws), ids)
        elif message.get("type") == "containers":
            ids, logs = (
                [i for i in got if isinstance(i, str) and i] if isinstance(got, list) else []
                for got in (message.get("stats"), message.get("logs"))
            )
            ops.containers_shown(window(ws), message.get("open") is True, ids, logs)
        elif message.get("type") == "used":
            ops.window_used(ws.query_params.get("client", "")[:64])

    return handle


async def while_watching(
    ops: Operations, ws: WebSocket, sending: Coroutine[Any, Any, None]
) -> None:
    """`while_open`, with the tab known (its `client`) and what the window shows watched until
    the socket closes."""
    client = ws.query_params.get("client", "")[:64]
    ops.window_opened(client)
    try:
        await while_open(ws, sending, received(ops, ws))
    finally:
        ops.unwatch_shown(window(ws))
        ops.unsaved_shown(window(ws), [])
        ops.containers_shown(window(ws), False, [])
        ops.window_closed(client)
