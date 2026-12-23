# Header, toolbar and sidebar

> Status: Implemented.

This page covers the Node Editor's regions: the header along its top, the toolbar (T) on its left, the sidebar (N) on its right, and what the canvas shows around the graph. It ends with how several workflows are open at once.

## Header

**Left:** the View, Select, Add and Node menus.

- **View** has the toolbar, sidebar, grid, snap to grid, minimap, frame all / selected, [go to frame](nodes-and-links.md#frames-as-bookmarks), and the area options.
- **Node** has the editing commands ([Editing](editing.md#editing)), and also:
  - Mark as Asset / Clear Asset for the workflow or group shown ([library/assets.md](../../library/assets.md));
  - Lock Workflow / Unlock Workflow… ([graph/model.md](../../graph/model.md#locked-workflows));
  - Delete Workflow…, which asks first and closes it wherever it's shown ([resource-manager.md](../resource-manager.md#deleting)).
- **Right-clicking empty canvas** shows these menus too, with Add and Paste working where it was clicked ([window/commands.md](../window/commands.md#context-menus)).

**Middle:** the workflow shown, in the [data-block selector](../window/area-header.md#the-data-block-selector).

- **The browser** is a mega menu of workflows (Blender's data-block selector), with a search field. It has **Create** (New Workflow and New Behaviour), **Recent** (the open ones, then the last saved), **All** (every workflow by name), **Workflows** and **Behaviours**, and **Assets** (workflows and groups marked as assets; a group opens its workflow), grouped by catalogue.
- **Icons.** Each entry shows its kind's icon, the same as in the Resource Manager: a workflow, a behaviour, or a lock when it's locked. Changed defaults say so. The browser's button shows the kind of the workflow shown.
- **Right-clicking a workflow** in the browser offers Rename, Close while it's open, and Delete Workflow… ([window/area-header.md](../window/area-header.md#the-data-block-selector)).
- **Then** come its name, with a dot at the end of the field while there are unsaved changes, Save and Close. A locked workflow's name can't be edited, and Save becomes a lock button that unlocks it.

**Right**, in order:

- **Runs:** how many runs Run queues ([graph/execution/run-queue.md](../../graph/execution/run-queue.md)).
- **Run**, or Queue while a run of it is going. For a workflow that has parameters its tooltip says where they're set, the sidebar's Workflow tab, as the Input node does.
- **The Cache menu:** Reuse Cached Results (on by default, and kept per area), Run Fresh, Clear This Workflow's Results (with how many there are), and Clear All Results (with the cache's size) ([graph/execution/caching-and-live-runs.md](../../graph/execution/caching-and-live-runs.md#caching)). It's faded while reuse is off, and also under View › Cache.
- **Live**, lit while the area runs its Viewer or Group Output again as the workflow changes ([graph/execution/caching-and-live-runs.md](../../graph/execution/caching-and-live-runs.md#live-runs)).
- **The dimming button**, lit while a run's skipped routes are dimmed, which clears the dimming (View › Clear Skipped Dimming too, [graph/execution/running.md](../../graph/execution/running.md#lazy-inputs)).
- **Cancel** while a run is going, and **Cancel All** while the runs one Run queued are going, the queue ([graph/execution/run-queue.md](../../graph/execution/run-queue.md)).
- Snapping, and the toolbar and sidebar toggles.

## Toolbar and sidebar

- **The toolbar** (T, left) starts with Blender's annotate tools: Select, Annotate, Annotate Line, Annotate Polygon and Annotate Eraser, and the pen they draw with ([annotations.md](../annotations.md#in-the-node-editor)).
  - Below them it lists what the [Add menu](editing.md#placing-nodes) has: a section for each of its menus with nodes of its own ("AI › Skills"), in the same order, searchable. Click a node to add it in the middle of the view, or drag it onto the canvas; the drag shows its name.
  - Sections collapsed in it stay collapsed while it's closed and reopened, kept with the area.
  - Only the entries in view are drawn, as they're scrolled to, so with every node type in it, it opens in under a tenth of a second.
  - Assets are in the menus their catalogues name, or in a heading per catalogue in their kind's domain ([library/assets.md](../../library/assets.md#in-the-node-editor)).
- **The sidebar** (N, right) has the **Node** tab, the **View** tab and the **Group** tab.

  The **Node** tab shows the selected node:
  - its label, empty until one is set;
  - its header colour: the swatch shows the colour the header has now, its category's until one is picked (a frame's colour);
  - a group's icon;
  - **Properties**, as Blender's panel: the node's structural properties, and every input's value through the node's own widgets. Inputs its menus' values don't use are left out, hidden as on the node ([graph/nodes/menus-and-panels.md](../../graph/nodes/menus-and-panels.md#inputs-a-menu-uses)). A linked input's value is greyed out, with a link button naming what feeds it, which selects that node;
  - the links into its multi-input sockets;
  - its item lists ([graph/nodes/item-lists.md](../../graph/nodes/item-lists.md)).

  The **View** tab has the group's frames ([Frames as bookmarks](nodes-and-links.md#frames-as-bookmarks)).

  The **Group** tab (**Workflow** at the top level) starts with the Asset section. At the top level the workflow's **usage** comes next (Workflow or Behaviour, [ai/agents/behaviours.md](../../ai/agents/behaviours.md)). Then comes the interface, as one tree of its sockets and panels, outputs above inputs, with the selected item's settings below it ([graph/groups.md](../../graph/groups.md#the-interface)):
  - + adds an input, an output or a panel, and − removes;
  - dragging reorders, and moves sockets into and out of panels;
  - right-clicking duplicates or deletes.

  A behaviour's fixed sockets show locked. A socket's description is its tooltip.
- **The Node tab's description:** the node's first sentence under its title, or all of a short one. Below the panel, folded as Preferences' sections are, come **Description** (the whole of it), **Inputs** and **Outputs** (each socket shown on the node, with its type and description). They stay open or folded with the area as other nodes are selected.
- **What the canvas shows:**
  - Inside a group, the group path, with an Exit button.
  - Inside a linked group, a banner saying where it comes from, with Open and Make Local ([graph/groups.md](../../graph/groups.md#linked-workflows)).
  - A locked workflow shows *Locked: read-only* with Unlock.
  - On a wall display the graph is read-only too, and nothing runs ([dashboard](../dashboard/wall-display.md#editors-on-a-wall)).
- **Undo.** Edits are undone with Ctrl+Z, which is the window's: it undoes the most recent change wherever it was made ([window/saving-and-undo.md](../window/saving-and-undo.md#undo)).
- **The view.** Each area remembers its view of each workflow and group (the point at the centre of the canvas, and the zoom), so a view survives resizing and reloading. A graph without one is framed.

## Several workflows

Several workflows can be open at once, each with its own graph, selection, unsaved changes and runs. Any node editor area can show any of them.

- **Staying open.** A workflow stays open, and keeps its unsaved changes, when no area shows it, until it's closed from a header. Closing one with unsaved changes asks first.
- **Shared between areas.** Areas showing the **same** workflow share its graph, selection (stored on the nodes, as in Blender) and runs. Each has its own path into groups ([graph/groups.md](../../graph/groups.md#editing-groups)) and its own view.
- **A new area.** A new node editor area shows an open workflow, else the most recently saved one, else a new one.
