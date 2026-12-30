# Events

> Status: **Implemented** (v0.2).

This page covers what an event has, its times and time zones, what is kept from other apps, and repeating events.

- **What one has:** a title, a description, a location, a start and an end, a repeat rule (an RRULE), reminders (minutes before it starts), busy or free, confirmed, tentative or cancelled, a web address, and links as a task's are (workflows, chats, files). It keeps who made it and its history, as a task does ([automation/tasks.md](../../automation/tasks.md#model)): *Created*, *Changed the title and the time*, *Split at 2026-11-10*. Its id is iCalendar's UID, the same as on the server. When a UID is already an event's in another calendar (a file imported into two), the new event gets an id of its own and keeps its UID.
- **Its times.** A timed event's start and end are wall-clock times in its IANA zone (`2026-11-09T09:00`, `zone: "Europe/London"`), the system's zone unless given.
  - A time given with an offset (`…Z`, `…-05:00`) is moved into the zone.
  - Changing the zone alone keeps the wall-clock times, as Google does.
  - `start_at` and `end_at` say when it is in the user's zone, with the offset.
  - An all-day event's start and end are dates. **End its last day**, as Google shows it (iCalendar's DTEND is the day after). It's free and has no reminders unless given.
  - An end left out keeps how long the event lasts. For a new event it's an hour, or the day.
  - **Years 1000 to 8999.** An event (an import's or a feed's too, or one whose DURATION ends past them) and a range of dates asked for are refused outside them, so a day or zone added at either end never runs past Python's dates. A feed's or a server's sync leaves out and logs an event it can't read.
- **Attendees** and the organizer, from a server, are shown as they came. Sending and answering invitations waits for mail ([open questions](README.md#open-questions)).
- **What JIG doesn't use** of an event from a server or a file is kept as it came and sent back unchanged, so syncing never strips another app's data. A record keeps the event's iCalendar: its VEVENT, those of occurrences changed on their own, and the time zones they name. A change sets only the properties JIG shows, with DTSTAMP, LAST-MODIFIED and SEQUENCE.
- **Time zones.** Events show in the user's zone (the system's), and each keeps its own. So a meeting set in Toronto stays at its time there when the user is elsewhere. Clock changes follow the zone's rules, as schedules do ([automation/triggers.md](../../automation/triggers.md#shape)).

**A repeat that can't be worked out is refused**: an INTERVAL below 1, a rule by the second or the minute, or a series of more than 500 parts, in an import, a subscribed feed, a server's calendar or Create Event, which would otherwise freeze the engine listing it. One stored before this lists no occurrences. A COUNT past 20,000 is taken as endless.

**Repeating events** keep their rule: RRULE, with RDATE, EXDATE and occurrences changed on their own (RECURRENCE-ID). Occurrences are worked out for the dates asked and never stored one by one, so *every day, forever* costs nothing. An occurrence's id is its event's id and its start as first planned, `<id>@2026-11-09T09:00` (a date for an all-day event). Changing or deleting one asks which, as Google Calendar does:

- **This event:** a VEVENT of its own with its RECURRENCE-ID, or, when deleted, an EXDATE. The default for an occurrence's id.
- **This and following events:** the rule ends before it (its UNTIL, or what's left of its COUNT), and a new event, with an id of its own, takes the rest, with the occurrences changed on their own from then. From the first occurrence, it's all of them.
- **All events:** the event itself, the default for its own id. A time changed from an occurrence moves the event by as many days as the occurrence moved, at its new time, with its new length.

A rule that doesn't parse is refused. A repeating event moves to another calendar all at once.
