# Toolbar and sidebar

> Status: Implemented.

Every editor has Blender's two side regions: a **toolbar** on one side and a **sidebar** on the other. The window draws them, so they look and behave the same everywhere (`EditorToolbar.svelte`, `EditorSidebar.svelte`). This page covers the two regions, how they overlap the editor and which side each is on, editing a page's fields in the sidebar, and the Editor Settings and view options every sidebar ends with.

## The two regions

- **The toolbar** (T) is the tool or list region on the left, or on the right when [swapped](#overlap-and-sides). It holds, for example, the node editor's tools, the Text Editor's and the Document Viewer's outlines, the Resource Manager's catalogues, the agents, skills and prompts, the File Browser's places, the task lists, the database's tables, and the Sites editor's views.
- **The sidebar** (N) is on the right, or on the left when swapped. It has the editor's own tabs (the node editor's Node and Workflow, an agent, a task, a record), then **Docs**, the editor's own document ([docs.md](../docs.md#the-docs-tab)), and **Editor Settings**, which every editor has. An editor with nothing else to show there (Info, the Terminal, Chats, Preferences) has a sidebar with only those two, opening at Editor Settings.
- **The sidebar's tabs are a column of icons** down its left edge, whichever side it's docked on, as Blender's Properties editor has them; under a language written right to left, down its right edge. The editor's tabs come first, then Docs and Editor Settings as a group of their own below a gap.
  - Each icon's tooltip names its tab, and a header at the top of the sidebar names the tab shown, with Close at its end.
  - A narrow sidebar or a larger Resolution Scale never crowds it, and on a phone its icons grow to be tapped.
  - To the keyboard it's one set of tabs: Up and Down move along it, and Home and End go to its ends, each showing its tab.
  - An editor gives each of its tabs an icon (`SidebarTab`), its own icon for the same thing where it has one.
- **Opening and sizing.** Both are toggled from View and from the end of the header's right side, the toolbar's toggle then the sidebar's ([Area header](area-header.md#the-headers-parts)). Drag a region's inner edge to resize it, or double-click the edge for the usual width. The width is kept per area and editor.
- **A small area.** Each region keeps its width whatever the area's size, as Blender's do. **In an area too small for them they're hidden**, as Blender's are, and shown again when the area grows (by resizing it, joining it or widening the window). Whether they're open (T, N) doesn't change.
  - The toolbar is fitted first, and the sidebar in what the toolbar leaves, as Blender lays out its tool region before its sidebar.
  - A region fits when it leaves the editor's body at least 15rem (`MIN_BODY_REM` in `region-fit.svelte.ts`). Blender's leave the body nothing, but its regions are strips of icons and ours are lists and forms.
  - A hidden toolbar does nothing when T opens it, as in Blender.
  - **A hidden sidebar leaves a hint**, a thin strip at the area's edge with a button to show it, so it's never gone without a sign. The button, or N over the area, shows it **over the body**, as an overlapping one is, until it's closed or the area fits it again (`sidebarOver`, for the session). N then closes it, as ever. Blender leaves N doing nothing there ([departures](departures.md#departures-from-blender)).

## Overlap and sides

These are Blender's **Region Overlap**, and its regions' **Flip to Left / Flip to Right**, set for both regions at once.

