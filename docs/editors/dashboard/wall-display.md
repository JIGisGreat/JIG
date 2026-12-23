# A wall display

> Status: Implemented.

A wall display is one dashboard on a page of its own, for a screen on a wall. This page covers the page itself, who acts through it, how what's done on it is taken back, and which editors can be used there.

## The page

`/full/<dashboard>`, the dashboard's id as in its key (`/full/home`), opens one dashboard on a page of its own: the dashboard alone, as a [full-screen area](../window/workspaces.md#full-screen) shows it, with no top bar, header or status bar. The Dashboard menu's **Open as Wall Display** opens it in a new tab. The browser can't go full screen as a page loads, so a faint button in the top corner does it, once tapped or clicked; a browser's kiosk mode needs none. On the page:

- **The screen is kept awake** with the Screen Wake Lock API, where the page is secure (HTTPS, or `localhost`) and the browser has it. The lock is taken again whenever the page is shown, since the browser lets it go while the page is hidden. Elsewhere the screen sleeps as it would.
- **It reconnects** when the engine restarts. The event socket tries again every few seconds. Once it's back, the dashboard is drawn again, read as it is now, and its forms and widgets run as on being shown. An engine away when the page opens is asked again every 5 seconds, with no Retry to press.
- **It stays signed in while it's open.** A session ends after 30 days unused ([sign-in/sessions.md](../../architecture/sign-in/sessions.md#sessions)), and a dashboard can be looked at without a request. So the page asks the engine once an hour, which notes the session's use. It's the same session, not a token that never ends: signing it out elsewhere still ends it, and the page then asks to sign in. The locked bar shows over it as over the window.
- **It's its own area.** The layout is loaded for the theme and the look but never saved, so the window's workspaces aren't changed by it. There's no window round it, so no top bar menus or command palette. Right-click menus are drawn as in the window, and the window's undo is there ([Taking it back](#taking-it-back)).
- **It's one dashboard, with nowhere else to go.** Nothing on it opens anything in the window or another editor:
  - Open in…, Show in…, Go to… and Edit Agent aren't offered;
  - a reply's or a question's toast has no Go to Chat or Review;
  - a desktop notification clicked only brings the page forward;
  - what a widget shows elsewhere, as a chat clicked in a Chats list or a task double-clicked, is shown in the wall's own area widget of that editor if it has one, and otherwise nowhere. On a wall `open-editor.svelte.ts` finds only the wall's areas and never takes one.
- **Its layout is view-only.** A shared screen is for using the dashboard, not rearranging it:
  - there's no Edit mode (`E` does nothing and no Edit button is offered);
  - nothing can be dropped on it;
  - a placement's right-click has only Run or Refresh;
  - the sidebar (`N`) shows only the parameters' values, which are the area's view state, not the dashboard's.

  Using it works as anywhere: forms, Run and Stop, widgets' controls, area widgets' everyday editors ([Editors on a wall](#editors-on-a-wall)) and Refresh All (`Ctrl+R`). What a viewer types or changes is kept or saved as [Keep Author's State](apps.md#the-authors-state) says. A dashboard nested in one of its widgets is view-only too. To change it, open it in the window.

## Who's at the wall

A wall is used, not changed: what its dashboard offers works, and nothing on it changes the dashboard or how JIG is set up.

Whoever is at it acts as the signed-in user, because the wall's session is the user's own ([sign-in/sessions.md](../../architecture/sign-in/sessions.md#sessions)). Ticking a chore, sending a chat or running a widget's workflow is done as them, with their access, their accounts and their agents' tools. The history, the runs and the log show the user.

So put a wall only where everyone who can reach the screen may act as the user through what its dashboard offers, and choose its widgets with that in mind: a Chat widget lets anyone at it talk to the user's agents. A guest or kiosk account of its own, with only what a dashboard offers, is planned, in no version yet.

## Taking it back

People press things on a shared screen by accident, so what they do on a wall is easy to take back. It uses the window's [undo history](../window/saving-and-undo.md#undo), the same steps the window makes:

- **A toast after each step** names it, with **Undo**: ticking a task shows "Complete Task · Undo", moving an event "Move Event · Undo". Only the latest step's toast shows, each replacing the one before, for 8 seconds. Undoing shows "Undo Complete Task" with **Redo**, and redoing shows the step's toast again. A button acts only while its step is still the one it would undo or redo.
- **Ctrl+Z and Ctrl+Shift+Z** (or Ctrl+Y) undo and redo, as in the window. A text field keeps its own, but a check box just ticked doesn't hold the keys, here or in the window.
- **Deleting asks first**, with the window's confirm dialog: "Delete “Water the plants”?". This covers a task or task list, an event or calendar, a contact, address book or contact group, a chat folder, and a table's records. Chats ask everywhere already. The stores' delete operations ask through `history.mayDelete`, which only a wall answers; elsewhere nothing changes. What follows a delete, such as the next task selected, waits for the answer, so Cancel leaves the list as it was. Undo and redo never ask.
- **What can't be taken back** isn't a step, as anywhere: a workflow run from a form or a widget's button, and what it did; a widget's controls' values; a chat's message sent.

## Editors on a wall

An [area widget](placements.md#area-widgets) can hold any editor, but a shared screen is for everyday use, not for changing the setup. Each editor type says which it is (`wall` in `editors.ts`), and the page tells every editor it's a wall (`wall-mode.svelte.ts`), so its menus, keys and stores follow the same rule as its buttons:

- **Everyday, used as anywhere:** Tasks and Task, Calendar and Event, Contacts and Contact, Mail, Chats and Chat, the Document Viewer, Image Viewer, Media Player and 3D Viewer, the Spreadsheet, Video Sequencer and Timeline (their changes are undo steps, with the wall's toasts), Docs, Info, the Dashboard (view-only, [above](#the-page)) and the Widget editor.
- **View-only:**
  - The **Node Editor** shows the graph as a locked workflow does, with *On a wall display: view only* over it. Nothing is added, deleted, moved, linked or set, by a key, a menu or a drop, and nothing runs: Run, Run to Here, View Output and Live are gone, and Ctrl+Enter starts nothing. There's no New Workflow, New Behaviour, Save, Rename, Lock, Mark as Asset or Delete Workflow.
  - The **File Browser** browses, opens and copies paths, but doesn't rename, delete, cut, paste, compress, extract, encrypt, make folders, record voice notes or take drops.
  - The **Database** is read only, as its System tables are: no records or tables made, changed or deleted, nothing imported, and a query runs as Query.
- **Not shown, a notice in its place:** the Terminal, Containers, Preferences, the Resource Manager, Automations, Agents, Skills and Prompts, the Layout Editor, the Theme Editor, Sites, and the Text Editor, which can edit any file, a workflow's or a skill's too. Each changes how JIG is set up, and view-only makes little sense for most. So the area says *Terminal can't be used on a wall display*, with none of the editor's menus or keys. That also keeps their deletes, which a wall wouldn't ask about, off it.

What's offered for reuse doesn't change on a wall either, in any editor. Mark as Asset and Clear Asset are gone from every menu and sidebar, which shows an asset's details read only, and the operation refuses one. A Widget editor's browser has no Duplicate or Delete, a chat's widget no Keep as Widget, and a picture no Keep as Resource.

To change any of them, open the dashboard in the window.
