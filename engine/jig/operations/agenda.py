"""Agenda: everything dated in a range, as the Calendar editor shows it
(docs/communication/calendar.md#operations-and-nodes): events, tasks due, automations' upcoming
runs and contacts' birthdays, so an agent asked what's on today gets the user's day in one
call."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from .. import task_statuses
from ..automations import due
from ..calendar import moments, times
from .base import OperationsBase
from .event_lists import bounds

# The most runs a schedule lists in an agenda: one every minute fills it quickly.
MOST_RUNS = 200


class AgendaOps(OperationsBase):
    async def agenda(self, start: str = "", end: str = "") -> list[dict[str, Any]]:
        """Everything dated from Start (today when empty) to End (Start's day's end when empty,
        a date including that day), by when it starts: each item's `kind` (event, task,
        automation or birthday), id, title, start, end and whether it's all day, and its own
        fields."""
        lo, hi = self._range(start, end, 1)
        with self._db():
            rows = await self.events.between(self._calendar_ids(None), lo, hi)
        events = await self._expanded(rows, lo, hi)
        items = [{"kind": "event", **e} for e in events]
        items += self._tasks_due(lo, hi) + self._runs_due(lo, hi) + self._event_runs(events, hi)
        items += await self.birthdays(lo, hi)
        return sorted(items, key=lambda i: (_starts(i), not i["all_day"], i["title"].lower()))

    def _tasks_due(self, lo: datetime, hi: datetime) -> list[dict[str, Any]]:
        out = []
        for lst, t in self.tasks.all():
            if not t.due:
                continue
            when = times.parse(t.due, None)
            begins = times.seconds(when)
            all_day = not isinstance(when, datetime)
            ends = begins + 86400 if all_day else begins
            if not (
                begins < hi.timestamp()
                and (ends > lo.timestamp() if all_day else begins >= lo.timestamp())
            ):
                continue
            category = lst.set.category(t.status)
            out.append(
                {
                    "kind": "task",
                    "id": t.id,
                    "title": t.title,
                    "start": t.due,
                    "end": t.due,
                    "all_day": all_day,
                    "start_at": times.at(when),
                    "list": lst.id,
                    "status_name": lst.set.name(t.status),
                    "done": category not in task_statuses.UNFINISHED,
                }
            )
        return out

    def _runs_due(self, lo: datetime, hi: datetime) -> list[dict[str, Any]]:
        """Automations' upcoming runs: from now on, never those past. JIG's own (the shipped
        clean-ups) are left out, or their nightly runs would fill every day."""
        out = []
        start = max(lo, datetime.now(times.local()))
        own = self._own_automations()
        for a in self.automations.items.values():
            if not a.enabled or a.id in own:
                continue
            for t in a.triggers:
                at, n = start, 0
                while n < MOST_RUNS and (when := due.next_after(t, at)) is not None:
                    if when >= hi:
                        break
                    out.append(_run_item(a, t, when))
                    at, n = when, n + 1
        return out

    def _own_automations(self) -> set[str]:
        """The ids of the automations JIG ships (docs/library/sharing/defaults.md)."""
        try:
            return set(self.defaults.documents("automations"))
        except (OSError, ValueError):
            return set()

    def _event_runs(self, events: list[dict[str, Any]], hi: datetime) -> list[dict[str, Any]]:
        """Calendar event triggers' coming runs, for the events in the range they take."""
        triggers = [
            (a, t)
            for a in self.automations.items.values()
            if a.enabled
            for t in a.triggers
            if t.kind == "calendar_event"
        ]
        now, tz = datetime.now(times.local()).timestamp(), times.local()
        out = []
        for a, t in triggers:
            for m in moments.triggered(events, [(a, t)]):
                if now <= m.at < hi.timestamp():
                    out.append(_run_item(a, t, datetime.fromtimestamp(m.at, tz)))
        return out


def _run_item(a: Any, t: Any, when: datetime) -> dict[str, Any]:
    local = when.astimezone(times.local())
    text = times.text(local.replace(tzinfo=None))
    return {
        "kind": "automation",
        "id": a.id,
        "trigger": t.id,
        "title": a.name,
        "start": text,
        "end": text,
        "all_day": False,
        "start_at": local.isoformat(timespec="seconds"),
    }


def _starts(item: dict[str, Any]) -> float:
    if item["kind"] == "event":
        return bounds(item)[0]
    if item.get("start_at"):
        return datetime.fromisoformat(item["start_at"]).timestamp()
    return times.seconds(times.parse(item["start"], None))
