"""Whether JIG appears to be offline (docs/editors/window/status-bar.md#offline): the background
syncs' outcomes, kept by `online.Online`, its notice announced to every window as `offline`."""

from __future__ import annotations

from functools import cached_property
from typing import Any

from ..online import Online
from .base import OperationsBase


class OnlineOps(OperationsBase):
    @cached_property
    def online(self) -> Online:
        def announce(message: dict[str, Any]) -> None:
            for listener in list(self.listeners):
                listener(message)

        o = Online(self.log, announce)

        def heard(event: dict[str, Any]) -> None:
            # An account changed or removed: what its servers did no longer counts; nor does a
            # deleted calendar's, address book's or task list's.
            what, action = event.get("what"), event.get("action")
            if what == "accounts":
                o.forget()
            elif what == "calendars" and action == "deleted":
                o.gone(f"calendar:{event.get('id')}")
            elif what == "address_books" and action == "deleted":
                o.gone(f"book:{event.get('id')}")
            elif what == "tasks" and action == "list" and event.get("list") not in self.tasks.lists:
                o.gone(f"tasks:{event.get('list')}")

        self.listeners.add(heard)
        return o
