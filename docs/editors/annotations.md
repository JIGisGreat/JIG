# Annotations

> Status: **Implemented** on a canvas (`src/lib/app/annotate/`, `src/lib/app/canvas/annotations.svelte.ts`), in the Node Editor (`src/lib/graph/canvas/annotate.ts`), and on an image in the Image Viewer, in layers (`src/lib/editors/image/image-annotations.svelte.ts`, `engine/jig/annotations.py`).

Annotations are freehand marks drawn over the work: a circle round a group of windows, an arrow to a note, a word written by hand, a ring round what's wrong in a render. They follow **Blender's Annotate tool**, its tools, keys and eraser, as the [Node Editor](node-editor/README.md) and every other Blender editor have it. A canvas's and a workflow's annotations are never run or read by a workflow. An image's are, by the annotation nodes ([below](#on-an-image)).

## Drawing

- **The tools** are at the top of the toolbar, a [canvas](window/canvases.md#the-canvass-toolbar-and-sidebar)'s and the Node Editor's, as in Blender's:
  - **Select**, the usual: a drag on empty space selects;
  - **Annotate**, freehand;
  - **Annotate Line**, a straight line, from where it's pressed to where it's let go;
  - **Annotate Polygon**, a click at each point, the line following the pointer to the next, until Enter, Esc or a right-click ends it;
  - **Annotate Eraser**.

  With an annotate tool chosen, a drag on the empty plane or a note draws; over a window, the window's editors take it as always. Space and the middle button still pan.
- **The keys,** Blender's, whatever tool is chosen: hold **D** and drag to draw, **Alt+D** for a line, **Shift+Alt+D** and click for a polygon, and **D and a right-drag** to erase. They work over the empty plane and the notes, not over a window.
- **The pen.** While Annotate, Line or Polygon is chosen, the tools show the colour new strokes are drawn in (one of the design system's palettes, cyan first, near Blender's annotation colour) and their thickness, 1 to 10, as Blender's tool settings do. Both are kept with the canvas.
- **Kept as drawn, lighter.** A freehand stroke is smoothed a little and thinned to the points its shape needs, as Blender smooths and simplifies one, so a long scribble stays small to save and quick to draw. A click without a drag is a dot.
- **The eraser** cuts what's under its ring, 20 pixels across on screen as Blender's is, the rest of each stroke kept as strokes of their own, so a line loses only its middle.

## On a canvas

- **Where they are.** Strokes lie on the plane just under the backmost window they touch, its title bar included ([order](window/canvas-items.md#order-on-a-canvas)). So they're over the notes, texts and pictures behind it, and under it and anything in front of it, and no mark hides an editor in use. Touching no window, they're over everything, so a ring round a note just made shows. They scale with the plane, as Blender's do with the view, so a mark made zoomed out stays the size it was beside what it marks.
- **One layer.** A canvas's strokes are one layer, kept with it in the layout as its notes are, and carried with them when the workspace is exported or copied. Each stroke keeps its own colour and thickness.
- **Undo.** Each stroke drawn, and each drag of the eraser, is an undo step, named Delete Annotations when it leaves none, as the Node Editor names it. Right-clicking the empty plane offers **Delete Annotations** while there are any, one step.
- **Getting around.** Zoom to Fit takes the strokes in. They aren't selected, moved or lined up, as Blender's aren't; erase one and draw it again.

## In the Node Editor

- **Where they are.** Strokes are kept in the group shown, as Blender keeps them with the node tree, in the [workflow document](../graph/model.md#workflow-document) as layout only, as a node's `ui` is: the engine never runs or reads them. Each group, the workflow's top level too, has its own. They're drawn over the nodes, links and frames, as Blender's are, and move and scale with the view. An annotate tool, or D, draws over a node as over empty canvas; a node's fields, buttons and sockets keep their presses.
- **The tools** are at the top of the [toolbar](node-editor/header-and-sidebar.md#toolbar-and-sidebar) (T), with the pen while one of Annotate, Line or Polygon is chosen; the pen is kept with the area. The keys work whether the toolbar is open or not.
- **Undo.** A stroke drawn, an eraser's drag and Delete Annotations (the Node menu, or right-clicking the empty canvas, while there are any) are edits to the workflow, undone with Ctrl+Z as moving a node is, and saved with it.
- **Copied with the group.** Make Unique, Make Local and a workflow saved as another keep a group's strokes. Nodes copied, grouped (Ctrl+G) or pasted don't take strokes with them, as Blender's don't.
- **Read-only.** A linked group shows its source's strokes, and a locked workflow its own, but neither can be drawn on: only Select is offered, and D does nothing.
- **Getting around.** Home frames the nodes alone, as Blender's View All does.

## On an image

- **The tools.** The [Image Viewer](image-viewer.md)'s toolbar (T) has Blender's Image Editor's: **Sample** (a left-drag reads the pixel under the pointer), then Annotate, Annotate Line, Annotate Polygon and Annotate Eraser; the keys are the same. While one that draws is chosen, its settings are the active layer's, as Blender's annotate tool shows them: its colour, the layer picked from a menu (or New Layer), and its thickness.
- **Where they are.** Strokes are in the image's pixels, X from the left and Y from the bottom as Sample and Crop count them, drawn over it, so they zoom and pan with it; a stroke's thickness is in the image's pixels too.
- **Layers,** as Blender's annotation layers. The sidebar's View tab lists them top first, each with its colour (any colour, picked from its swatch), its name (double-click or F2 to rename, made unique as Blender's are: Note.001) and its eye, which hides it. + adds one on top, − removes the active one with its strokes, and the arrows move it. Under them are the active layer's **Opacity**, the layer faded as a whole, and **Thickness**, 1 to 10. A layer's colour, thickness and opacity are every one of its strokes'. A stroke goes on the active layer; with none, **Note** is made for it, as Blender makes its first. The eraser cuts every shown layer, as Blender's does.
- **Kept with the image, never in it.** JIG keeps an image's layers (`annotations/` in the data folder, a file each): a file's by its whole path, a reference's (a run's result, a resource) by its id. So a file keeps its layers when it changes, and loses them if it's moved or renamed. Load Image's reference to a file is an image of its own, without the file's layers. A reference is named by its content, so the same picture made again has the same layers.
- **Undo.** Each stroke, eraser drag and layer change is an undo step; a drag of Opacity or Thickness is one once it settles. Right-clicking the image offers **Delete Annotations** while it has layers: all of them, one step.
- **Kept at once.** Each change is written whole (`PUT /api/annotations`), and an Image Viewer showing the image reads a change made elsewhere (a run, another window) when it's announced.
- **The nodes,** in Media › Annotations (`nodes/image/annotations.py`), over the operations the Image Viewer uses (`read_annotations`, `write_annotations`, `draw_annotations`):

| Node | Does |
|---|---|
| **Read Annotations** | Image → Layers: the image's layers, bottom first, each an object with `name`, `colour` (hex), `thickness`, `opacity`, `hidden` and `strokes`, each stroke a list of numbers, X then Y for each point, in pixels from the bottom left. Empty when it has none |
| **Write Annotations** | Image, Layers → Image: the image's layers replaced, all of them, a name used twice made unique and what a layer leaves out given its default (colour #00D3F3, thickness 3, opacity 1, shown); an empty list removes them. Its side effect changes the user's data, so it's logged; the user's strokes aren't, as a canvas's aren't |
| **Draw Annotations** | Image, Layers → Image: the shown layers drawn into the pixels as the viewer shows them, the last on top, round-ended, antialiased and faded by their opacity; unlinked, the image's own. A grey is made colour; a picture's colour is mixed in sRGB, as the screen shows it, an EXR's in linear light, premultiplied, and an EXR stays one |

Drawing 400 strokes of 100 points into a 24-megapixel photo takes 0.6 s, one stroke 0.01 s, before reading it and writing the PNG.

## Departures from Blender

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| Layers | Annotation layers, each with its colour, thickness and opacity, changed for every stroke on it | One layer per canvas and per group in the Node Editor; each stroke keeps the colour and thickness it was drawn with. An image has Blender's layers | Marks beside windows are a few at a time, in a few colours: layers are more to manage than they give back. An image's marks are often kept apart, a pass of notes each, and drawn in by a node, so it has them |
| Where an image's are kept | In the blend file, an Annotations data-block linked to the Image Editor, shared by every image it shows | Per image, by JIG, a file's by its path and a reference's by its id | An image is a file or a reference, with no blend file; marks belong with the image they're on |
| Layer settings | Onion skinning, In Front, locking and the data-block menu | Colour, name, shown, opacity and thickness | An image is one frame, drawn over by nothing else |
| Where strokes are drawn | Over everything in the editor | On a canvas, just under the backmost window they touch, over everything when they touch none; in the Node Editor, over everything, as Blender | A window is live editors in use; a mark over one would be in the way, and a ring round it still shows round its edges. A new note is in front of the windows, so marks round one, touching none, show |
| Line ends | Annotate Line can end in arrows and other styles | Plain ends | Not yet needed; an arrow can be drawn |
| Stabilize Stroke | A setting that delays the stroke to smooth it as it's drawn | Every freehand stroke smoothed a little once it's let go | One less setting, and the stroke follows the pointer while drawing |
| Placement | 3D Cursor, Surface, Image or View | Always the surface shown; on an image, its pixels | JIG's surfaces are flat |
