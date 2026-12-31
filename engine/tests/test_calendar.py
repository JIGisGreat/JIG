"""Calendars and their events (docs/communication/calendar/README.md): local calendars, events with
time zones, repeating events' occurrences and changing one, some or all of them."""

from __future__ import annotations

import pytest
from helpers import state
from test_agents import client


@pytest.fixture(autouse=True)
def toronto(monkeypatch):
    # The user's zone, which events are shown in.
    monkeypatch.setenv("TZ", "America/Toronto")


def calendar(c, **data) -> dict:
    res = c.post("/api/calendars", json={"name": "Work", **data})
    assert res.status_code == 200, res.text
    return res.json()


def event(c, **data) -> dict:
    res = c.post("/api/calendar-events", json=data)
    assert res.status_code == 200, res.text
    return res.json()


def listed(c, start: str, end: str, **q) -> list[dict]:
    res = c.get("/api/calendar-events", params={"start": start, "end": end, **q})
    assert res.status_code == 200, res.text
    return res.json()["events"]


def test_events_are_kept_with_their_zone_and_found_by_date(tmp_path):
    with client(tmp_path) as c:
        work = calendar(c)
        assert work["kind"] == "local" and work["reminders"] == [10]
        # A meeting set in London stays at its time there, and reads as Toronto's here.
        talk = event(
            c,
            calendar="Work",
            title="Call with London",
            start="2026-11-09T14:00",
            zone="Europe/London",
        )
        assert talk["end"] == "2026-11-09T15:00" and talk["zone"] == "Europe/London"
        assert talk["start_at"] == "2026-11-09T09:00:00-05:00"
        assert talk["reminders"] == [10] and talk["busy"] is True
        assert talk["history"][0]["text"] == "Created"
        # An all-day event's End is its last day, and it's free unless set.
        trip = event(c, title="Trip", start="2026-11-10", end="2026-11-12")
        assert trip["all_day"] is True and trip["busy"] is False
        assert trip["calendar"] == work["id"]  # the first local calendar
        ics = c.delete(f"/api/calendar-events/{trip['id']}").json()["ics"]
        assert "DTEND;VALUE=DATE:20261113" in ics
        back = event(c, calendar=work["id"], id=trip["id"], ics=ics)
        assert back["end"] == "2026-11-12"

        assert [e["title"] for e in listed(c, "2026-11-09", "2026-11-09")] == ["Call with London"]
        assert [e["title"] for e in listed(c, "2026-11-11", "2026-11-11")] == ["Trip"]
        assert listed(c, "2026-11-13", "2026-11-20") == []
        found = c.get("/api/calendar-events", params={"search": "london"}).json()["events"]
        assert [e["id"] for e in found] == [talk["id"]]

        # A zone changed alone keeps the wall-clock time; an end before the start is refused.
        moved = c.patch(f"/api/calendar-events/{talk['id']}", json={"zone": "America/Toronto"})
        assert moved.json()["start_at"] == "2026-11-09T14:00:00-05:00"
        assert moved.json()["history"][0]["text"] == "Changed the time zone"
        assert moved.json()["history"][0]["said"]["values"]["fields"]["list"] == [
            {"id": "the time zone", "values": {}}
        ]
        bad = c.patch(f"/api/calendar-events/{talk['id']}", json={"end": "2026-11-09T08:00"})
        assert bad.status_code == 400 and "before it starts" in bad.json()["detail"]
        unknown = c.patch(f"/api/calendar-events/{talk['id']}", json={"colour": "x"})
        assert unknown.status_code == 400

        # A calendar deleted takes its events.
        gone = c.delete(f"/api/calendars/{work['id']}").json()
        assert gone["events"] == 2
        assert c.get(f"/api/calendar-events/{talk['id']}").status_code == 404


