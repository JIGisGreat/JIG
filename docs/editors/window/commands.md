# Menus and the command palette

> Status: Implemented.

This page covers the menus at the left of the top bar, what right-clicking shows anywhere in the window, the command palette that finds anything the menus can do, the window's own shortcuts, and What's New.

## Top bar menus

The top bar has four menus: JIG, File, Edit and Help.

### JIG

**JIG** is shown as JIG's word mark, its icon's letters (`app/JigMark.svelte`). It's Blender's menu under its logo, where About Blender is.

- **About JIG** opens a dialog with no title bar, only its close button. It has a small *About* over the word mark, large and centred, then:
  - what JIG is;
  - its version and build ([architecture/deployment/running.md](../../architecture/deployment/running.md#version));
  - its licence, the GNU AGPLv3 or later, linked to its text;
  - its **Source Code**, a link to where JIG's source is, and its **Notices**, links to its NOTICE and the editor's third-party licences, each opening in a new tab ([architecture/deployment/releases.md](../../architecture/deployment/releases.md#source-code));
  - the engine's address, Python and platform, and the settings and data folders.
- **Acknowledgements**, under them, opens a list of everything JIG ships and runs, and scrolls the dialog to it. It's grouped: the editor, the engine, inside the engine's packages, its database, the runtimes it installs, the programs its nodes run, the Docker image, and what it ships. Each entry has its licence and a link that opens in a new tab. Under a group, folded, is a compact list of the packages or libraries its entries use. It's one file, `app/acknowledgements.ts`, tested to hold every package the editor declares or bundles and every one the engine's lock installs, and drawn only once opened. The README's list is made from it (`npm run credits`).
- **Sign Out**, under it, ends this browser's session ([architecture/sign-in/sessions.md](../../architecture/sign-in/sessions.md#sessions)). It isn't there with sign-in off.

### File

**File** acts on the workflow in the node editor used last ([library/sharing/README.md](../../library/sharing/README.md)). It has:

- **Add** ([below](#file--add));
- **Open**: the saved workflows;
- **Import…**: a JIG file (a backup, a package, a workflow or a workspace), picked in the file dialog ([file-browser/file-dialog.md](../file-browser/file-dialog.md)). Dropping one from the computer onto the window does the same. The Import dialog shows what it holds first;
- **Export Workflow…** and **Export Workspace…**, to a file named in the file dialog;
- **Share Assets…** and **Export Backup…** ([library/sharing/exporting.md](../../library/sharing/exporting.md#backups-and-shared-packages));
- **Revert to Default**, on a changed default;
- **Restore Defaults…** (Preferences › Defaults).

### File › Add

**File › Add** makes anything JIG makes. Each is made as its editor's New makes it, and opened where Find Anything's result of its kind opens ([Opening editors](editor-types.md#opening-editors)). When the workspace in front has no area of such an editor at all (one it can't use, a text pinned to another, still counts) but another workspace has one it can use (not Home), the window goes to the first that does and opens it there, rather than turning an area of this one into it; on a phone or a wall display it opens as anywhere else. They're in groups:

- Workflow and Behaviour ([ai/agents/behaviours.md](../../ai/agents/behaviours.md));
- Agent, Skill, Prompt and Chat (with the pinned agent, or the first);
- Dashboard, Widget, Layout, Document Template, Page, Web Template, Site and Theme;
- Task (in the Inbox), Task List, Event (the next hour), Automation and Contact;
- Text, Image… and Font… (each picked in the file dialog), Collection, and Project, which the window is put in.

Each has its icon and says what it makes. The Resource Manager's New offers the kinds it lists from the same table (`app/add-menu.ts`), filed in the catalogue it shows. What needs more than a name to make (a workspace, a calendar, an address book, a database table) is made where it's kept.

### Edit

**Edit** has Undo, Redo, and the Undo History ([Undo](saving-and-undo.md#undo)); **Command Palette…** (F3), which opens the [command palette](#command-palette) as its keys do; **Dictate** ([Dictation](status-bar.md#dictation)) and **Record Voice Note** ([file-browser/previews.md](../file-browser/previews.md#voice-notes)); then **Preferences…**.

### Help

**Help** has **Docs**, JIG's docs from their map, and **Docs for This Editor**, the document of the editor under the pointer (or the one used last, while the pointer is over the top bar), each in a Docs editor ([docs.md](../docs.md#the-help-menu)); then **What's New** ([below](#whats-new)), where Blender has its Release Notes.

Right-clicking the top bar (anywhere but a tab or a field) offers the four menus as submenus, then Add Workspace.

## Context menus

Right-click opens JIG's menu or nothing, never the browser's. The exceptions are text fields and the Text Editor's text, which keep the browser's menu (copy, paste, spelling). Setup and sign-in have no menus, so they show none either.

- **On something with its own menu** (a node, a file, an asset or catalogue, a workspace tab, an area's header, an item in a [browser](area-header.md#the-data-block-selector)), that menu. Inside a menu, right-click never shows the browser's: an item with a menu of its own opens it over the first, and picking from it closes both.
- **On the top bar**, its menus ([above](#top-bar-menus)). **On the status bar**, what it shows ([Status bar](status-bar.md)).
- **Anywhere else in an area**, the editor's header menus as submenus (the node editor's View, Select, Add and Node; the File Browser's and Info's View), then Area: the [header options](area-header.md#header-options), split, maximize and close, or in the pop-up window only the header options. View's own Area submenu is left out there, so Area is offered once. In the node editor, Add and Paste from there work where you clicked.
- **By keyboard,** the context-menu key or Shift+F10 opens the menu of what has focus, as right-click there would, and its keys move through it ([forms.md](forms.md#keyboard)). Closed, any menu gives focus back to the button that opened it, or to what had focus, unless what was picked put it elsewhere. A right-click on something else than what had focus (a canvas, while a field elsewhere has it) sends focus back to nothing (`utils/focus_return.ts`).
- **One menu at a time** is shown, by the window (`context-menu.svelte.ts`).
- **Ctrl, Shift and Cmd** with the right button open no menu, since right-drags with them cut links and add reroutes.

## Command palette

**F3**, as Blender's menu search, or **Ctrl+K**, as most apps have it, opens one field over the window, centred near its top, that finds anything the menus can do.

- **Keys.** It works while you're typing too, except in a terminal, which keeps both keys for the programs in it. Pressing either key again closes it, as Esc does. So in a text F3 isn't Find Next, as it is in Blender's Text Editor: Ctrl+G finds the next and Shift+F3 the one before. On a Mac, Cmd+K is the palette's, not a text field's delete to the end of the line.

### What it finds

In this order:

- every item of the header menus of the area under the pointer (or the one used last, while the pointer is over the top bar), Area's included;
- then the top bar's JIG, File, Edit and Help, submenus' items by their own names. Each shows its icon, its shortcut, and the menus it's in (File › Open), which are searched too;
- then the window's own: on a canvas, its windows and notes, to [go to](canvases.md#getting-around-a-large-canvas); the other workspaces, to switch to; the other editor types, to change the area to (none over Home, which can't change); and Preferences' pages, to open it at one;
- last, **what's been made**, found by the engine's [Find Anything](../../architecture/operations/window.md#find-anything) once typing rests for a moment.

**What's been made** covers workflows, behaviours, agents, skills, prompts, dashboards, widgets, themes, fonts, images, chats, task lists, tasks, events, contacts, automations, projects and collections, and the pages of JIG's docs, by name, description and tags, in the window's project. Then folders and files by name: the folders the project points to and their files, or outside a project the files folder and every project's.

- It's grouped under each kind, the kind with the closest match first, five of each. Each shows its description, and a file its folder.
- Under a kind with more, a line says how many and the word that lists them (*2 more: type agent: to list them*).
- While the database can't be reached, a line under them all names the kinds that couldn't be searched (chats, events and contacts).

### Using it

- **Picking one** opens it where its list's Open does: a workflow in a node editor, an agent in the Agents editor, a task in a Task editor, an event in an Event editor, a collection in the Resource Manager, a theme in the Theme Editor, a font in the Resource Manager, a page of the docs in a Docs editor, a folder in a File Browser, and a file where the File Browser opens it (a text in a Text Editor, anything else shown in its folder). A project puts the window in it.
- **The highlight stays put.** It stays on its item as what's been made arrives under it, and moves to one under the pointer only when the pointer moves, not when the list changes under a still pointer. Enter doesn't run what was found for the earlier text while the engine answers for the new: pressed before the answer, it waits for it and runs what's highlighted then, unless the search has changed meanwhile.
- **Tab stays in it**, as in any dialog, and Esc gives focus back to where it was ([Keyboard](forms.md#keyboard)).
- **Narrowing.** A kind's name and a colon before the search (`agent: garden`, `file: notes`, `task list:`) finds that kind alone, fifty of it, by name while nothing follows, and says how many more there are. `commands:` finds only the menus' items. The name can be singular or plural, in the language shown or in English, so there's no sign to remember. A word that names no kind (`meeting: 3 pm`) is searched like the rest.
- **While the field is empty** it lists **Recent** first: the last 10 items picked, newest first, as Blender's search does, saved with the layout so they last. Then the rest in their menus' order: the area's, under its editor's name, the top bar's, Workspaces, Editor Types and Preferences. An item is the same in every area of its editor type, so one picked in a node editor is Recent in the next. What's been made isn't in Recent.
- **Typing** lists them closest first, by the [one matcher](area-header.md#search-and-filter). It draws at most 100 (of each group while the field is empty), and says how many more there are: the node editor's Add menu alone can hold hundreds.
- **Disabled items** are shown, greyed, and not run, so a command is found even when it can't be used now.
- **Read aloud as it's used.** The field is a combobox over the list, naming the option the arrows reach, and each heading's items are a group with its name. A status that isn't shown says how many were found and what was left out, as the lines under the list do.
- **What it acts on.** An item runs as picking it from its menu would, on the area it came from, whatever is under the pointer by then. The palette closes first, so a dialog the item opens isn't under it.

## Shortcuts

Shortcuts go to the **area under the pointer**, as in Blender.

- **Ctrl+S, Ctrl+Enter and Esc** also reach the node editor used last when the pointer is over another kind of area.
- **Esc with a pop-up open.** While a menu, pop-over, picker or dialog is open, Esc closes it and does nothing else, as Blender's closes only a pop-up: the editor under it keeps its selection, its Edit mode and its run. That holds for a picker inside a dialog: Esc closes the picker's list, and the dialog stays for the next press.
- **A middle click** pastes only into a text field it lands on. On Linux the browser would paste the primary selection into whichever text has focus, and pointing at another area doesn't move focus, so panning a node editor used to paste into a Text Editor.

The window's own shortcuts:

| Keys | What they do |
|---|---|
| `Ctrl+Z`, `Ctrl+Shift+Z` (or `Ctrl+Y`) | Undo and redo, except in a text field, which keeps its own |
| `Ctrl+Space` | Maximize the area under the pointer, or restore the layout |
| `Ctrl+Alt+Space` | Show the area [full screen](workspaces.md#full-screen), or return |
| `Ctrl+PageUp` / `Ctrl+PageDown` | Switch workspaces |
| `F3` or `Ctrl+K` | Open the [command palette](#command-palette) |
| `Alt+Q` | Open the [Quick Menu](../preferences/interface.md#pies) round the pointer, except in a text field |
| `Ctrl+Shift+Space` | Start and stop [dictation](status-bar.md#dictation) |

## What's New

> Status: Implemented (`src/lib/app/whats-new/`).

What's New is a window over the workspace, as Preferences' pop-up is, with what each release brought, back to the first test build, so anyone can scroll back through what was added.

- **Grouped by version,** newest first, each headed *Version 0.4*. Within a version there's **a section for each release**, newest first, holding the test builds that led to it: *JIG 0.3.0* is 0.3's three test builds and its release, and a patch (*JIG 0.4.1*) has its own section beside its line's `.0`. A version not yet released has one section, named after its newest build (*0.5 test build 1*) until the release is tagged.
- **A section is an accordion.** Its header has its title, **New** if any of its builds is new, and its date: the release's, or before the release, the newest build's (*This build* while it has none). Opened, it shows the release's line about it, if it has one, then its builds' items together, **grouped by domain**, the newest build's first within a domain. Each item is an icon, a title and a sentence or two, with **Open** for the editor it's about where there is one.
- **Which sections are open.** The newest opens by itself, with any marked New; every other is closed.
- **Domains** come in a fixed order: Window & editors, Nodes & workflows, AI & agents, Images, Video & audio, 3D, Documents & data, Dashboards & widgets, Tasks, calendar & mail, Library & sharing, Account & system (`DOMAINS` in `notes.ts`).
- **Done** closes it.
- **It opens by itself after an update,** once the layout loads, when an entry is newer than the newest one seen, and marks those **New**. Help › What's New opens it at any time.
- **The newest seen** is kept with the layout (`whats_new`), so it's the user's, not the browser's. A new install has seen everything, so it opens on nothing until its next build: its layout is the one the engine writes at first start, which the editor hasn't saved yet (no `interface`). A layout from v0.1, which had no What's New, has seen up to `v0.1.0`.
- **Builds' tags.** A test image keeps its version between builds ([deployment/running.md](../../architecture/deployment/running.md#version)), so entries are named by their builds' tags, ordered as the release scripts make them: a line's test builds, then its releases, each patch's test builds (`v0.4.1-test.1`) after the release before it, then the next line's (`order.ts`).
- **The entries are a table in the editor** (`notes.ts`), translated as the rest of the window is. Each build keeps its own entry there, by its tag, and `order.ts` gathers them into releases. A change a user would notice adds an item, with its domain, to the next build's entry ([CHECKLIST.md](../../../scripts/CHECKLIST.md)). The entry is dated as the build is tagged, and the release scripts refuse a tag without one ([scripts/release/README.md](../../../scripts/release/README.md#cutting-a-test-build)).
