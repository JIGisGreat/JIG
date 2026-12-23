# The Layout Editor

> Status: Implemented (`src/lib/editors/layout/`).

The Layout Editor (editor type `layout`) builds every kind of layout: widgets, Layouts of pages, Document Templates, a site's Pages and Web Templates. This page covers its header, component tree, canvas and sidebar, its keys, saving, the Widget area that shows one widget alone, making a layout, and the nodes.

## The editor's parts

- **Header:**
  - **Menus:** the **Layout** menu (the New items of [Making a layout](#making-a-layout), Save, Revert, Close, Duplicate, [Render…](running-and-rendering.md#rendering) for a layout of fixed-size pages, Mark or Clear Asset, Delete); **View** (Edit Mode, Refresh, zoom and [widths](web-pages.md#widths-and-zoom), [Present](pages.md#presenting) and with Notes, the panels, Area); **Page** ([the strip's](pages.md#the-page-strip), for the page shown); and **Add**.
  - **Add** has the components in a submenu per group (Layout, Display and Controls), and in each one per category, such as Controls › Date and Time, but for Display's text components, Text, Heading, Markdown and Badge, which are Display's own first items (Add › Display › Heading); then **Widget**, the widgets it can show. Typing searches them all, as the Node Editor's Add does. Shift+A and right-clicking the list's empty space open the same.
  - **The [selector](../window/area-header.md#the-data-block-selector):** the layout browser (its tabs a type each, [window/area-header.md](../window/area-header.md#the-data-block-selector)), its name with a dot for unsaved changes, **Save** (`Ctrl+S`), New, and **Close** (×), which shows no layout here and keeps its unsaved changes for the session ([Saving](#saving)).
  - **On the right:** [widths](web-pages.md#widths-and-zoom), **Edit**, **Present**, **Refresh** (`Ctrl+R`) and the panel toggles.
- **Components (T, left):** the tree as an indented list, each row with its type, its label or text, and its [eye](layout.md#visible). A container's arrow folds its contents away.
  - **Drag** a component onto the top or bottom of another to put it before or after it, onto a container's middle to put it inside (last), or below the list to put it last, as the Tasks list's rows are ([tasks.md](../tasks.md)).
  - One of several selected takes them all, what's inside comes along, and nothing goes into itself.
- **Acting on components:** several are selected as any list's are ([window/area-header.md](../window/area-header.md#selecting-many)), in the list or on the canvas. Above the list, and on **right-clicking** a component in the list or on the canvas (in Edit mode):
  - **Add:** inside the selected component when it's a container, after it otherwise, and at the end with nothing selected;
  - **Move Up** and **Down**, within its container (selected ones next to each other move together);
  - **Move In** (into the container above it) and **Out**;
  - **Duplicate** (`Shift+D`);
  - [**Hide**](layout.md#visible) (`H`; `Alt+H` shows all);
  - **Delete**, with what's inside it.

  Each acts on every selected component as one step. Right-clicking the list's empty space offers Add, at the end. The canvas around the widget keeps the header's menu.
- **Canvas (middle):**
  - A layout that isn't a widget is drawn as a page ([Placing on a page](pages.md#placing-on-a-page)).
  - A widget is drawn live at the size it's placed at, in cells of a dashboard's usual grid: as tall as its content with Height Fit. With a fixed number of rows, a dashed line shows where that height ends, and what's below it, which scrolls on a dashboard, is dimmed.
  - Its data sources run as they would on a dashboard, so the user sees real values while building.
  - In **Edit mode** a click selects the component under the pointer (the innermost), outlined, and the controls are inert. A Widget or Repeat component is selected whole, and its right-click and sidebar have **Open in Layout Editor**. Off, the controls work, so a Button can be tried.
- **Duplicate** copies each selected component with what's inside it, right after it, as Blender's Shift+D does, the copies then selected (`copies.ts`). A binding to a control copied with it names the copy. On a page, the copy is placed 16 pixels down and right of the original.
- **Sidebar (N, right):** tabs, then Editor Settings.
  - **Component**, the selected one's: its properties, each with its binding. For a Widget or Repeat component, the widget it shows, with Open, and a binding per parameter. For a control, which data sources each of its events runs.
  - **Data**, the widget's: **Runs In**, the project its data sources run in ([library/projects.md](../../library/projects.md#runs-carry-their-project)); and each data source: its name, what it runs (a workflow with Open, or a [node](layout-document.md#a-node-as-a-data-source)), when it runs, a binding per input, its outputs, its last run, and Run.
  - **Layout**, the layout's own: its name and description; a widget's Size (its Width and Rows, the cells of the dashboard it's placed on, and Height Fit or Rows), or another type's Page Size; its [Theme](pages.md#its-theme); a Layout's page shown ([The page strip](pages.md#the-page-strip)); its Background and Padding; its parameters, outputs and events; and the Asset section ([library/assets.md](../../library/assets.md#assets)).

**Every change is an undo step:** adding, moving and deleting components, setting a binding or an action, data sources, parameters, outputs and events, the name and size. Typed values settle first, as one change.

## Keys

| Key | Does |
|---|---|
| `Shift+A` | Add at the cursor |
| `E` | Edit mode on and off |
| `A` | Select every component the list shows |
| `Alt+A`, `Esc` | Select nothing, as a click on empty space does, on the canvas or in the list, so Add puts the next at the end |
| `Shift+D` | Duplicate the selected |
| `X`, `Delete` | Delete the selected components |
| `H`, `Alt+H` | Hide the selected, show all |
| `T`, `N` | Toggle the panels |
| `Ctrl+S`, `Ctrl+R` | Save, Refresh |
| Arrow keys (on a page) | Nudge the selected |
| `+`, `−`, `Home`, `1` (on a page) | Zoom |
| `Page Up`, `Page Down` | A Layout's page before and after |

## Saving

A layout is a document, saved by hand ([window/saving-and-undo.md](../window/saving-and-undo.md#saving)).

- The editor changes a draft of it, kept for the session, until **Save** (`Ctrl+S`) or Auto Save writes it. **Revert** drops the changes.
- The canvas shows the draft and runs its data sources as they are, unsaved: the run sends the data source with it, as the node editor runs its unsaved workflow. It finds what an unsaved data source's workflow takes through `GET /api/targets/<key>`.
- Dashboards and Widget areas show the saved widget, so what's being built changes nothing they show until it's saved.

## The Widget Editor, before

The Layout Editor was once the Widget Editor, and a layout a widget: format `jig.widget`, kept in `data/widgets/`, key `widget:<id>`, its Background and Padding its `layout`, and its nodes the Widget nodes (`widgets.*`).

Everything that holds one of those names is read up wherever it's read (`engine/jig/old_names.py`), so nothing saved or shared before stops working:

- the folder moves as the engine starts;
- a dashboard's placements, a project's items, the window's layout and saved workspaces take the new names (an area showing the Widget Editor shows the Layout Editor, with what it showed);
- so do workflows (format version 12), and packages and asset libraries from an older JIG.

## A Widget area

The **Widget** editor type (`widgetview`) shows one widget, working, filling the area, with no dashboard to make around it, as an agent takes a node with no workflow made around it. It's for a widget wanted on its own in a workspace, as an area widget is on a dashboard ([dashboard/placements.md](../dashboard/placements.md#area-widgets)), or placed on a canvas, where it's a window with no header ([window/canvas-items.md](../window/canvas-items.md#widgets-on-a-canvas)).

- **Header:** View (Refresh, Open in Layout Editor, the sidebar, Area); the [selector](../window/area-header.md#the-data-block-selector), with the widget browser (the Layout Editor's, of widgets alone: New Widget, Recent, All by catalogue, Assets) and its name, read-only here; and on the right, Open in Layout Editor, **Refresh** (`Ctrl+R`) and the sidebar toggle.
- **Sidebar (N):** its parameters' values here, with the same widgets as a socket's. They're the area's, view state saved with the layout, not an undo step: a different City in each area.
- **Showing one:** choose it in the browser or the empty area's list, drag it in from the Resource Manager, or use **Show in Widget Area** on its right-click there (this workspace's Widget area, or one opened as Preferences › Interface › Open Editors says). Its controls' values and runs are the area's ([Running](running-and-rendering.md#running)).
- **Building it** stays the Layout Editor's: Open in Layout Editor, or New Widget, which shows the new widget here and opens it there.

## Making a layout

- **New Widget**, **New Layout**, **New Document Template**, **New Page** and **New Web Template** are in the Layout Editor's browser and Layout menu, its empty canvas, File › Add, and the Resource Manager's New menu.
  - A Layout starts with one empty page, and a Document Template empty, both Slides 16:9 (1280 by 720), as PowerPoint's start. The Layout tab's Page Size changes it.
  - A Page and a Web Template, a site's ([library/sites/building-a-site.md](../../library/sites/building-a-site.md#the-model)), start with no size, flowing at the reader's width. The Sites editor's New Page makes one in its site, a draft there.
  - **New** in the Layout Editor shows what it made, with Back to what was shown. So a web template made from a Page the Sites editor opened goes back to the Page, then to the Sites editor.
  - The browser groups them by type: Widgets, Layouts, Pages, Web Templates and Document Templates.
- **New Widget** in a dashboard's Add menu or toolbar, in Edit mode: the widget is made, placed where there's room, and opened in the Layout Editor, in this workspace's or as Preferences › Interface › Open Editors says ([window/editor-types.md](../window/editor-types.md#opening-editors)). Back (or Done, in a pop-up window) returns to the dashboard, where the widget already is. From Home, whose area can't be swapped, it opens in a workspace that has a Layout Editor (Layouts, as JIG ships), which has room to build it; Home's tab returns. Only with no such workspace does it open in the pop-up.
- **Edit mode.** Whatever makes a layout opens it in **Edit mode**, to be built: the Layout Editor's New, File › Add, a dashboard's or a canvas's New Widget, the Widget editor's New, and a site's new Page.
- **Open in Layout Editor** on a placed widget (its right-click, or Open in the sidebar's Widget tab), and Open in the Resource Manager, open it the same way.

## Nodes

**Layouts are views,** so their *content* has no nodes: the workflows and nodes behind them do the work. Running a data source has no node of its own: Run Workflow runs the same workflow with the same values, and a node source's node is a node already.

**Layouts are data,** so making, changing and deleting them are operations with nodes, in the Layouts category, with a Layout input suggesting the layouts:

- **List Layouts** and **Get Layout**;
- **Create Layout**: a Type, and a Page Width and Height for a [fixed-size page](pages.md#fixed-size-pages);
- **Update Layout**: its Type, Page, Theme, Side and Surface; its Outputs and Events; a Layout's Pages; a Page's or Web Template's Template; its components' places and the widgets Widget and Repeat components show, in Components; and its data sources' project ([library/projects.md](../../library/projects.md#runs-carry-their-project));
- **Delete Layout**;
- **Rename Item Field** ([Renaming an Item Field](interface-and-bindings.md#renaming-an-item-field));
- **Render Layout**: its pages to a PDF or pictures ([Rendering](running-and-rendering.md#rendering)).

Create and Update Layout take what the editor makes: a source's `node`, a Repeat's own components with their Item bindings, a component's Overflow.

Layout assets get the asset nodes (List Assets, Set Asset Metadata, Move to Catalogue), like other kinds.