def test_a_repeating_event_is_listed_as_its_occurrences_and_changed_one_or_all(tmp_path):
    with client(tmp_path) as c:
        calendar(c)
        standup = event(
            c,
            title="Standup",
            start="2026-11-02T09:00",
            end="2026-11-02T09:15",
            repeat="FREQ=DAILY",
        )
        week = listed(c, "2026-11-02", "2026-11-06")
        assert [e["id"] for e in week] == [
            f"{standup['id']}@2026-11-0{d}T09:00" for d in range(2, 7)
        ]
        assert week[0]["event"] == standup["id"] and week[0]["repeat"] == "FREQ=DAILY"
        # Every day, forever, costs nothing: a year's are worked out when asked.
        assert len(listed(c, "2027-01-01", "2027-12-31")) == 365

        # This event: moved on its own, the rest as they were.
        one = week[1]["id"]
        changed = c.patch(f"/api/calendar-events/{one}", json={"start": "2026-11-03T10:00"})
        assert changed.json()["start"] == "2026-11-03T10:00"
        assert changed.json()["end"] == "2026-11-03T10:15"
        assert c.get(f"/api/calendar-events/{one}").json()["start"] == "2026-11-03T10:00"
        starts = [e["start"][-5:] for e in listed(c, "2026-11-02", "2026-11-04")]
        assert starts == ["09:00", "10:00", "09:00"]
        # Deleted on its own: taken out of the rule.
        c.delete(f"/api/calendar-events/{week[2]['id']}", params={"which": "this"})
        assert len(listed(c, "2026-11-02", "2026-11-06")) == 4

        # All events: a time moved by as much as the occurrence's, from its own start.
        c.patch(
            f"/api/calendar-events/{week[3]['id']}",
            params={"which": "all"},
            json={"start": "2026-11-05T08:30", "end": "2026-11-05T09:00"},
        )
        whole = c.get(f"/api/calendar-events/{standup['id']}").json()
        assert whole["start"] == "2026-11-02T08:30" and whole["end"] == "2026-11-02T09:00"
        assert whole["history"][0]["text"] == "Changed the time"

        # This and following: the rule split in two, the later part a new event.
        later = c.patch(
            f"/api/calendar-events/{standup['id']}@2026-11-10T08:30",
            params={"which": "following"},
            json={"title": "Team standup"},
        ).json()
        assert later["id"] != standup["id"] and later["title"] == "Team standup"
        assert later["start"] == "2026-11-10T08:30" and later["repeat"] == "FREQ=DAILY"
        titles = [e["title"] for e in listed(c, "2026-11-08", "2026-11-11")]
        assert titles == ["Standup", "Standup", "Team standup", "Team standup"]
        first = c.get(f"/api/calendar-events/{standup['id']}").json()
        assert "UNTIL=20261110T132959Z" in first["repeat"]

        # Deleting this and following ends the rule before it.
        following = {"which": "following"}
        c.delete(f"/api/calendar-events/{later['id']}@2026-11-12T08:30", params=following)
        assert len(listed(c, "2026-11-10", "2026-11-30")) == 2
        # Which is checked.
        res = c.delete(f"/api/calendar-events/{later['id']}@2026-11-10T08:30?which=x")
        assert res.status_code == 400


def test_a_counted_rule_split_keeps_what_is_left_of_its_count(tmp_path):
    with client(tmp_path) as c:
        calendar(c)
        e = event(c, title="Course", start="2026-11-02", repeat="FREQ=WEEKLY;COUNT=6")
        assert len(listed(c, "2026-11-01", "2027-03-01")) == 6
        # One taken out still counts toward COUNT, as RFC 5545 has it.
        c.delete(f"/api/calendar-events/{e['id']}@2026-11-09")
        rest = c.patch(
            f"/api/calendar-events/{e['id']}@2026-11-16",
            params={"which": "following"},
            json={"location": "Room 2"},
        ).json()
        assert "COUNT=4" in rest["repeat"] and rest["location"] == "Room 2"
        assert "COUNT=2" in c.get(f"/api/calendar-events/{e['id']}").json()["repeat"]
        assert len(listed(c, "2026-11-01", "2027-03-01")) == 5
        # A rule that doesn't parse is refused.
        bad = c.patch(f"/api/calendar-events/{e['id']}", json={"repeat": "FREQ=SOMETIMES"})
        assert bad.status_code == 400


def test_imported_events_keep_what_jig_doesnt_use_and_ids_may_hold_at(tmp_path):
    with client(tmp_path) as c:
        work = calendar(c)
        text = (
            "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:x\r\nBEGIN:VEVENT\r\nUID:abc@example.com\r\n"
            "DTSTART:20261109T150000Z\r\nDTEND:20261109T160000Z\r\nSUMMARY:Lunch\r\n"
            "X-OTHER-APP:kept\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n"
        )
        got = c.post(f"/api/calendars/{work['id']}/import", json={"text": text}).json()
        assert got == {"calendar": work["id"], "added": 1, "changed": 0}
        lunch = c.get("/api/calendar-events/abc@example.com").json()
        assert lunch["title"] == "Lunch" and lunch["start_at"] == "2026-11-09T10:00:00-05:00"
        c.patch("/api/calendar-events/abc@example.com", json={"title": "Long lunch"})
        out = c.get(f"/api/calendars/{work['id']}/ics").text
        assert "X-OTHER-APP:kept" in out and "SUMMARY:Long lunch" in out
        # Importing again updates rather than doubles.
        again = c.post(f"/api/calendars/{work['id']}/import", json={"text": text}).json()
        assert again["added"] == 0 and again["changed"] == 1
        assert len(listed(c, "2026-11-09", "2026-11-09")) == 1


