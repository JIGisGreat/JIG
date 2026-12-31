"""Events as records in JIG's database (docs/communication/calendar/calendars.md), in `system`'s
`event` table, indexed by calendar and by when they happen: a synced calendar brings years of
them, found by date.

A record keeps the event's iCalendar (`ics`, `ical.py`), what JIG shows of it worked out once as
it's saved (`data`), when its first occurrence starts and its last ends (`begins`, `finishes`,
timestamps), and JIG's own: its links, who made it and its history. An account's calendar's
event keeps where it is on the server too (`href`, `etag`), and `pending` while a change made in
JIG is still to send."""

from __future__ import annotations

import time
from datetime import datetime
from typing import Any

import icalendar

from ..database import Database, Kept, delete_all, plain, writes
from . import ical, occurrences, times

DEFINE = """
DEFINE TABLE IF NOT EXISTS event SCHEMALESS;
DEFINE INDEX IF NOT EXISTS event_when ON event FIELDS calendar, begins;
DEFINE INDEX IF NOT EXISTS event_uid ON event FIELDS calendar, uid;
DEFINE INDEX IF NOT EXISTS event_ref ON event FIELDS ref;
DEFINE INDEX IF NOT EXISTS event_href ON event FIELDS calendar, href;
DEFINE INDEX IF NOT EXISTS event_people ON event FIELDS people;
"""
# Changes kept in each event's history, as a task's.
HISTORY_KEPT = 30
# The most events a search without dates lists.
SEARCHED = 200
# Records written in one call; `put_many`'s new ones `PUT` at a time, quicker in fewer calls,
# but each call's are encoded on the engine's loop, which waits. An import reads `READ` a call.
BATCH = 250
PUT = 1000
READ = 5000
# The events with one of `$who` among their people, read through `event_people`: SurrealDB uses
# the index only when it's the whole of the condition, so the rest is matched among them. Kept in
# a variable, as SurrealDB 3 doesn't order what it selects from a subquery of ids.
WITH_WHO = "LET $with = (SELECT VALUE id FROM event WHERE people CONTAINSANY $who); "


def _source(who: list[str] | None) -> tuple[str, str]:
    """What runs first, and what the events are selected from."""
    return (WITH_WHO, "$with") if who else ("", "event")


def people(cal: icalendar.Calendar) -> list[str]:
    """The addresses of everyone an event's occurrences have as organizer or attendee, the
    changed ones' own too, lowercase and once each, for List Events' Attendee."""
    found: list[str] = []
    for e in cal.walk("VEVENT"):
        given = e.get("attendee")
        listed = given if isinstance(given, list) else [] if given is None else [given]
        for a in [*listed, e.get("organizer")]:
            text = str(a or "").strip()
            text = text[7:] if text.lower().startswith("mailto:") else text
            if text.strip():
                found.append(text.strip().lower())
    return list(dict.fromkeys(found))


def has_people(event: dict[str, Any], who: list[str]) -> bool:
    """Whether an event or occurrence, as the API gives it, has one of `who` (lowercase) as its
    organizer or an attendee."""
    organizer = event.get("organizer") or {}
    emails = [a.get("email") for a in event.get("attendees") or []] + [organizer.get("email")]
    return any(str(x or "").strip().lower() in who for x in emails)


def content(
    cal: icalendar.Calendar,
    ref: str,
    calendar: str,
    *,
    links: list[dict[str, Any]] | None = None,
    history: list[dict[str, Any]] | None = None,
    by: dict[str, Any] | None = None,
    created: float | None = None,
    ics: str | None = None,
) -> dict[str, Any]:
    """A record for an event's iCalendar (with `ics`, its text written already). One that can't
    be read raises EventError: icalendar reads a property only when it's asked for, so a broken
    one (an RRULE of `FREQ=FOO`) raises a ValueError of its own here, after parsing went well."""
    m = ical.master(cal)
    try:
        data = ical.fields(m)
        begins, finishes = occurrences.span(cal)
    except ical.EventError:
        raise
    except ValueError as e:
        raise ical.EventError(str(e)) from e
    except OverflowError as e:  # a DURATION of millions of days, past the year 9999
        raise ical.EventError("It ends outside the years an event can be in, 1000 to 8999") from e
    now = time.time()
    return {
        "ref": ref,
        "calendar": calendar,
        "uid": str(m.get("uid") or ref),
        "ics": ical.text_of(cal) if ics is None else ics,
        "data": data,
        "repeating": occurrences.repeats(cal),
        "begins": begins,
        "finishes": finishes,
        "search": " ".join((data["title"], data["location"], data["description"])).lower(),
        "people": people(cal),
        "links": links or [],
        "history": (history or [])[:HISTORY_KEPT],
        "by": by,
        "created": created or now,
        "updated": now,
    }


