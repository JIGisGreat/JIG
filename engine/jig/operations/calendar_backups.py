"""Calendars in a backup (docs/library/sharing/importing.md#what-only-a-backup-carries): each
calendar's settings with its events' records, their iCalendar, links, who made them and their
history, a file each under `calendars/`. Events are records in `system`, not the user's database, so
the database's export doesn't carry them."""

from __future__ import annotations

import uuid
from typing import Any

from pydantic import ValidationError

from .. import sharing
from ..calendar import Calendar, EventError, ical
from ..calendar.calendars import message, new_id
from ..calendar.events import content
from .base import Invalid, OperationsBase


class CalendarBackupOps(OperationsBase):
    async def _backup_calendars(self) -> dict[str, Any] | None:
        """Every calendar for a backup, by id: its settings and its events' records."""
        out: dict[str, Any] = {}
        with self._db():
            for c in self.calendars.ordered():
                rows = await self.events.of_calendar(c.id)
                kept = [{k: v for k, v in r.items() if k != "id"} for r in rows]
                out[c.id] = {"calendar": c.dump(), "events": kept}
        return out or None

    def _calendars_here(self, docs: dict[str, Any] | None) -> int:
        """How many of a backup's calendars are here already, by id: a clash, counted as one."""
        return sum(1 for cid in docs or {} if cid in self.calendars.items)

    async def _restore_calendars(
        self, docs: dict[str, Any], conflict: str, renames: sharing.Renames
    ) -> list[dict[str, str]]:
        """Put a backup's calendars back. One whose id is here is replaced (its events with it),
        skipped, or with Keep Both made again under a new id. An event whose id another
        calendar's event has here gets one of its own, its UID kept, as an import's does. Every
        calendar and event is read before anything is written. Returns the calendars written."""
        ready: list[tuple[Calendar, list[dict[str, Any]]]] = []
        for cid, doc in docs.items():
            if not isinstance(doc, dict) or not isinstance(doc.get("calendar"), dict):
                raise Invalid("The calendar “{cid}” can't be read: it has no settings", cid=cid)
            here = cid in self.calendars.items
            if here and conflict == "skip":
                continue
            new = new_id() if here and conflict == "keep_both" else cid
            try:
                c = Calendar.model_validate({**doc["calendar"], "id": new})
            except ValidationError as e:
                raise Invalid(
                    "The calendar “{cid}” can't be read: {message}", cid=cid, message=message(e)
                ) from e
            events = doc.get("events")
            rows = [self._backed_up_event(c, r, renames) for r in events or []]
            ready.append((c, rows))
        with self._db():
            for c, rows in ready:
                if c.id in self.calendars.items:
                    await self.events.delete_calendar(c.id)
                taken = await self.events.existing([r["ref"] for r in rows])
                for r in rows:
                    if r["ref"] in taken:
                        r["ref"] = str(uuid.uuid4())
                await self.events.put_many(rows)
                self.calendars.save(c)
                self._changed("calendars", id=c.id, action="updated")
                self._events_changed(c.id, None, "imported")
        return [{"id": c.id, "name": c.name} for c, _ in ready]

    @staticmethod
    def _backed_up_event(c: Calendar, r: Any, renames: sharing.Renames) -> dict[str, Any]:
        """A backed-up event's record for calendar `c`, worked out again from its iCalendar, so
        one that doesn't read is refused; its links follow Keep Both's renames."""

        def kept(field: str, kind: type | tuple[type, ...]) -> Any:
            v = r.get(field)
            return v if isinstance(v, kind) and not isinstance(v, bool) else None

        try:
            if not isinstance(r, dict):
                raise ValueError("it isn't an event's record")
            links = renames.document(kept("links", list) or [])
            created = kept("created", (int, float))
            return content(
                ical.parse(str(r["ics"])),
                str(r["ref"]),
                c.id,
                links=links if isinstance(links, list) else [],
                history=kept("history", list),
                by=kept("by", dict),
                created=float(created) if created is not None else None,
            )
        except (KeyError, EventError, ValueError) as e:
            raise Invalid(
                "An event in “{name}” can't be read: {error}", name=c.name, error=e
            ) from e
