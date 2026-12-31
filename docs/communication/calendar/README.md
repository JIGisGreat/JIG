# Calendars and events

> Status: **Implemented** (v0.2): local and subscribed calendars; events in iCalendar's model as database records; repeating events and changing one, some or all of their occurrences; time zones; the agenda; `.ics` import and export; the calendar nodes; backups carrying calendars with their events ([library/sharing/importing.md](../../library/sharing/importing.md#what-only-a-backup-carries)); the [Calendar editor](../../editors/calendar.md); reminders and the event trigger; an account's calendars synced both ways over CalDAV; and task lists synced with an account's calendars of tasks.

Events follow iCalendar's model (RFC 5545), so what JIG keeps is what other apps send and take. The editor that shows them, with tasks' due dates and automations' upcoming runs, is [editors/calendar.md](../../editors/calendar.md).

## Its pages

- [Calendars](calendars.md): a calendar's kinds, and why calendars are files and events are records.
- [Events](events.md): what an event has, its times and time zones, what's kept from other apps, and repeating events.
- [Reminders and the event trigger](reminders.md): what a reminder shows and when, and starting workflows from events.
- [Syncing](syncing.md): subscribed calendars, CalDAV, conflicts, iCalendar files and the limits.
- [Tasks over CalDAV](tasks-over-caldav.md): task lists synced with an account's calendars of tasks, as VTODO.
- [Operations and nodes](operations.md): the calendar, event and agenda operations, their endpoints and nodes.

Where calendars depart from Google Calendar, and the questions still open, are below.

## Departures from Google Calendar

Blender has no calendar, so this follows Google Calendar ([editors/calendar.md](../../editors/calendar.md)).

| Behaviour | Google Calendar | JIG | Why |
|---|---|---|---|
| Where events are kept | Google's servers | In JIG, an account's server over CalDAV, or a subscribed address | Local first; the user chooses the server |
| Tasks | Google Tasks, a service of its own | JIG's task lists, synced as VTODO | One kind of task in JIG |
| Events doing work | None | The event trigger starts a workflow before or at an event | Triggers are how JIG starts runs |
| Conflicts | One server, so none | The server's copy kept, JIG's change in the history | As Thunderbird; the server is what other apps see |

## Open questions

- **Invitations** (iTIP and iMIP): sending them and answering them, now that JIG has mail ([mail/README.md](../mail/README.md)).
- **JMAP Calendars** once it's an RFC. Microsoft's calendars and To Do lists sync through Microsoft Graph already ([accounts.md](../accounts.md#microsoft-graph)).
- **Free and busy**, and finding a time that suits several calendars.