def event_json(row: dict[str, Any]) -> dict[str, Any]:
    """An event as the API and nodes give it."""
    return {
        "id": row["ref"],
        "calendar": row["calendar"],
        "uid": row["uid"],
        **row["data"],
        "repeating": bool(row.get("repeating")),
        "not_synced": bool(row.get("pending")),
        "links": row.get("links") or [],
        "by": row.get("by"),
        "history": row.get("history") or [],
        "created": row.get("created"),
        "updated": row.get("updated"),
    }


def occurrence_json(event: dict[str, Any], occ: icalendar.Component, first: times.When) -> dict:
    """One occurrence of a repeating event: the event, with the occurrence's own fields, its id
    and when it was planned."""
    at = times.same_kind(occurrences.planned(occ), first)
    own = ical.fields(occ)
    own["repeat"] = event["repeat"]
    return {
        **event,
        **own,
        "id": occurrences.occurrence_id(event["id"], at),
        "event": event["id"],
        "planned": times.text(at),
    }


class EventStore:
    def __init__(self, db: Database):
        self.db = db
        self._defined = -1
        # Repeating events' iCalendar as read, by id, while their record is unchanged.
        self._parsed: dict[str, tuple[float, icalendar.Calendar]] = {}
        self._named = Kept(db)

    def forget_tables(self) -> None:
        """Its table was removed (Delete Everything): define it again on the next call."""
        self._defined = -1
        self._parsed.clear()
        self._named.changed()

    async def _run(self, text: str, variables: dict[str, Any] | None = None) -> Any:
        """Run SurrealQL in `system` as root, defining the table first on a new connection."""
        if self._defined != self.db.generation or self.db.generation == 0:
            await self.db.one("root", DEFINE)
            self._defined = self.db.generation
            await self._fill_people()
        try:
            return plain(await self.db.one("root", text, variables))
        finally:
            if writes(text):
                self._named.changed()

    async def _fill_people(self) -> None:
        """Events saved before their people were kept are given them, once, leaving `updated`
        as it was, so a sync doesn't take them for changed."""
        rows = plain(await self.db.one("root", "SELECT ref, ics FROM event WHERE people = NONE"))
        for i in range(0, len(rows or []), BATCH):
            given = []
            for r in rows[i : i + BATCH]:
                try:
                    found = people(ical.parse(r["ics"]))
                except ValueError:  # one that can't be read (EventError) has nobody
                    found = []
                given.append({"ref": r["ref"], "people": found})
            await self.db.one(
                "root",
                "FOR $r IN $rows { UPDATE type::record('event', $r.ref) SET people = $r.people; }",
                {"rows": given},
            )

    def parsed(self, row: dict[str, Any]) -> icalendar.Calendar:
        """A record's iCalendar, read once while it's unchanged."""
        ref, updated = row["ref"], float(row.get("updated") or 0)
        kept = self._parsed.get(ref)
        if kept and kept[0] == updated:
            return kept[1]
        cal = ical.parse(row["ics"])
        self._parsed[ref] = (updated, cal)
        return cal

    async def get(self, ref: str) -> dict[str, Any] | None:
        rows = await self._run("SELECT * FROM type::record('event', $key)", {"key": ref})
        return rows[0] if rows else None

    async def find(self, calendar: str, uid: str) -> dict[str, Any] | None:
        rows = await self._run(
            "SELECT * FROM event WHERE calendar = $calendar AND uid = $uid LIMIT 1",
            {"calendar": calendar, "uid": uid},
        )
        return rows[0] if rows else None

    async def named(self) -> list[dict[str, Any]]:
        """Every event's title and location, once each however often it repeats, for Find
        Anything (`operations/finding.py`), which scores them itself; kept between changes."""
        return await self._named.rows(
            lambda: self._run(
                "SELECT ref, calendar, data.title AS title, data.location AS location, begins "
                "FROM event"
            )
        )

    async def between(
        self, calendars: list[str], start: datetime, end: datetime, who: list[str] | None = None
    ) -> list[dict]:
        """The events with an occurrence that may fall in a range: a day either side, for
        all-day and floating events, which are the user's wherever they are. With `who`, only
        those with one of these addresses as organizer or attendee."""
        lo, hi = start.timestamp() - 86400, end.timestamp() + 86400
        first, source = _source(who)
        return await self._run(
            f"{first}SELECT * FROM {source} WHERE calendar IN $calendars AND begins < $hi "
            "AND finishes > $lo ORDER BY begins",
            {"calendars": calendars, "lo": lo, "hi": hi, "who": who or []},
        )

    async def matching(
        self, calendars: list[str], text: str, who: list[str] | None = None
    ) -> list[dict[str, Any]]:
        """Events with `text` in their title, location or description, whenever they are; with
        `who`, with one of these addresses as organizer or attendee. The latest `SEARCHED`, by
        when they start."""
        first, source = _source(who)
        rows = await self._run(
            f"{first}SELECT * FROM {source} WHERE calendar IN $calendars "
            f"AND string::contains(search, $text) ORDER BY begins DESC LIMIT {SEARCHED}",
            {"calendars": calendars, "text": text.lower(), "who": who or []},
        )
        return rows[::-1]

    async def of_calendar(self, calendar: str) -> list[dict[str, Any]]:
        return await self._run(
            "SELECT * FROM event WHERE calendar = $calendar ORDER BY begins",
            {"calendar": calendar},
        )

    async def compared(self, calendar: str) -> list[dict[str, Any]]:
        """A calendar's events as an import compares them, without what they show: a page at a
        time by UID (`event_uid`), so a big calendar's don't hold up the engine as they're
        decoded. An import takes one event to a UID, and so does this."""
        rows: list[dict[str, Any]] = []
        while page := await self._run(
            "SELECT ref, calendar, uid, ics, links, by, created, history, href, etag FROM event "
            f"WHERE calendar = $calendar AND uid > $after ORDER BY uid LIMIT {READ}",
            {"calendar": calendar, "after": rows[-1]["uid"] if rows else ""},
        ):
            rows += page
            if len(page) < READ:
                break
        return rows

    async def at_hrefs(self, calendar: str, hrefs: list[str]) -> list[dict[str, Any]]:
        """An account's calendar's events at these places on its server."""
        return await self._run(
            "SELECT * FROM event WHERE calendar = $calendar AND href IN $hrefs",
            {"calendar": calendar, "hrefs": hrefs},
        )

    async def pending(self, calendar: str) -> list[dict[str, Any]]:
        """An account's calendar's events with a change still to send."""
        return await self._run(
            "SELECT * FROM event WHERE calendar = $calendar AND pending = true",
            {"calendar": calendar},
        )

    async def sent(
        self,
        row: dict[str, Any],
        href: str,
        etag: str | None,
        history: list | None,
        done: bool = True,
    ) -> bool:
        """An event's change sent, or refused for the server's (with `history` saying so): where
        it is on the server and its ETag, and no longer pending unless it changed meanwhile or isn't
        `done` (made there, the rest to send).
        False when it was deleted or moved to another calendar meanwhile, which leaves a copy
        on the server to delete."""
        self._parsed.pop(row["ref"], None)
        fields: dict[str, Any] = {"href": href, "etag": etag}
        if history is not None:
            fields["history"] = history
        # By `ref` rather than the record's id, which would make one deleted meanwhile again.
        clear = (
            "UPDATE event SET pending = false "
            "WHERE ref = $key AND calendar = $calendar AND updated = $updated; "
        )
        kept = await self._run(
            (clear if done else "")
            + "UPDATE event MERGE $fields WHERE ref = $key AND calendar = $calendar "
            "RETURN VALUE ref;",
            {
                "key": row["ref"],
                "calendar": row["calendar"],
                "fields": fields,
                "updated": row.get("updated"),
            },
        )
        return bool(kept)

    async def existing(self, refs: list[str]) -> set[str]:
        """Which of these ids are events'."""
        found = await self._run("SELECT VALUE ref FROM event WHERE ref IN $refs", {"refs": refs})
        return set(found or [])

    async def counts(self) -> dict[str, int]:
        rows = await self._run("SELECT calendar, count() AS n FROM event GROUP BY calendar")
        return {r["calendar"]: r["n"] for r in rows or []}

    async def put(self, row: dict[str, Any]) -> dict[str, Any]:
        rows = await self._run(
            "UPSERT type::record('event', $key) CONTENT $data RETURN AFTER",
            {"key": row["ref"], "data": row},
        )
        return rows[0]

    async def put_many(
        self, rows: list[dict[str, Any]], read: dict[str, Any] | None = None
    ) -> set[str]:
        """Many records at once, a batch to a call: an import's, a fetch's. With `read`, each
        record's `updated` when it was read (a sync's, which waited on its server meanwhile):
        one changed or deleted since isn't written. Returns the ids of those not written."""
        for r in rows:
            self._parsed.pop(r["ref"], None)
        known = [{"row": r, "was": read[r["ref"]]} for r in rows if read and r["ref"] in read]
        fresh = [r for r in rows if not read or r["ref"] not in read]
        for i in range(0, len(fresh), PUT):
            await self._run(
                "FOR $r IN $rows { UPSERT type::record('event', $r.ref) CONTENT $r; }",
                {"rows": fresh[i : i + PUT]},
            )
        written: set[str] = set()
        for i in range(0, len(known), BATCH):
            done = await self._run(
                "FOR $r IN $rows { UPDATE event CONTENT $r.row "
                "WHERE ref = $r.row.ref AND updated = $r.was; }; "
                "SELECT VALUE ref FROM event WHERE ref IN $refs AND updated IN $stamps;",
                {
                    "rows": known[i : i + BATCH],
                    "refs": [k["row"]["ref"] for k in known[i : i + BATCH]],
                    "stamps": [k["row"]["updated"] for k in known[i : i + BATCH]],
                },
            )
            written |= set(done or [])
        return {k["row"]["ref"] for k in known} - written

    restore = put_many  # an undone deletion's records, put back as they were

    async def delete_many(self, refs: list[str], read: dict[str, Any] | None = None) -> set[str]:
        """With `read`, as `put_many`'s: one changed since it was read stays. Returns the ids of
        those that stayed."""
        for ref in refs:
            self._parsed.pop(ref, None)
        if read is None:
            for i in range(0, len(refs), BATCH):
                await self._run(
                    "FOR $k IN $keys { DELETE type::record('event', $k); }",
                    {"keys": refs[i : i + BATCH]},
                )
            return set()
        stayed: set[str] = set()
        for i in range(0, len(refs), BATCH):
            keys = [{"ref": r, "was": read.get(r)} for r in refs[i : i + BATCH]]
            left = await self._run(
                "FOR $k IN $keys { DELETE event WHERE ref = $k.ref AND updated = $k.was; }; "
                "SELECT VALUE ref FROM event WHERE ref IN $refs;",
                {"keys": keys, "refs": refs[i : i + BATCH]},
            )
            stayed |= set(left or [])
        return stayed

    async def delete(self, ref: str) -> None:
        self._parsed.pop(ref, None)
        await self._run("DELETE type::record('event', $key)", {"key": ref})

    async def delete_calendar(self, calendar: str, kept: list[dict[str, Any]] | None = None) -> int:
        """Delete a calendar's events (`delete_all`), added to `kept` as they were; how many."""
        self._parsed.clear()
        return await delete_all(self._run, "event", "calendar", calendar, self.put_many, kept)
