# Triggers

> Status: **Implemented** for the user, automations (schedules, start-up, calendar events, new mail, files changed and forms sent on a site), tasks' Run buttons, chats, the Run Workflow node, dashboards' forms and widgets (on load, timers, control events), and sequences' markers as playback passes them. Other event triggers are **Planned**.

This page is what starts a run. It's one mechanism, shared by automations, widgets, tasks and chats, so each of them is a way of starting workflows rather than an engine of its own. The part the user sets up, automations, is in [automations.md](automations.md).

## The idea

A **trigger** runs a workflow asset with a set of input values when something happens. The workflow doesn't know or care what started it. Its Group Input sockets are its parameters, whoever calls it ([PHILOSOPHY.md](../PHILOSOPHY.md#graph-principles), principle 4). The same workflow can be run by hand, every morning, from a dashboard button, and by an agent, with different inputs each time.

Triggers always belong to something:

| Owner | Its triggers | Where they fire |
|---|---|---|
| **An automation** ([automations.md](automations.md)) | Schedules, JIG starting, and later engine events | In the engine, whether or not a browser is open |
| **A widget** ([editors/layout-editor/README.md](../editors/layout-editor/README.md)) | On load, timers, control events | While the widget is on screen; the run still happens in the engine |
| **A chat** ([ai/agents/chats.md](../ai/agents/chats.md)) | A message being sent | In the engine |
| **The user** | Run in the node editor, Run Now anywhere, an API call | In the engine |
| **A task** ([tasks.md](tasks.md#doing-a-task)) | Its Run button, or the Run Task node | In the engine |
| **A run** | A Run Workflow node | In the engine |
| **A sequence's marker** ([editors/timeline.md](../editors/timeline.md#markers-that-run-workflows)) | Playback passing it | While it plays; the run still happens in the engine |

A trigger that should fire on its own, with nobody looking, is an automation's. A trigger that belongs to something on screen stays with that thing. So a dashboard's timers stop when it's closed, and don't fill the Automations editor.

## Kinds

| Kind | Fires | Owners | Status |
|---|---|---|---|
| **Manual** | The user presses Run or Run Now, or an API call | The user | Implemented |
| **Schedule** | At times: once, every interval, on days and times, or a cron expression, in a time zone | Automations | Implemented |
| **Startup** | When the engine starts | Automations | Implemented |
| **On load** | When a dashboard or widget is shown | Workflow forms, widgets' data sources | Implemented |
| **Timer** | Every interval while a dashboard or widget is shown | Workflow forms, widgets' data sources | Implemented |
| **Control event** | A control is used (a button pressed, a value changed) | Widgets' controls | Implemented |
| **Chat message** | A message is sent | Chats | Implemented |
| **Calendar event** | At a time from an event's start or end ([communication/calendar/reminders.md](../communication/calendar/reminders.md#the-event-trigger)) | Automations | Implemented (v0.2) |
| **Mail received** | A new message in a folder, from senders or domains and with a subject chosen ([communication/mail/changing-and-sending.md](../communication/mail/changing-and-sending.md#the-new-mail-trigger)) | Automations | Implemented (v0.2) |
| **File changed** | A file created, changed or deleted in a folder, matching a pattern ([architecture/file-watching.md](../architecture/file-watching.md#the-trigger)) | Automations | Implemented (v0.2) |
| **Marker** | Playback passes a marker that names a workflow, in a Timeline or Video Sequencer; run only when this JIG set it ([editors/timeline.md](../editors/timeline.md#markers-that-run-workflows)) | Sequences' markers | Implemented |
| **Form submitted** | A visitor sends a Form on a site's published page, on the sites chosen, its name holding text chosen ([library/sites/forms.md](../library/sites/forms.md#forms)) | Automations | Implemented (v0.4a) |
| **Later** | A task is assigned or changed, a workflow run finishes, a webhook is called | Automations | Planned |

## Shape

A trigger is a small object inside its owner's document. It has an `id`, so the engine can keep its state (when it's next due) across edits:

```jsonc
{ "id": "a1b2", "kind": "schedule", "repeat": "days", "days": [0, 1, 2, 3, 4], "times": ["08:00"], "timezone": "", "missed": "skip" }
{ "id": "c3d4", "kind": "schedule", "repeat": "cron", "cron": "0 8 * * 1-5", "timezone": "Europe/London", "missed": "run_once" }
{ "id": "e5f6", "kind": "schedule", "repeat": "interval", "every": 15, "unit": "minutes", "start": "2026-10-05T08:00" }
{ "id": "a7b8", "kind": "schedule", "repeat": "once", "at": "2026-10-06T08:00" }
{ "id": "c9d0", "kind": "startup" }
{ "id": "e1f2", "kind": "calendar_event", "calendars": [], "match": "Standup", "at": "start", "offset": -15, "missed": "skip" }
{ "id": "f3a4", "kind": "mail_received", "accounts": [], "folder": "inbox", "from": ["@example.com"], "subject": "Invoice", "subject_is": false, "missed": "skip" }
{ "id": "a5b6", "kind": "file_changed", "folder": "~/Inbox", "pattern": "*.pdf", "depth": 0, "changes": ["created"], "missed": "skip" }
{ "id": "c7d8", "kind": "form_submitted", "sites": ["4f2c…"], "match": "Contact" }
```

Schedules (`automations/`):

- **once:** at a local date and time.
- **interval:** every n minutes, hours or days from a start. Days keep the start's time of day across clock changes.
- **days:** days of the week (Monday is 0) at one or more times.
- **cron:** five fields, with ranges, steps, lists, names and `@daily`-style aliases. When both day fields are set, a day matching either is enough, as in cron; a day field starting with `*` (`*/2` too) counts as not set, as in Vixie cron. Numbers are ASCII digits, and a `/` needs a step after it.
- Times are wall-clock times in the trigger's **time zone**, an IANA name, or the system's when empty. A time skipped by a clock change runs as far after the change as it was into the skipped hour, at the instant it names on the clock from before the change, as iCalendar reads such a time: where clocks go from 02:00 to 03:00, 02:30 runs at 03:30 and 02:00 at 03:00. A repeated time runs once, at its first occurrence, or at its second if the trigger is worked out between the two.
- **Missed** says what happens to a time that passed while the engine was down: `skip` it, or `run_once` at start-up, however many were missed. A time more than two minutes late while the engine runs (a suspended laptop) counts as missed too.

Other rules:

- **Event data.** A firing trigger carries data its owner's input bindings can use (*From trigger* in [automations.md](automations.md#inputs)):
  - a schedule: its `time` (when it fired) and `scheduled` (when it was due), as ISO dates and times;
  - start-up: its `time`, the same way;
  - a calendar event: its event's id, title, description, location, start, end and calendar;
  - new mail: its message's id, sender and their name, recipients, subject, date, account, folder and text ([communication/mail/changing-and-sending.md](../communication/mail/changing-and-sending.md#the-new-mail-trigger));
  - a changed file: its path, folder, name, change and time ([architecture/file-watching.md](../architecture/file-watching.md#the-trigger));
  - a form sent: its record, fields, form, page, site and time ([library/sites/forms.md](../library/sites/forms.md#forms));
  - a marker: its name, frame, time, sequence and id;
  - later ones: the task that was assigned.
- **Results** are handled as for any run: shown in Info and returned, then discarded. A widget shows them. An automation keeps nothing unless its workflow saves something through side-effect nodes ([graph/execution/running.md](../graph/execution/running.md#group-output-semantics)).
- **Failures** from runs nobody is watching are reported as toasts and in Info, as the automation's notify setting says, and the Automations editor shows each automation's last outcome.
- **The workflow** is named by link key, so it follows the saved version and survives renames. A missing workflow makes the trigger fail with a clear message, as a missing linked group does.

## Sources

**Every run records its source**: what started it. It's shown in the queue pop-over, on the run's outcome in Info, and in the run's activity record ([architecture/logging.md](../architecture/logging.md#activity-records)):

```jsonc
{ "kind": "user" }
{ "kind": "automation", "id": "…", "name": "Morning summary", "trigger": { "id": "a1b2", "kind": "schedule" } }   // "manual" for Run Now
{ "kind": "run", "run": "r_118", "workflow": { "id": "…", "name": "Caller" }, "node": "n_4", "label": "Run Workflow" }
{ "kind": "task", "id": "…", "title": "Summarize the inbox", "list": "inbox" }
{ "kind": "chat", "id": "…", "title": "Plan my week", "agent": { "key": "agent:assistant", "name": "Assistant" } }
{ "kind": "chat", "id": "…", "title": "Plan my week", "message": "…", "widget": "w1", "name": "Order", "data": "Sizes" }   // a data source of a widget in a message
{ "kind": "dashboard", "id": "…", "name": "Wall", "placement": "p1", "title": "Weather", "data": "Forecast" }   // a form, or a widget's data source ("data")
{ "kind": "layout", "id": "…", "name": "Weather", "source": "s1", "data": "Forecast" }   // the Layout Editor's canvas
{ "kind": "sequence", "path": "…/cut.otio", "name": "cut", "marker": "marker-2", "title": "Drop" }   // a marker playback passed
```

A run that runs an agent (a chat's turn, an automation or task sending one a message, Send to Agent) names it in its source's `agent`. `widget` sources come later.

The source also sets the run's **class** in the queue. The user's runs, Run Now and a task's Run are interactive. An automation's triggers are background. A run started by another run takes that run's class ([graph/execution/run-queue.md](../graph/execution/run-queue.md#run-priority)). The operations a run's nodes perform carry its source in their cause, so a change can be traced back to the automation that set it off.

## Nodes

| Node | Does |
|---|---|
| Run Workflow | Start a workflow asset as a separate run, with Group Input values by name or id, through the queue. With **Wait** (on by default), the calling run lends its turn while the new one runs ([graph/execution/run-queue.md](../graph/execution/run-queue.md#run-priority)) and outputs its results by output name, failing if that run fails; without it, outputs the new run's id at once. A workflow can't start a run of itself, directly or through other runs. A group instance is the way to run a workflow inside the same run. |

Automations have their own nodes ([automations.md](automations.md#nodes)).

## Departures

| Behaviour | n8n | JIG | Why |
|---|---|---|---|
| Where a trigger lives | A trigger node inside the workflow | Outside it, in the automation, widget or chat that runs the workflow | A workflow is a function with an interface. Keeping triggers out lets one workflow be run many ways with different inputs, and keeps it usable as a group and a tool. Blender has nothing equivalent. |

## Open questions

- None for the mechanism itself. How background runs share the queue is [run priority](../graph/execution/run-queue.md#run-priority); how they show in Info is [logging](../architecture/logging.md#in-info).
