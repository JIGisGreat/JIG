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
            # An account changed or removed: what its servers did no longer counts.
            if event.get("what") == "accounts":
                o.forget()

        self.listeners.add(heard)
        return o
