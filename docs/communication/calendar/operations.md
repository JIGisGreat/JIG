# Operations and nodes

> Status: **Implemented** (v0.2).

This page covers the engine's calendar operations, their endpoints and their nodes.

The logic is the engine's (`engine/jig/calendar/`, `operations/calendars.py`, `calendar_files.py`, `events.py` and `agenda.py`). Over it are `/api/calendars`, `/api/calendar-events` (`/api/events` is the engine's event socket) and `/api/agenda`, and the nodes in Communication › Calendar ([architecture/operations/README.md](../../architecture/operations/README.md)). An agent's changes are side effects, asked about as tools' are ([ai/tools/approving.md](../../ai/tools/approving.md)). A calendar is named by its id or name.

- **Calendars:**
  - **List Calendars**.
  - **Create Calendar**: local; subscribed, fetched first; or an account's that was left out, brought back.
  - **Update Calendar**: name, colour, icon, reminders, Remind Me Here, a subscribed one's address, and refresh.
  - **Delete Calendar**: its events go with it. An account's is only left out of JIG, after its changes are sent, or with Discard Unsent without them.
    - A local one's events are kept: Create Calendar with its id brings them all back, with their links and history, outside an import's limits. They're kept in memory and, written as the deletion answers, in the cache's `deleted/`, so they come back after the engine has restarted too; the copy is removed once they're back, and after a week. If it's gone when JIG's undo asks for them (`kept`, how many the deletion said went), the undo fails saying so, and no empty calendar is made. A deletion of 50,000 events takes seconds, and so does bringing them back.
  - **Sync Calendar**: a subscribed one fetched now, or an account's synced. It gives how many events were added, changed and removed, and for an account's, how many changes were sent and how many conflicts kept the server's copy.
- **List Events** takes:
  - calendars; Start (empty for today) and End (a last day included, or empty for 30 days on);
  - text in the title, location or description;
  - Attendee: events with one of its addresses as organizer or attendee (a changed occurrence by its own), as a contact's Activity asks;
  - Event: only that event, a repeating one's occurrences in the range;
  - Occurrences: all of a repeating event's in the range, or only its first or last.

  Repeating events' occurrences are worked out. Text or Attendee with no dates finds events whenever they are, each once, the latest 200.
- **Get Event** (with `runs`, those its automations' Calendar event triggers started), **Create Event**, **Update Event** (or `calendar`, to move it) and **Delete Event**, with **Which** (this, following or all) for an occurrence. For undo, Delete returns the event with its iCalendar, which Create Event takes back with its id. Update returns `previous`, the event's id, calendar and iCalendar before, which Update Event takes back as `ics` (a split's later part deleted too).
- **Agenda:** everything dated from Start to End (Start's day when End is empty): events, tasks due, automations' upcoming runs and contacts' birthdays ([contacts.md](../contacts.md#contacts)), as the Calendar editor shows them, each with its `kind`. So an agent asked what's on today gets the user's day in one call.
- **Import Calendar** and **Export Calendar**.
- Changes are announced as `calendars` and `calendar_events` changes, so every window's calendars follow them. Delete Everything removes calendars and events.
