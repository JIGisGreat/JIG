"""An account's event too big to take in (`calendar.limits.MOST_EVENT`): left out of a sync,
and a change made in JIG to one whose server copy has grown past it waits, said in Info
(docs/communication/calendar/syncing.md#limits). Contacts' are `carddav_big.py`'s."""

from __future__ import annotations

from typing import Any

from .. import sizes
from ..accounts import caldav
from ..accounts.syncing import Adapter, Changes, too_big_fetched, too_big_there
from ..calendar import Calendar, limits
from .base import OperationsBase


class CalDavBigOps(OperationsBase):
    def _events_too_big(
        self,
        c: Calendar,
        server: Adapter,
        got: Changes,
        wanted: list[str],
        fetched: dict[str, tuple[str | None, str]],
    ) -> dict[str, str]:
        """The events fetched, or asked for, past what JIG takes in: taken out of `fetched` and
        said in Info, as one that can't be read is, the rest synced. Returns each one's ETag."""
        big: dict[str, str] = {}
        most = sizes.megabytes(limits.MOST_EVENT)
        for href, size in too_big_fetched(server, wanted, fetched, limits.MOST_EVENT).items():
            name = href.rstrip("/").rsplit("/", 1)[-1]
            said = f"{size} MB" if size else f"over {sizes.megabytes(caldav.MOST_ANSWER)} MB"
            self.log.warning(
                f"“{name}” in the calendar “{c.name}” is {said}, more than the {most} MB an "
                "event can be, so it wasn't taken in",
                source="jig",
                calendar={"id": c.id, "name": c.name},
            )
            big[href] = got.etags[href]
        return big

    async def _event_too_big_there(self, server: Adapter, url: str, href: str) -> bool:
        return await too_big_there(server, url, href, limits.MOST_EVENT)

    def _say_event_too_big_to_change(self, c: Calendar, row: dict[str, Any]) -> None:
        """Said once for each change that waits because the server's copy is too big."""
        said: set = self.__dict__.setdefault("_event_too_big_said", set())
        if (key := (c.id, row["ref"], row.get("updated"))) in said:
            return
        said.add(key)
        self.log.warning(
            f"“{row['data']['title'] or 'An event'}” in “{c.name}” is too big to take in on the "
            "server, so neither copy was changed: your change is kept in JIG, not synced",
            notify=True,
            calendar={"id": c.id, "name": c.name},
        )

    def _say_event_too_big_to_delete(self, c: Calendar, title: str) -> None:
        self.log.warning(
            f"“{title or 'An event'}” in “{c.name}” changed on the server too, to a copy too big "
            "to take in, so it wasn't deleted there, only in JIG: delete it on the server too, or "
            "make it smaller there to have it back",
            notify=True,
            calendar={"id": c.id, "name": c.name},
        )
