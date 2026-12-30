# Event editor

> Status: **Implemented** (v0.2, `src/lib/editors/calendar/EventEditor.svelte`, editor type `event`).

The Event editor shows one event, with what the [Calendar editor](calendar.md)'s sidebar can't show. The model, sync and nodes are in [communication/calendar/](../communication/calendar/README.md). Blender has no calendar, so this follows **Google Calendar**'s event page, as the Calendar editor follows Google Calendar ([window/editor-types.md](window/editor-types.md)).

## The idea

The Calendar editor is the days; this is one event's page, as the [Task editor](task.md) is one task's. The sidebar holds an event's fields well. It doesn't hold its description as a document, who's coming and what they answered, a series' coming occurrences, what JIG ran for it, or a long history, so they're here. The fields stay in the Calendar sidebar for quick edits. The same fields are this editor's N panel, so they're never drawn twice in one area.

## Which event it shows

It shows the **active event**, as the Task editor shows the active task. The active event is the event chosen last in any Calendar editor, or shown from elsewhere. It's the window's, saved with the layout (`active_event`). An occurrence of a repeating event is shown as that occurrence, with **The series** in its path to show the event it's part of.

**Keep This Event Here** (the pin in the header, and View) keeps it, whatever is chosen elsewhere. Following an occurrence or the series in a pinned area changes the one it keeps.

## Opening it

- **Double-click an event** in a Calendar editor, or use **Open in Event Editor** on its card or in the Event menu, or **More Options** on a new event's card, which makes it first. The event becomes active, so the workspace's Event editors that aren't pinned show it. With none to show it, it opens in the **pop-up window**, as a task does ([task.md](task.md#opening-it)), since the user was browsing their days.
- The card's **Show in Sidebar** shows it in the Calendar's sidebar instead. Everything that opens a thing in its own editor is named for that editor, as Open in Task Editor and Open in Contact Editor are.
- A reminder's **Open** shows it here, the same way.
- Selecting an event in a Calendar editor makes it active too, which every unpinned Event editor follows.
- From the editor itself: the header's browser ([window/area-header.md](window/area-header.md#browsers): New Event, then the next two weeks' events under their days), New, an occurrence, or the series.

## Layout

- **Header:** **Event** (New Event, Duplicate, Edit Description, Delete) and **View** (Sidebar, Keep This Event Here, Show in Calendar, Refresh, Area). In the middle is the [data-block selector](window/area-header.md#the-data-block-selector), whose name renames the event, with the pin beside it. On the right is the sidebar. New Event is the next hour of today, an hour long, in this event's calendar when it can take one. Show in Calendar shows it in a Calendar editor on its day, selected.
- **Body,** a page-wide column like the Task editor's. Each section folds, and which are folded is the area's:
  - **The path:** its calendar's colour, its account's name and the calendar's, and for an occurrence The series.
  - **The title,** struck through when cancelled. Then what it is at a glance: when, the repeat rule in words as the sidebar's Repeat names it ("Weekly on Tuesday", or the rule itself), location, busy or free, status, **Not Synced** while a change waits, a lock when it can't be changed here, and its web address. Clicking the title, when, the repeat, the location, busy or free, the status or the calendar in the path, or Enter on it, focuses its field in the sidebar ([select to edit](window/toolbar-and-sidebar.md#select-to-edit)). The web address is a link.
  - **Description,** shown formatted: Markdown, or the HTML Outlook and Google send. HTML is shown as the engine's sandboxed page in a frame, as the Mail editor shows a message ([mail.md](mail.md)): nothing in it runs, its links open in a new tab, and **Load Pictures** loads those from the web. **Edit** (or a double-click, or Event › Edit Description) turns it into a text field, HTML as it came. Clicking away or Ctrl+Enter saves it as one undo step, and Esc puts it back.
  - **Attendees,** as received: the organizer, then each attendee with their answer (accepted, tentative, declined, delegated, not yet). One whose address is a contact's is named as the contact is, and **Open the contact** beside it shows it in a [Contact editor](contact.md#opening-it).
  - **Occurrences,** for a repeating event: the next eight from today, within the year. Cancelled and moved ones are marked, and so is the one shown. Each shows that occurrence here.
  - **Links and runs:** its links (tasks, chats, workflows, files), each opening in a suitable editor. Then the runs its automations' Calendar event triggers started ([communication/calendar/reminders.md](../communication/calendar/reminders.md#the-event-trigger)), with how they ended, the day of the occurrence each was for when the series is shown, and what each node did. The automation's name opens it.
  - **History:** every change it keeps, who made it and when.
- **Sidebar (N):** the Calendar editor's event fields without the description, attendees and history, which the body shows.

## Changes

Every change is one of the calendar operations, so it has a node. Each is an undo step in the window's history, as the Calendar editor's are. A repeating event's change asks which (This event, This and following events, All events), as there; its rule and calendar change all of them. A subscribed calendar's event, or one the server lets only be read, is shown and not changed. What the editor shows is read through operations too: Get Event, with the runs, and List Events with Event for the occurrences.

## Departures from Google Calendar

| Behaviour | Google Calendar | JIG | Why |
|---|---|---|---|
| An HTML description | Edited formatted | Edited as its HTML | Outlook's and Google's markup isn't JIG's to rewrite; a formatted editor can come later |
| What ran for it | Nothing | Its automations' runs | Everything the user's automations did is shown where it was for |
