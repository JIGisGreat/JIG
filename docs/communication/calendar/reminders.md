# Reminders and the event trigger

> Status: **Implemented** (v0.2).

This page covers the reminders events give, and the trigger that starts workflows before or at an event.

## Reminders

A reminder fires in the engine whether or not a window is open. It shows:

- a toast in every open window with the event's title and when it starts, and **Open**, which shows the event in an [Event editor](../../editors/event.md#opening-it);
- a desktop notification too, when Preferences turns them on ([window/status-bar.md](../../editors/window/status-bar.md#system-notifications));
- an entry in Info.

A reminder that passed while the engine was down shows once at start-up if its event hasn't ended, looking back a week at most. A calendar has default reminders for its new events (10 minutes before, unless set), as Google's calendars do. It also has **Remind Me Here** (on unless turned off), to turn off for a calendar whose reminders another app already gives. Cancelled events remind of nothing. The [tray](../../editors/window/tray.md) lists each reminder until it's dismissed or its event ends, and its toast shows under it.

**In the engine** (`operations/reminders.py`, `calendar/moments.py`), a loop plans what's due in the next hour, reminders and triggers alike. It works them out from the events around that hour, each only as far as its reminders and the triggers reach. It plans again whenever a calendar, an event or an automation changes, and sleeps until the next one is due. When it last looked is kept in `calendar-state.json`, so what passed while it was down can be told apart. Planning around three years of events and twenty daily ones takes about 50 ms.

## The event trigger

**Calendar event** is a trigger kind automations own ([automation/triggers.md](../../automation/triggers.md#kinds)). It fires at a time from an event's start or end, for events in the calendars chosen (any by default) whose title contains some text (any when empty):

```jsonc
{ "id": "e1f2", "kind": "calendar_event", "calendars": [], "match": "Standup", "at": "start", "offset": -15, "missed": "skip" }
```

- **Offset** is in minutes, before when negative: `-15` is 15 minutes before it starts, and `0` as it starts.
- **Each occurrence fires once.** An event moved after its time fires again at its new time. One deleted or cancelled before its time never fires. Missed times follow `missed`, as schedules' do: skipped and recorded in the automation's runs, or run once at start-up however many were missed, with the latest's event data. A time more than two minutes late while the engine runs counts as missed too.
- **In the editors:** the Automations editor's Add Trigger offers **Calendar Event** (the calendars, Title Has, the minutes and Before or After it starts or ends, If Missed). Its coming runs show in the Calendar editor and the agenda with the automations' others ([editors/automations.md](../../editors/automations.md#layout)).
- **Its runs** name the occurrence they were for (`event` in the automation's runs, a missed or skipped one's too). So Get Event and the [Event editor](../../editors/event.md#layout) show what ran for an event.
- **Event data:** `event` (the occurrence's id, for the event nodes), `title`, `description`, `location`, `start`, `end` and `calendar`, for *From trigger* ([automation/automations.md](../../automation/automations.md#inputs)).
