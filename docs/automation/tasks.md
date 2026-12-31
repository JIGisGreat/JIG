# Tasks

> Status: **Implemented** (`tasks.py`): to-do lists, each chat's own list ([below](#chats-lists)), statuses per list ([below](#statuses-per-list)), edited in the Tasks editor ([editors/tasks.md](../editors/tasks.md#statuses)), and lists synced with an account's calendars of tasks over CalDAV, as iCalendar's VTODO ([communication/calendar/tasks-over-caldav.md](../communication/calendar/tasks-over-caldav.md)). **Planned:** task events as triggers.

Tasks are to-do lists for the user and for agents, which can be assignees ([ai/agents/agents.md](../ai/agents/agents.md)). The editor is in [editors/tasks.md](../editors/tasks.md).

## The idea

Tasks are things to do, kept by the user and by agents in the same lists. The user plans their work. An agent plans its steps, reports progress, and takes tasks the user hands it. Because tasks are data with operations and nodes, workflows can create and update them too. An automation can add a weekly review; a file-processing workflow can file a task for each problem it finds.

**Tasks are not automations.** A task is something to do, with an optional due date. Nothing runs because it's due. An automation runs a workflow at set times or when something happens ([automations.md](automations.md)). "Scheduled tasks", in the sense of jobs that run on their own, are automations.

## Model

A **task**:

