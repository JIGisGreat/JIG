# Calendar editor

> Status: **Implemented** (v0.2), with an account's calendars over CalDAV and contacts' Birthdays.

The Calendar editor shows everything dated in one place (review Q30): calendars' events, tasks' due dates, automations' upcoming runs and contacts' birthdays. Blender has no calendar, so this follows **Google Calendar** ([window/editor-types.md](window/editor-types.md)). The model, sync and nodes are in [communication/calendar/](../communication/calendar/README.md). One event's page is the [Event editor](event.md).

## Layout

- **Header:**
  - the **Event** menu (New Event, Open in its editor, Duplicate, Delete) and **View** (Day, Week, Month, Schedule, Days, Show Weekends, Calendars, Sidebar, Sync Now, New Calendar, Area), then New;
  - in the middle, **Today**, the previous and next arrows, the range's name ("November 2026", "9–15 November 2026"), and a button that opens a month to pick a day, whose title zooms out to months and years ([window/forms.md](window/forms.md#dates)); then the [search](window/area-header.md#search-and-filter);
  - on the right, the view, as icons, and the Calendars and Sidebar toggles.
- **Calendars (T, left):**
  - A small month, as Google's. Its days go to that day, and its shading shows the days in view.
  - The calendars, under **My Calendars**, each account's name and **Subscribed**. Each has its colour and a box to show or hide it in this area. A warning shows when it couldn't be fetched or synced, and a lock on an account's calendar the server lets only be read.
  - **Other**: each task list's tasks, the automations' runs and **Birthdays**, hidden the same way. Birthdays are contacts' birthdays as all-day items with a cake, their card saying the age they turn ([communication/contacts.md](../communication/contacts.md#contacts)).
  - In a project, All Projects shows calendars outside it too.
  - The sections and rows are one Tab stop ([window/forms.md](window/forms.md#keyboard)): the arrows go between them, Enter or Space folds a section or shows and hides a row's (as a click anywhere on a row does), and the context-menu key (or Shift+F10) opens a calendar's menu.
  - Double-click a calendar to rename it. So that the first click of the two doesn't hide it, a click on a calendar's row (not its box) takes a quarter of a second to show or hide it. Right-click it for New Calendar, Rename, Icon…, Sync Now, Add to and Remove from (a project or collection) and Delete (for an account's, **Remove from JIG**, kept on the server).
- **Syncing:** opening the editor quietly syncs the accounts' calendars it shows. View › Sync Now syncs them and fetches the subscribed ones.
- **Body:**
  - **Day, Week and Days** (two to seven days, Days Shown in the view options, as Google's custom view): the days' names, whose dates open that day; an all-day row, with all-day events, tasks due on a day at no time, and anything a day long or more; then the hours, with a line at now, opened scrolled to the morning. Events at the same time sit side by side. In each cluster of overlapping events, each takes the first column free when it starts, as Google lays them out.
  - **Month:** the weeks, each day with what fits, laid in lanes across its week (longer first, events before tasks before runs) and *3 more*, which opens that day.
  - **Schedule:** the days with something on them, from the day shown, four weeks at a time and four more as it's scrolled to its end (the design system's `VirtualList`).
  - **Search** lists the events whose title, location or description has the text, in the calendars shown, whenever they are, drawn as Schedule is.
  - **What shows:**
    - events in their calendar's colour, cancelled ones struck through, repeating ones marked outside the hours;
    - tasks with their check box, which completes them or opens them again, and their list's icon;
    - automations' runs, faded, with their icon, read only. Calendar event triggers' runs are among them, at their time from the events they take. JIG's own housekeeping, the shipped automations that clear temporary chats and old branches each night, is left out ([library/sharing/defaults.md](../library/sharing/defaults.md)). They're known by their ids, so they stay off the Calendar even when rescheduled or changed.

**View options:** the view (Week by default), Days Shown and Show Weekends, which leaves Saturday and Sunday out of Week, Days and Month ([window/toolbar-and-sidebar.md](window/toolbar-and-sidebar.md#view-options)).

Showing a range asks the engine for that range only (the agenda, [communication/calendar/operations.md](../communication/calendar/operations.md)), and its repeating events' occurrences are worked out there. So a calendar of years shows as fast as one of a week: a month of three years of daily events, and an event every day, shows in under a tenth of a second (`e2e/calendar.spec.ts`).

## Making and changing

- **Drag across the hours** (or across days, in the all-day row or Month) to make an event there, in quarter hours. A card asks its title and calendar, with **More Options**, which makes it and opens it in an Event editor. Double-click an empty time to make one an hour long, or a day for one all day. **C** opens the card for the next hour of the day shown.
- **Click** an event, a task or a run to select it and see its card: title, when, where, its calendar or list, its description, Delete, and Open in its editor (Open in Event Editor, Open in Task Editor, and so on). An event's card has **Show in Sidebar** too. Changing the view or the date closes the card, a new event's draft included: what was typed there isn't kept.
- **Double-click** to open it: an event in an [Event editor](event.md), a task in a [Task editor](task.md), a run's automation in an Automations editor, a birthday's contact in a [Contact editor](contact.md). A selected event is the window's active event, which Event editors show.
- **Drag an event** to move it, and its bottom edge to change its end. In Month and the all-day row, drag it to another day. A repeating event's occurrence asks which: This event, This and following events, All events. Its repeat rule and its calendar change all of them. A subscribed calendar's events don't move.
- **A task** dragged to another day or time changes its due date.
- **Several** are selected as every list's are ([window/area-header.md](window/area-header.md#selecting-many)): Ctrl+click and Shift+click, A and Alt+A. Dragging one of them moves them all, and Delete deletes them, one undo step either way.
- **Undo:** changes are undo steps in the window's history, as tasks' are ([window/saving-and-undo.md](window/saving-and-undo.md#undo)).
  - An event's change is undone by putting its iCalendar back (Update Event's `previous`), with a split's later part deleted.
  - A delete is undone by making the event again from the iCalendar Delete returned.
  - A local calendar deleted comes back with its events, their links and history too, after the engine has restarted as well ([communication/calendar/operations.md](../communication/calendar/operations.md)); a failure is said. A subscribed one is fetched again, and an account's is synced again.
  - A big calendar's deletion takes seconds: its row in the toolbar is dimmed with a spinner until it's gone, and an undo or redo taking a while says so in the status bar.
  - An account's calendar goes once its changes are sent. When its server can't take them, the editor asks before they're lost.

## Reminders

An event's reminders come as a toast in every open window, whatever it shows. **Open** shows the event in an [Event editor](event.md#opening-it), the workspace's or the pop-up ([communication/calendar/reminders.md](../communication/calendar/reminders.md#reminders)). The Event editor's Show in Calendar shows it here: on its day, selected, with its sidebar open and its calendar shown.

## Keys

Google Calendar's keys, where every editor's keys don't come first:

- **1** or **D** Day, **2** or **W** Week, **3** or **M** Month, **4** Schedule.
- **Home** goes to today.
- **J** and **K**, or Page Down and Page Up: the next and previous range.
- **C** a new event; **/** the search.
- **X** or **Delete** deletes what's selected; **Esc** closes the card.
- **T** and **N** are the regions, and **A** selects all, as everywhere.

## Sidebar

The sidebar (N, right) shows the selected event's fields, each saved as it's changed:

- title, calendar and All Day;
- start and end: a calendar and the [time picker](window/forms.md#times). A new start keeps how long it lasts;
- time zone;
- **Repeat**: Google's choices from its start. Doesn't Repeat, Daily, Weekly on the day, Monthly (on the same weekday, or the last one, or on the date), Yearly, Every Weekday, and Custom…, an RRULE typed;
- reminders (minutes before), location, description, Show As (busy or free), status and web address;
- links, attendees as received, and its history.

A subscribed calendar's event is shown, not changed, as is an event of an account's calendar the server lets only be read. One changed here and not yet sent says **Not Synced**. A task selected shows the [Tasks editor's sidebar](tasks.md#sidebar). An automation's run shows its automation, with Open.

## Nodes

Every action here is one of the calendar operations, so it has a node ([communication/calendar/operations.md](../communication/calendar/operations.md)): making, changing and deleting events and calendars, Sync Calendar, and Agenda for what the editor shows.

## Departures from Blender

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| Home | View All | Goes to today | The nearest meaning in a calendar: back to where things are |

## Departures from Google Calendar

| Behaviour | Google Calendar | JIG | Why |
|---|---|---|---|
| Today | T | Home | T is the toolbar, as in every editor |
| Schedule | A or 6 | 4 | A selects all, as in every editor; there's no year view for 5 |
| Calendars' list | On the left, always | The toolbar (T), hidden as any | The window's editor plan |
| An event's details | A pop-up or a page of its own | The card, the sidebar (N) for quick edits, and the [Event editor](event.md) for its page | As the Tasks editor's and the Task editor's |
| What shows | Events and Google Tasks | Events, task lists' tasks and automations' runs | Everything dated in one place (review Q30) |
| A calendar's colour | Chosen from its menu | The next of eight as it's made; Update Calendar or its node changes it | Left for later, with the colour picker's place in the list |
| Year view | Yes | None | Rarely used; it can come later |

## Open questions

- **Time blocking:** dragging a task from a Tasks editor onto the hours to give it a time.
- **A year view**, if it's missed.
- **A calendar's colour** chosen in the editor, from its right-click.
