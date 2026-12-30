# Tasks editor

> Status: **Implemented**.

The editor for task lists. The model, operations and nodes are in [automation/tasks.md](../automation/tasks.md).

**Simple for every day, more when it's wanted.** A task list starts as plain as **Todoist**'s: type a title, tick it off. Statuses, priorities, assignees, subtasks, the board and links are there for tracking work as **Linear** does it. They stay out of the way until they're used. Where Blender has nothing to copy, those two are followed ([window/editor-types.md](window/editor-types.md)).

## Layout

- **Header,** from left to right:
  - the **Task** menu (New Task, Status, Run, Open in Task Editor, Open Workflow, Add Subtask, Make Subtask of Task Above, Move Out of Parent, Move to List, Rename, Icon…, Delete);
  - **List** (New List, Rename List, Icon…, Edit Statuses…, Sync Now);
  - **View** (Lists, Sidebar, As a List, As a Board, Refresh, Area), then New;
  - in the middle, the [search and filter](window/area-header.md#search-and-filter). The search looks in titles, notes and tags. The **filter** narrows by status (in list view: open, any or one), assignee (you, agents, nobody or anyone), due (overdue, today, the next seven days or no date) and a tag. Its button names what narrows the list ("Agents · Today");
  - List or Board, a [view option](window/toolbar-and-sidebar.md#view-options) that follows Preferences unless the area sets its own;
  - the Lists and Sidebar toggles.
- **Lists (T, left):** All Lists, the Inbox, then the user's lists by name, each with its icon and its count of open tasks. New List is at the bottom.
  - Double-click or F2 to rename a list.
  - Right-click for New, Rename, **Icon…** (the [Icon dialog](window/forms.md#icons), with the icon's colour; Default Icon goes back to the Inbox's, a chat's or a list's own), **Edit Statuses…**, **Add to** and **Remove from** (a project or collection, [library/projects.md](../library/projects.md#collections)), and Delete, which deletes its tasks (the Inbox can't be deleted). This works as catalogues do in the Resource Manager.
  - Drop a task on a list to move it there with its subtasks.
  - Below them is a folded **Chats** section (open per area), with how many open tasks its lists have. These are the lists chats keep ([automation/tasks.md](../automation/tasks.md#chats-lists)), named after their chats, so they can't be renamed here. Right-clicking one offers Show Chat.

## The tasks

The tasks are in the middle.

- **List view:** a quick-add field at the top: type a title and press Enter. The task goes in the list shown, or the Inbox in All Lists. Then come the tasks in groups by status, each with its subtasks indented under it.
  - A group is the status of the top-level task, so a subtask stays under its parent whatever its own status.
  - Groups and tasks with subtasks fold.
  - With a filter, a task's parents show (faded) when only the task passes.
  - **A task ticked off** while the filter shows open tasks stays in its place for a moment, fading, as Todoist's do, rather than vanishing under the pointer. Then the list says how many it has hidden so (*1 done · Show*); Show sets the filter to every status. Unticked while fading, it stays; ticked again, it fades afresh. One opened again, by its box or Undo, drops out of the count, and the count starts again when the list or the filter's status changes.
  - A long list (150 rows or more) draws only the rows in view, the rest kept as space as tall as it would be, so 500 tasks show as fast as 50 (the design system's `VirtualList`). The selected task is scrolled into view when Up, Down or a link selects it.
- **Board view:** a column per status ([below](#statuses)), every status whatever the filter says, scrolling sideways when they don't fit. Drag a card to another column to change its status. Each column scrolls on its own, drawing only the cards in view, so a column of thousands opens at once; the selected card, chosen by Up and Down or made by New, is scrolled into view. Subtasks are cards of their own, saying whose they are. A task's icon is drawn before its title. New makes a task and opens the sidebar on its Title, selected, to be typed over, since a card isn't renamed in place.
- **Each task shows:**
  - a round check box;
  - its status, unless it's its list's first open one or finished (its icon: dashed for Planned, a dot for Doing, and so on);
  - its priority, and its icon if it has one (in its colour);
  - its title, a mark if it has notes, and its tags;
  - its list with the list's icon (in All Lists);
  - its due date (red when overdue, amber when due today);
  - who it's assigned to, when it isn't you;
  - a Run button, if a workflow does it or it's assigned to an agent, which it's sent to (as the Task menu's Run, and the sidebar's).
- **Working with tasks:**
  - Click the check box to complete a task or open it again.
  - Double-click to show it in a [Task editor](task.md#opening-it) (the workspace's, or a pop-up). F2 renames it.
  - Drag a task onto the top or bottom of another to put it before or after it, or onto its middle to make it a subtask.
  - Tab makes it a subtask of the task above. Shift+Tab moves it out of its parent.
  - X or Delete deletes it with its subtasks. Up and Down move the selection.
  - Right-click for the Task menu's actions, with Add to and Remove from.
- **Several tasks** are selected as every list's are ([window/area-header.md](window/area-header.md#selecting-many)): Ctrl+click, Shift+click, A, and in the list a box from the space below the rows. The right-click and the Task menu then act on them all, each change one request and one undo step: Status, Make Subtasks of Task Above (Tab, under the one above the first), Move to List, Add to and Remove from, and Delete (X). A task moves or goes with its subtasks. Dragging one of them on the board to another column gives them all its status.

Changes are undo steps in the window's history ([window/saving-and-undo.md](window/saving-and-undo.md#undo)): adding, deleting (undoing brings the task back with its id, subtasks, place and history), moving, completing, each change in the sidebar, and changes to the lists. Typing in an input's widget is saved once it settles, as one step. So are the notes: saved after a pause in typing, on leaving the field and on choosing another task or reloading, so what was typed is never lost with the field. While they wait the header says Saving…, not Saved. Running isn't a step. Editors follow changes from another tab or task nodes.

## Sidebar

The sidebar (N, right) shows the selected task's fields:

- title, notes (Markdown), status, and assignee (you, nobody, or an agent);
- list (each with its icon);
- due date and time: a calendar, and the [time picker](window/forms.md#times), typed as people write times or picked from its hours and minutes. A time without a day is today's;
- priority and tags;
- icon: the [Icon dialog](window/forms.md#icons), with its colour; No Icon takes it away. It's also chosen from the task's right-click, Icon….

**Links**, with Add (a workflow, a task, a file through the file dialog, or a web address). Each opens in a suitable editor: a workflow in a node editor, a file in a Text Editor, a task in this editor, a chat in a Chat editor, a web page in a new tab. A chat whose agent worked on the task is added by the engine ([automation/tasks.md](../automation/tasks.md#chats-and-runs)).

**Done By**: the workflow asset that does it, with Run and Open. With no workflow, Run sends a task assigned to an agent to that agent ([automation/tasks.md](../automation/tasks.md#doing-a-task)). Its input values are drawn with the same widgets as a group instance's, and each can take a field of the task instead (⚡, *From task*).

**History**: who changed what (the user, an agent, a workflow or an account's server), and its runs.

In a synced list, a task changed here and not yet sent says **Not Synced** under its title. In a list its server lets only be read, only its assignee, icon, links and workflow can change.

The task chosen becomes the window's active task, which [Task editors](task.md) show. The same sidebar is theirs, without the notes and history their body shows.

## Synced lists

An account's calendars of tasks are lists synced with its server ([communication/calendar/tasks-over-caldav.md](../communication/calendar/tasks-over-caldav.md)). They're synced as they're shown. Their row marks what went wrong (its tooltip), changes not yet sent, or a lock when the server lets them only be read. Right-clicking one offers Sync Now, and Remove from JIG in place of Delete: its tasks stay on the server, and Preferences › Connections › Accounts brings it back.

## On a phone

On a phone ([window/phone.md](window/phone.md)) Tasks is a tab, and the tasks fill the screen. A task tapped opens into the tab as a [Task editor](task.md#on-a-phone), with Back to the list; pressing the Tasks tab again goes back too. Tapping selects nothing, so several tasks are chosen on a desktop. The lists are the toolbar, sliding in from the header's Lists button, and choosing one closes them.

The header keeps to what fits, so New is always in reach: the menus as one button (with Undo and Redo), Lists, the search (which takes the room left), the filter, and New as its icon. List or Board is in the View menu. The check box ticks a task off as anywhere, as an undo step.

## Nodes

Every action here is one of the task operations, so it has a node ([automation/tasks.md](../automation/tasks.md#operations-and-nodes)).

## Statuses

Built in `statuses.ts` and `StatusesDialog.svelte`.

**Edit Statuses…**, in a list's right-click and the List menu, opens a dialog of the list's statuses grouped by category, each category with what it means, as Linear's team workflow settings are. In it:

- **Add** one to a category (+), or rename one.
- **Choose its icon and colour** in the [Icon dialog](window/forms.md#icons), with the theme's Success, Warning, Info, Muted and Faint besides Primary and Accent.
- **Reorder** it: drag it by its grip within its category, or move it a place with Up and Down on the grip, or with **Move Up** and **Move Down** in its menu. A click on the grip or a right-click on the row opens the menu.
- **Delete** it. When it has tasks, the dialog asks where they go (its category's first by default). The last of a category can't be deleted.
- **Problems** are said under the list: a name used twice, or a category's word in another category.
- **Copy From** takes another list's set, or **The Default Set**. Tasks of a status it lacks take the one of their name, else their category's first.

Nothing is kept until **Done**. That's one undo step, in one request, and undoing it puts back each task's status; each task's history gets a change. The set keeps its order across categories, so On Hold stays after Done. The default set's names, shown translated, are kept as new data's are (Preferences › Interface): English unless New Data is translated, so the lists still on it merge with this one's.

The board's columns and the list view's groups are the list's statuses in order, each with its icon and colour. The Status menus, the sidebar and the filter offer them. The default set's names are translated; a list's own are as written.

**All Lists** merges statuses by name (case aside), with a column or group for each name. The first list's come in its order. A name only a later list has is placed after the last of its category. So lists on the default set show the eight as they do today. A task given a merged status, by a drop in its column or from the Status menu with tasks of several lists selected, takes its own list's status of that name. When its list has none, it takes the first of that status's category.

## Departures from Blender

Blender has no task lists; this follows the window's editor plan ([window/editor-types.md](window/editor-types.md)) and the Resource Manager for its lists.

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| Tab and Shift+Tab | Edit mode | Make a subtask of the task above / move it out of its parent | What outliners and to-do apps do; there's no edit mode here |
| Double-click | The Outliner renames | Shows the task in a Task editor; F2 renames | A task has more than its name to show ([task.md](task.md#departures-from-blender)) |

## Departures from Todoist and Linear

The model's are in [automation/tasks.md](../automation/tasks.md#departures): a task done by a workflow, and a parent completed on its own.

## Open questions

- Markdown in the sidebar's notes is shown as typed; the [Task editor](task.md) renders them (review Q31).
