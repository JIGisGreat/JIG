# Automations editor

> Status: **Implemented**.

The editor for automations: workflows that run on a schedule, at start-up, at a time from a calendar's events, when mail comes, when files change, or (later) when something else happens. What an automation is is in [automation/automations.md](../automation/automations.md).

## Layout

- **Header:** the **Automation** menu (New Automation, Run Now, Open Workflow, Duplicate, Enable/Disable, Share… ([library/sharing/exporting.md](../library/sharing/exporting.md#automations-in-a-shared-package)), Add to and Remove from a project or collection, Delete) and **View** (Sidebar, Refresh, Area), then New. In the middle is the [search and filter](window/area-header.md#search-and-filter): search by name, description, triggers or workflow, and filter to All, Enabled, Disabled or Failing, with counts. The sidebar's toggle is on the right.
- **Automations (middle):** a table. Each row has the automation's name, the workflow it runs (with a warning when it's missing), its triggers in words ("Weekdays at 08:00 and at start-up"; a schedule lacking days, times or both reads "never (no days)", "never (no times)" or "never (no days or times)"), the next run ("Tomorrow 08:00 · in 23 h"), the last run's outcome and when, and an enabled switch.
  - Click to select. Select several with Ctrl+click and Shift+click, or a box from the empty space below, as in every list ([window/area-header.md](window/area-header.md#selecting-many)).
  - X or Delete deletes. Up and Down move the selection.
  - Right-click for Run Now, Open Workflow, Duplicate, Enable/Disable, Share…, Add to and Remove from ([library/projects.md](../library/projects.md#collections)) and Delete. With several selected, the right-click and the Automation menu offer Enable, Disable, Share…, Add to and Remove from, and Delete for them all, each change as one undo step.
  - A new automation runs on weekdays at 08:00 until it's changed, and is disabled until it's first given a workflow to run, unless it's switched on or off by hand before then ([automation/automations.md](../automation/automations.md#runs)). A duplicate starts disabled, so the two don't both fire.
- **Runs (below the table):** the selected automation's last 20 runs: when, what started it (a schedule, start-up, a calendar event, mail, Run Now), and its duration, or why it failed, was skipped (its last run hadn't finished) or missed (JIG wasn't running). Drag its top edge to change its height; it keeps it.
- **Sidebar (N, right):** the selected automation, every change saved at once ([below](#sidebar)).

## Sidebar

The selected automation, every change saved at once:

- **Name**, **Description** and **Enabled**.
- **Run:** A Workflow or An Agent.
  - A workflow: a picker of the saved workflow assets, with Open to show the workflow in a node editor of this workspace. The user's own come first; JIG's own (those it ships, such as Default Behaviour and Name Chat) are under **JIG**, folded until its heading is clicked, a search is typed or one of them is chosen. A workflow that's gone shows as **Missing**, never by its key. While none of the workflow assets is the user's own (only JIG's), it says to mark one as an asset. A task's Run and a marker's pick their workflow the same way, and so does New Automation on a phone.
  - An agent: the agent, the message it's sent (with `{field}`s from the trigger's event data) and Keep the Reply in a New Chat ([automation/automations.md](../automation/automations.md#shape)).
  - An automation can only run an asset, as everything offered for reuse is ([library/assets.md](../library/assets.md)). The sidebar says so while the user has none of their own.
- **Inputs:** the workflow's Group Input values, drawn with the same widgets as a group instance's inputs. The ⚡ button beside each takes it from the trigger instead (*From trigger*), picking a field of the event data the triggers carry ([automation/automations.md](../automation/automations.md#inputs)).
- **Triggers:** a list, with Add (On Days and Times, Every Interval, Once, Cron Expression, At Start-up, Calendar Event, Mail Received, File Changed, Form Submitted). A schedule is set in one of these ways:
  - once: a date and time;
  - every interval: minutes, hours or days, from a date and time;
  - on days and times: day toggles and a list of times;
  - by a cron expression.

  Each date and time is set with a calendar and the [time picker](window/forms.md#times). The time zone defaults to the system's. It's typed or picked from the zones; Enter takes the zone the text names, in any case, or the only one it's part of, and text that names none is marked as not saved rather than taken as the system's. Switching a schedule to once starts it an hour from now, as Add's Once does, unless it already has a time to come. The next five run times, worked out by the engine, are listed so the user can check them. A disabled automation lists none, since none will happen, and the sidebar says it's disabled.
- **Triggers from events:**
  - A **Calendar Event** trigger is set by its calendars (any when none are chosen), Title Has, a number of minutes Before or After it starts or ends, and If Missed ([communication/calendar/reminders.md](../communication/calendar/reminders.md#the-event-trigger)). Its coming runs show in the Calendar editor rather than here, and its Next Run is empty.
  - A **Mail Received** trigger is set by its accounts (any when none are chosen), Folder (the Inbox when empty), From (addresses or domains), Subject Has or Subject Is, and If Missed (Skip It, or Run for Each); a folder other than the Inbox says it's checked every five minutes ([communication/mail/changing-and-sending.md](../communication/mail/changing-and-sending.md#the-new-mail-trigger)).
  - A **File Changed** trigger is set by its Folder (typed, or chosen in the file dialog), Depth (This Folder Only, And Its Subfolders, Two Levels Down, All Subfolders), Names (patterns such as `*.pdf`, any when empty), When a File Is (Created, Changed, Deleted) and If Missed (Skip Them, or Run for Each) ([architecture/file-watching.md](../architecture/file-watching.md#the-trigger)).
- **A Form Submitted trigger** is set by its Sites (any when none are chosen) and Form, text the Form's name holds. What was sent while JIG was stopped runs it once JIG starts ([library/sites/forms.md](../library/sites/forms.md#forms)).
- **Runs:** what happens when a trigger fires while the last run is still going (Skip, Queue another); when to notify (Failures, Always, Never); and **Runs In**, the project its runs run in. An automation made in a project starts with that project ([library/projects.md](../library/projects.md#runs-carry-their-project)).

Changes are undo steps in the window's history ([window/saving-and-undo.md](window/saving-and-undo.md#undo)): creating, deleting and each change in the sidebar. Typing in an input's widget is saved once it settles, as one step. Running isn't a step.

Editors follow changes made anywhere (another tab, a workflow's automation nodes) and a workflow saved or deleted, which can change what an automation runs.

## On a phone

On a phone ([window/phone.md](window/phone.md)) the table can't fit, so it's a **list** of the automations. Each shows its name, its triggers in words and when it next runs, how its last run went, and its switch. Only the rows in view are drawn, however many there are. Then come those whose files couldn't be read, in red with why, as under the table. The header keeps the search and filter, and New as its icon.

- **An automation tapped opens into its page,** with Back to the list: what it runs, when, its next run, Enabled, **Run Now**, and its recent runs. **Settings** (or the header's sidebar button) slides in the sidebar, the same fields as a desktop's.
- **New Automation is a form of menus,** in the list's place with Back: its name, the workflow it runs (a saved workflow asset), its trigger (any kind Add Trigger offers, or none, for Run Now alone) and that trigger's settings, then Create. It makes the automation as the desktop's New does, through Create Automation. Then it opens the automation's page in the form's place, where its inputs are set in Settings. Back from there goes to the list, not the form: the form is done once Create is pressed, and going back to it would only offer to make another.
- **A workflow's graph stays on a desktop:** Open Workflow asks for one, with Back.

## Nodes

The editor's actions are the automation nodes in [automation/automations.md](../automation/automations.md#nodes): Create, Update, Delete, Enable, List and Run Automation.

## Departures from Blender

Blender has no automations; this follows the window's editor plan ([window/editor-types.md](window/editor-types.md)), and **Home Assistant's automations** where Blender is silent. Departures from those are in [automation/automations.md](../automation/automations.md#departures).

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| Inputs from a trigger | Group inputs take a value or a link | A value or a field of the trigger's event data | An automation has no graph to link from; the trigger is its one source of data |

## Open questions

- **A calendar** (v0.2, review Q30): upcoming runs show in the [Calendar editor](calendar.md), with everything else dated (tasks, events), rather than a view of their own here.
