"""What Outlook can't hold (docs/communication/accounts.md#microsoft-graph): an event or contact
saved in a Microsoft account's calendar or address book, checked before it's marked to send. A
repeat Outlook can't hold is refused, saying why; what else has no place in Outlook (a second
reminder, a fourth email address, an anniversary) stays in JIG, which Info says once for the
item."""

from __future__ import annotations

import functools
from typing import Any

from .. import accounts
from ..calendar import Calendar
from ..contacts import AddressBook, CardError
from .base import Invalid, OperationsBase


class OutlookOps(OperationsBase):
    @functools.cached_property
    def _said_kept(self) -> set[str]:
        """The events and contacts Info has said keep what Outlook has no place for, by kind
        and id."""
        return set()

    def _graph_account(self, id: str | None) -> bool:
        a = next((x for x in self.accounts.items if x.id == id), None)
        return a is not None and accounts.KINDS[a.kind].graph

    def _outlook_holds(self, c: Calendar, row: dict[str, Any]) -> None:
        """An event saved in an Outlook calendar: a repeat Outlook can't hold is refused;
        reminders past the one it keeps stay in JIG."""
        if not self._graph_account(c.account):
            return
        try:
            out = accounts.graph_events.to_graph(row["ics"])
        except accounts.graph_recurrence.Unheld as e:
            raise Invalid("Outlook can't hold this repeat: {error}", error=e) from e
        except ValueError:
            return  # iCalendar that can't be read is refused where it's read
        if out.dropped and f"event:{row['ref']}" not in self._said_kept:
            self._said_kept.add(f"event:{row['ref']}")
            title = row["data"]["title"] or "An event"
            self.log.info(
                f"“{title}” has {len(out.dropped) + 1} reminders and Outlook keeps one, so the "
                f"others stay in JIG and aren't sent to “{c.name}”",
                calendar={"id": c.id, "name": c.name},
            )

    def _outlook_holds_contact(self, b: AddressBook, row: dict[str, Any]) -> None:
        """A contact saved in an Outlook address book: what has no place there stays in JIG."""
        if not self._graph_account(b.account):
            return
        try:
            out = accounts.graph_cards.from_vcard(row["vcf"])
        except (CardError, ValueError):
            return
        if out.dropped and f"contact:{row['ref']}" not in self._said_kept:
            self._said_kept.add(f"contact:{row['ref']}")
            name = row["data"]["name"] or "A contact"
            self.log.info(
                f"Outlook has no place for {'; '.join(out.dropped)} of “{name}”, so it stays in "
                f"JIG and isn't sent to “{b.name}”",
                address_book={"id": b.id, "name": b.name},
            )
