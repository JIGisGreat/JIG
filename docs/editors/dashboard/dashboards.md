# Dashboards

> Status: Implemented.

This page covers what a dashboard is and holds, the Dashboard editor's layout (its header, grid, Edit mode, toolbar and sidebar), the dashboard's background, and the nodes that work on dashboards.

## What a dashboard holds

A dashboard is a document in `data/dashboards/<id>.json`, key `dashboard:<id>`. Its pictures are beside it in `data/dashboards/<id>/` (`dashboards.py`). It has:

- a name, a description, a catalogue and an icon;
- the **grid**: how many columns share its width (`columns`, 12 by default), how tall a row is (`row_height`, in pixels) and the space between placements (`gap`, 8 pixels by default, up to 64);
- its **placements**. Each one has:
  - what it shows (`source`): a workflow, as a [workflow form](../layout-editor/layout-document.md#the-simplest-widget-a-workflow-form); a widget (`layout:<id>`, [Widgets](placements.md#widgets)); or `area`, an [area widget](placements.md#area-widgets), with its editor in `area`;
  - its cell (`x`, `y`) and size (`w`, `h`);
  - a title (empty shows the workflow's name);
  - the workflow's input values, or the widget's parameter values;
  - whether it shows its inputs, and for a workflow form whether it keeps its results past the session (`keep_results`, [Results](placements.md#results));
  - when it runs by itself (`update`, `every`, [Workflow forms](placements.md#workflow-forms));
- its **background** ([below](#background));
- `keep_author`, whether it keeps its [author's state](apps.md#the-authors-state);
- its `parameters`, which its placements' inputs can be bound to ([A dashboard's parameters](apps.md#a-dashboards-parameters));
- `asset`: the asset metadata while it's an asset, else `null`.

There can be any number of dashboards. **A dashboard doesn't have to be an asset to be used**, any more than an agent does ([library/assets.md](../../library/assets.md#what-assets-are-for)). Any dashboard can be:

- shown in any Dashboard editor;
- found in the dashboard browser and the Resource Manager;
- filed in a catalogue.

Marking one as an asset offers it in menus (and to others, when shared), and asks for the details that needs.

The engine keeps every placement inside the grid's width, and keeps their ids unique. A placement starts on row 10,000 at the lowest and takes 1,000 rows at most: past them, it's brought back, and one brought back onto another goes under it rather than over it. The editor keeps to the same rows as it moves, resizes, fits and finds room for a placement (`grid-spots.ts`): with no room above row 10,000, a new one goes there and what it lands on moves down.

## Layout

- **Header:**
  - the **Dashboard** and **View** menus, and **Add** in Edit mode;
  - the [selector](../window/area-header.md#the-data-block-selector): the dashboard **browser** ([window/area-header.md](../window/area-header.md#browsers): New Dashboard, Recent, All by catalogue, Assets), the dashboard's name, and New;
  - on the right, **Edit**, **Wiring** in Edit mode, **Refresh All** (`Ctrl+R`), and the toolbar and sidebar toggles. The toolbar belongs to Edit mode: outside it, its toggle (and `T`) is off and does nothing.
- **Dashboard menu:** New Dashboard, Duplicate (its picture is copied too), **Set as Home**, **Open as Wall Display** ([A wall display](wall-display.md)), Mark or Clear Asset, and Delete (undo brings it back; the dashboard Home shows is asked about first, [home.md](home.md)).
- **Grid (middle):** each placement in its cells, with its title and Run (or Stop) in a header. Its **Show header** hides that header outside Edit mode, so the placement sits on the dashboard as an editor does; its right-click still runs it. In an area narrower than about 35rem, outside Edit mode, placements stack in one column, top to bottom.
- **Edit mode** (`E`, or the Edit button; `Esc` leaves it). The grid shows its columns.
  - **Moving and resizing:** drag a placement's header to move it, and its corner to resize it. Whatever it lands on moves down below it, and so on down the grid.
  - **Add** (the header's, or `Shift+A` over the dashboard) is a mega menu, as the Node Editor's is. It has **Widgets** (New Widget, then Assets, then Others, the user's other widgets), **Workflows** (Assets, then Others, the other saved workflows) and **Editors** in the window's groups (Build, AI, Organize, Data, Media, System, as the Editor Type menu has them), with a search over all of them. What's picked takes the first free spot, and is scrolled to and outlined a moment, so one placed below the fold is seen.
  - **The toolbar** (T) lists the same, as the Node Editor's toolbar lists its nodes: a search, then a section per menu (Widgets, Widgets › Assets, Widgets › Others, Workflows › Assets, Workflows › Others, Editors › Build…). Each section folds, and what's folded is kept with the area. Click an item to place it where there's room, or drag it to place it where it's dropped.
  - **Placing workflows:** from Add, the toolbar, or by **dragging** a workflow from the Resource Manager, asset or not. A placed workflow takes the first free spot of 4 × 5 cells, room for a few fields and their results, or the spot where it's dropped.
  - **Placing widgets:** any widget, asset or not, from Add or the toolbar or by dragging it from the Resource Manager, or **New Widget**, which makes one, places it and opens it in the Layout Editor ([layout-editor/the-editor.md](../layout-editor/the-editor.md#making-a-layout)). A widget takes the width it says. Its height [fits it](placements.md#fitting-a-widget) unless it says a number of rows.
  - **Placing editors:** from Add or the toolbar, clicked or dragged in: an [area widget](placements.md#area-widgets) of 6 × 6 cells.
  - **Removing:** `X` or `Delete` removes the selected placement.
  - **Wiring** (View › Wiring, or the Wiring button) shows the placements as nodes and their wires as links, in place of the grid ([The Wiring view](wiring.md#the-wiring-view)).
- **Sidebar (N):**
  - **Widget**, in Edit mode, where placements are selected (a placement's Widget Settings turns Edit mode on). For a workflow form: its title, Show header, the workflow it runs (with Open), Show inputs, Keep results, and when it runs. For a widget: its title, Open in Layout Editor, and its parameters' values. For an area widget: its title and editor; it has no Show header, since its title decides. Then the placement's wiring ([Wiring in the Widget tab](wiring.md#wiring-in-the-widget-tab)).
  - **Dashboard:** name, description, columns, row height, spacing (between placements), a note that a dashboard has no theme of its own (it's drawn in the window's, and its look is its [background](#background)), Set as Home, and the Asset section: Mark as Asset, or its metadata and Clear Asset ([library/assets.md](../../library/assets.md#assets)).
  - **[Editor Settings](../window/toolbar-and-sidebar.md#editor-settings):** its View has the dashboard's [background](#background). There's no Background for the area, as other editors have, since the dashboard's is the same everywhere.
- **Right-click** a placement for Run, Open in Node Editor, Widget Settings and Remove. A widget's offers Refresh, Open in Layout Editor, Widget Settings and Remove. An area widget's offers Widget Settings and Remove, from its header in Edit mode; outside Edit mode its editor has the right-click.

A dashboard is a record, saved as it changes, unlike the widgets on it, which are saved by hand ([window/saving-and-undo.md](../window/saving-and-undo.md#saving)). Its header says Saving… and Saved. Every change to it is an undo step, as an agent's are: moving, resizing, placing and removing, settings, values typed in a form or a widget's parameters, and the background.

**Refresh All** (`Ctrl+R`) runs every workflow form again, and every widget's data sources.

### Runs by hand

Runs started by hand on a placement are a form's Run, a widget's Refresh, or a control's action, such as a Button's. When they have all ended:

- a **toast** says so: “Weather” finished, or failed with its error;
- the placement's **outline** shows how, in the success or error colour for a moment, then fades.

Refresh All's runs end in one toast (Refresh All finished, or how many failed), and each placement is still outlined. Runs a placement starts by itself say nothing, and nor do runs the user stopped. This is the dashboard's alone: in the Layout Editor's canvas and a Widget area, the run is right where it was asked for.

**A run that fails** shows its error without the results of the run before it, by hand or by itself, a form's or a widget's data source's: the old results would read as the new. What's wired to them takes nothing until a run gives results again.

## Background

A dashboard can have a picture behind its widgets. The background is part of the dashboard, so Home looks the same in any area that shows it:

- **Picture:** picked in the file dialog, from the files or the images kept as resources. It's copied into the dashboard's folder, named by its content, as agents' pictures are ([agents.md](../agents.md#body)), so undo can bring an earlier one back. Pictures no dashboard shows any more are cleared when the engine starts.
- **Dim** (0–100 %, half by default) and **Blur** (0–40 px), so widgets stay readable over it. Dimming fades the picture into the editor's colour, as every editor's [background](../window/backgrounds.md) does. Widgets are drawn on a translucent, blurred card, unless their Background is None ([Widgets](placements.md#widgets)).
- **Effects:** a stack of background effects drawn over the picture. They're the same ones as Preferences › Themes has, [set the same way](../window/backgrounds.md#effect-settings), and each layer's unset settings are Preferences' for dashboards. When the dashboard sets none, Preferences' stack for dashboards is drawn. It's the only effect choice for a dashboard: areas showing one have no Background of their own.

A dashboard with no picture of its own shows Preferences' picture for dashboards, with Preferences' dim and blur. It's drawn by the same code as every editor's background.

They're edited in the sidebar's Editor Settings › View, under *Background*. Changing them is an undo step, like any change to the dashboard.

## Nodes

Dashboards are data, so what the editor does to them is an operation with a node ([architecture/operations/README.md](../../architecture/operations/README.md)):

- List Dashboards, Get Dashboard, Create Dashboard, Update Dashboard (name, description, catalogue, icon, grid, placements with their wires, logic nodes, Keep Author's State, parameters, background), Delete Dashboard, Set Dashboard Picture and Check Dashboard Wires (whether the saved wires loop now), in the Dashboards category. A Dashboard input suggests the dashboards there are.
- Being an asset gets them the asset nodes too.
- Running a form has no node of its own: Run Workflow runs the same workflow with the same values.
- Which dashboard Home shows is window state, with no node.
