# Input widgets

> Status: **Implemented**.

An input's widget is what it shows on the node while it isn't linked. Most follow from the socket's type ([../model.md](../model.md#sockets-and-types)). This page covers the hints that change an input's widget: suggestions from the engine, paths with a file dialog, dates with a calendar, factors and pixels as sliders, and curves.

## Suggested values

An input can name a **suggestion source**: `Input(str, suggest="agents")`. Its widget stays a free text field, but offers the values the source returns (`GET /api/suggest/<source>`), such as the agents.

- **Not a limit.** The value isn't limited to the suggestions: what isn't there yet can still be typed.
- **Labels.** A value that's one of the suggestions shows its label rather than itself, as Blender's ID fields show a name. So a Fill Prompt node reads *Summarize* rather than `prompt:3f1c…`, and the value is the field's tooltip. Typing a label exactly picks its value.
- **Fetched once.** Each source's list is fetched once for every field using it, and again after the user's data changes.
- **Sources** are async functions registered in the engine with `@suggestions("<id>")`. Each gets the current settings and the engine's operations.

A source registered with `by=True` is also given another input's value, which the input names: `Input(str, suggest="model_profiles", suggest_by="model")`. Chat's Profile offers the [profiles for its Model](../../ai/models/nodes.md#model-profiles) (`GET /api/suggest/<source>?by=<value>`, kept per value). While Model is linked, its value isn't known, so Profile offers every one.

The built-in sources: `workflows` (saved workflows, by id), `assets` (workflow asset keys), `catalogues` (catalogue paths), `defaults` (the shipped defaults, by id), `agents`, `behaviours`, `skills`, `chats`, `node_categories`, `node_types`, `tasks`, `task_lists`, `automations`, `variables`, `database.tables`, `assignees` (you, the agent running it, each agent) and `model_profiles` (given a model).

A model input is a `model` socket instead, whose picker lists every connection's models ([ai/models/connections.md](../../ai/models/connections.md#the-model-value)).

Suggestion sources are a small case of the shared-logic rule. The same operation backs the node that outputs the list (List Models, List Workflows, List Assets, List Catalogues), so a workflow sees what the widget offers.

## Paths

A text input that holds a path says so, as Blender's string properties do with their `FILE_PATH` and `DIR_PATH` subtypes: `Input(str, subtype="file_path")` or `subtype="dir_path"`. Its widget is still a text field, with a folder button after it, as in Blender. The button opens the file dialog ([editors/file-browser/file-dialog.md](../../editors/file-browser/file-dialog.md)) where the value points, and puts what's picked in the field.

A file path's dialog lists files. Accept with no name picks the folder shown, as Blender's does, for inputs that take either (Copy File's Path). A folder path's dialog lists only folders, and picks the one selected or else the one shown.

- **Relative when it can be.** A pick inside the files folder is kept relative to it, as Blender keeps paths relative to the .blend file, so a workflow moved with its files still finds them. Elsewhere the whole path is kept.
- **Folder and File.** Nodes that take a Folder and a File ([editors/file-browser/nodes.md](../../editors/file-browser/nodes.md)) declare which Folder a file goes with: `Input(str, subtype="file_path", folder="folder")`. Picking a file fills both, the folder in Folder and the name in File. While Folder is linked, File gets the whole path.
- **Where relative paths start.** A description says it with `{files}`, as in `"A folder. Relative paths start in {files}"` (`RELATIVE` in `nodes/common.py`).
  - In the tools it hands a model, the engine fills it with the files folder and its path: "the files folder (/home/sam/JIG)". The path differs between installs, and a model told only "the files folder" writes `files/notes` for it.
  - The editor is sent `{files}` with the path beside it, and fills it in once the description is translated (docs/architecture/i18n/keys.md#keys).
  - Without a path, as in a bare registry, it's "the files folder".
- **Pictures.** A file path that takes a picture says which. `Input(str, subtype="file_path", picture="shown")` is for one a place shows (PNG, JPEG, GIF, WebP: an agent's, a chat's, a dashboard's). `picture="any"` is for any JIG reads (Load Image's, BMP and TIFF too). Its dialog lists those and offers the image resources beside the files ([../images/image-values.md](../images/image-values.md#images-as-resources)). A resource picked fills in its reference, `image:<id>`.
- **Through groups.** A group's text input linked to a path input inside gets the button too, and a picture's dialog too, like a suggestion source ([../model.md](../model.md#special-nodes)). It does on an instance, in a dashboard's form and in an agent's settings. It always gets the whole path, having no Folder beside it.

Every built-in input that takes a path or a folder is marked: the File nodes, pictures for agents and dashboards, the database's export and import, and the Sharing nodes' files.

## Dates

A text input that holds a date says so too: `Input(str, subtype="date")`. Its widget is a text field with a calendar button and a clock button side by side above it, so the text keeps the whole row for a date and time.

- **Picking a day** writes it as `YYYY-MM-DD`, keeping a time already in the text (`2026-10-06T17:00`).
- **Picking a time** from the clock's lists (an hour, then a minute every 5) sets the time, on the day already there or today.
- **The field can still be typed in or linked.**

Create Task's Due is one, and so is every Date input of the [date nodes](../../nodes/dates.md#date-and-time). Blender has no date property; the buttons follow its path fields' button.

## Factors

A number input that's a fraction of something says so, as Blender's float properties do with their `FACTOR` and `PERCENTAGE` subtypes: `Input(float, min=0.0, max=1.0, subtype="factor")`, or `subtype="percentage"` for one from 0 to 100. Its widget is a slider, a fill bar over its bounds, which it must have (`min` and `max`, or the soft ones). Every other number is a plain field with arrows ([editors/window/forms.md](../../editors/window/forms.md#number-fields)).

- **Examples.** Random Value's Probability is a factor, and the agent and chat nodes' Dim a percentage.
- **Pixels.** A count of pixels is `subtype="pixel"`, Blender's `PIXEL`. It's a slider too, as the agent and chat nodes' Blur is, the same as the window's Blur ([editors/window/backgrounds.md](../../editors/window/backgrounds.md)). Blender draws it as a plain field ([departure](README.md#factors)).
- **Through groups.** A group's input linked to one inside gets the slider too, as a path input gets the button.

## Curves

A **Curve** input (`curve`) is Blender's curve mapping: a curve for each channel of its kind. The kind is the input's subtype: `Input("curve", subtype="rgb")` gives RGB Curves' C, R, G and B (`curves.CHANNELS`).

Its value is `{curves: {c: [{x, y, handle?}, …], …}, extend, tone, clip}`:

- **`curves`:** each curve's points in order of X. A point's handle is `auto` (left out), `vector` or `auto_clamped`.
- **`extend`:** `extrapolated` (the default) or `horizontal`.
- **`tone`:** `standard` or `film_like`.
- **`clip`:** `use`, and `min_x`, `min_y`, `max_x`, `max_y` (0 to 1).

The engine makes it a table and evaluates it as Blender's `colortools` does, auto handles and all (`curves.py`). The widget draws it with the same maths (`src/lib/utils/curve_map.ts`). Both are held to `curve_map_cases.json`.

Its widget is Blender's curve widget, on the node, which starts wider for it, and in the Node tab:

- **Over the curve:** Tone (RGB Curves'), the channels' tabs (C, R, G, B), Zoom In and Zoom Out, Clipping (Use Clipping, Min and Max X and Y, which keep points and the view inside) and the Tools menu: Reset View, Extend Horizontal or Extrapolated, and Reset Curve.
- **On the curve:** a click selects the nearest point, and Shift+click adds it to the selection. Ctrl+click, or a click on the curve, adds a point. Dragging moves the selected points, Shift finely and Ctrl on a grid of eighths. A point dropped on its neighbour goes. A drag on empty space pans the view.
- **Under it,** for the selected points: their handle type (Auto, Vector, Auto Clamped), the first one's X and Y, which move them all, and Delete, which keeps the curve's ends.

A curve converts to and from JSON, a missing curve becoming a line from (0, 0) to (1, 1), so an agent or a JSON node can give one. The view and the selection are the widget's own, not saved. Where this departs from Blender is in [Departures from Blender](README.md#curves).
