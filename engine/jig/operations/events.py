"""Events: making, changing and deleting them, one occurrence, some or all of a repeating one's
(docs/communication/calendar/events.md). Reading them is `event_lists.py`'s."""

from __future__ import annotations

import time
import uuid
from typing import Any

import icalendar

from ..calendar import (
    FIELDS,
    Calendar,
    EventError,
    event_json,
    ical,
    series,
    times,
)
from ..calendar import occurrences as occ_
from ..calendar.events import HISTORY_KEPT, content
from ..change_history import changed, entry, then
from ..messages import Message, msg
from ..tasks import Link
from .base import Cause, Invalid, NotFound
from .errors import ForGood
from .event_lists import EventListOps

# How a change reads in an event's history.
FIELD_WORDS = {
    "title": msg("the title"),
    "description": msg("the description"),
    "location": msg("the location"),
    "start": msg("the time"),
    "end": msg("the time"),
    "zone": msg("the time zone"),
    "all_day": msg("the time"),
    "repeat": msg("how it repeats"),
    "reminders": msg("the reminders"),
    "busy": msg("busy or free"),
    "status": msg("the status"),
    "url": msg("the web address"),
    "links": msg("the links"),
}


def change_text(old: dict[str, Any], new: dict[str, Any]) -> Message | None:
    """ "Changed the title and the time", from an event's fields before and after."""
    return changed(FIELD_WORDS, old, new)


def _links(given: Any) -> list[dict[str, Any]]:
    try:
        return [Link.model_validate(x).model_dump() for x in given or []]
    except ValueError as e:
        raise Invalid("an event's links are {kind, target, label}: {error}", error=e) from e