- **Overlap.** The toolbar and sidebar are see-through, blurring what's behind them, which is the area's [background](backgrounds.md) where nothing else is.
  - How opaque and how blurred they are is set by **Opacity** (72%) and **Blur** (8 px). These show while Overlap is on, and are set at the same levels as Overlap: for every editor and for each kind in Preferences › Interface, and for an area in its Editor Settings, each following the level under it. The Agents editor's form sits on the same panel ([agents.md](../agents.md#body)).
  - In the **Node Editor** and on a [canvas](canvases.md#the-canvass-toolbar-and-sidebar), the regions also float over the canvas instead of pushing it aside, as Blender's do over its 3D Viewport: the canvas runs under them and shows through. Other editors' bodies are lists and forms that would be hidden under them, so there the regions keep their room.
  - An editor whose body runs under them sets `overlaps` in `editors.ts`. What floats at its body's edges moves clear of them: each region over the body sets `--region-inset-left` / `--region-inset-right` on its row, which the node editor's zoom buttons, minimap and attribution, and a canvas's, follow.
- **Sides.** Swapped, the toolbar is on the right and the sidebar on the left; their borders and resize edges move with them. Under a language written right to left the area mirrors, the toolbar at its right and the sidebar at its left, and swapping swaps those ([i18n/language.md](../../architecture/i18n/language.md#right-to-left)).

Both are set at three levels, as backgrounds are: **Preferences › Interface › Editors** for every editor, then for each editor type ([preferences/interface.md](../preferences/interface.md#editors)), then an area's **Editor Settings › View › Toolbar and Sidebar**. Each level offers the one under it first (`Preferences (Off)`). The area's header menu has **Swap Toolbar and Sidebar** too. They're saved with the layout: Preferences' under `interface` (`regions`, `editor_regions`), and an area's in its Editor Settings (`regions`).

The regions do it themselves (`regionsFor(area)` in `interface.svelte.ts`), so an editor needs nothing for it. But it must keep them as direct children of its body's flex row: swapping is CSS `order`, and running under them is a negative margin the size of the region.

## Select to edit

An editor that shows one item's page and edits its fields in the sidebar (the [Task](../task.md#layout), [Event](../event.md#layout) and [Contact](../contact.md#layout) editors) lets you edit a field from where it's shown, as most task tools do.

- **Clicking** the title, the status, a date or another field on the page opens the sidebar if it's closed, on the editor's own tab rather than Docs or Editor Settings. It scrolls to that field there and focuses it, its outline glowing once: a text field takes the caret, and a picker takes the focus (Enter or Space opens it).
- **Each such field** shows a faint wash on hover and is in the Tab order, where Enter or Space does the same. A link or button inside the page keeps doing what it does, and dragging across a field's text selects it. A field that can't be changed (an item its server lets only be read) does nothing.
- **One attachment** does it for all three editors (`app/edit-in-sidebar.ts`): the page's field is `edit(key)`, and the sidebar's is the element marked `data-field`.

## Editor Settings

Editor Settings are the settings for this area's editor. They're kept with the area for each editor type it shows (`settings` on the area in the layout, beside its editor state).

- **The editor's own** settings come first, where it has any: the node editor's Reuse Cached Results.
- **View**, at the bottom, is what the editor looks like here:
  - first the editor's [view options](#view-options), where it has any;
  - then **Background**, which every editor has: this area's [background](backgrounds.md), which by default follows Preferences › Themes. The Dashboard editor is the exception. Its background belongs to the dashboard, the same in every area, so its View has the dashboard's background instead ([dashboard/dashboards.md](../dashboard/dashboards.md#background));
  - then **Toolbar and Sidebar**, this area's Overlap and Sides ([above](#overlap-and-sides)).

## View options

View options are what an editor looks like, apart from its background and regions. Snap to Grid is one too, since it goes with the grid.

| Editor | Options |
|---|---|
| Node Editor | **Grid**, on; **Snap to Grid** (Shift+Tab), off |
| Text Editor | **Line Numbers** and **Word Wrap**, on |
| File Browser | **Display** (List, Tree or Thumbnails), **Thumbnail Size** (16, 32, 64, 128 or 256 px; 128), **Sort By** (Name, Date Modified, Size or Type), **Reverse** and **Hidden Files** (H), off |
| Resource Manager | **Display** (Thumbnails or List), **Thumbnail Size** (64), **Sort By** (Name, Type, Catalogue, Users or Date Modified) and **Reverse**, off |
| Chat | **Message Boxes**, Solid or See-through; while See-through, **Message Opacity** (72 %) and **Message Blur** (8 px); **Message Outlines**, off ([chat/chat-editor.md](../chat/chat-editor.md#conversation)) |
| Tasks | **Display**, List or Board |
| Canvas | **Grid**, on; **Minimap**, off ([the canvas's header](canvases.md#the-canvass-header)) |

- **Two levels.** They're set in **Preferences › Interface › Editors**, under Per Editor, for each kind of editor ([preferences/interface.md](../preferences/interface.md#editors)), then in an area's **Editor Settings › View**, which offers Preferences' value first (`Preferences (On)`). There's no level for every editor, since each kind has its own options.
- **The editor's header menus and keys set the area's own:** View › Grid, the Node Editor's Shift+Tab and magnet, the File Browser's H, the Tasks header's List and Board, the thumbnails' slider. Editor Settings puts it back to Preferences'.
- **Saved** with the layout: Preferences' under `interface` (`editor_view`), and an area's in its Editor Settings (`view`).
- **For an editor's code.** An editor lists its options in `editors.ts` (`view`) and reads them with `viewFor(area)` (`interface.svelte.ts`). Preferences and Editor Settings draw them from that list (`ViewFields.svelte`), so a new option needs nothing else. An option is a switch, a choice, or a whole number in a range. A level over another shows the option as its own value or as what it follows, with a button back to that once it's set. An option that does nothing without a switch (`needs`) shows only while that switch is on.
- **Not view options:** what an editor shows (the folder, the task list, the filters) and whether its toolbar and sidebar are open. These stay its own state, kept per area, since they aren't how it looks.
- **Older layouts** kept these options in each area's editor state. They move into its Editor Settings when the layout is read, and those still at the editor's default are dropped, so they follow Preferences.
