"""A step of a loop that runs for as long as the engine does: subscribed calendars' refreshes and
accounts' syncs, mail's too (docs/communication/calendar/syncing.md). What a step is expected to
fail with says so where it should (on the calendar, list, address book or account, and in Info)
and passes quietly; anything else is logged. Neither stops the loop or the steps after it."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from .. import accounts
from ..log import EngineLog
from ..online import Online
from .base import Invalid, NotFound, Unavailable

# Each says what went wrong itself, and the step is tried again when it's due.
EXPECTED = (Invalid, NotFound, Unavailable, OSError, accounts.DavError, accounts.MailError)


@contextmanager
def step(
    log: EngineLog,
    what: str,
    account: str | None = None,
    heard: tuple[Online, str, str] | None = None,
) -> Iterator[None]:
    """`what` is the step in words, for the log: “Syncing the calendar “Work””. A step for an
    `account` with nowhere else to say what went wrong (finding its calendars or address books)
    notes the server's refusal in Info; one for want of signing in is shown on the account.
    `heard` is `online`, the server asked and the step's key: how it went is told to it, and a
    network failure's warning held (docs/editors/window/status-bar.md#offline)."""
    try:
        yield
    except Invalid:
        pass
    except EXPECTED as e:
        if account is not None and heard is not None:
            online, where, key = heard
            online.failed(where, key, e, f"{what} failed: {e}", account=account)
        elif account is not None:
            log.warning(f"{what} failed: {e}", source="jig", account=account)
    except Exception as e:  # noqa: BLE001 — anything at all, or the loop stops silently
        log.error(f"{what} failed: {type(e).__name__}: {e}", source="jig")
    else:
        if heard is not None:
            heard[0].reached(heard[1], heard[2])