class EventOps(EventListOps):
    # ── Changing ─────────────────────────────────────────────────────────────

    def _writable(self, c: Calendar) -> Calendar:
        if c.kind == "subscribed":
            raise Invalid(
                "“{name}” is subscribed, so its events can't be changed in JIG", name=c.name
            )
        if c.read_only:
            raise Invalid(
                "“{name}”'s server lets it only be read, so its events can't change", name=c.name
            )
        return c

    def _event_done(
        self, row: dict[str, Any], message: str, cause: Cause | None, action: str
    ) -> None:
        title = row["data"]["title"] or "an event"
        self._done(
            message.replace("{title}", title), cause, event={"id": row["ref"], "title": title}
        )
        self._events_changed(row["calendar"], cause, action, id=row["ref"])

    async def create_event(self, data: dict[str, Any], cause: Cause | None = None) -> dict:
        """A new event in a calendar (the first local one when none is named): its title,
        start (a date for an all-day event) and end, zone (the system's unless given), and the
        rest of its fields. Reminders are its calendar's unless given. An `id` brings one back
        with it (undo)."""
        data = dict(data)
        c = self._writable(
            self._calendar(data.pop("calendar"))
            if data.get("calendar")
            else self._default_calendar(cause)
        )
        ref = str(data.pop("id", None) or "").strip() or uuid.uuid4().hex
        links = _links(data.pop("links", None))
        if ics := str(data.pop("ics", None) or "").strip():
            return await self._put_back(c, ref, ics, links, cause)
        unknown = set(data) - set(FIELDS)
        if unknown:
            raise Invalid("an event has no {list}", list=", ".join(sorted(unknown)))
        if not str(data.get("start") or "").strip():
            raise Invalid("an event needs a start: a date, or a date and time")
        e = ical.new_event(ref)
        # An all-day event is free, and takes no reminders, unless given.
        timed = times.DATE.fullmatch(str(data["start"]).strip()) is None
        given = {"reminders": c.reminders if timed else [], "busy": timed, **data}
        with self._db():
            if await self.events.get(ref) is not None:
                raise ForGood("there's already an event {ref}", ref=repr(ref))
            try:
                ical.apply(e, given, str(data.get("zone") or ""))
                cal = ical.wrapped([e], [])
                by = self._by(cause)
                row = content(cal, ref, c.id, links=links, by=by)
            except EventError as err:
                raise Invalid(str(err)) from err
            row["history"] = [entry(time.time(), by, Message("Created"))]
            row = await self.events.put(self._outgoing(c, row, None))
        self._event_done(row, f"Created the event “{{title}}” in “{c.name}”", cause, "created")
        return event_json(row)

    async def _put_back(
        self, c: Calendar, ref: str, ics: str, links: list[dict], cause: Cause | None
    ) -> dict[str, Any]:
        """An event put back as it was, from the iCalendar Delete Event returned (undo)."""
        try:
            cal = ical.parse(ics)
            row = content(cal, ref, c.id, links=links, by=self._by(cause))
        except EventError as err:
            raise Invalid(str(err)) from err
        with self._db():
            if await self.events.get(ref) is not None:
                raise ForGood("there's already an event {ref}", ref=repr(ref))
            self._put_back_on_server(c, row)
            row = await self.events.put(self._outgoing(c, row, None))
        self._event_done(row, f"Put back the event “{{title}}” in “{c.name}”", cause, "created")
        return event_json(row)

    async def _save(
        self,
        row: dict[str, Any],
        cal: icalendar.Calendar,
        cause: Cause | None,
        said: Message | None,
        **jig: Any,
    ) -> dict[str, Any]:
        """An event's record again, its iCalendar changed, with `said` in its history."""
        try:
            new = content(
                cal,
                row["ref"],
                jig.get("calendar", row["calendar"]),
                links=jig.get("links", row.get("links")),
                history=row.get("history"),
                by=row.get("by"),
                created=row.get("created"),
            )
        except EventError as err:
            raise Invalid(str(err)) from err
        if said:
            change = entry(time.time(), self._by(cause), said)
            new["history"] = [change, *new["history"]][:HISTORY_KEPT]
        new = self._outgoing(self._calendar(new["calendar"]), new, row)
        with self._db():
            return await self.events.put(new)

    async def update_event(
        self, ref: str, changes: dict[str, Any], which: str = "", cause: Cause | None = None
    ) -> dict[str, Any]:
        """Change an event's fields, or move it to another calendar (`calendar`). For an
        occurrence of a repeating event, `which` says what changes: `this` occurrence (the
        default), it and the `following` ones (the rule split in two at it), or `all`, a time
        moved by as much as the occurrence's. `ics` puts the event's iCalendar back as it was,
        with its calendar and links when given (undo). Returns the event, or the occurrence, with
        `previous`: the event's id, calendar and iCalendar before, which `ics` takes back."""
        row, at = await self._row(ref)
        done = await self._update_event(row, at, ref, dict(changes), which, cause)
        was = {"id": row["ref"], "calendar": row["calendar"], "ics": row["ics"]}
        return {**done, "previous": was}

    async def _update_event(
        self,
        row: dict[str, Any],
        at: str | None,
        ref: str,
        changes: dict[str, Any],
        which: str,
        cause: Cause | None,
    ) -> dict[str, Any]:
        c = self._writable(self._calendar(row["calendar"]))
        jig: dict[str, Any] = {}
        if "links" in changes:
            jig["links"] = _links(changes.pop("links"))
        if "calendar" in changes:
            dest = self._writable(self._calendar(changes.pop("calendar")))
            if dest.id != c.id:
                if at is not None and which != "all" and "ics" not in changes:
                    raise Invalid("a repeating event moves to another calendar all at once")
                jig["calendar"] = dest.id
        if "ics" in changes:
            return await self._event_put_back(row, changes, jig, cause)
        unknown = set(changes) - set(FIELDS)
        if unknown:
            raise Invalid("an event has no {list}", list=", ".join(sorted(unknown)))
        which = which.strip().lower() or ("this" if at is not None else "all")
        if which not in series.WHICH:
            raise Invalid("Which is this, following or all, not {which}", which=repr(which))
        cal = ical.parse(row["ics"])
        before = event_json(row)
        try:
            if at is None or not row.get("repeating"):
                ical.apply(ical.master(cal), changes, "")
                ical.touched(ical.master(cal))
                return await self._changed_event(row, cal, before, jig, cause, ref)
            occ = self._occurrence(row, at)
            if which == "this":
                cal = series.change_this(cal, occ, changes, "")
                day = at[:10]
                said = Message("Changed the event on {day}", day=day)
                saved = await self._save(row, cal, cause, said, **jig)
                self._event_done(
                    saved, "Changed the event “{title}” on " + at[:10], cause, "updated"
                )
                return await self._after(saved, at)
            if which == "following" and not series.first_planned(cal, occ):
                cal, rest = series.split(cal, occ, uuid.uuid4().hex)
                later = ical.master(rest)
                ical.apply(later, series.shifted(changes, occ, later, ""), "")
                saved = await self._save(row, cal, cause, Message("Split at {day}", day=at[:10]))
                new = content(
                    rest,
                    str(later.get("uid")),
                    saved["calendar"],
                    links=saved.get("links"),
                    by=self._by(cause),
                )
                split = Message("Split from another event")
                new["history"] = [entry(time.time(), self._by(cause), split)]
                new = self._outgoing(self._calendar(saved["calendar"]), new, None)
                with self._db():
                    made = await self.events.put(new)
                self._event_done(saved, "Changed “{title}” from " + at[:10], cause, "updated")
                self._events_changed(made["calendar"], cause, "created", id=made["ref"])
                return event_json(made)
            m = ical.master(cal)
            ical.apply(m, series.shifted(changes, occ, m, ""), "")
            ical.touched(m)
            return await self._changed_event(row, cal, before, jig, cause, ref)
        except EventError as err:
            raise Invalid(str(err)) from err

    async def _event_put_back(
        self, row: dict[str, Any], changes: dict[str, Any], jig: dict[str, Any], cause: Cause | None
    ) -> dict[str, Any]:
        """An event's iCalendar put back as it was, the same event's (undo)."""
        if set(changes) != {"ics"}:
            raise Invalid("ics puts an event back whole: give only its calendar and links with it")
        try:
            cal = ical.parse(str(changes["ics"]))
        except EventError as err:
            raise Invalid(str(err)) from err
        if str(ical.master(cal).get("uid") or "") != row["uid"]:
            raise Invalid("ics is another event's: an event is put back with its own")
        saved = await self._save(row, cal, cause, Message("Put back as it was"), **jig)
        if saved["calendar"] != row["calendar"]:
            self._events_changed(row["calendar"], cause, "deleted", id=row["ref"])
        self._event_done(saved, "Put back the event “{title}”", cause, "updated")
        return event_json(saved)

    async def _changed_event(
        self,
        row: dict[str, Any],
        cal: icalendar.Calendar,
        before: dict[str, Any],
        jig: dict[str, Any],
        cause: Cause | None,
        ref: str,
    ) -> dict[str, Any]:
        new_fields = {**ical.fields(ical.master(cal)), "links": jig.get("links", before["links"])}
        said = change_text(before, new_fields)
        if "calendar" in jig:
            moved = Message("Moved to “{calendar}”", calendar=self._calendar(jig["calendar"]).name)
            said = then(moved, said)
        saved = await self._save(row, cal, cause, said, **jig)
        if "calendar" in jig and jig["calendar"] != row["calendar"]:
            self._events_changed(row["calendar"], cause, "deleted", id=row["ref"])
        self._event_done(saved, "Changed the event “{title}”", cause, "updated")
        _, at = occ_.split_id(ref)
        return event_json(saved) if at is None else await self._after(saved, at)

    async def _after(self, saved: dict[str, Any], at: str) -> dict:
        """The occurrence once it's changed, or the event if it's no longer there."""
        try:
            return await self.get_event(occ_.occurrence_id(saved["ref"], times.parse(at, None)))
        except NotFound:
            return event_json(saved)

    async def delete_event(
        self, ref: str, which: str = "", cause: Cause | None = None
    ) -> dict[str, Any]:
        """Delete an event, or for an occurrence of a repeating one, `this` occurrence (the
        default), it and the `following` ones, or `all`. Returns what was deleted, the event's
        `ics` with it, so it can be put back."""
        row, at = await self._row(ref)
        self._writable(self._calendar(row["calendar"]))
        which = which.strip().lower() or ("this" if at is not None else "all")
        if which not in series.WHICH:
            raise Invalid("Which is this, following or all, not {which}", which=repr(which))
        gone = {**event_json(row), "ics": row["ics"]}
        if at is not None and row.get("repeating") and which != "all":
            cal = ical.parse(row["ics"])
            occ = self._occurrence(row, at)
            if which == "this" or not series.first_planned(cal, occ):
                cal = (
                    series.delete_this(cal, occ)
                    if which == "this"
                    else (series.delete_following(cal, occ))
                )
                one = which == "this"
                key = (
                    msg("Deleted the event on {day}")
                    if one
                    else msg("Deleted the events from {day}")
                )
                said = Message(key, day=at[:10])
                saved = await self._save(row, cal, cause, said)
                self._event_done(saved, "Deleted “{title}” on " + at[:10], cause, "updated")
                return {**gone, "id": ref, "which": which}
        with self._db():
            await self.events.delete(row["ref"])
        self._delete_on_server(row)
        self._event_done(row, "Deleted the event “{title}”", cause, "deleted")
        return {**gone, "which": "all"}
