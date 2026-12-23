# Task editor

> Status: **Implemented** (`src/lib/editors/tasks/TaskEditor.svelte`, editor type `task`).

The Task editor shows one task, with what the [Tasks editor](tasks.md)'s sidebar can't show. The model, operations and nodes are in [automation/tasks.md](../automation/tasks.md). It follows **Todoist**'s task view for everyday tasks and **Linear**'s issue for tracked work, as the Tasks editor does ([tasks.md](tasks.md)).

## The idea

The Tasks editor is the list; this is one task's page. A sidebar holds a task's settings well. It doesn't hold its notes as a document, its subtasks, the chats and runs that worked on it, or a history longer than a few lines, so they're here. The settings stay in the Tasks sidebar for quick edits. The same sidebar is this editor's N panel, so they're never drawn twice in one area.

## Which task it shows

It shows the **active task**, as Blender's Properties editor shows the active object. The active task is the task chosen last in any Tasks editor, or shown from elsewhere. It's the window's, saved with the layout (`active_task`). So a workspace with a Tasks area and a Task area works as a list and its detail.

**Keep This Task Here** (the pin in the header, and View) keeps the task it shows, whatever is chosen elsewhere. It works as Blender's pin does, and as a Chat editor's Keep This Chat Here does ([window/editor-types.md](window/editor-types.md)). Following a parent or a subtask in a pinned area changes the task it keeps.

## Opening it

- **Double-click a task** in a Tasks editor, in the list or on the board, or use **Task › Open in Task Editor**. The task becomes active, so the workspace's Task editors that aren't pinned to another show it. With none to show it, it opens in the **pop-up window** rather than swapping an area, whatever Preferences › Interface › Open Editors says. That's because the user was browsing a list, and swapping it away would lose their place ([window/editor-types.md](window/editor-types.md#opening-editors)). On Home, it's the pop-up in any case.
- Choosing a task in a Tasks editor (a click, Up and Down, a new task) makes it active too, which every unpinned Task editor follows.
- From the editor itself: the header's browser ([window/area-header.md](window/area-header.md#browsers): New Task, Recent the last changed, every task under its list, indented under its parents, and a tab per list), New, a parent in the path above the title, or a subtask.

### On a phone

A task tapped in the Tasks tab opens there, with Back ([tasks.md](tasks.md#on-a-phone)). The header has Back, the menus as one button (with Undo and Redo), the browser and the name, Run as its icon, and the sidebar. Keep This Task Here and New Task are in the menus. The sidebar slides over the page from the header. Its fields are stacked the screen's width, each a row big enough to tap. The pickers (status, assignee, list, the due date's calendar and time) open over it, as they do anywhere.

## Layout

- **Header:** **Task** (New Task, Status, Run, Open Workflow, Add Subtask, Edit Notes, Insert Picture…, Delete) and **View** (Sidebar, Keep This Task Here, Refresh, Area); in the middle, the [data-block selector](window/area-header.md#the-data-block-selector), whose name renames the task, with the pin beside it; on the right, **Run** (its workflow, or its agent with none: [automation/tasks.md](../automation/tasks.md#doing-a-task)) and the sidebar.
- **Body,** a page-wide column like the Agents editor's:
  - **The path:** its list with the list's icon, then its parents, each a link.
  - **The title,** with its round check box and its icon if it has one. Then what it is at a glance: status, priority, due date (red when overdue, amber when due today), assignee and tags. They're changed in the sidebar. Clicking one of them, the title, the icon or the list in the path, or Enter on it, focuses its field in the sidebar ([select to edit](window/toolbar-and-sidebar.md#select-to-edit)).
  - **Notes,** rendered as Markdown, with their pictures.
    - A picture given as a path (`![Trip](/mnt/photos/trip.jpg)`, `~/…`, `file://…`, or relative to the files folder) can be any file JIG can read. It's shown at once, as the File Browser would show it. So is an image resource's reference (`![Map](image:<id>)`, [graph/images/image-values.md](../graph/images/image-values.md#images-as-resources)). One that isn't there says "Picture not found".
    - A picture from the web loads on a click, as a chat's do ([chat/chat-editor.md](chat/chat-editor.md)).
    - **Edit** (or a double-click, or Task › Edit Notes) turns the notes into a text field, with a microphone for [dictating](window/status-bar.md#dictation) into it. Clicking away or Ctrl+Enter saves them as one undo step, and Esc puts them back.
  - **Insert Picture…** (the button while the notes are edited, or the Task menu) opens the [picture dialog](file-browser/file-dialog.md), with its files or resources. It writes the picture at the caret, named after it: `![trip](</mnt/photos/trip one.jpg>)`, or `![Map](image:<id>)`. It's a reference, not a copy, so it follows the file or the resource.
  - **Subtasks:** its own subtasks, with how many are done. Each shows its check box, its status unless it's its list's first open one (To Do) or finished, how many subtasks it has, and its due date; its title shows it here. **Add a subtask** below takes a title and Enter.
  - **Chats and Runs** ([below](#chats-and-runs)).
  - **History:** every change it keeps (the last 30), each with who made it and when, the runs coloured by how they ended.
  - Each section folds, and which are folded is the area's.
- **Sidebar (N):** the [Tasks sidebar](tasks.md#sidebar) without its notes and history, which the body shows: title, status, assignee, list, due date, priority, tags, icon, links, and Done By.

## Chats and runs

What agents and workflows did for the task, gathered from its history and its links:

- **Chats:** a chat whose agent changed the task (Update Task, Complete Task, Create Task from a chat), and the chat an agent's reply went to when the task's Run sent it to that agent. The engine adds each to the task's links once (`chat` links), so they outlast the 30 changes the history keeps. Each shows its title, its agent, how many changes it made and when. Its title opens it in a Chat editor.
- **Runs:** the runs the task's Run started, with how they ended and, for an agent's, **Reply**, which opens the chat the reply went to. Also the runs of workflows (an automation's, say) that changed it, with what they changed. A run's arrow opens what each of its nodes did, as Info does ([info.md](info.md)). The engine keeps the last 50 runs' nodes.

## Changes

Every change is one of the task operations, so it has a node ([automation/tasks.md](../automation/tasks.md#operations-and-nodes)). Each is an undo step in the window's history ([window/saving-and-undo.md](window/saving-and-undo.md#undo)), as in the Tasks editor. Running isn't a step. Neither is showing a task or pinning one, which are view state.

## Departures from Blender

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| Double-clicking an item in a list | The Outliner renames it | Shows the task in a Task editor; F2 renames it | A task has more than its name; F2 renames in both, as Blender's does |
| Showing it with no editor for it | Blender's temporary windows follow its *Temporary Editors* setting | A pop-up window, whatever Open Editors says | The user was browsing the list; a swap would take it away |
