# Tasks over CalDAV

> Status: **Implemented** (v0.2).

This page covers task lists synced with an account's calendars of tasks.

A task list can be linked to a calendar of an account that keeps tasks (iCalendar's VTODO). Its tasks then show in the apps that read them: Nextcloud Tasks, Thunderbird, Tasks.org, 2Do. The list stays a file, changed through the task operations, and syncs as an account's calendar does.

- **Found and linked.** A calendar of tasks alone on the account's server becomes a task list when its calendars are looked for. A calendar of events and tasks both (Nextcloud's are) keeps its events in its calendar, and its tasks' list starts switched off, so a server whose every calendar takes tasks doesn't fill the Tasks editor. Preferences › Connections › Accounts lists them under **Task lists in JIG**, a switch each, as calendars are. Create Task List with an account and the calendar's address does what switching one on does.
- **Synced** every five minutes, as a Tasks editor shows the list, and with Sync Now in its menu (Sync Task List). JIG's changes go first, each with the ETag it was read at, then the server's, by sync token, else every ETag compared. A task changed in JIG is *Not Synced* until it goes. A conflict keeps the server's copy, and JIG's change goes into the task's history and Info, with a toast.
- **In the task's history,** what came from the server says so, under the account's name: *Added on the server*, *Marked done on the server*. A change to what iCalendar has no place for (below) sends nothing.
- **Deleting** a task, or moving it to another list, deletes it on the server. Undoing a deletion not yet sent keeps it there. Deleting the list, or switching it off, only removes it from JIG, and it isn't added again; its changes are sent first, as a calendar's are ([Syncing](syncing.md)). Removing the account removes it. A list the server lets only be read takes JIG's own fields, but not changes to its tasks.
- **Packages** carry a synced list as a list of its own, without its link, since the account is this install's.

| JIG | iCalendar |
|---|---|
| Title, notes, due | SUMMARY, DESCRIPTION, DUE (a date, or a date and time) |
| Status | STATUS by [category](../../automation/tasks.md#statuses-per-list): planned and open NEEDS-ACTION, active IN-PROCESS, done COMPLETED, cancelled CANCELLED; the status's own id in `X-JIG-STATUS`, so it comes back as it went while it's in the category STATUS says. One another app moved to another category takes its list's first of it, as does one with no `X-JIG-STATUS` |
| Priority | PRIORITY: critical 1, high 3, medium 5, low 9, none 0; read back as 1–2 critical, 3–4 high, 5 medium, 6–9 low |
| Subtasks, tags, completed | RELATED-TO its parent, CATEGORIES, COMPLETED |

What iCalendar has no place for (assignee, workflow and inputs, links, icon, history) stays in JIG. A task is written over the VTODO last read, with only what changed set, so what JIG doesn't use (alarms, repeats, another app's own properties) goes back as it came. A UID that will do as an id is the task's id, so a task made in JIG has its id as its UID; any other UID is kept beside a new id. `task_ical.py` reads and writes them, and `operations/task_sync.py` and `task_taking.py` sync them from the calendars' loop.
