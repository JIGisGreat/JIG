"""Events read: by dates, by text, and one event or occurrence by its id
(docs/communication/calendar.md#events). The part of the event operations that changes nothing;
`events.py` makes, changes and deletes them."""

from __future__ import annotations

from datetime import datetime
from typing import Any

import icalendar

from ..calendar import event_json, ical, occurrence_json, times
from ..calendar import occurrences as occ_
from ..calendar.events import has_people
from ..calendar.moments import bounds
from ..mail.messages import address_list
from ..mail.page import framed
from .base import Invalid, NotFound, OperationsBase

# What List Events covers when its End isn't given, in days from its Start.
LISTED_DAYS = 30
# Which of a repeating event's occurrences in the range List Events gives.
OCCURRENCES = ("all", "first", "last")


class EventListOps(OperationsBase):
    def _range(self, start: str, end: str, days: int) -> tuple[datetime, datetime]:
        """A range of dates or times in the user's zone: Start empty is today, an End that's a
        date includes that day, and an empty one is `days` after Start's day."""
        tz = times.local()
        try:
            lo = times.instant(times.parse(start, tz)) if start.strip() else None
            hi = times.parse(end, tz) if end.strip() else None
        except ValueError as e:
            raise Invalid(str(e)) from e
        if lo is None:
            lo = datetime.now(tz).replace(hour=0, minute=0, second=0, microsecond=0)
        if hi is None:
            day = lo.replace(hour=0, minute=0, second=0, microsecond=0)
            hi_at = times.instant((day + times.DAY * days).date())
        elif isinstance(hi, datetime):
            hi_at = times.instant(hi)
        else:
            hi_at = times.instant(hi + times.DAY)
        if hi_at <= lo:
            raise Invalid("the range ends before it starts")
        return lo, hi_at

    def _calendar_ids(self, calendars: Any) -> list[str]:
        if isinstance(calendars, str):
            calendars = [x for x in calendars.split(",") if x.strip()]
        if not calendars:
            return list(self.calendars.items)
        return [self._calendar(str(c)).id for c in calendars]

    async def _expanded(
        self,
        rows: list[dict],
        lo: datetime,
        hi: datetime,
        who: list[str] | None = None,
        occurrences: str = "all",
    ) -> list[dict]:
        """Records' events and repeating events' occurrences in a range, by when they start:
        with `who`, those with one of them as organizer or attendee, an occurrence by its own
        people; a series' first or last of them only, by `occurrences`."""
        a, b = lo.timestamp(), hi.timestamp()
        out: list[dict[str, Any]] = []
        for row in rows:
            event = event_json(row)
            if not row.get("repeating"):
                start, end = bounds(event)
                if start < b and (end > a or (start == end and start >= a)):
                    out.append(event)
                continue
            cal = self.events.parsed(row)
            first = ical.start_of(ical.master(cal))
            found = [occurrence_json(event, o, first) for o in occ_.between(cal, lo, hi)]
            if who:
                found = [e for e in found if has_people(e, who)]
            if occurrences != "all" and found:
                found = [found[0] if occurrences == "first" else found[-1]]
            out += found
        out.sort(key=lambda e: (bounds(e)[0], not e["all_day"], e["title"].lower()))
        return out

    async def list_events(
        self,
        calendars: Any = None,
        start: str = "",
        end: str = "",
        search: str = "",
        event: str = "",
        attendee: Any = "",
        occurrences: str = "all",
    ) -> list[dict[str, Any]]:
        """Events in a range of dates (Start empty is today, End empty 30 days on), repeating
        ones as each occurrence; with `search`, those with it in their title, location or
        description; with `attendee` (addresses, commas between), those with one of them as
        organizer or attendee. Search or Attendee without dates finds events whenever they are,
        each once. With `event`, only that event: a repeating one's occurrences in the range
        (the Event editor's coming ones). `occurrences` is `all` of a repeating event's in the
        range, or its `first` or `last` only (a contact's Activity, each series once)."""
        if occurrences not in OCCURRENCES:
            raise Invalid("occurrences is all, first or last, not {value}", value=repr(occurrences))
        if event.strip():
            row, _ = await self._row(event.strip())
            lo, hi = self._range(start, end, LISTED_DAYS)
            return await self._expanded([row], lo, hi, occurrences=occurrences)
        ids = self._calendar_ids(calendars)
        text = search.strip().lower()
        who = address_list(attendee)
        if (text or who) and not start.strip() and not end.strip():
            with self._db():
                rows = await self.events.matching(ids, text, who)
            return [event_json(r) for r in rows]
        lo, hi = self._range(start, end, LISTED_DAYS)
        with self._db():
            rows = await self.events.between(ids, lo, hi, who)
        found = await self._expanded(rows, lo, hi, who, occurrences)
        if text:
            found = [
                e
                for e in found
                if text in " ".join((e["title"], e["location"], e["description"])).lower()
            ]
        return found

    async def _row(self, ref: str) -> tuple[dict[str, Any], str | None]:
        """An event's record and, for an occurrence's id, its planned start as written."""
        event_id, at = occ_.split_id(str(ref or ""))
        with self._db():
            row = await self.events.get(event_id) if event_id else None
            if row is None and at is not None:
                # A UID ending in what looks like a date is still an event's.
                row, at = await self.events.get(str(ref).strip()), None
        if row is None:
            raise NotFound("no event {ref}", ref=repr(ref))
        return row, at

    def _occurrence(self, row: dict[str, Any], at: str) -> icalendar.Component:
        cal = self.events.parsed(row)
        found = occ_.find(cal, at) if row.get("repeating") else None
        if found is None:
            raise NotFound("“{title}” has no occurrence at {at}", title=row["data"]["title"], at=at)
        return found

    async def get_event(self, ref: str) -> dict[str, Any]:
        """An event, or one occurrence of a repeating event by its id (`<id>@<planned start>`),
        with the runs its Calendar event triggers started (`runs`)."""
        row, at = await self._row(ref)
        event = event_json(row)
        if at is not None:
            cal = self.events.parsed(row)
            first = ical.start_of(ical.master(cal))
            event = occurrence_json(event, self._occurrence(row, at), first)
        return {**event, "runs": self._trigger_runs(row["ref"], event["id"] if at else None)}

    def _trigger_runs(self, event_id: str, occurrence: str | None) -> list[dict[str, Any]]:
        """The runs automations' Calendar event triggers started for an event, any of its
        occurrences or only `occurrence`, newest first, as each automation's runs keep them."""
        out: list[dict[str, Any]] = []
        for a in list(self.automations.items.values()):
            for h in self.automations.history(a.id):
                ran = str(h.get("event") or "")
                mine = ran == occurrence if occurrence else occ_.split_id(ran)[0] == event_id
                if ran and mine:
                    out.append({**h, "automation": {"id": a.id, "name": a.name}})
        out.sort(key=lambda h: -float(h.get("at") or 0))
        return out

    async def event_page(self, ref: str) -> str:
        """An event's description as a page for the Event editor's frame, as a message's HTML
        is (`mail/page.py`): nothing in it runs, and pictures from the web load when asked."""
        return framed((await self.get_event(ref))["description"])
