# Editor types

> Status: Implemented.

Editors are the kinds of view an area can show. Each is registered in `editors.ts` (its name, icon, status-bar hints and keymap) and drawn by its own component. The window knows nothing else about them, so adding an editor doesn't change the window ([architecture/overview.md](../../architecture/overview.md#the-editor)).

This page lists every editor type and the program each follows, then says how editors follow what's chosen elsewhere and what happens when something opens in another editor.

## Every editor

| Editor | Status | Shows | Follows |
|---|---|---|---|
| [Node Editor](../node-editor/README.md) | Implemented | A workflow's graph | Blender's Node Editor |
| [Resource Manager](../resource-manager.md) | Implemented | Everything made in JIG, and the asset library | Blender's Asset Browser |
| [Agents](../agents.md) | Implemented | Agents: their settings, and what their model costs to run | Open WebUI's Workspace |
| [Skills](../skills.md) | Implemented | Skills: their instructions, tools and files | Open WebUI's Workspace |
| [Prompts](../prompts.md) | Implemented | Prompts: their template, variables, and a form to try them | Open WebUI's Workspace |
| [Info](../info.md) | Implemented | The activity log | Blender's Info |
| [Preferences](../preferences/README.md) | Implemented | Settings | Blender's Preferences |
| [Chat](../chat/README.md) | Implemented | One conversation with an agent, with the list of chats beside it | Open WebUI |
| [Tasks](../tasks.md) | Implemented | Task lists | Todoist, and Linear for tracking work |
| [Task](../task.md) | Implemented | One task: its notes, subtasks, chats, runs and history | Todoist, and Linear for tracking work |
| [Automations](../automations.md) | Implemented | Workflows that run on their own, and their runs | Home Assistant's automations |
| [Calendar](../calendar.md) | Implemented | Everything dated: events, tasks' due dates, automations' runs | Google Calendar |
| [Event](../event.md) | Implemented | One event: its description, attendees, occurrences, runs and history | Google Calendar |
| [Contacts](../contacts.md) | Implemented | Address books and contacts | Google Contacts |
| [Contact](../contact.md) | Implemented | One contact: who they are, their details, notes and history | Google Contacts |
| [Mail](../mail.md) | Implemented | Mail: folders, messages and writing them | Thunderbird |
| [Database](../database.md) | Implemented | The database's tables and records, and SurrealQL | Blender's Spreadsheet |
| [Dashboard](../dashboard/README.md) | Implemented | A grid of workflow forms, widgets and editors; Home | Home Assistant's dashboards |
| [Layout Editor](../layout-editor/README.md) | Implemented | One widget's components, data sources and bindings, live | Appsmith |
| [Widget](../layout-editor/the-editor.md#a-widget-area) | Implemented | One widget, working, without a dashboard | Appsmith |
| [Theme Editor](../theme-editor.md) | Implemented | One theme: what it sets, and the design system's components drawn in it | Blender's Preferences › Themes |
| [Sites](../sites/README.md) | Implemented | A site's pages and posts: addresses, visibility, templates, and writing posts | WordPress's Pages and Posts |
| [File Browser](../file-browser/README.md) | Implemented | Folders and files | Blender's File Browser |
| [Text Editor](../text-editor/README.md) | Implemented | A text file (a prompt's or a skill's too) | Blender's Text Editor |
| [Docs](../docs.md) | Implemented | JIG's own documentation | The Blender Manual's site |
| [Spreadsheet](../spreadsheet.md) | Implemented | A spreadsheet file, viewed and edited | LibreOffice Calc |
| [Document Viewer](../document-viewer.md) | Implemented | A PDF, DOCX, ODT, RTF or EPUB, beside any other editor; a DOCX or ODT edited as Markdown and written back | A browser's PDF viewer |
| [Image Viewer](../image-viewer.md) | Implemented | A picture file, an image resource, a run's image result, or the image a Preview showed last | Blender's Image Editor |
| [Media Player](../video-player.md) | Implemented | A video or sound file, a run's Media result, or the Media a Preview showed last | Blender's Movie Clip Editor |
| [3D Viewer](../3d-viewer.md) | Implemented | A 3D file, a run's geometry result, or the geometry a Preview showed last | Blender's 3D Viewport |
| [Video Sequencer](../sequencer.md) | Implemented | A sequence's strips in video and audio channels, edited by hand, and its Preview | Blender's Video Sequencer |
| [Timeline](../timeline.md) | Implemented | The sequence the Video Sequencer used last shows: its range, a transport, its markers and the frame played to | Blender's Timeline |
| [Terminal](../terminal.md) | Implemented | A shell on the engine's host | VS Code's terminal |
| [Containers](../containers/README.md) | Implemented | Docker's or Podman's containers, images, networks and volumes on the engine's machine | Portainer |

- **No longer offered.** An editor marked `retired` in `editors.ts` is left out of the Editor Type menu, Add Workspace, the command palette, and a canvas's or a dashboard's windows. It's kept, though, so an area saved with it still shows it. [Chats](../chat/chats-list.md), the list of chats in an area of its own, is one: the Chat editor's list (T) does its job. A phone's Chat tab is still one ([On a phone](phone.md)).
- **What each follows.** The window, and every editor Blender has, copy Blender. An editor Blender doesn't have follows the program in the table wherever its document is silent, just as Blender is followed elsewhere. Its document names that program, and a deliberate departure goes in the document's *Departures from* table for it. The programs are chosen because they're what users of that kind of editor already know. They're credited for their ideas, not copied in code.
- **Every editor follows the same plan:** a header (type menu, menus, what it shows, actions); T and N panels where they help; data read and changed only through engine operations, so what the editor does, a node can do ([architecture/operations/README.md](../../architecture/operations/README.md)); its state saved per area; and a document that lists the nodes matching its actions.
- **On a wall display** each type is everyday, view-only, or a notice in its place, as `wall` in `editors.ts` says ([dashboard/wall-display.md](../dashboard/wall-display.md#editors-on-a-wall)).

## Pinning

Some editors show the *active* thing, chosen in another editor, and can be **pinned** to a thing of their own instead:

| Editor | Shows | Pinned by |
|---|---|---|
| Chat | The chat chosen in a Chats list | Keep This Chat Here |
| Task | The task chosen in a Tasks editor | Keep This Task Here |
| Event | The event chosen in a Calendar editor | Keep This Event Here |
| Contact | The contact chosen in a Contacts editor | Keep This Contact Here |
| Timeline | The sequence of the Video Sequencer used last | Keep This Sequence Here |
| Text Editor | The file opened last from elsewhere (a File Browser, a skill's SKILL.md) | Keep This Text Here |

A Text Editor kept on its own text leaves the next file opened to another Text Editor, or to one opened as Preferences says. The pin is beside the [data-block selector](area-header.md#the-data-block-selector).

## Opening editors

Many things show something in another editor: a chat from the Chats list, a workflow from the File menu, anything made from File › Add, an automation or the Resource Manager, an agent from a chat, a text from the File Browser, a terminal from Open Terminal Here, a question's Go to Chat.

When the workspace has an editor of that type, it's shown there (in the one used last). When it has none, **Preferences › Interface › Open Editors** says what happens (`open-editor.svelte.ts`), as Blender's *Temporary Editors* setting does for its render and file windows:

- **Swap Area** (the default): the area you were using (the one under the pointer, else the largest) becomes that editor, and its header shows **Back** to return to what it showed ([Back](area-header.md#back)).
- **Pop-up Window:** the editor opens over the window, as Preferences does. **Done** closes it, and **Move to Area** puts it in the workspace instead, as a swap with Back. Its state for each editor type lasts the session.
- **Ask:** a small dialog offers Swap Area or Pop-up Window, with **Don't ask again**, which changes the preference.

Some places work differently:

- **On a canvas** the preference doesn't apply. Something with no editor there opens in a new window of that editor beside the one in use (the one under the pointer, else the one in front), and the view goes to it. Something already shown in a window is panned to when it's out of view. The pop-up's Move to Area is **Move to Window** there.
- **On a phone** it doesn't apply either. The editor's own tab is shown and becomes that editor (a chat in the Chat tab), else the tab shown does, with Back ([On a phone](phone.md)).
- **On a wall display** nothing opens elsewhere, since there's no window round it. Something is shown only in an area widget of that editor on the wall, and otherwise not at all, and items that only open something elsewhere (Open in…, Show in…, Go to…) aren't offered ([dashboard/wall-display.md](../dashboard/wall-display.md)).
- **On Home**, whose one area can't be swapped, it's always the pop-up window, and Move to Area is off ([dashboard/home.md](../dashboard/home.md)). The same goes from inside an area widget, whose area can't be swapped either.
- **An editor in a widget** counts as one of the workspace's, after the workspace's own areas, so a text opened from a File Browser can go to the Text Editor on Home. But a dashboard is never shown in a widget's Dashboard editor from elsewhere: a widget is part of its dashboard.
- **A task double-clicked** in a Tasks editor always opens in the pop-up when no Task editor shows it, since you were browsing that list ([task.md](../task.md#opening-it)). So does an event double-clicked in a Calendar editor when no Event editor shows it ([event.md](../event.md#opening-it)), and a contact double-clicked in a Contacts editor when no Contact editor shows it ([contact.md](../contact.md#opening-it)).
- **A workflow** can show something the same way with the Show node, in the window its run was started from ([architecture/operations/window.md](../../architecture/operations/window.md#show)). An automation's run has no window, so it never changes what the window shows; it offers it in [the tray](tray.md) instead.
