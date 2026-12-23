# Canvas workspaces

> Status: Implemented, with [widgets](canvas-items.md#widgets-on-a-canvas), [notes](canvas-items.md#notes-on-a-canvas), [text](canvas-items.md#text-on-a-canvas), [pictures](canvas-items.md#pictures-on-a-canvas), [annotations](canvas-items.md#annotations-on-a-canvas), [order](canvas-items.md#order-on-a-canvas), [aligning](canvas-items.md#align-and-distribute) and [frames](canvas-items.md#frames-on-a-canvas).

A workspace can be a **canvas** instead of tiled: an endless plane with **windows** on it, each window a tiled layout of its own. You pan and zoom the plane as you would Miro's board. Blender has nothing like it, so a canvas follows Miro, and its departures from Miro are in [Departures from Miro](departures.md#departures-from-miro). Home is always tiled.

What you can put on a canvas besides windows is in [Things on a canvas](canvas-items.md).

## Making and moving around a canvas

- **Making one.** + › **Canvas** adds an empty canvas, with its toolbar open to show what you can add. **Convert to Canvas**, on a tab's right-click, turns a tiled workspace into one: its layout becomes one window, with a margin of plane round it. A canvas isn't turned back, so Duplicate first to keep a tiled copy.
- **Panning:** a middle drag on empty space, Space and a drag anywhere, or a trackpad's two fingers over empty space. Over a window the middle button belongs to its editor, unless Ctrl is held.
- **Zooming,** toward the pointer, from 5% to 400%: the wheel over empty space, Ctrl and the wheel anywhere (over a window too), or a trackpad's pinch. Over a window the wheel alone belongs to its editor, so lists and chats scroll as they do elsewhere.
- **Framing:**
  - the Node Editor's buttons at the lower left, Zoom In, Zoom Out and Zoom to Fit, drawn as the Node Editor's are;
  - View's items;
  - right-clicking the empty plane: Zoom to Fit, Zoom to 100%, Zoom In and Zoom Out;
  - over empty space, Home or Shift+1 is Zoom to Fit and Shift+0 is 100%.

  Zoom to Fit shows every window, at most at 100%.

## Windows

- **What a window is.** Each is a card like a dashboard's placement. Above it is a **title bar**, styled like the placement's header and, like the title of a Miro frame, the same size at any zoom. The bar has the window's name (its first area's editor, until you rename it with a double-click), **Maximize** and **Close**.
- **Adding one.** Right-clicking the empty plane offers **Add ›**, as does Shift+A over empty space, with a search as the Node Editor's Add has. What it adds is centred where the pointer is:
  - **Editor ›**: a window of one editor;
  - **Workspace ›**: a copy of a tiled workspace's layout, an open one or a template as + lists them, at the size the window shows a workspace and named after it;
  - **Widget ›**: a widget ([Widgets on a canvas](canvas-items.md#widgets-on-a-canvas)).
- **Arranging them.** Windows and [notes](canvas-items.md#notes-on-a-canvas) are arranged the same way:
  - A drag on a title bar moves the window. Its edges and corners resize it, down to 240 by 160.
  - Edges and middles snap to other windows' within 6 pixels, and a line shows them lined up, as Miro's guides do. Ctrl turns snapping off.
  - A click on a bar selects the window, and Shift adds it or takes it away. A drag from empty space draws a box that selects what it touches (Shift adds). The selected move together. Esc or a click on empty space clears the selection.
  - A window you use comes to the [front](canvas-items.md#order-on-a-canvas).
- **Maximize** fills the view with the window at 100%. While it's maximized, its bar has **Back** first, as an [area's header](area-header.md) has.
- **Close**, also on a bar's right-click for every selected window, removes the window and its areas, even the last window.
- **Taking an area out.** Drag an area's corner out of its window onto the empty plane, and the area becomes a window of its own, the same size on screen, with that corner where you let go. Its neighbour takes its space, as Close Area does. A window's only area isn't taken out this way: its bar moves it.
- **Joining two windows.** Move a window by its bar and hold the pointer a moment just inside another window's edge (or over its bar, for its top). The other window is shown grown by the moved one's width or height. Let go, and their layouts become one, side by side or stacked, under the other window's name. Ctrl turns joining off, as it does snapping. Ctrl and a corner drag swap two areas in different windows too.
- **Inside a window,** everything works as in a tiled workspace: areas split, join and swap by their corners, and editors work at any zoom. A window is drawn scaled. The Node Editor and the Terminal, which measure the pointer themselves, are drawn at the zoom instead, once it settles ([decision 76](../../DECISIONS.md)). A window's corners are rounded.
- **Saved** in the layout as the workspace's `canvas`: its windows (each a rectangle, an area tree, maybe a name, and whether it's a widget), its notes and their order, its annotations and pen, its view (the point in the middle and the zoom, kept once it settles), and which window is maximized. The canvas's own area keeps its view options (Grid, Minimap).
- **Exported,** a canvas carries everything but which window is maximized, and its editors leave out their content view state ([library/sharing/exporting.md](../../library/sharing/exporting.md#what-exports-leave-out)). A picture carries its image resource with it ([library/sharing/packages.md](../../library/sharing/packages.md#image-resources)).

## The canvas's header

A canvas has a [header](area-header.md) of its own above the plane, as an area does, with the Node Editor's menus:

- **View:**
  - the **Toolbar** and **Sidebar** ([below](#the-canvass-toolbar-and-sidebar));
  - **Grid**, the dots on the plane, on by default;
  - the **Minimap**, off by default ([below](#getting-around-a-large-canvas));
  - **Zoom In**, **Zoom Out**, **Zoom to Fit** and **Zoom to 100%**;
  - **Go to Frame ›** ([Frames on a canvas](canvas-items.md#frames-on-a-canvas));
  - **Save Workspace…** and **Update Saved Workspace** ([Saved workspaces](workspaces.md#saved-workspaces));
  - **Header**, its [options](area-header.md#header-options): Show Header, Show Menus and Flip. Right-clicking the header gives them too.
- **Select:** **All**, **None** and **Invert**, over every window and note. A, Alt+A and Ctrl+I do the same over the empty plane, and its right-click offers them too.
- **Add:** what Shift+A offers, placed in the middle of the view.

While a window is maximized, the zoom items, Select and Add are greyed out, as the plane is out of sight.

The plane is the colour every editor is, not the colour of the gaps between areas, and shows a [background](backgrounds.md) as an area does.

The header, the view options and the background are kept as an area's are, in a `canvas` area of the canvas's own (`canvas.area`), which an export carries without its content view state. It isn't an editor type:

- the Editor Type menu doesn't offer it;
- a `canvas` area that a layout puts anywhere else (in a tiled workspace or a window, from an import or an edited file) is read as a Node Editor;
- but Preferences sets its view options and background, and lists its keys, as it does any editor's.

Over the header or the empty plane, the status bar shows the canvas's hints and the command palette its menus.

## The canvas's toolbar and sidebar

A canvas has the [toolbar and sidebar](toolbar-and-sidebar.md) every editor has, beside the plane. They're toggled from View, from the buttons at the header's right, and with T and N anywhere over the canvas but its windows, as in every editor.

- **The toolbar** is open at first, and is the Node Editor's. At its top are the [annotate tools](canvas-items.md#annotations-on-a-canvas) and their pen. Then come what Add offers, as sections: Note, Text, Image… and Frame, then Editor, Workspace and Widget. The field above them searches them by name and other words ("picture" finds Image…). Clicking one adds it in the middle of the view; dragging one onto the plane adds it where you let go. Its sections stay folded as you leave them. Both toolbars are the window's one Add list (`AddList.svelte`). It's hidden while a window is maximized.
- **The sidebar** has a **View** tab with the canvas's [frames](canvas-items.md#frames-on-a-canvas) as bookmarks, and Editor Settings: View's Grid and Minimap, the plane's [background](backgrounds.md), and the toolbar and sidebar's [Overlap and Sides](toolbar-and-sidebar.md#overlap-and-sides).
- **Overlap** lets the plane run under both, as the Node Editor's canvas does; the minimap moves clear of the sidebar and the zoom buttons clear of the toolbar. Without it they take their own room, and Convert to Canvas fits its window in the room the plane is left.
- Whether each is open is kept in the canvas area's state (`canvasSpace`), with the layout.

## Getting around a large canvas

- **The minimap** is the Node Editor's. It's View › Minimap, a view option off by default, kept with the canvas's area and set for every canvas in Preferences. It sits at the lower right, drawn as the Node Editor's is: every window as a rectangle, the selected ones in the primary colour, notes in their colours, and what's out of view shaded.
  - A click puts the view's middle there, as Miro's does, and a drag pans it. A drag that starts inside the view rectangle moves it from where you took it.
  - What it shows stays put while you drag, so nothing moves under the pointer.
  - The wheel over it zooms about the view's middle.
- **Going to a window.** The [command palette](commands.md#command-palette) lists the canvas's windows by their titles. Picking one brings it to the front and pans to it, as Show does, zooming in when the canvas is zoomed out to outlines.
- **Going to a note.** The palette lists the canvas's notes and texts too. Each is named by its first line that has words, with its Markdown's marks taken off, and found by anything it says. Picking one brings it to the front and pans to it, as for a window. Pictures have no words, so the palette doesn't list them.
- **Drawn at scale.**
  - Windows well out of view (more than a quarter of the view past its edges) aren't drawn. They're drawn again as a pan brings them near, one per frame, so a pan isn't held up drawing several at once; one already in view is drawn at once. Their editors start again, as a workspace's do when you switch to it.
  - Zoomed out below 25%, windows are drawn as **outlines**, as dashboards nested deep are: the title bar and a dashed outline with the window's icon, its editors not drawn. Going out this happens at once; coming back in, once the zoom settles. The wheel over an outline zooms the canvas, a drag moves the window, and a double-click zooms in to it.