def test_events_and_ranges_outside_the_years_kept_are_refused(tmp_path):
    def text(start: str) -> str:
        return (
            "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:x\r\nBEGIN:VEVENT\r\nUID:far\r\n"
            f"DTSTART:{start}\r\nSUMMARY:Far\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n"
        )

    with client(tmp_path) as c:
        work = calendar(c)
        for start in ("00010101T000000Z", "99991230T120000Z"):
            res = c.post(f"/api/calendars/{work['id']}/import", json={"text": text(start)})
            assert res.status_code == 400 and "outside the years" in res.text, res.text
        res = c.get("/api/calendar-events", params={"start": "9999-12-30", "end": "9999-12-31"})
        assert res.status_code == 400
        far = c.post("/api/calendar-events", json={"calendar": work["id"], "start": "0001-01-01"})
        assert far.status_code == 400
        assert listed(c, "8999-12-30", "8999-12-31") == []
        # A DURATION that would end it past the years Python keeps: refused, not a failure.
        huge = text("80000101T000000Z").replace("SUMMARY", "DURATION:P999999D\r\nSUMMARY")
        res = c.post(f"/api/calendars/{work['id']}/import", json={"text": huge})
        assert res.status_code == 400 and "outside the years" in res.text, res.text


def test_delete_everything_removes_calendars_and_their_events(tmp_path):
    with client(tmp_path) as c:
        calendar(c)
        event(c, title="Gone", start="2026-11-09T10:00")
        assert c.post("/api/delete-everything", json={"confirm": "Delete Everything"}).is_success
        assert c.get("/api/calendars").json()["calendars"] == []
        assert listed(c, "2026-11-09", "2026-11-09") == []
        # The table is made again for the next event, in a calendar made for it.
        again = event(c, title="Back", start="2026-11-09T10:00")
        assert c.get("/api/calendars").json()["calendars"][0]["id"] == again["calendar"]


def test_a_change_gives_back_what_it_was_and_puts_it_back(tmp_path):
    with client(tmp_path) as c:
        calendar(c)
        home = calendar(c, name="Home")
        standup = event(c, title="Standup", start="2026-11-09T09:00", repeat="FREQ=DAILY")
        # This and following splits it; putting the first back and deleting the new one undoes it.
        occ = f"{standup['id']}@2026-11-11T09:00"
        res = c.patch(
            f"/api/calendar-events/{occ}", params={"which": "following"}, json={"title": "Sync"}
        )
        assert res.status_code == 200, res.text
        later, was = res.json(), res.json()["previous"]
        assert was["id"] == standup["id"] and "FREQ=DAILY" in was["ics"]
        assert later["id"] != standup["id"]
        back = c.patch(f"/api/calendar-events/{standup['id']}", json={"ics": was["ics"]})
        assert back.status_code == 200, back.text
        assert back.json()["history"][0]["text"] == "Put back as it was"
        c.delete(f"/api/calendar-events/{later['id']}")
        titles = {e["title"] for e in listed(c, "2026-11-12", "2026-11-12")}
        assert titles == {"Standup"}
        # Moved to another calendar and back, with its iCalendar.
        moved = c.patch(f"/api/calendar-events/{standup['id']}", json={"calendar": home["id"]})
        prev = moved.json()["previous"]
        put = c.patch(
            f"/api/calendar-events/{standup['id']}",
            json={"ics": prev["ics"], "calendar": prev["calendar"]},
        ).json()
        assert put["calendar"] == prev["calendar"]
        # Another event's iCalendar isn't taken.
        other = event(c, title="Lunch", start="2026-11-09T12:00")
        bad = c.patch(f"/api/calendar-events/{other['id']}", json={"ics": prev["ics"]})
        assert bad.status_code == 400


def invitation(uid: str, start: str, *people: str, organizer: str = "") -> str:
    lines = [f"ATTENDEE;CN=Guest;PARTSTAT=ACCEPTED:mailto:{p}" for p in people]
    if organizer:
        lines.append(f"ORGANIZER:mailto:{organizer}")
    return "\r\n".join(
        [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//Test//EN",
            "BEGIN:VEVENT",
            f"UID:{uid}",
            f"SUMMARY:{uid}",
            f"DTSTART:{start}",
            "DURATION:PT1H",
            *lines,
            "END:VEVENT",
            "END:VCALENDAR",
            "",
        ]
    )