| Field | Notes |
|---|---|
| `id`, `title` | The title is tidied to one line |
| `notes` | Markdown |
| `status` | The id of one of its list's statuses ([below](#statuses-per-list)), each in a category; a list without its own has the default eight, `planned`, `todo`, `doing`, `for_review`, `approved`, `done`, `on_hold` and `cancelled`. Done and cancelled ones are finished; every other is open, held and waiting ones too. `completed` is when it entered a done status |
| `assignee` | `"user"` (the default), an agent (`"agent:<id>"`, [ai/agents/agents.md](../ai/agents/agents.md)), or `null` for nobody |
| `parent` | For subtasks: a task in the same list. Any depth, walked with explicit stacks like groups |
| `due` | A local date (`"2026-10-06"`, due by the end of that day) or date and time (`"2026-10-06T17:00"`). An open task assigned to you is in the [tray](../editors/window/tray.md) once its time comes, or its day's start |
| `priority` | `low`, `medium`, `high`, `critical`, or none |
| `tags` | Words, without repeats |
| `icon`, `icon_colour` | Optional: an Iconify name drawn before its title, and its colour, as a list's are (below). A task without one shows none, not its list's, so an icon marks the tasks it was chosen for |
| `links` | `{kind, target, label?}`: workflows (by link key), runs, chats, files, other tasks and web addresses it refers to |
| `run`, `inputs` | Optional: the workflow asset that *does* the task and its input values, in the automation's shape ([automations.md](automations.md#inputs)), and refused as it's set when it doesn't exist, as an automation's is ([automations.md](automations.md#shape)). The task shows a Run button |
| `created`, `updated`, `by` | When, and who made it: the user, or the run and node (later the agent) |
| `history` | The last 30 changes, newest first: when, who, and what in words ("Marked done", "Moved to “Work”", "Ran “Summarize”: it succeeded"), and as its message, `said`, which the editor translates ([i18n/engine.md](../architecture/i18n/engine.md#the-engines-messages)) |

**Lists** are named groups of tasks. Each is a file, `data/tasks/<list id>.json`. It holds the list's `name`, its `icon` and the icon's colour if it has them, and its tasks in order:

```jsonc
{
  "id": "4be1…",
  "name": "Work",
  "icon": "lucide:briefcase",
  "icon_colour": "accent",
  "tasks": [
    { "id": "a1…", "title": "Quarterly report", "status": "todo", "due": "2026-10-09", "tags": ["work"], … },
    { "id": "b2…", "title": "Collect numbers", "parent": "a1…", "status": "done", … }
  ]
}
```

- **Order:** the order in the file is the order among siblings. A subtask can be anywhere after or before its parent.
- The **Inbox** (`inbox`) always exists, takes tasks that don't name a list, and can be renamed but not deleted.
- **Moving** a task moves its subtasks with it, into another list too. **Deleting** one deletes its subtasks. A task can't go inside its own subtasks.
- A list's **icon** is an Iconify name. Its colour is the theme's `primary` or `accent`, or the user's own `#rrggbb` ([editors/window/forms.md](../editors/window/forms.md#icons)). Without one, the editor draws the Inbox's, a chat's or any list's. Both go with the list into exports.
- **A file that can't be read** is listed with the reason and left alone.

## Doing a task

A task can name a workflow asset that does it. **Run** (the task's button, the Run Task node, `POST /api/tasks/{id}/run`) starts it as an interactive run. The run's source is `{"kind": "task", "id", "title", "list"}` ([triggers.md](triggers.md#sources)), so Info and the queue say which task started it. Inputs are values, or a field of the task: its `task` id, `title`, `notes` or `due`, as an automation's inputs take a field of the trigger's event data. The workflow can then mark the task done itself with Complete Task, given the id.

**A task assigned to an agent** with no workflow of its own is sent to that agent by Run. The agent is asked to do the task: it's given the task's title, notes and id, and asked to mark it complete with Complete Task when done. The task and the agent's reply go to a new chat named after the task.

The run and its outcome go in the task's history, with the chat the agent's reply went to. A run that can't start (no workflow, a missing one, errors) is a toast and an entry in Info. Running doesn't change the task otherwise: nothing completes a task but the user or a workflow saying so.

## Chats and runs

A task keeps what worked on it, which the [Task editor](../editors/task.md#chats-and-runs) shows.

- **Each change** in its history records who made it: a run's node, and what started that run. So a change an agent made from a chat names the chat.
- **A run of the task's Run** is in its history too, with how it ended and, for an agent's, the chat its reply went to (`chat`).
- **The chat is kept in its links.** The history keeps only the last 30 changes. So the chat is also added to the task's links (a `chat` link) the first time its agent changes the task, or its reply to the task is posted. It stays until the user removes it.

## Chats' lists

An agent keeps its working steps in a list of the chat's, not the user's (review Q14).

- **Made when first used:** a list `chat-<id>`, holding the chat's id (`chat`), named after the chat. It's made when a task is first put in it, and renamed with the chat.
- **`this`:** Create Task and List Tasks take `this` for the list of the chat the run is a turn of, as the chat nodes take it for the chat ([ai/agents/chats.md](../ai/agents/chats.md)). List Tasks finds nothing there until the list is made. Outside a chat's turn, `this` is an error. In a chat's turn, a task given no list or parent goes there rather than to the Inbox. The agent adds to the user's lists when asked, by naming one.
- **Where they're shown:** in the chat's sidebar, ticked off there ([editors/chat/chat-editor.md](../editors/chat/chat-editor.md#sidebar-n)); in the Tasks editor under a folded **Chats** section, so they don't pile up among the user's lists ([editors/tasks.md](../editors/tasks.md#layout)); and after the user's lists in List Task Lists. A task moved to another list stays there.
- **Deleted with the chat**, a temporary chat's too when it's cleared. While the chat is kept, its finished list is kept as history. A package doesn't carry one, since it goes with its chat.

## Statuses per list

Lists keep their statuses (`task_statuses.py`), nodes and the API name them, and the Tasks editor draws each list's and edits a set in Edit Statuses… ([editors/tasks.md](../editors/tasks.md#statuses)), as Update Task List does.

Each list has its own statuses, as Linear's teams have. Each status is in one of five fixed **categories**. Views across lists, filters and agents use the categories, so they can rely on them while each list names its own steps.

| Category | Means | The default set's |
|---|---|---|
| `planned` | Not ready to start yet | Planned |
| `open` | Ready to start | To Do |
| `active` | Under way, in review or held | Doing, For Review, Approved, On Hold |
| `done` | Finished | Done |
| `cancelled` | Set aside for good | Cancelled |

- **A status** is `{id, name, icon, colour, category}`, kept in order in the list's file as `statuses`.
  - A list without them has the **default set**, the eight, whose ids stay `todo`, `doing` and the rest, so tasks saved before statuses per list need no change. Its names are translated as the editor's words are, until the list has a set of its own.
  - New lists, chats' lists among them, start with the default set.
  - A colour is an icon's (`primary`, `accent`, `#rrggbb`) or one of the theme's that the defaults use (`success`, `warning`, `info`, `secondary`, `tertiary`).
- **Every category keeps at least one status**, as Linear requires, so a move or Complete Task always has somewhere to go. The last of a category can't be deleted.
- **Ids and names** are each used once in a list. An id or name that's a category's word (`done`, Cancelled) must be in that category. So naming a status by id, name or category never disagrees. A status added without an id is given one from its name (`in_review`). A move naming it by its name means it, even when the name is another status's id.
- **A task's `status`** is a status id of its list. `completed` is set when it enters a done status, and cleared when it leaves one. Open still means not done or cancelled: planned, open or active.
- **Moving a task to another list** keeps its status if that list has the same id, else takes the one with the same name, else the first of its category there. Its subtasks do likewise.
- **Deleting a status** moves its tasks first: to a status the user picks, else the one with the same name, else the first of its category. Each task's history says so. A task in a file changed by hand, with a status its list lacks, takes the one it names, or the list's first open one. A task brought back by undo after its status went is carried by its status's name and category, as a move to another list is.
- **Naming a status** in a node or `/api/tasks`: its id, its name (case aside), or a category, meaning the list's first status in it. So `done` completes a task in any list. Complete Task leaves one already in a done status as it is.
  - Create Task and Update Task take it as text, suggesting every list's statuses and the categories, rather than a menu of the eight. Saved nodes keep their value.
  - List Tasks' status filter takes open, any, a category or a status; a name matches each list's status of that name. There `open` means not finished, as it always has, so the open category alone is named by its statuses.
- **What nodes and the API give:**
  - a task carries its status's name and category beside its id (`status_name`, `category`);
  - List Task Lists gives each list's `statuses`, and whether they're its own (`own_statuses`);
  - `/api/tasks` gives the default set too (`default_statuses`, for Copy From);
  - Update Task List changes them (Statuses and Moves in its Fields), with where a deleted status's tasks go, and Task Moves some tasks' own by id, in the same change. That's how undoing Edit Statuses puts each task back.

## Operations and nodes

Every change goes through `Operations` with its cause. So a task's history and Info say whether the user, a workflow (and through it an automation) or, later, an agent made it.

| Node | Does |
|---|---|
| Create Task | Adds a task to a list (by id or name, or `this`; the Inbox by default, or in a chat's turn the chat's list), or under a parent as a subtask, with a status of that list's ([above](#statuses-per-list)), its first open one by default; outputs it and its id. Assignee `me` is the agent running it ([ai/agents/agents.md](../ai/agents/agents.md#tasks-for-agents)); its field suggests You, This Agent and each agent (`assignees`), and Due's has a calendar button ([graph/nodes/input-widgets.md](../graph/nodes/input-widgets.md#dates)), both still text that can be typed or linked; an icon and its colour if given |
| Update Task | Replaces the fields given (status, assignee, notes, icon…), as sockets picked in its Fields ([graph/nodes/item-lists.md](../graph/nodes/item-lists.md#field-lists)) or in Changes, a socket winning; assignee `me` is the agent running it, as Create Task's; `list`, `parent` and `before` move it with its subtasks; outputs the task and its id |
| Complete Task | Marks it done (its list's first done status, unless it's in one), with an optional note in its history; outputs it and its id |
| Get Task | One task, with its title, notes and status |
| List Tasks | Tasks filtered by list (`this` for the chat's), status (open by default: every status but done and cancelled ones; any, a category, or a status by id or name), assignee (you, this agent, agents, nobody), tag, due date (overdue, today, the next seven days, none) and text (each word on its own and fuzzily, as the editor's search matches), each followed by its subtasks with their `depth` |
| Update Tasks | Changes many tasks alike, as Update Task does one: given as a list of ids or of tasks (List Tasks' output), or ids separated by commas; moved, they keep that order. Outputs them and their ids |
| Delete Task | Removes it and its subtasks; outputs its id |
| Delete Tasks | Removes many, each with its subtasks; outputs the ids of every task deleted |
| Run Task | Runs the workflow that does it, as its Run button does; outputs the run's id |
| List Task Lists, Create Task List, Delete Task List | The lists, Create Task List with an icon and its colour if given, or with an account and its calendar's address, synced ([communication/calendar/tasks-over-caldav.md](../communication/calendar/tasks-over-caldav.md)); deleting one deletes its tasks, a synced one only from JIG once its changes are sent, or without them with Discard Unsent |
| Sync Task List | Syncs a synced list now: how many changes were sent, tasks added, changed and removed, and conflicts |
| Update Task List | Changes a list's name, icon, icon's colour or statuses (with Moves, where a deleted status's tasks go, and Task Moves, some tasks' own), picked in its Fields or in Changes as Update Task's are; an empty name keeps its own. It was Rename Task List, whose saved nodes become it with Name picked ([graph/model.md](../graph/model.md#versions-and-migration)) |

Their nodes suggest task ids (`tasks`), lists (`task_lists`), and statuses (`task_statuses`: every list's and the categories; List Tasks' `task_status_filters`, with open and any first). The same operations back the Tasks editor and `/api/tasks` ([architecture/api.md](../architecture/api.md)).

Many tasks are created, changed or deleted in one operation. Each change is made in order to the lists in memory. Then each list it touched is written once, and one entry is logged. A change that's refused refuses them all. The editor's selection and its undo use these, so changing 200 tasks is one request. Each change costs what its task and subtasks do, not the list's length: moving 2,000 tasks in a list of 10,000 takes under a second, and changing one about 40 ms, most of it writing the file, in which only the tasks changed are made into text again.

Each list changed is announced (`tasks`) with what a view needs to follow it without reading every list again ([architecture/operations/how-it-works.md](../architecture/operations/how-it-works.md#keeping-views-current)): `order`, whether a task was made, moved or deleted there, and the list's counts; with the tasks changed in place; or, where tasks were made or moved, those and the others changed there, in the list's order, each with the task before it (`after`), and the ids moved out of it (`removed`); or the ids deleted, subtasks too (`removed`).

An announcement carries up to 1,000 tasks, about half a megabyte, a tenth of reading 10,000 again. More than that, and a change to a list itself (made, renamed, synced, imported, its statuses), say only which list, and the lists are read again. A run's entry in a task's history is announced with the task. The editor waits for its own changes' announcements too, rather than reading the lists, so a task moved among 10,000 is shown in under 100 ms.

Default workflows built from these nodes are to be the **task tools** agents get ([ai/agents/agents.md](../ai/agents/agents.md#tasks-for-agents)).

## Recurring tasks

A task that comes back is an automation's job: JIG keeps no repeat rule on tasks, so one mechanism, triggers, starts everything ([triggers.md](triggers.md)). For a weekly review every Monday morning:

1. **A workflow, marked as an asset,** "Weekly Review Task": a Group Input `Due` (text), a **Create Task** node with Title *Weekly review*, List *Inbox* and Due linked from `Due`, and its Task output linked to the Group Output, so it runs.
2. **An automation** that runs it on Mondays at 08:00, with `Due` taken from the trigger's `scheduled` time (*From trigger*, [automations.md](automations.md#inputs)):

```jsonc
{
  "name": "Weekly review",
  "run": { "workflow": "lib:<its workflow id>:root" },
  "inputs": { "<Due's socket id>": { "kind": "event", "field": "scheduled" } },
  "triggers": [{ "kind": "schedule", "repeat": "days", "days": [0], "times": ["08:00"] }]
}
```

Each Monday a new task appears, due that morning; ticking one off leaves next week's to come. For a task that comes back only once the last is done, the workflow can first ask **List Tasks** for an open one of that title and, with a Switch on what it found, make one only when there's none.

## Later

- **Agents as assignees**, offered in the editor once agents exist; the model already takes `agent:<id>`.
- **Task events as triggers**: a task assigned to an agent runs that agent with the task as its message (an automation trigger, [automations.md](automations.md)); a task marked done can start a follow-up workflow.
- Folders of lists, if wanted, using the asset catalogues' tree rather than their own.

## Departures

Blender has no tasks; this follows **Todoist** for everyday lists and **Linear** for tracking work, where Blender is silent ([editors/tasks.md](../editors/tasks.md)).

| Behaviour | Todoist and Linear | JIG | Why |
|---|---|---|---|
| Doing a task | Todoist keeps tasks apart from any automation | A task can name a workflow asset, with inputs, that does it | One way of running things (triggers and workflow inputs) shared with automations |
| Completing a parent | Todoist completes its subtasks too | Each task is completed on its own | Subtasks can be finished or set aside separately; nothing changes but what's asked |
| Editing statuses | Linear keeps each change in its workflow settings at once | Edit Statuses keeps nothing until Done, one undo step | As the Icon dialog does; a deleted status's tasks move once, where the user said |
| A held status | Linear has no category for it | On Hold is in the active category | Held work is under way, not finished; five categories stay enough for filters and agents |
| Across lists | Linear's views show one team's statuses | All Lists merges every list's statuses by name | Lists on the default set show the eight as one; a list's own name joins them where it's the same |
