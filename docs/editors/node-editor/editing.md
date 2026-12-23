# Editing and placing nodes

> Status: Implemented.

This page covers changing the nodes in a graph: the node menu, moving, copying, duplicating, renaming, swapping and deleting. Then it covers placing nodes: onto links, from a link let go, onto other nodes, the grid and the minimap. Last come the Add menu (Shift+A) and the Quick Menu (Alt+Q).

## Editing

Right-clicking a node opens its menu, for the selection. A node outside the selection becomes the selection, as in Blender. The menu has:

- on group instances, Edit Group, Make Unique, Make Local, Ungroup and Move to New Workflow… ([graph/groups.md](../../graph/groups.md#move-to-new-workflow)), and on a local one Mark as Asset / Clear Asset ([library/assets.md](../../library/assets.md)), for its group without entering it;
- Run to Here and View Output;
- Rename, Colour and Swap;
- Copy, Paste, Duplicate and Move;
- Mute, Collapse and Toggle Unused Sockets;
- Make Group and the frame commands;
- Delete and Delete with Reconnect.

What they do:

- **Move** (G, as Blender's grab): the selected nodes follow the pointer, without a button held, until a click or Enter keeps them where they are. Esc or a right-click puts them back. X or Y locks the move to that axis (press again to free it), and Shift+Tab snaps to the grid. Kept, they drop onto a link and push nodes aside as a dragged node does ([Placing nodes](#placing-nodes)), and a frame brings its nodes. The whole move is one undo step. With every node of a 481-node graph selected it keeps to 60 frames a second, without the wait at the start that dragging them has ([Nodes](nodes-and-links.md#nodes)).
- **Copy and paste** (Ctrl+C, Ctrl+V): the selected nodes (a selected frame brings what's in it) and the links between them. Paste puts them centred on the pointer, selected. The clipboard is the window's, so nodes can be pasted into another workflow; the group definitions their instances use come with them. Pasting skips a second Group Output, and a group that would contain itself. Ctrl+C says what it copied in the status bar only (no toast, no Info line). With text selected, in a node's output or a preview, Ctrl+C copies the text instead, as in a text field.
- **Duplicate** (Shift+D): copies of the selected nodes where the originals are, moved as G moves them, as in Blender, without touching the clipboard. Cancelling the move leaves the copies on top of the originals.
- **Rename** (F2, or double-click the title): edits the node's label in its header. Enter keeps it, Esc cancels. An empty label goes back to the type's name.
- **Swap** (Shift+S, or the menu): changes the node's type in place. It keeps the node's position, label, colour, frame and mute, the values of inputs the new type also has, and the links of sockets it can match (by id, then name, then type). Other links go.
- **Delete with Reconnect** (Ctrl+X): deletes the selected nodes, and links what fed each one to what it fed, through the inputs a muted node would pass on ([graph/model.md](../../graph/model.md#node-display)). X and Delete delete without reconnecting, as in Blender.

## Placing nodes

- **Onto a link:** dragging a node with no links over a link highlights it. Dropping inserts the node, as Blender does: the link's source goes into the node's first input that takes it, and the node's first fitting output goes on to the link's target. Nodes downstream that would be in the way move right (Blender's auto-offset). A node dragged from the toolbar onto a link goes in the same way.
- **From a link let go in empty space:** a search opens where it was let go (Blender's link-drag search).
  - It lists every node with a socket the link fits, one entry per socket ("Format String ▸ Format"), less inputs the new node's menus hide ([graph/nodes/menus-and-panels.md](../../graph/nodes/menus-and-panels.md#inputs-a-menu-uses)). The workflow's groups and assets are included, under the Add menu's categories, and searched as it is.
  - A link from an input lists outputs that it takes.
  - The node picked is added where the link was let go, linked by that socket. Esc adds nothing.
  - Let go on a node or a socket, nothing opens. A link picked up off an input and let go in empty space is still removed.
- **Onto other nodes:** nodes dropped, added, pasted or duplicated on top of others push those aside, each the shortest way out, and those push what they land on in turn. Frames and reroutes stay put.
- **Grid:** View › Grid shows or hides the background grid. It's a [view option](../window/toolbar-and-sidebar.md#view-options) that follows Preferences unless the area sets its own. Snapping (Shift+Tab, the magnet in the header, View › Snap to Grid) puts nodes on it as they move, and is a view option too.
  - The grid's dots are the same size on screen at every zoom, in levels ten times apart. Zooming out, a level's dots fade as they crowd together, and each level's dots are heavier than the finer ones still shown, so a grid always shows (`GridBackground.svelte`).
  - Snapping keeps to the finest level.
- **Minimap:** View › Minimap shows the whole graph in small in the lower right, with the view's outline. Drag in it to pan, and scroll in it to zoom. It's a view option, off by default. With 481 nodes, panning and dragging with it shown keep to 60 frames a second.

### The Add menu

The Add menu (Shift+A, or Add in the header) is laid out by the engine, as Blender lays out its own (`engine/jig/nodes/menu.py`). It has eleven domains, by what they're for:

| Domain | What's in it |
|---|---|
| **Utilities** | Input, Math, Colour, Text, Vector, Date, System, Group, Layout |
| **Logic** | Logic, Zones, Field |
| **Data** | JSON, List, CSV, Database, Records |
| **Documents** | File, Archive, Git, Document, PDF, Spreadsheet |
| **Media** | pictures, generating them, video, sound, sequences, music and speech |
| **3D** | geometry in Blender's Geometry Nodes order, then Material and the shader headings in its Shader Editor's |
| **AI** | chat, histories, agents, tools, MCP, skills, chats and models |
| **Communication** | the web, accounts, events, tasks, contacts and mail |
| **Containers** | the Containers editor's operations: listing, inspecting, starting and stopping containers, and images, networks and volumes (Utilities › System keeps variables, SSH keys, runs and notifications) |
| **Resources** | workflows, automations, prompts, assets, projects and sharing |
| **Design** | dashboards, layouts, themes, fonts and sites |

**Headings.** Each domain has headings, and a big heading has subheadings (Utilities › Text › Find), never deeper. A heading holds about 3 to 15 nodes. A heading of operations goes List, Get, Create, Update, Delete, then the rest, with lines between kinds of node. Where JIG has Blender's nodes, Utilities, Logic and 3D group and order them as Blender's Geometry Nodes and Shader Editor menus do.

**What the layout doesn't place.** A node's category stays what it is, for its header colour and icon. A node pack's node the layout doesn't place is listed in a last **Other** domain, a heading per category, shown only when something is in it. What isn't a node type is placed as the engine says too (`PLACES`, served with the layout as `places`, each a domain and a heading), so the editor names no node:

- an agent, as Send to Agent with it picked;
- a file dragged from a File Browser, as Load File, and a folder as Load Folder;
- an image resource dragged from the Resource Manager, as Load Image;
- each kind of asset's heading. Assets follow ([library/assets.md](../../library/assets.md#in-the-node-editor)).

**Opening it.** It's a mega menu (`AddMenu.svelte`, the design system's `MegaMenu`). Shift+A opens it centred on the pointer (on the canvas's middle from Node › Add…), and the header's Add opens it under the button. It's kept inside the window.

**Its layout:**

- **Down the left:** its title, Add, over the domains, then Essentials and any other asset library, and Other when there is one.
- **Beside them:** hovering a domain or clicking it shows it whole, under the search field. Its headings are titled groups in columns as even as they can be; subheadings are smaller titles and lines are thin rules. Nothing is clicked into.
  - A heading too tall for the view goes on in the next column, its title there again, muted, as "System (cont.)", and its subheading too. One that fits a column is kept whole.
  - It scrolls when it doesn't fit, drawn a page at a time. A heading the bottom of the view would show without its first nodes starts below it instead.
- **On the right:** a panel the menu's height describes the node pointed at or chosen by key: its icon in its header's colour, where it's listed, its description, and its inputs and outputs with their types. For a group, an asset or an agent, it shows its description and interface.
- It opens on the domain shown last.

**Keys and pointer:**

- Up and Down move between domains, Right goes into the nodes, where the arrows move down a column and on and across to the nearest, and Left goes from the first column back.
- Enter places the node chosen: at the pointer for Shift+A, and in the middle of the view from the header's Add.
- The pointer chooses an item only as it moves, so one that comes under it as the menu opens or results change isn't chosen.
- A search's Enter places its closest. Esc closes it.
- Under about 46rem wide, the details panel gives way to tooltips, and the columns to fewer.
- Right-clicking empty canvas, and the header's right-click, offer the same items as cascading menus, and the toolbar lists them as sections.

**Searching.** Typing searches every node, and each result names where it's listed ("AI › Skills"). A node is found by its name, and by other words its node pack gives it ([graph/nodes/writing-nodes.md](../../graph/nodes/writing-nodes.md#shape)), for what people look for under another name: "exists" finds File Info, "unzip" Extract, "rename" Move File or Folder, and "api" HTTP Request. The closest come first. The toolbar's search and link-drag search find nodes the same way.

### Quick Menu

**Alt+Q** opens the Node Editor's [Quick Menu](../preferences/interface.md#pies) round the pointer. It's the pie every editor opens on Alt+Q: the design system's `PieMenu`, a ring of eight wedges round the pointer. Here its wedges can be node types as well as commands. A node type's is placed where the pie was opened, as Shift+A places. Until the Node Editor has a Quick Menu of its own, it shows Global's. With nothing in it, the pie's centre says how to fill it.

- **Picking:** there are three ways.
  - Press Alt+Q and let go, then click a slice, or anywhere in its direction.
  - Hold Alt+Q, move toward a slice, and let go.
  - Press its number, shown on it: the number pad's key in its direction (4 left, 8 top, 9 top-right and so on), on the number pad or the main row.

  The slice the pointer's direction points to is lit, with its full name in the centre. Each also shows its icon and its name, cut short with an ellipsis where it doesn't fit its wedge. Esc, a right-click or a click in the centre closes it.
- **Its slots** go in this order: left, right, bottom, top, then top-left, top-right, bottom-left and bottom-right. Each wedge keeps the place Preferences gives it. Empty ones are drawn as ghost wedges, outlined and at part strength so they show over the canvas, and can't be picked. A node type that can't be placed here (a locked workflow, a type no longer installed) is greyed.
- **Add to Quick Menu** and **Remove from Quick Menu** are on a node's right-click menu, and on a node's entry in every Add menu (Shift+A's, the header's, the right-click Add and the toolbar's). They change the Node Editor's own pie, started from Global's. With eight already, Add is greyed, and its tooltip says to remove one first.
- **It's Preferences',** kept with the layout ([preferences](../preferences/interface.md#pies)), not the workflow's, so a locked workflow's nodes offer it too. Preferences › Interface › Pies sets each wedge from a search, with the node types under the Add menu's menus, found as Shift+A finds them.
- **Quick Add.** Quick Add's picks of before were moved into the Node Editor's Quick Menu once, as the layout was read. The fill by the types placed most is gone, so the pie changes only when the user changes it.
