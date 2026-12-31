"""What the endpoints share: the engine they adapt, the error mapping, and sending on a
WebSocket while it's open."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Coroutine
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from fastapi import HTTPException as APIError
from fastapi import Request, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse

from .. import revisions
from ..account import Account, Sessions, SetupCode, Tokens
from ..account.gate import print_pass_of, token_of
from ..log import EngineLog
from ..messages import message_of
from ..operations import (
    Changed,
    ForGood,
    HostKeyChanged,
    Invalid,
    Locked,
    NotFound,
    Operations,
    SignerChanged,
    Taken,
    Unavailable,
    Unconfirmed,
    Unsent,
    UntrustedLibrary,
    WrongPassphrase,
)
from ..paths import Paths
from ..registry import Registry
from ..runs import RunManager
from ..settings import Settings
from ..storage import InvalidId

if TYPE_CHECKING:
    from ..hub import Hub
    from ..library import Library


@dataclass
class Engine:
    """What `create_app` builds, for the endpoints."""

    ops: Operations
    paths: Paths
    runs: RunManager
    log: EngineLog
    hub: Hub
    library: Library
    registry: Registry
    current_settings: Callable[[], Settings]
    account: Account
    setup_code: SetupCode
    sessions: Sessions
    tokens: Tokens
    # Sign-in is on: JIG_AUTHENTICATION isn't 0
    # (docs/architecture/sign-in/account.md#turning-it-off).
    authentication: bool


# Endpoints are thin adapters over the operations (docs/architecture/operations/README.md).


class Refused(APIError):
    """An operation's refusal, with its message id and values (`messages.py`) for the editor to
    translate, sent beside `detail` as `message` (`refused`)."""

    def __init__(self, status: int, detail: Any, message: dict[str, Any] | None):
        super().__init__(status, detail)
        self.message = message


async def refused(_request: Request, e: Exception) -> JSONResponse:
    assert isinstance(e, Refused)
    body: dict[str, Any] = {"detail": e.detail}
    if e.message:
        body["message"] = e.message
    return JSONResponse(body, e.status_code, headers=e.headers)


def refusal(e: Exception) -> APIError:
    """An operation's error as a response: its status, the message in `detail`, and its id and
    values in `message`. A refusal the editor answers itself has a code too
    (docs/architecture/api.md)."""
    message = message_of(e)
    if isinstance(e, NotFound):
        return Refused(404, str(e), message)
    if isinstance(e, Locked):
        return Refused(423, str(e), message)
    if isinstance(e, Taken):
        return Refused(409, {"message": str(e), "code": "taken", "path": str(e.path)}, message)
    if isinstance(e, Changed):
        # With the revision found, so the editor can tell the same refusal from a new one.
        found = {"path": str(e.path), "revision": revisions.of_file(e.path)}
        return Refused(409, {"message": str(e), "code": "changed", **found}, message)
    if isinstance(e, ForGood):
        return Refused(400, {"message": str(e), "code": "for_good"}, message)
    if isinstance(e, Unsent):
        return Refused(409, {"message": str(e), "code": "unsent", "unsent": e.count}, message)
    if isinstance(e, Unconfirmed):
        return Refused(409, {"message": str(e), "code": "confirm"}, message)
    if isinstance(e, HostKeyChanged):
        return Refused(409, {"message": str(e), "code": "host_key_changed"}, message)
    if isinstance(e, SignerChanged):
        return Refused(409, {"message": str(e), "code": "signer_changed"}, message)
    if isinstance(e, UntrustedLibrary):
        body = {"message": str(e), "code": "untrusted", "packages": e.packages}
        return Refused(409, body, message)
    if isinstance(e, WrongPassphrase):
        return Refused(400, {"message": str(e), "code": "wrong_passphrase"}, message)
    if isinstance(e, Unavailable):
        return Refused(503, str(e), message)
    return Refused(400, str(e), message)


def the_users_only(request: Request, what: str) -> None:
    """Refuse what only the user may do
    (docs/architecture/operations/how-it-works.md#the-exceptions) to a request that came with an API
    token, or the print page's pass, rather than a signed-in browser's session: trusting a signer,
    importing or adding what no trusted signer signed, unlocking a workflow, and answering an
    agent's approval. With sign-in off
    there's neither, and the browser is let in as ever. Their endpoints' other checks, the editor's
    client header and `confirm`, stay as they are."""
    if token_of(request) is None and print_pass_of(request) is None:
        return
    why = f"Only the signed-in user can {what}, not a token: do it from JIG's editor"
    raise Refused(403, {"message": why, "code": "session_only"}, None)


def op(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except (NotFound, Invalid, InvalidId, Unavailable) as e:
        raise refusal(e) from e


async def aop(fn, *args, **kwargs):
    """`op` for operations that are coroutines."""
    try:
        return await fn(*args, **kwargs)
    except (NotFound, Invalid, Unavailable) as e:
        raise refusal(e) from e


async def while_open(
    ws: WebSocket,
    sending: Coroutine[Any, Any, None],
    received: Callable[[str], None] | None = None,
) -> None:
    """Send until `sending` is done or the socket closes, whether the editor went away or the
    engine is stopping. A handler that only waits on its queue never sees the close, and its task
    keeps the engine from stopping (and, with it, from letting go of the database). Text the
    editor sends goes to `received`."""

    async def closed() -> None:
        while (message := await ws.receive())["type"] != "websocket.disconnect":
            if received is not None and message.get("text"):
                received(message["text"])

    tasks = [asyncio.create_task(sending), asyncio.create_task(closed())]
    try:
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for task in tasks:
            task.cancel()
            task.add_done_callback(_retrieved)
        # Waited for, not gathered: a gather cancelled as its tasks end raises a cancellation of
        # its own, without the message anyio's cancel scopes know theirs by, and the test client,
        # cancelling its socket's scope, would have it escape as an error now and then.
        await asyncio.wait(tasks)
        for task in tasks:
            error = None if task.cancelled() else task.exception()
            # Sending to a socket that has just closed is the usual way for this to end.
            if isinstance(error, Exception) and not isinstance(
                error, (WebSocketDisconnect, RuntimeError)
            ):
                raise error


def _retrieved(task: asyncio.Task) -> None:
    """Marks a task's error as seen, for a handler cancelled before it looked."""
    if not task.cancelled():
        task.exception()