def test_events_with_someone_are_found_by_their_address(tmp_path, monkeypatch):
    with client(tmp_path) as c:
        work = calendar(c)
        for uid, start, people, by in (
            ("Lunch", "20261110T120000Z", ("Ana@Lima.br",), ""),
            ("Review", "20261111T150000Z", ("hana@lima.br",), "ana@lima.br"),
            ("Retro", "20261112T150000Z", ("hana@lima.br",), ""),
        ):
            event(c, calendar=work["id"], ics=invitation(uid, start, *people, organizer=by))
        event(c, title="Alone", start="2026-11-10T08:00")

        def titles(**q) -> list[str]:
            res = c.get("/api/calendar-events", params=q)
            assert res.status_code == 200, res.text
            return [e["title"] for e in res.json()["events"]]

        # As an attendee in any case, or the organizer; whenever, each once, by when.
        assert titles(attendee="ana@lima.br") == ["Lunch", "Review"]
        assert titles(attendee="Ana <ana@lima.br>, hana@lima.br") == ["Lunch", "Review", "Retro"]
        assert titles(attendee="lima.br") == []
        # With dates, only those in them.
        assert titles(attendee="ana@lima.br", start="2026-11-11", end="2026-11-30") == ["Review"]
        # Past the most a search lists, the latest, still by when.
        monkeypatch.setattr("jig.calendar.events.SEARCHED", 2)
        assert titles(attendee="ana@lima.br, hana@lima.br") == ["Review", "Retro"]


def series(uid: str, *changed: tuple[str, str]) -> str:
    """A daily stand-up from 9 November 2026 with Ana, and occurrences changed to have only
    someone else (each its planned start and who)."""
    vevent = ["BEGIN:VEVENT", f"UID:{uid}", f"SUMMARY:{uid}", "DURATION:PT1H"]
    lines = [*vevent, "DTSTART:20261109T140000Z", "RRULE:FREQ=DAILY;COUNT=10"]
    lines += ["ATTENDEE:mailto:ana@lima.br", "END:VEVENT"]
    for at, who in changed:
        lines += [*vevent, f"RECURRENCE-ID:{at}", f"DTSTART:{at}", f"ATTENDEE:mailto:{who}"]
        lines.append("END:VEVENT")
    return "\r\n".join(
        ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Test//EN", *lines, "END:VCALENDAR"]
    )


def test_a_series_is_found_by_its_occurrences_own_people_and_given_once(tmp_path):
    with client(tmp_path) as c:
        work = calendar(c)
        ics = series("Stand-up", ("20261109T140000Z", "bo@x.org"), ("20261118T140000Z", "bo@x.org"))
        event(c, calendar=work["id"], ics=ics)

        def days(**q) -> list[str]:
            q = {"start": "2026-11-01", "end": "2026-11-30", **q}
            res = c.get("/api/calendar-events", params=q)
            assert res.status_code == 200, res.text
            return [e["start"][:10] for e in res.json()["events"]]

        # Ana isn't at the first and last, changed to have Bo; Bo is only at those.
        ana = days(attendee="ana@lima.br")
        assert ana[0] == "2026-11-10" and ana[-1] == "2026-11-17" and len(ana) == 8
        assert days(attendee="bo@x.org") == ["2026-11-09", "2026-11-18"]
        # Each series once: its first or its last in the range, of those with them.
        assert days(attendee="ana@lima.br", occurrences="first") == ["2026-11-10"]
        assert days(attendee="ana@lima.br", occurrences="last") == ["2026-11-17"]
        assert days(occurrences="last") == ["2026-11-18"]
        refused = c.get("/api/calendar-events", params={"occurrences": "most"})
        assert refused.status_code == 400

        # Events kept before their people were are given them, once, as they were.
        store = state(c).ops.events

        async def forget() -> list:
            await store.db.one("root", "UPDATE event UNSET people")
            store._defined = -1  # noqa: SLF001 - as a new connection would
            rows = await store.of_calendar(work["id"])
            return [(r["people"], r["updated"]) for r in rows]

        assert c.portal is not None
        updated = c.get("/api/calendar-events", params={"start": "2026-11-09"}).json()
        assert c.portal.call(forget) == [
            (["ana@lima.br", "bo@x.org"], updated["events"][0]["updated"])
        ]
        assert days(attendee="bo@x.org") == ["2026-11-09", "2026-11-18"]
