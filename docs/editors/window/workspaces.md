# Workspaces and areas

> Status: Implemented.

A workspace is a named layout, like Blender's Layout, Shading and Scripting tabs. Each one is split into areas, and each area shows an editor. This page covers the workspace tabs, saved workspaces, and how areas are split, joined, swapped and maximized.

## Workspaces

The top bar has, from left to right:

- the **JIG**, **File** and **Edit** menus ([Menus and the command palette](commands.md#top-bar-menus));
- the workspace tabs;
- at its right, the **project selector**, where Blender has its scene selector. It shows the window's project (*No Project* outside one), and lets you browse projects, rename one, make one with New and leave one with ×. It's framed as one group ([library/projects.md](../../library/projects.md#being-in-a-project)).

A line sets the menus and the selector apart from the tabs. When the tabs don't fit, they scroll sideways between them, as a header does: by the wheel, the middle button, or a drag on their empty space. The strip fades at an edge with tabs past it, and a button at its end lists every workspace, to go to any. A long name is cut short at 12rem, its tab's tooltip and the list giving it whole.

### Adding a workspace

- **+** opens **Add Workspace**, a mega menu like the node editor's Add ([node-editor/editing.md](../node-editor/editing.md#placing-nodes)): its tabs down the side, the chosen tab laid out whole, a details panel saying what the item under the pointer adds, and typing searches everything.
- Its **Editor** tab lists the editor types in six groups: Build, AI, Organize, Data, Media and System. Editor types are grouped this way everywhere they're listed (`src/lib/app/editor-groups.ts`). Choosing one makes a workspace of one area of that editor, with the editor's name and icon.
- Its **Canvas** tab lists **New Canvas**, an empty [canvas](canvases.md), then the [saved](#saved-workspaces) canvases by catalogue. With none saved, a click on the tab makes one.
- **Duplicate Current** copies the current workspace at a click. When you point at a tab that acts at a click, it shows one item that does the same (**New Canvas**, **Duplicate Current**), so the tab is never found empty.
- Its **Workspace** tab lists the tiled [saved workspaces](#saved-workspaces), imported ones among them, in a group per catalogue (Unassigned last), each with its icon. The ones JIG ships are saved workspaces too, in the **Workspaces** catalogue: Chat, Tasks, Automation, Resources, Workflows, Agents, Layouts, Sites, Database, Files and Terminal, which a new install opens with, and **Calendar**, **Contacts**, **Mail**, **Images**, **Media** and **3D**, which it doesn't, kept here to add when wanted. The Canvas tab has JIG's **Canvas**, a canvas with a chat, a node editor and a note on it.
- Add Workspace opens on the tab shown last. Right-clicking the bar offers **Add Workspace…**, which opens it at the pointer.
- A new workspace goes at the end, beside +, as in Blender.
- The shipped workspaces aren't code. They're default files the engine ships (`engine/jig/defaults/workspaces/`), seeded as the user's own saved workspaces, assets by JIG under CC0 ([library/sharing/defaults.md](../../library/sharing/defaults.md)); Essentials offers them too, as they shipped. Saved, seeded and imported workspaces are kept in `data/workspaces/` ([library/assets.md](../../library/assets.md#kinds)).

### Working with the tabs

- **Rename** a tab by double-clicking it, or F2 on it.
- **Move** a tab by dragging it between two others. A line shows where it will land, as a multi-input socket shows where a link goes.
- **Right-click** a tab to rename it, choose its icon, duplicate it, convert it to a canvas, save it ([below](#saved-workspaces)), move it or delete it. Delete is an undo step: Ctrl+Z puts the tab back where it was, with everything in it.
- While the tabs run off the screen, a tab being renamed or given an icon stays in view. Its name field takes its place inside a slot that stays put, so the strip isn't rebuilt, and the strip moves only as far as it must to show the tab whole (`tab-in-view.ts`).
- The page behind the window never scrolls, so a dialog's lock on it changes nothing. In Firefox that change used to rebuild the page, sending every scrolled strip and list back to its start.
- **Icons.** A tab shows its workspace's icon before the name, in the icon's colour. Both are chosen with **Icon…** in the tab's menu, which also has No Icon ([Icons](forms.md#icons)). The shipped workspaces come with icons, which a tab added from one keeps. A copy keeps the original's icon, and an exported workspace carries it. Home's icon is always the house.
- **Home** is always the first tab. It shows the user's chosen dashboard in one area that can't be split, joined, swapped or changed, and its tab can't be moved, renamed or deleted ([dashboard/home.md](../dashboard/home.md)). A layout without Home gets it when it's loaded.
- **Ctrl+PageUp** and **Ctrl+PageDown** switch workspaces. However it's gone to (the keys, the list, the palette), the tab shown is scrolled into view whole.
- **By keyboard** the tabs are one Tab stop, the workspace shown; Left and Right go to the one beside it, Home and End to the first and last ([Keyboard](forms.md#keyboard)).
- A new install starts with Home and the shipped workspaces marked `startup`, in their `order`, written into `config/layout.json` on first start. Their names are put in the language shown as the window first loads that layout (`layout/shipped-names.ts`), and from then on they're the user's names, never translated again. Home's name is always the language shown, since it can't be renamed. Each tab remembers its saved workspace, so **Update Saved Workspace** keeps a changed one.
- **Unsaved changes.** A tab shows a dot when one of its editors shows a workflow or text with unsaved changes, so you don't miss them from another workspace. With several, it shows how many; hover for their names. Other tabs leave out what the active workspace already shows, so a mark on another tab always means something you can't see.

### Several windows

The layout is one for every browser tab and phone signed in. Each keeps its own view as it changes and saves it, and takes up the others' saves before its next one, so two tabs (or a desktop and a phone) never drop each other's changes ([saving-and-undo.md](saving-and-undo.md#saving)).

### Saved workspaces

> Status: Implemented: saving, updating, adding from + and the Resource Manager, renaming and deleting with Undo, and a preview drawn from the layout.

A workspace can be saved as a copy, the `workspace` kind of [asset](../../library/assets.md#kinds), to add again later or to share. It's a copy, not the tab itself: a live link would make every drag of a pane change a shared file.

- **Save Workspace…**, on a tab's right-click and in a canvas's View menu ([The canvas's header](canvases.md#the-canvass-header)), asks for a name. The tab's name is filled in to start with, and a name that's taken gets `.001`. It saves a copy of the workspace: its name, icon, and area tree or canvas, with each area's editor state but not its content view state, which an export leaves out too ([library/sharing/exporting.md](../../library/sharing/exporting.md#what-exports-leave-out)). The engine strips that out. Undo deletes the copy. Home isn't saved.
- **The tab remembers** the saved workspace it was saved as or added from (`saved` on the workspace in the layout). While that saved workspace still exists, the tab's menus offer **Update Saved Workspace**, which writes the layout again from the tab, keeping the saved workspace's name, catalogue and asset metadata. Undo writes back what it was.
- **Adding one.** + lists every saved workspace, asset or not ([above](#adding-a-workspace)). The [Resource Manager](../resource-manager.md) lists them as Workspaces: double-click one, or drag it onto the workspace tabs, to add it as a tab. Its catalogue, Mark as Asset and its metadata are set in the Resource Manager, as every kind's are, and its preview can be drawn from its layout ([library/assets.md](../../library/assets.md#previews)).
- **Renaming and deleting.** Right-clicking a saved workspace in + offers **Rename…** (a dialog; a name that's taken gets `.001`) and **Delete Saved Workspace**. Delete acts at once, since Undo can bring it back. The Resource Manager renames one in its sidebar, and deletes it as it deletes every kind, asking first. Each is an undo step, and undoing a delete makes it again with the same id. Tabs added from a saved workspace keep their own names and layouts. A tab that remembers a deleted one stops offering Update until it's back.

### A layout that can't be read

> Status: Implemented.

The saved layout is a file, and a hand edit, a newer JIG's file or a half-finished write can leave it wrong. The window never locks up on one, and never saves over one without keeping it first.

- **Mended.** Loading reads what it can. A workspace that isn't one, or has no tree or canvas, is dropped or given an Info area (so there's a way to add areas); a split missing a part is its other part; an area showing an editor this JIG hasn't (a newer one's) shows Info; two workspaces, areas or windows with one id are given their own; a maximized area that isn't there is let go. Trees are walked with a stack, so the window reads a tree of any depth the engine serves (see *Served*).
- **Not usable.** A file that isn't JSON, a `version` this JIG doesn't read (a newer one's), or no workspace left gives way to the **startup set**, the workspaces a new install starts with (Home first), as the engine ships them (`GET /api/layout/startup`), not a stand-in.
- **Kept first.** Whenever anything was mended, dropped or replaced, the file as it was is copied beside it as `layout.json.bad` (then `.bad-2`, and so on, never writing over an earlier one), and a notification says so. The engine does the same when the file can't be parsed at all. If the copy can't be made, nothing is saved over it.
- **One area breaking.** An editor that throws as it's drawn (a saved document it shows is damaged) fails in its own area, with **Try Again** and **Show Info Instead** (not on Home's area, which can't change), and the rest of the window works.
- **Served.** The engine caps how deep a layout nests: it refuses to save one nested past 400 levels of JSON, and a saved file nested deeper is kept aside as one that can't be parsed, as one that deep can't be served again.

## Areas

Each workspace is divided into areas by splitting them.

- **Resize** two areas by dragging the line between them, or Tab to it and use the arrow keys: 5% a press, 1% with Shift, Home and End as far as they go. An area is never made narrower or shorter than 6rem, so its header and lists stay readable.
- **An area keeps its place**, as Blender's keeps its view per workspace. Leave a workspace and come back, maximize an area and restore it, or bring a canvas's window back into view, and each list, text and page in it is scrolled where it was. The Node Editor's view and the Image Viewer's zoom and pan are the area's state, saved with the layout. Other scrolling is kept for the session in the editor and put back once the content is there, unless you scroll, click or type first (`area-scroll.ts`).
- **Right to left.** Under a language written right to left, the areas keep their places, as a saved layout is the same in any language; what's inside each area mirrors ([i18n/language.md](../../architecture/i18n/language.md#right-to-left)).
- **The area menu.** Right-click an area's header, or use the node editor's View › Area, to:
  - split it vertically or horizontally (the new area shows the same editor, with a copy of its state);
  - close it (its neighbour takes the space);
  - maximize it (**Ctrl+Space**, and again to restore);
  - or show it [full screen](#full-screen) (**Ctrl+Alt+Space**).
- **Maximized.** While an area is maximized, the top bar shows **Back to Previous** in place of the workspace tabs, as Blender's does. The area has an outline in a theme colour, which Preferences › Themes turns off or recolours ([preferences/themes.md](../preferences/themes.md)).

### Corners

As in Blender, each area's **corners** can be dragged:

- **into the area** to **split** it where the pointer is. The first clear movement picks the direction, and the new area is on the corner's side;
- **out over a neighbour** to **join** them. The area you drag from takes the neighbour's place, which is darkened with an arrow while you drag;
- **with Ctrl, over any area** to **swap** the two.

Esc or a right-click cancels a corner drag.

Two areas join if they touch along part of an edge, as in Blender:

- Ends up to 28 px out of line (about Blender's tolerance, a header's height) are snapped together. The neighbour's edges move to line up with the area dragged from, or the other way round where an edge is on the outside of the areas being rearranged.
- Past that, the longer of the two is first trimmed to the other's length, and only the part that joins is darkened while you drag.
- What's trimmed off the neighbour stays, as an area of its own.
- What's trimmed off the area dragged from is closed, along with any of the neighbour's, by the area beside it that shares its whole edge. Where none does, it stays.

### Full screen

**Toggle Full Screen Area** (**Ctrl+Alt+Space**, or Area › Toggle Full Screen Area) is Blender's Toggle Fullscreen Area, beside Maximize. It shows the area under the pointer alone with nothing round it: no top bar, no header and no status bar. The browser goes full screen too (the Fullscreen API) where it allows it; where it doesn't, the area still fills the page.

- **Any area can,** Home's too. Over an area widget, the area showing its dashboard goes full screen, and a dashboard is what it's for.
- **Its toolbar and sidebar** stay as they were, and T and N still open them.
- **Returning.** The same keys return, as does **Esc** (unless a pop-up is open to close, or a field has the key), leaving the browser's full screen by its own means, or the faint button in the area's top corner, which shows as the pointer comes near, as Blender's does. Switching workspaces returns too.
- **Never saved.** It belongs to the session and is never saved in the layout, since a browser goes full screen only when asked.
- A Document Viewer keeps these keys for its own [Full Screen](../document-viewer.md#full-screen).
- A dashboard can also be shown full screen on its own page, for a wall ([dashboard/wall-display.md](../dashboard/wall-display.md)).

### Areas inside a dashboard

A dashboard can hold areas too, in its **area widgets** ([dashboard/placements.md](../dashboard/placements.md#area-widgets)). They're areas like any other, with their own header and header options, but fixed in the widget: they have no corners, and can't be split, joined or maximized. Areas can be inside areas this way, so the area under the pointer, which gets the shortcuts, is the innermost one.
