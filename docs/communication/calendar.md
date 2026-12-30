# Calendars and events

> Status: **Implemented** (v0.2): local and subscribed calendars; events in iCalendar's model as database records; repeating events and changing one, some or all of their occurrences; time zones; the agenda; `.ics` import and export; the calendar nodes; backups carrying calendars with their events ([library/sharing/importing.md](../library/sharing/importing.md#what-only-a-backup-carries)); the [Calendar editor](../editors/calendar.md); reminders and the event trigger; an account's calendars synced both ways over CalDAV; and task lists synced with an account's calendars of tasks.

Events follow iCalendar's model (RFC 5545), so what JIG keeps is what other apps send and take. The editor that shows them, with tasks' due dates and automations' upcoming runs, is [editors/calendar.md](../editors/calendar.md).

## Calendars

A calendar is a name, a colour, an icon, and where its events come from:

| Kind | Its events | Changed in JIG |
|---|---|---|
| **Local** | Kept only in JIG | Yes |
| **Subscribed** | An iCalendar address (`webcal:` or `https:`), fetched every hour unless set (`refresh`, five minutes at least) | No |
| **An account's** | One of an [account](accounts.md)'s calendars, synced both ways over [CalDAV](#syncing) every five minutes unless set (`refresh`) | Yes, where the server allows |

**Calendars are files and events are records.**

- **A calendar** is written by hand, so it's a file, `data/calendars/<id>.json`, key `calendar:<id>`. It holds its colour (the next of eight unless given), its new events' reminders (10 minutes before, unless set) and Remind Me Here. A subscribed calendar's file also holds its address and last fetch (its ETag, when, and what went wrong). An account's holds its account, its address on the server, whether the server lets it change, its sync token, and deletions still to send.
- **Events** pile up, a synced calendar bringing years of them, and are found by date. So they're records in `system`'s `event` table, indexed by calendar and time ([architecture/database/records.md](../architecture/database/records.md#two-databases)).

A calendar can be in projects, as anything with a key can, and joins the window's project when it's made ([library/projects.md](../library/projects.md)).

An event created without a calendar goes in the first local one. When there's none, one is made, named *Calendar*, as Google's own calendar is always there.

## Events

- **What one has:** a title, a description, a location, a start and an end, a repeat rule (an RRULE), reminders (minutes before it starts), busy or free, confirmed, tentative or cancelled, a web address, and links as a task's are (workflows, chats, files). It keeps who made it and its history, as a task does ([automation/tasks.md](../automation/tasks.md#model)): *Created*, *Changed the title and the time*, *Split at 2026-11-10*. Its id is iCalendar's UID, the same as on the server. When a UID is already an event's in another calendar (a file imported into two), the new event gets an id of its own and keeps its UID.
- **Its times.** A timed event's start and end are wall-clock times in its IANA zone (`2026-11-09T09:00`, `zone: "Europe/London"`), the system's zone unless given.
  - A time given with an offset (`…Z`, `…-05:00`) is moved into the zone.
  - Changing the zone alone keeps the wall-clock times, as Google does.
  - `start_at` and `end_at` say when it is in the user's zone, with the offset.
  - An all-day event's start and end are dates. **End its last day**, as Google shows it (iCalendar's DTEND is the day after). It's free and has no reminders unless given.
  - An end left out keeps how long the event lasts. For a new event it's an hour, or the day.
  - **Years 1000 to 8999.** An event (an import's or a feed's too, or one whose DURATION ends past them) and a range of dates asked for are refused outside them, so a day or zone added at either end never runs past Python's dates. A feed's or a server's sync leaves out and logs an event it can't read.
- **Attendees** and the organizer, from a server, are shown as they came. Sending and answering invitations waits for mail ([open questions](#open-questions)).
- **What JIG doesn't use** of an event from a server or a file is kept as it came and sent back unchanged, so syncing never strips another app's data. A record keeps the event's iCalendar: its VEVENT, those of occurrences changed on their own, and the time zones they name. A change sets only the properties JIG shows, with DTSTAMP, LAST-MODIFIED and SEQUENCE.
- **Time zones.** Events show in the user's zone (the system's), and each keeps its own. So a meeting set in Toronto stays at its time there when the user is elsewhere. Clock changes follow the zone's rules, as schedules do ([automation/triggers.md](../automation/triggers.md#shape)).

**A repeat that can't be worked out is refused**: an INTERVAL below 1, a rule by the second or the minute, or a series of more than 500 parts, in an import, a subscribed feed, a server's calendar or Create Event, which would otherwise freeze the engine listing it. One stored before this lists no occurrences. A COUNT past 20,000 is taken as endless.

**Repeating events** keep their rule: RRULE, with RDATE, EXDATE and occurrences changed on their own (RECURRENCE-ID). Occurrences are worked out for the dates asked and never stored one by one, so *every day, forever* costs nothing. An occurrence's id is its event's id and its start as first planned, `<id>@2026-11-09T09:00` (a date for an all-day event). Changing or deleting one asks which, as Google Calendar does:

- **This event:** a VEVENT of its own with its RECURRENCE-ID, or, when deleted, an EXDATE. The default for an occurrence's id.
- **This and following events:** the rule ends before it (its UNTIL, or what's left of its COUNT), and a new event, with an id of its own, takes the rest, with the occurrences changed on their own from then. From the first occurrence, it's all of them.
- **All events:** the event itself, the default for its own id. A time changed from an occurrence moves the event by as many days as the occurrence moved, at its new time, with its new length.

A rule that doesn't parse is refused. A repeating event moves to another calendar all at once.

## Reminders

A reminder fires in the engine whether or not a window is open. It shows:

- a toast in every open window with the event's title and when it starts, and **Open**, which shows the event in an [Event editor](../editors/event.md#opening-it);
- a desktop notification too, when Preferences turns them on ([window/status-bar.md](../editors/window/status-bar.md#system-notifications));
- an entry in Info.

A reminder that passed while the engine was down shows once at start-up if its event hasn't ended, looking back a week at most. A calendar has default reminders for its new events (10 minutes before, unless set), as Google's calendars do. It also has **Remind Me Here** (on unless turned off), to turn off for a calendar whose reminders another app already gives. Cancelled events remind of nothing. The [tray](../editors/window/tray.md) lists each reminder until it's dismissed or its event ends, and its toast shows under it.

**In the engine** (`operations/reminders.py`, `calendar/moments.py`), a loop plans what's due in the next hour, reminders and triggers alike. It works them out from the events around that hour, each only as far as its reminders and the triggers reach. It plans again whenever a calendar, an event or an automation changes, and sleeps until the next one is due. When it last looked is kept in `calendar-state.json`, so what passed while it was down can be told apart. Planning around three years of events and twenty daily ones takes about 50 ms.

## The event trigger

**Calendar event** is a trigger kind automations own ([automation/triggers.md](../automation/triggers.md#kinds)). It fires at a time from an event's start or end, for events in the calendars chosen (any by default) whose title contains some text (any when empty):

```jsonc
{ "id": "e1f2", "kind": "calendar_event", "calendars": [], "match": "Standup", "at": "start", "offset": -15, "missed": "skip" }
```

- **Offset** is in minutes, before when negative: `-15` is 15 minutes before it starts, and `0` as it starts.
- **Each occurrence fires once.** An event moved after its time fires again at its new time. One deleted or cancelled before its time never fires. Missed times follow `missed`, as schedules' do: skipped and recorded in the automation's runs, or run once at start-up however many were missed, with the latest's event data. A time more than two minutes late while the engine runs counts as missed too.
- **In the editors:** the Automations editor's Add Trigger offers **Calendar Event** (the calendars, Title Has, the minutes and Before or After it starts or ends, If Missed). Its coming runs show in the Calendar editor and the agenda with the automations' others ([editors/automations.md](../editors/automations.md#layout)).
- **Its runs** name the occurrence they were for (`event` in the automation's runs, a missed or skipped one's too). So Get Event and the [Event editor](../editors/event.md#layout) show what ran for an event.
- **Event data:** `event` (the occurrence's id, for the event nodes), `title`, `description`, `location`, `start`, `end` and `calendar`, for *From trigger* ([automation/automations.md](../automation/automations.md#inputs)).

## Syncing

- **Subscribed calendars** are fetched when they're due (checked each minute while the engine runs) and with Sync Calendar. The request sends the last ETag (`If-None-Match`), so an unchanged calendar sends nothing. Its events then become what the address gives, by UID. One that can't be read when it's added isn't added. Later, what went wrong is kept on the calendar and logged, and it's tried again when next due. The request goes through the web nodes' client, so it can't reach JIG's own API ([nodes/web.md](../nodes/web.md)), and its answer is read up to 32 MB. Its events keep to an import's [limits](#limits): too many fails the fetch, and an event too big is left out and said in Info.
- **CalDAV** (RFC 4791): an account used for calendars has its calendars of events found on its server once it connects: at start-up, when it changes or passes Test Account, and each hour. A server's refusal is noted in Info. Each calendar found is added, with the server's colour; one of tasks becomes a task list ([below](#tasks-over-caldav)).
  - Preferences › Connections › Accounts lists them with a switch each. Off removes one from JIG (Delete Calendar does the same): it's kept on the server and not added again. On brings it back.
  - Its changes not yet sent go first. When they can't, removing it is refused (409, `unsent`) unless Discard Unsent is given, so the editor asks before they're lost.
  - A calendar the server lets only be read can't be changed in JIG.
  - Removing the account removes its calendars from JIG.
- **Each is synced** every five minutes (its `refresh`), when a Calendar editor opens showing it, and with Sync Now. JIG's changes go first, then the server's come in: those changed since its sync token (RFC 6578), else, where the server forgot the token or has none, by every event's ETag compared. The changed ones come many to a request (calendar-multiget), a hundred at most. What went wrong is kept on the calendar and logged once, and it's tried again when due.
- **A change in JIG is sent at once,** each with the ETag it was read at (`If-Match`; a new event `If-None-Match: *`), to `<uid>.ics` in the calendar. One that can't be sent stays *Not Synced* (`pending`; `not_synced` in the API) and goes with the next sync.
- **Conflicts.** When the server's copy changed too (a 412, or a change found for an event still to send), the server's copy is kept, as Thunderbird keeps it. JIG's change goes into the event's history (*Not sent (Changed the time): it changed on the server too*) and Info, with a toast, so it isn't lost silently.
- **Deleting** in JIG deletes on the server, as does moving an event to another calendar. An event deleted there is deleted here, its reminders and triggers with it. Undoing a deletion not yet sent keeps it on the server. An event changed on the server says *Changed on the server* in its history, and keeps JIG's links.
- **iCalendar files.** Import Calendar reads an `.ics` file or text into a local calendar or an account's. In an account's, the events it adds or changes are *Not Synced* and sent to its server, as any change made in JIG is. It keeps UIDs, so importing again updates rather than duplicates. An event without a UID gets one made from its text, so it's found again too. Export Calendar writes one file, with each time zone its events use once. It's a side-effect node with the file's path as its output ([graph/execution/running.md](../graph/execution/running.md#group-output-semantics)). `GET /api/calendars/{id}/ics` gives it as a download.
- **In the engine,** iCalendar is read and written with `icalendar`, a calendar's `X-WR-TIMEZONE` is taken in with `x-wr-timezone`, and occurrences are worked out with `recurring-ical-events`. CalDAV is a few WebDAV requests (PROPFIND, REPORT, PUT, DELETE) sent with the accounts' HTTP client (`accounts/caldav.py`), and synced by `operations/caldav.py`'s loop (`caldav_taking.py` the server's changes, `caldav_big.py` those too big); no package more. A Microsoft account's calendars go through Microsoft Graph behind the same loop, their events made into iCalendar as they come in. Its To Do lists become task lists the same way, their tasks made into VTODOs ([accounts.md](accounts.md#microsoft-graph)).

## Limits

What a calendar takes in is bounded, so no file, address or server can fill JIG's memory.

- **An import** is at most 256 MB, as the engine takes in one request, and 50,000 events (a changed occurrence counts as one), twenty years of seven a day, each at most 8 MB (`calendar/limits.py`: `MOST_FILE`, `MOST_EVENTS`, `MOST_EVENT`). Its size and events are checked before it's read; one past any is refused, saying which and by how much, and nothing is taken in. A big file is read without holding up the engine. A subscribed calendar's fetch keeps to them too, but an event too big is left out and said in Info, the rest taken in.
- **A synced event** is at most 8 MB too, with its changed occurrences and zones: room for a file attached inline. A server's answers, a task list's too, are read as they come up to 64 MB (`caldav.MOST_ANSWER`), as an address book's are ([contacts.md](contacts.md#address-books)): a multiget past it is asked again in halves, and a list of the calendar past it fails the sync. An event too big is left out and said in Info, the rest synced, and isn't fetched again until it changes. A change made in JIG over one stays *Not Synced*, and a deletion is made in JIG only. Microsoft Graph's events, read without their attachments, keep to the same 8 MB.

## Tasks over CalDAV

A task list can be linked to a calendar of an account that keeps tasks (iCalendar's VTODO). Its tasks then show in the apps that read them: Nextcloud Tasks, Thunderbird, Tasks.org, 2Do. The list stays a file, changed through the task operations, and syncs as an account's calendar does.

- **Found and linked.** A calendar of tasks alone on the account's server becomes a task list when its calendars are looked for. A calendar of events and tasks both (Nextcloud's are) keeps its events in its calendar, and its tasks' list starts switched off, so a server whose every calendar takes tasks doesn't fill the Tasks editor. Preferences › Connections › Accounts lists them under **Task lists in JIG**, a switch each, as calendars are. Create Task List with an account and the calendar's address does what switching one on does.
- **Synced** every five minutes, as a Tasks editor shows the list, and with Sync Now in its menu (Sync Task List). JIG's changes go first, each with the ETag it was read at, then the server's, by sync token, else every ETag compared. A task changed in JIG is *Not Synced* until it goes. A conflict keeps the server's copy, and JIG's change goes into the task's history and Info, with a toast.
- **In the task's history,** what came from the server says so, under the account's name: *Added on the server*, *Marked done on the server*. A change to what iCalendar has no place for (below) sends nothing.
- **Deleting** a task, or moving it to another list, deletes it on the server. Undoing a deletion not yet sent keeps it there. Deleting the list, or switching it off, only removes it from JIG, and it isn't added again; its changes are sent first, as a calendar's are ([above](#syncing)). Removing the account removes it. A list the server lets only be read takes JIG's own fields, but not changes to its tasks.
- **Packages** carry a synced list as a list of its own, without its link, since the account is this install's.

| JIG | iCalendar |
|---|---|
| Title, notes, due | SUMMARY, DESCRIPTION, DUE (a date, or a date and time) |
| Status | STATUS by [category](../automation/tasks.md#statuses-per-list): planned and open NEEDS-ACTION, active IN-PROCESS, done COMPLETED, cancelled CANCELLED; the status's own id in `X-JIG-STATUS`, so it comes back as it went while it's in the category STATUS says. One another app moved to another category takes its list's first of it, as does one with no `X-JIG-STATUS` |
| Priority | PRIORITY: critical 1, high 3, medium 5, low 9, none 0; read back as 1–2 critical, 3–4 high, 5 medium, 6–9 low |
| Subtasks, tags, completed | RELATED-TO its parent, CATEGORIES, COMPLETED |

What iCalendar has no place for (assignee, workflow and inputs, links, icon, history) stays in JIG. A task is written over the VTODO last read, with only what changed set, so what JIG doesn't use (alarms, repeats, another app's own properties) goes back as it came. A UID that will do as an id is the task's id, so a task made in JIG has its id as its UID; any other UID is kept beside a new id. `task_ical.py` reads and writes them, and `operations/task_sync.py` and `task_taking.py` sync them from the calendars' loop.

## Operations and nodes

The logic is the engine's (`engine/jig/calendar/`, `operations/calendars.py`, `calendar_files.py`, `events.py` and `agenda.py`). Over it are `/api/calendars`, `/api/calendar-events` (`/api/events` is the engine's event socket) and `/api/agenda`, and the nodes in Communication › Calendar ([architecture/operations/README.md](../architecture/operations/README.md)). An agent's changes are side effects, asked about as tools' are ([ai/tools/approving.md](../ai/tools/approving.md)). A calendar is named by its id or name.

- **Calendars:**
  - **List Calendars**.
  - **Create Calendar**: local; subscribed, fetched first; or an account's that was left out, brought back.
  - **Update Calendar**: name, colour, icon, reminders, Remind Me Here, a subscribed one's address, and refresh.
  - **Delete Calendar**: its events go with it. An account's is only left out of JIG, after its changes are sent, or with Discard Unsent without them.
    - A local one's events are kept until the engine stops: Create Calendar with its id brings them all back, with their links and history, outside an import's limits.
  - **Sync Calendar**: a subscribed one fetched now, or an account's synced. It gives how many events were added, changed and removed, and for an account's, how many changes were sent and how many conflicts kept the server's copy.
- **List Events** takes:
  - calendars; Start (empty for today) and End (a last day included, or empty for 30 days on);
  - text in the title, location or description;
  - Attendee: events with one of its addresses as organizer or attendee (a changed occurrence by its own), as a contact's Activity asks;
  - Event: only that event, a repeating one's occurrences in the range;
  - Occurrences: all of a repeating event's in the range, or only its first or last.

  Repeating events' occurrences are worked out. Text or Attendee with no dates finds events whenever they are, each once, the latest 200.
- **Get Event** (with `runs`, those its automations' Calendar event triggers started), **Create Event**, **Update Event** (or `calendar`, to move it) and **Delete Event**, with **Which** (this, following or all) for an occurrence. For undo, Delete returns the event with its iCalendar, which Create Event takes back with its id. Update returns `previous`, the event's id, calendar and iCalendar before, which Update Event takes back as `ics` (a split's later part deleted too).
- **Agenda:** everything dated from Start to End (Start's day when End is empty): events, tasks due, automations' upcoming runs and contacts' birthdays ([contacts.md](contacts.md#contacts)), as the Calendar editor shows them, each with its `kind`. So an agent asked what's on today gets the user's day in one call.
- **Import Calendar** and **Export Calendar**.
- Changes are announced as `calendars` and `calendar_events` changes, so every window's calendars follow them. Delete Everything removes calendars and events.

## Departures from Google Calendar

Blender has no calendar, so this follows Google Calendar ([editors/calendar.md](../editors/calendar.md)).

| Behaviour | Google Calendar | JIG | Why |
|---|---|---|---|
| Where events are kept | Google's servers | In JIG, an account's server over CalDAV, or a subscribed address | Local first; the user chooses the server |
| Tasks | Google Tasks, a service of its own | JIG's task lists, synced as VTODO | One kind of task in JIG |
| Events doing work | None | The event trigger starts a workflow before or at an event | Triggers are how JIG starts runs |
| Conflicts | One server, so none | The server's copy kept, JIG's change in the history | As Thunderbird; the server is what other apps see |

## Open questions

- **Invitations** (iTIP and iMIP): sending them and answering them, now that JIG has mail ([mail/README.md](mail/README.md)).
- **JMAP Calendars** once it's an RFC. Microsoft's calendars and To Do lists sync through Microsoft Graph already ([accounts.md](accounts.md#microsoft-graph)).
- **Free and busy**, and finding a time that suits several calendars.
