# Area header

> Status: Implemented.

Every area has a header, a bar along its top laid out the same way in every editor. This page covers what's in it: the selector for what the editor shows and its browser, searching and filtering lists, selecting many things, the header's own options, and the footer some editors have along the bottom.

## The header's parts

- **On the left:** the editor-type menu; **Back**, while there's somewhere to go back to ([below](#back)); the editor's menus; then what makes something new, **New** or **Add** (a task, an event, a contact, a record, an automation, a post, Containers' Add); and the File Browser's New Folder before its Back, Forward, Up and Refresh.
- **In the middle:** what the editor shows, in the [data-block selector](#the-data-block-selector) with its pin beside it, or its [search and filter](#search-and-filter). The middle is centred on the whole header, whatever is beside it, so a browser stays in the same place; what's in the middle is centred together rather than leaning to one side.
- **On the right:** the editor's other actions and settings, then at the end the **toolbar's toggle** (T) and the **sidebar's** (N), in that order, as the regions lie. Every editor that has a toolbar or sidebar has its toggle (`HeaderToggles.svelte`). A toolbar the editor names its own way keeps its name: Lists, Tables, Folders, Calendars, Address Books, Places, Catalogues, List, Contents, Outline or Views.

**The Editor Type menu** is a mega menu, like Add Workspace ([Workspaces](workspaces.md#adding-a-workspace)), but since it has only the editor types it has no tabs. The six groups of Add Workspace's Editor tab are laid out in columns, every editor shown at once as in Blender's, with the area's own checked. A search over them is at the top and, where there's room, a panel at the side says what the editor under the pointer is for (`EditorTypeMenu.svelte`). The command palette lists the editor types too ([Command palette](commands.md#command-palette)).

**A narrow header.** When the header is too narrow for what it holds, nothing in it is squeezed. What sizes itself to the header (the search, the File Browser's path) narrows first. Then the header scrolls sideways, with no scrollbar, by the wheel or a middle-drag anywhere on it, as Blender's does, or by a drag on its empty space. Until then the middle keeps its place. Under 30rem wide, the header's Saved indicator keeps its icon alone (its words are still read out and in its tooltip), as on a phone. Meanwhile a control that only adjusts the view can fold into a button that opens it in a popover, as the thumbnails' size does ([file-browser/browsing.md](../file-browser/browsing.md#layout)).

**Switching an area's type** keeps the area's state for each type it has shown, so switching back restores it (Blender's space data).

An editor gives its header menus to `AreaHeader` (`menus`), which shows them as buttons and offers them on right-click too ([Context menus](commands.md#context-menus)).

## The data-block selector

Every editor that shows one thing at a time has the same selector in the middle of its header: Blender's `template_ID` (`DataBlockSelector`). The editors with one are the Node Editor, Layout Editor, Widget, Dashboard, Text Editor, Spreadsheet, Document Viewer, Image Viewer, Media Player, 3D Viewer, Video Sequencer, Timeline, Terminal, Chat, Prompts, Skills, Agents, Theme Editor, Sites, Docs, and the Task, Event and Contact editors. The top bar's project selector is one too.

From the left, it has:

- **The browser:** a button with the kind's icon. It opens a mega menu of what can be shown, searchable, with what can be made first ([below](#browsers)), centred under the whole selector and at least as wide. Right-clicking an item offers what right-clicking it in its editor's list offers, with **Rename** first where the name can be edited. Rename shows the item and selects its name in the field, to type over. What each offers:
  - workflows: Close (while open) and Delete Workflow…;
  - agents, skills and prompts: their list's menu;
  - chats: the Chats list's;
  - dashboards and widgets: their header menu's Duplicate, Mark as Asset and Delete (and for a widget in the Widget editor, Open in Layout Editor first);
  - tasks: the Tasks list's, without what acts on its rows (Open in Task Editor, Add Subtask, nesting, Rename);
  - texts: Save and Close;
  - terminals: Close.
- **The name,** in a field of one width everywhere, with a dot inside its end while there are unsaved changes. The field keeps room for the dot, so the name doesn't move. Edit it to rename: Enter keeps the new name, Esc puts the old one back. Some names are read-only: a text's (it's its file's, so renaming it would rename the file), a terminal's, a widget's in the Widget editor, and Home's dashboard's.
- **Save,** next to the name, for what's saved by hand: workflows, texts, widgets, prompts and skills. Records are saved as they change, and say so on the right instead ([Saving](saving-and-undo.md#saving)). A locked workflow has its lock button in Save's place.
- **The editor's own:** a temporary chat's Keep Chat (Blender's fake user), a terminal's folder.
- **New** (an icon while something is shown, labelled when nothing is), **Open** in the Text Editor, and **Close** (×) where what's shown can be closed: a workflow, a text, a terminal, a widget.
- **The pin,** last, in an editor that follows what's chosen elsewhere ([Editor types](editor-types.md#pinning)): Keep This Task, Event, Contact, Chat, Sequence or Text Here, highlighted while it's kept. Blender's Image Editor has its pin beside its selector the same way. On a phone the Task and Chat editors put it in their menus instead, so the header fits.

Prompts, Skills and Agents also have a list beside the selector, as Blender's Image and Text editors keep theirs beside the Outliner. The list is a second way to switch, and can be hidden (T).

Editors that show many things (Tasks, Database, Automations, File Browser, Resource Manager, Chats, Info) have their [search and filter](#search-and-filter) in the middle instead, after the File Browser's path.

### Browsers

A browser is Blender's data-block selector (workflows, chats, texts) made a mega menu, like Add Workspace (`DataBlockBrowser`).

- **Its tabs:**
  - **Create**: what can be made. Where there's only one thing, it's a tab that acts.
  - **Recent**.
  - the editor's own lists (a chat's **Pinned**).
  - **All**.
  - each **kind**, where two or more kinds have something: Workflows and Behaviours; Widgets, Layouts, Pages, Web Templates and Document Templates; a task's lists, a contact's address books; a viewer's Opened, Run Results and Resources.
  - **Assets**, where what it lists can be an asset: workflows, layouts, dashboards, agents.
- **Opening.** It opens on Recent (All where there's no Recent) with the search focused, so typing a name and Enter still switches. A search finds each thing once, however many tabs list it, and finds two things with the same name both. A browser that holds only some of what there is (the Chat editor's, the newest chats) searches in the engine as well, and shows what the engine found as it's given, words the names haven't too.
- **Order.** Recent is the editor's own order: the last saved, opened or used first. All and the kinds group what's catalogued by catalogue, with the catalogue's path as the heading and Unassigned last. What isn't catalogued goes under the editor's own headings, in its order (a chat's day, a task's list, an event's day, a viewer's Opened and Run Results), or under none.
- **The details panel** shows what's under the pointer: its picture where it's an image (the Image Viewer's), its description, kind and catalogue, and when it was last saved, where it has them.
- **Its size.** It's only as tall as what it holds, up to the mega menu's usual height, and scrolls past it. With tabs, it's as tall as its tallest tab, so showing another tab doesn't make it jump. Holding ten things or fewer, it's one list without tabs, as the Editor Type menu is: Create, the groups, then assets not among them, as wide and as tall as it needs; or what's missing ("No open texts"). The details panel has room beside a short list, but its text never makes the menu taller.
- **Icons.** Items show their kind's icon, the same one everywhere they're listed.
- **It follows what it lists,** as Blender's menus do. A browser opened before its editor has read the list shows the items as they come. An item that changes while it's open changes in place, and the highlight, the search and any open submenu are kept.

## Search and filter

Every list is searched and narrowed the same way, as Blender's Outliner, File Browser and Asset Browser are.

- **The search field** (`SearchInput`) is a magnifier, the query, and × to clear it. Esc clears it, and Esc again leaves the field. Typing in it never triggers the editor's shortcuts. In a header it has one width everywhere, sized to the header. At the top of a list it fills the row. A search the engine does (Chats, the Database) waits for typing to settle first.
- **The match** (`matches()` in `utils/search.ts`). Each word of the query, ignoring case and in any order, is looked for in what's searched, closely or loosely, as Blender's menu search does. A word matches:
  - a whole word;
  - the start of one;
  - anywhere in one;
  - the starts of several words ("ctc" finds Clear Temporary Chats);
  - a word with a typo: one typo from five letters, two from nine ("scheduel");
  - or its letters in order from a word's start ("svtxt" finds Save Text).

  So "clear chats" finds "Clear Temporary Chats".
- **The closest first.** Menus and pickers put the closest matches first (`ranked`): the Add menu and every menu's search, the node editor's toolbar, link-drag search, dropdowns, the icon picker and `/` in the chat. A whole word comes before the start of one, a word in the name before one in the description, and of those alike the shortest name first, so "text" lists Text before Save Text File.
- **Menus rank in tiers.** A menu's search (`popup-menu.ts`) ranks in tiers: how closely the words were found first; among those alike, the Add menu's basics and pictures (Utilities › Input, Math, Colour and Text, and Media's Image, Transform, Colour and Mix), what most workflows use; then a name that is the query; then the shortest. So "trim" lists Trim String before Media's Trim, which cuts video, and "range" Map Range before 3D's shader Range, while "string" still lists String first; and a name found only by a word's start never comes before another found whole. Lists keep their own order (their Sort By), and the search only narrows them, as Blender's lists do.
- **The engine matches the same way** where it searches for the editor or an agent (`matching.py`, the twin of `search.ts`): the task filter; List Nodes, closest first as the Add menu; and the Chats search, which finds a message's words as typed and only a title's loosely, since messages are too many to score.
- **The filter** (`FilterButton`) is one funnel button beside the search. It opens a panel of the editor's own filters, centred under it, which stays open while you change them (Esc or a click outside closes it).
  - While any filter narrows the list, the funnel is highlighted and says how ("Enabled", "Agents · Overdue", "2 conditions"), and the panel offers Reset.
  - Showing more isn't narrowing, so it doesn't count: the File Browser's hidden files, and **All Projects**, which also shows what's outside the window's project ([library/projects.md](../../library/projects.md#being-in-a-project)).
  - A choice of a few (Everything, Files, Folders) is a pill as wide as the panel.
- **Or in the header.** Each of these editors has the [view option](toolbar-and-sidebar.md#view-options) **Filters**: In a Menu (the funnel), or In the Header, where the filters themselves sit beside the search, as they did before the funnel. Set it in Preferences › Interface for every editor of a kind, in Editor Settings › View for one area, or with View › Filters in the Header. The funnel is the default everywhere but two editors:
  - Info, whose levels' counts say what the log holds, not only how it's narrowed, so they stay in sight;
  - Containers, whose one row of choices and their counts (Running, Paused, Stopped; In Use, Unused) say what's there, so they're shown beside the search.

  The Database's conditions are rows of fields, so they're only ever in the panel.

| Editor | Search | Filter |
|---|---|---|
| Tasks | Titles, notes and tags | Status (list view), assignee, due date, tag |
| Automations | Names, descriptions, triggers and workflows | All, Enabled, Disabled or Failing, with counts |
| Info | Messages, nodes and workflows | All or one kind, with counts; in the header by default |
| Chats | Titles and messages (the engine) | One agent's chats |
| Docs | Sections' words, then their meaning (the engine), in place of the page | None |
| Database | Each record's text (the engine), in Records | The conditions ([database.md](../database.md)) |
| File Browser | Names in the folder shown | Everything, Files or Folders; Hidden Files |
| Resource Manager | Name, description, tags, author, and what it is or where | All, Assets or Unmarked; Unused Only |

Item lists beside a selector (Agents, Prompts, Skills) and the node editor's toolbar have the search field at the top of the list, as Blender's lists keep theirs.

## Selecting many

The lists whose actions act on what's selected all select the same way, as Blender's File Browser does (`app/select-many.ts`). They are:

- the File Browser's and the Resource Manager's;
- the Agents, Skills, Prompts and Chats lists, the Automations table, the Tasks list and board, the Database's records, and the Layout Editor's components. In these, the one clicked last is shown beside the list (in the body, a Chat editor or the sidebar), and Alt+A or a click on empty space leaves it selected alone (`app/picking.svelte.ts`). The Layout Editor is the exception: there they select nothing, as the selected component is where Add puts the next ([layout-editor/the-editor.md](../layout-editor/the-editor.md)).

How they select:

- **Clicking.** A click selects one. Ctrl+click adds one or takes it away. Shift+click selects the range from the last one clicked (with Ctrl, added to what's selected). A selects everything shown, Alt+A nothing.
- **A box.** A drag from empty space draws a box that selects what it touches. Shift+drag adds what it touches, Ctrl+drag takes it away. Past the list's top or bottom, it scrolls. In a list with folders a drag on a row moves the row, so the box starts in the space around the rows.
- **Acting on them.** The right-click, the editor's menu, Delete, and a drag onto a folder or catalogue all take everything selected, and a change to several is one undo step. A right-click or a drag on something not selected selects it alone first. The sidebar says how many are selected.

## Header options

As in Blender, right-clicking a header (or View › Area, or right-clicking anywhere in an area) starts with the header's own options:

- **Show Header.** Hidden, the header leaves a small tab in the middle of the edge it was on; click the tab to show the header again. The editor's menus are still on the right-click while it's hidden.
- **Show Menus.** Off, the editor's menus (View, Select, …) fold into one button, to give the header's middle and right more room.
- **Flip to Bottom / Flip to Top.** The header moves to the bottom of the area, below the editor's toolbar, sidebar and body, and below its [footer](#footer) if it has one. Menus opened from it open upward. An Info editor along the bottom of the window reads better with its header there.

After them, **Swap Toolbar and Sidebar** swaps this area's two side regions ([Overlap and sides](toolbar-and-sidebar.md#overlap-and-sides)).

They're kept per area and editor type, like Editor Settings (`area.settings[type]`: `header_hidden`, `header_bottom`, `menus_collapsed`), and saved with the layout. They work on Home and in the pop-up window too, since they don't change the layout. Home's header starts hidden ([dashboard/home.md](../dashboard/home.md)).

### Back

**Back** shows after the editor-type menu, in the primary colour as Run is so it isn't missed, while the area has something to return to. That's when the area was taken over to show something ([Opening editors](editor-types.md#opening-editors)), or followed a link inside its editor (a linked group's Open shows its source workflow in the same node editor).

- Each press goes back one step, to the editor and the state it had then.
- An area remembers ten steps.
- Choosing another editor from the editor-type menu forgets them: the area is the user's again.

## Footer

Blender's footer region: a bar along the bottom of an area, for what an editor keeps at hand there. The Timeline and the Video Sequencer keep their transport and Frame in it, Blender's Playback Controls ([timeline.md](../timeline.md#layout), [sequencer.md](../sequencer.md#layout)).

- It's drawn by the window (`AreaFooter.svelte`), so it looks like a header and scrolls sideways as one does when narrow.
- Any editor can have one. An editor that does puts it after its body and offers **View › Footer**, which hides it and shows it again, leaving nothing behind when hidden, as Blender's does.
- It's kept per area and editor type with the header's options (`footer_hidden`), and shown at first.
- A header flipped to the bottom goes below it.
