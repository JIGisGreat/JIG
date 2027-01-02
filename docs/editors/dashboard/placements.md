# Forms, widgets and editors

> Status: Implemented.

A dashboard holds three kinds of placement: a workflow form, a widget made in the Layout Editor, and an area widget, which holds a whole editor. This page covers each, how a widget's height is fitted, and dashboards nested inside each other.

## Workflow forms

A placed workflow shows:

- **Inputs:** its Group Input values as fields, drawn with the same widgets as its sockets. An input takes how its widget looks from what it reaches inside the workflow, as a group instance's does ([graph/model.md](../../graph/model.md#special-nodes)). So one that reaches a menu is a menu of that menu's options, known without running it (the target's `hints`, `GET /api/targets/<key>`). Saving the workflow reads them again, so a changed menu shows without a reload. What's typed is kept with the placement once it settles (for the session only, when the dashboard keeps its [author's state](apps.md#the-authors-state)). Run uses it straight away.
- **Status:** while it runs, Running… or Queued (with how many runs are ahead); if it fails, the error.
- **Outputs:** shown as Preview nodes show them. Text is rendered as Markdown.

When it runs by itself is set by **Runs** in the sidebar:

- **When Run is pressed:** only by hand.
- **When it's shown:** whenever the dashboard is shown.
- **On a timer, while shown:** every so many seconds (at least 10), while any area shows the dashboard.

Runs started by hand are interactive. Runs a form starts by itself are background runs, which wait for the user's ([graph/execution/run-queue.md](../../graph/execution/run-queue.md#run-priority)). A form doesn't start another background run while its last is still waiting or running, or when it ran a moment ago. So a dashboard shown in two areas runs once.

### Results

Results are kept for the session, so every area showing a dashboard shows the same ones. A run that fails without results shows none; a run stopped by the user leaves the last ones shown.

- **Keep Results**, a switch in the sidebar's Widget tab (`keep_results`), off at first, keeps a form's last results past the session: they're still there after a reload or a restart. Only a workflow form has it. Results it kept, until the form runs again, say when they're from under them ("From Today 9:02 p.m."), so they don't pass for a fresh run's.
- **Where:** the engine keeps them beside the dashboard's pictures, in `data/dashboards/<id>/results.json`, by placement id, and gives them with the dashboard (Get Dashboard, each form's `kept`: its `outputs` and when, `at`). Each run of the form that succeeds replaces them, whether run by hand, when shown or on a timer; one that fails lets go of them, as the session shows none; one stopped leaves them. A run queued before one that has already ended changes nothing, so an older run ending last never replaces newer results.
- **What they keep:** what they name in the cache (an image, Media, geometry) is kept while they keep it, as the result cache's entries are ([graph/images/image-values.md](../../graph/images/image-values.md#kept-while-used)).
- **Let go** when the switch goes off, the form's workflow is changed, the form is removed, its dashboard is deleted (an undo of the delete brings it back without them) or an import replaces the dashboard. Turning the switch on again starts with none until the form runs, and undoing Stop Keeping Results turns it on without them; the switch's tooltip says it drops what it kept.
- **This install's alone:** they're view state, so an export or a backup of the dashboard doesn't carry them, an import never writes them, whatever the file holds, and Delete Everything clears them. Turning the switch on or off is a change to the dashboard, an undo step.

A form's run goes through `Operations.run_placement` (`POST /api/dashboards/{id}/placements/{placement}/run`), with the values being typed laid over the saved ones. Its source in the queue and the log is the dashboard and the form.

## Widgets

A placed widget ([layout-editor/README.md](../layout-editor/README.md)) is drawn as in the Layout Editor. Its header has its title and **Refresh**, which runs its data sources again. Its parameters are set in the sidebar's Widget tab.

- **Shared for the session.** Its controls' values and its data sources' runs belong to the placement for the session, so every area showing the dashboard shares them and runs them once.
- **Logged as the dashboard's.** Its runs go through the placement, so the queue and the log name the dashboard.
- **Missing.** A deleted widget's placements say it's missing until it's back (undo) or removed.
- **Its card.** It's on a translucent, blurred card while its Background is **Card**, as it is at first, and the Layout Editor's canvas draws it on one too ([layout-editor/layout.md](../layout-editor/layout.md)); a page has no Card. With **None** there's no card at all, so the dashboard's background shows through it. With its header hidden too, it sits there as an editor does; in Edit mode a dashed outline shows where it is.
- **A site's posts.** A list whose Source is Posts lists its Site's, published, drafts, scheduled or all, and each item opens its post in the Sites editor ([library/sites](../../library/sites/building-a-site.md#posts-lists-inside-jig)); with no Site, it says to choose one.
- **Loading.** While its data sources run it's dimmed, with a spinner in its middle. A display with no value yet draws a [placeholder](../layout-editor/components/display.md#placeholders) its size.

### Fitting a widget

A widget's Height is **Fit** (at first) or a number of rows ([layout-editor/the-editor.md](../layout-editor/the-editor.md)).

- **Placed with Fit,** it's drawn at its rows, then measured at its width once its data sources have answered. It's given the rows its header and content need, and what it lands on moves down. Placing and fitting are one undo step.
- **After that** it's a placement like any other, resized by hand.
- **Fit Height**, in its right-click, fits it again as a step of its own, after its content or its width has changed.
- What fills its space rather than having a height of its own (a stretched component, a grid's Equal rows) is measured at the height it needs.

## Area widgets

An area widget is an area, with any editor in it, placed on a dashboard: a Tasks board, a Chat, the Info log, a Terminal, a File Browser, a node editor, another dashboard. Every editor is a widget this way, with nothing built for it.

- **The area** is like a workspace's ([window/workspaces.md](../window/workspaces.md#areas)). It has the editor's own header (its editor-type menu, menus and Back), toolbar and sidebar, and the [header options](../window/area-header.md#header-options), so a widget can hide its header and be just the board. It's fixed in the widget: no corners, splits, joins, maximizing or closing.
- **The widget's own header,** with its title, shows only in Edit mode (to move it by) or when the widget has a title, since the editor has a header of its own.
- **Edit mode** covers the editor, which is inert there, so the widget can be selected, moved and resized. Its right-click is the widget's (Widget Settings, Remove). Outside Edit mode the editor is live, and right-click is the editor's.
- **Opening other editors** from inside it uses the pop-up window, as from Home, since its area can't be swapped ([window/editor-types.md](../window/editor-types.md#opening-editors)). An editor in a widget counts as one of the workspace's when something is shown, after the workspace's own areas.
- **Fed by wires.** An editor that shows content takes it as an input in the wiring ([Editor descriptors](apps.md#editor-descriptors)): a Text Editor's text or file, an Image Viewer's image, a Media Player's media, a Document Viewer's or a Spreadsheet's file, a 3D Viewer's geometry, and a File Browser's file to show. A value given is shown as the editor's Open shows it, so a workflow's result goes straight into it. A Text Editor given text shows it as a text of its own, unsaved and new, which the next value replaces while it's unchanged. It's a result shown, so closing the window doesn't ask about it. These are the editors that show one thing from a value. The Info log, a Terminal, a Tasks board or a Chat shows what it holds instead, and a sequence or a Docs page waits until a workflow gives one.
- **What's kept:** the editor (its type, its state per editor type and its Editor Settings) belongs to the placement, in the dashboard's document, as a layout keeps an area's.
  - Every area showing the dashboard shows the same editor, and Duplicate and sharing carry it.
  - It's view state, saved through `Operations.set_placement_area` (`PUT /api/dashboards/{id}/placements/{placement}/area`) about a second and a half after it settles, as the layout is. It's not an undo step and not in the log.
  - What's shown in a window wins over what's saved, for that window's session: an undo of a move that wrote an older editor back is saved over again.
  - Update Dashboard sets a placement's `area` with the rest of it.
  - A dashboard that keeps its [author's state](apps.md#the-authors-state) keeps the editor for the session instead, and so does a phone, in a copy of its own ([window/phone.md](../window/phone.md)).

### Nested dashboards

A Dashboard editor in a widget can show any dashboard, the one it's on included. Dashboards are drawn in full **three deep** (`NESTED_DASHBOARDS`). A dashboard deeper than that is **scaffolding**: its placements are dashed outlines with their titles and icons, with no editor shown and nothing run inside. So a dashboard that shows itself ends in outlines rather than drawing forever, and nothing is refused. A nested dashboard is given its [parameters](apps.md#a-dashboards-parameters) by its area widget.
