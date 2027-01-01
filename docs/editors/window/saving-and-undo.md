# Saving and undo

> Status: Implemented.

What you author, such as a workflow or a text, is saved by hand, as a Blender file is. Records, such as tasks and agents, are saved as they change. Both kinds of change are undone through one undo history for the whole window. This page also says where the window's own layout is kept.

## The layout

The layout is saved in `config/layout.json` ([deployment/running.md](../../architecture/deployment/running.md#files-and-storage)). It holds:

- the workspaces, the areas, and each area's editor state and Editor Settings;
- the File Browser's bookmarks and recent folders ([file-browser/browsing.md](../file-browser/browsing.md#layout));
- the theme and background effects ([preferences/themes.md](../preferences/themes.md));
- Preferences › Interface;
- and the command palette's Recent.

It's saved half a second after it changes, or at once as the page is left or hidden, so the last change isn't lost. A canvas's strokes are made into JSON again only when they change.

Another tab, a phone, an agent or a node may save the layout meanwhile. The window sends the revision it read with each save, and the engine refuses a save over a layout changed since ([architecture/operations/how-it-works.md](../../architecture/operations/how-it-works.md#whole-document-writes)). So neither change is lost:

- **Each save is announced.** Every other tab reads the newer layout as it hears of it, and takes it up before its own next save: what that tab changed since its last save is made again over the newer layout (`layout/rebase.ts`), shown, and saved with the newer revision. Where both changed the same thing, the tab taking up the other's wins, its change being the later; a change to something the other removed, or to an area that has since been split or replaced, is dropped. Workspaces, a canvas's windows and its notes are matched by id, so a workspace added in one tab and another renamed in the other are both kept. The workspace a tab shows stays the one it shows: another tab's switch isn't taken up.
- **Refused all the same** (a save landed between), the window reads the newer layout and does the same once more, without a word. Refused a second time, it shows the saved layout and says its last change wasn't saved.
- **Leaving the page**, a save still waiting goes at once, over a newer layout it has heard of, without waiting for a save still in flight: the engine lets a tab's save follow its own earlier writes.

The window starts from the default layout only when the engine has none saved. If the engine can't be reached when the window opens, the window asks again for a few seconds, then shows the error with Retry. It saves nothing until the real layout has loaded, so a layout it fell back to never replaces the user's.

## Saving

What the user **authors** is saved by hand; **records** are saved as they change (`src/lib/app/saving.svelte.ts`).

- **Documents, saved by hand:** workflows, texts, prompts, skills and widgets.
  - A workflow saved elsewhere meanwhile (another tab, an agent) isn't overwritten unseen: Ctrl+S asks whether to *Overwrite* it or *Reload* the other version ([architecture/operations/how-it-works.md](../../architecture/operations/how-it-works.md#whole-document-writes)).
  - Changes stay in the editor until **Ctrl+S**, the editor's Save button or menu item, or Auto Save. Meanwhile there's a dot on the workspace tab ([Workspaces](workspaces.md#working-with-the-tabs)) and on the item in its editor's list.
  - Leaving the page with any unsaved changes asks first.
  - Prompts, skills and widgets are kept as **drafts** for the session (`src/lib/app/drafts.svelte.ts`). Switching to another one keeps the changes, each change is an undo step of the draft, and **Revert** in the editor's menu drops them.
  - A change made elsewhere while one has unsaved changes (the Resource Manager's Rename, say) goes into the draft too. One made by a node or another window is noted, and saving replaces it; a Web Template asks Overwrite or Reload instead, as its parameters name fields in posts.
  - The Layout Editor's canvas shows and runs the widget as it's being built; dashboards show the saved one.
  - **A workflow renamed or filed in the Resource Manager** (Rename, Move to Catalogue, a drop on a catalogue) is a change to the library, not an edit: the engine writes the new name or catalogue to the saved workflow at once, and a node editor with it open takes it in as saved, with the name as the engine tidied it ([graph/model.md](../../graph/model.md#names)), so it isn't an unsaved change. Edits not saved yet stay unsaved, and saving them later keeps the new name and catalogue. Every window with it open takes it, unless one read another version since, which then asks Overwrite or Reload as above.
  - Renaming in the node editor's header is an edit of the document, saved with the rest, as is either change to a workflow never saved, which the library hasn't yet.
- **Records, saved at once:** agents, tasks, automations, chats, dashboards, the database, files in the File Browser, and settings. A record editor's header says **Saving…** while a change is on its way, **Saved** once it's there, and **Not saved** when it failed (the log says why). A failed undo or redo isn't a change waiting to be saved, so it doesn't say so.
- **Ctrl+S** is always the window's, so the browser's Save dialog never opens, and it works while typing, as in Blender.
  - It saves what the area under the pointer shows.
  - Over a record editor it says that its changes are saved as they're made.
  - Over an area with nothing to save (the Info editor, the File Browser) it saves the node editor used last, as Blender saves the file from anywhere.
  - A workflow that's saved already isn't written again: Ctrl+S says it's already saved, and nothing goes in Info ([architecture/logging.md](../../architecture/logging.md#saves)).
  - A Terminal keeps the key for the programs in it.
- **Auto Save** (Preferences › Save & Load, [preferences/save-and-load.md](../preferences/save-and-load.md)) is off by default. Every so many minutes (2 by default) it saves every document with unsaved changes, except a locked workflow and a new text with no file yet. Saving isn't an undo step, so Undo still takes a change back, and it can be saved again.

## Undo

There's one **global undo history**, as in Blender (`src/lib/app/undo.svelte.ts`). Ctrl+Z and Ctrl+Shift+Z undo and redo the most recent change, wherever it was made. Edit › Undo History lists the steps, newest first with *Original* at the bottom, and jumps to any of them.

A focused check box or radio (a header's display toggle) keeps only Space and Enter, which press it, and a radio its arrow keys; any other key goes to the area under the pointer's shortcuts, as it would after clicking a button.

A text field being typed in keeps Ctrl+Z for its own text, and every other key. A check box doesn't keep Ctrl+Z, nor does a tag field whose every change is a step, with nothing typed in it: there Ctrl+Z is the window's, undoing the tags. Those are a contact's Groups, a task's Tags, a post's Tags, an automation's triggers' At and From in its sidebar, and an asset's Tags (in a sidebar or the Resource Manager). A tag field in a form that isn't saved yet keeps Ctrl+Z, as a text field does: Add Container's Ports and Volumes, an SSH key's Hosts, a widget's tag control, and a phone's New Automation.

### What's a step

A step is a change the user makes to their data through the UI:

- **Edits to an open workflow:** adding, deleting, moving, linking, values, groups, the interface, assets, frames, muting, the name. Each workflow watches its document. Once an edit settles (when the pointer is let go after a drag, or after a short pause in typing), the change is one step, named from what changed: *Add Node*, *Delete*, *Link*, *Move*, *Change Value*, *Make Group*, and so on. A frame fitted round its nodes again doesn't name the step, so moving a node inside one is *Move*. A node's look is named as its menu item is: *Toggle Mute*, *Toggle Collapse*, *Toggle Unused Sockets*, *Toggle Node Preview*, *Rename Node*, *Change Colour*.
  - **Each operator is a step of its own,** as in Blender, however quickly the next follows: a key or a click (a menu item, a button) closes the step under way before it acts, so M then Ctrl+H are two steps. A drag, G, a slider and typing in a field are each still one step.
  - **Opening a workflow makes no step.** Frames fit round their nodes as the nodes are first measured, and a fit that changes nothing else isn't an edit: it's neither a step nor an unsaved change.
- **A canvas's notes, text and pictures:** adding, writing, colouring, sizing, moving, resizing and deleting them ([Notes](canvas-items.md#notes-on-a-canvas), [Text](canvas-items.md#text-on-a-canvas), [Pictures](canvas-items.md#pictures-on-a-canvas)).
- **Annotations:** a stroke drawn, an eraser's drag, and Delete Annotations, on a canvas and in the Node Editor, where they're edits to the workflow ([annotations.md](../annotations.md)).
- **Deleting a workspace:** undoing it puts the tab back where it was, with its areas, canvas notes and pictures, and shows it again if it was the one shown.
- **Engine operations from the Resource Manager, the Agents and Skills editors and other editors:** adding, renaming, moving and deleting catalogues; renaming or filing a workflow, open or not; changing, renaming or clearing an asset of a workflow that isn't open; every change to an agent (its pictures too).
  - Undoing a workflow's rename or filing writes the one before to the saved workflow, and an open one takes it as it took the change. Undoing an edit made in the node editor before it leaves the new name and catalogue, since the edit didn't change them.
  - A change to several things selected is one step ([Selecting many](area-header.md#selecting-many)), besides open workflows' own steps.
  - Changes to a prompt, a skill or a widget are steps of its draft ([Saving](#saving)). Typing in a template or instructions is one step once it settles.
  - Each is recorded with the operation that reverses it. A deleted catalogue comes back with its id, so its assets are in it again.

### What isn't

- **View state** (selection, zoom, paths into groups, areas and workspaces), as in Blender.
- **Runs and their results,** and anything a run did, such as a file a Save Text node wrote, or a change a workflow made through an operation node. The log shows those ([architecture/logging.md](../../architecture/logging.md)).
- **Changes to files** in the File Browser and the Text Editor, as in Blender's File Browser. Deleting asks first, and a text keeps its own undo while it's open. The Spreadsheet editor's changes are steps, though ([spreadsheet.md](../spreadsheet.md#editing)).
- **Saving,** as in Blender: undo changes the open workflow, and it can be saved again.
- **Locking and unlocking,** since undo would get round the confirmation.
- **Imports, Revert to Default and environment variables,** which ask first or are settings. An import is reset or removed from Preferences › Imports ([library/sharing/importing.md](../../library/sharing/importing.md#the-imports-list)).

### How it works

- **Undoing where you aren't looking** still works, as in Blender. Undoing an edit to a workflow no area shows changes that workflow, and the status bar says so: "Undo Move in “Text Basics”". Every undo and redo is named in the status bar for a few seconds, and one that takes more than a moment (a big calendar's deletion) says it's under way until it's done: "Undoing Delete Calendar…".
- **Pressed while one runs.** Ctrl+Z, Ctrl+Shift+Z, Edit's Undo and Redo, and a jump in Undo History pressed while an undo or redo is still running wait their turn and run in order once it's done, as keys wait in Blender while its undo holds the window: three Ctrl+Z during a slow undo undo three steps. The status bar counts them: "Undoing Delete Calendar… · 2 more waiting". If one fails, the message saying so says those waiting weren't done, and they're dropped rather than undo from the wrong place.
- **A step that can never go** is taken out of the history, so it doesn't hold back the steps before it, and the message says so: the engine refused it for good (the copy it would bring back from is gone, or its id has been taken) or what it changed isn't there. A failure that may pass, such as the engine not answering, keeps the step.
- **A change made meanwhile.** An edit made while an undo or redo runs isn't lost: its step goes after the one being undone, which can then be redone no longer, as after any new change. Undos and redos still waiting are dropped, since the change was made on what they'd have undone, and the status bar says so. A jump in Undo History under way stops there.
- **Steps of a workflow.** A workflow keeps its document as of the last step. A step is that document before and after, and undoing puts the earlier one back. Areas stay inside the groups they were in, where those still exist. Redoing a step that made a group and entered it (Ctrl+G) enters it again, as Blender's redo does, unless the area has gone elsewhere since. Undoing back to the saved version clears the unsaved-changes dot. A locked workflow's steps can't be undone or redone.
- **A change still being made.** An engine operation's step is pushed once the engine answers. So Ctrl+Z and Ctrl+Shift+Z first wait for the changes still under way, however the editor sent them, and for any those start once answered, up to two seconds in all, rather than undo the step before one.
- **On a wall display** each step shows a toast with Undo, and deletes ask first ([dashboard/wall-display.md](../dashboard/wall-display.md#taking-it-back)).
- **Limits.** 32 steps (Blender's default), and the oldest are forgotten once the steps keep more than 256 MB, as Blender's Undo Memory Limit does. A spreadsheet's step, for instance, keeps its file as it was ([spreadsheet.md](../spreadsheet.md#editing)). The latest step is always kept.
- **Lost on reload.** The history is kept in the editor's memory and is lost on reload, as Blender's is on quit. Closing a workflow drops its steps.
