# Things on a canvas

> Status: Implemented.

Besides windows of editors, a [canvas](canvases.md) holds widgets, notes, text, pictures, annotations and frames. Most follow Miro's board; annotations and frames work as they do in Blender's Node Editor. This page covers each, and how they're put in order and lined up.

## Widgets on a canvas

**Widgets** sit among the windows as they do on a dashboard.

- **Adding one:** Add › Widget, or New Widget, which also opens it in the Layout Editor; or drag a widget from the Resource Manager onto the empty plane. It's centred where you let go, about the size a dashboard places it.
- **What it is:** a window of one [Widget area](../layout-editor/the-editor.md#a-widget-area) with no header and no corners: the widget alone, bordered, its runs going through the widget as that area's do.
- **Its bar** is named after the widget and shows only while the pointer is over it or it's selected. It moves, maximizes and closes it, as any window's bar does. Its edges resize it.
- **Right-clicking the widget** offers Refresh, Open in Layout Editor, and the sidebar with its parameters (N).
- It doesn't join other windows or take their areas, and Show puts another widget somewhere else rather than in it.

## Notes on a canvas

A **note** is Miro's sticky: a card of Markdown on the plane, tinted with its colour. **Add › Note**, or **Shift+N** over the empty plane, puts one where the pointer is and starts writing in it.

- **Writing.** Double-click a note, or choose Edit Text on its right-click, to write in it. Esc or a click elsewhere finishes; Ctrl+Enter is still Run, as it is while typing anywhere. A note shows its text as Markdown, as [chat](../chat/chat-editor.md#conversation) does, with working links, and grows to fit its text. Made smaller than its text, it grows back.
- **Arranging.** A drag anywhere on a note moves it. Notes are selected, lined up and moved together with windows, the same way windows are ([Windows](canvases.md#windows)). While a note is selected, its edges and corners resize it, down to 64 by 64. A note comes to the front when you use it, and [Order](#order-on-a-canvas) moves it in front of or behind anything else.
- **Colour.** Its right-click's **Colour ›** sets every selected note's colour: yellow, orange, red, pink, violet, blue, cyan, green or grey. These are the design system's palettes tinted into the theme's background, so they read in the light and dark themes alike.
- **Delete** (or X or Delete over the plane) removes the selected notes, texts and pictures. Windows are closed only by Close.
- A press on the plane ends typing in a note or in the toolbar's search.
- **Undo.** Adding, writing, colouring, moving, resizing and deleting notes are undo steps, as Miro's are, since what a note says is the user's. Where a window is isn't an undo step.
- Notes show in the minimap in their colours, and Zoom to Fit takes them in. Duplicating the workspace copies them. The [command palette](canvases.md#getting-around-a-large-canvas) finds them by what they say.

## Text on a canvas

A **text** is Miro's text: words on the plane with no card, at any size, such as a title over a group of windows. It's a note without its card, so everything about notes holds for it too, besides what's here. **Add › Text**, or **Shift+T** over the empty plane, starts one at the pointer to write in.

- **Its size.** A text is as wide as its words, each line as written, and as tall. Dragging its side edges sets a width, and from then on its words wrap to it. Dragging its corners scales it, words and all, to any size. Its right-click's **Size ›** is Small, Medium (a new text's size), Large or Huge.
- **Its colour** is the theme's text colour (Default), or one of the notes' palettes, in which its words are drawn. It has an outline only while pointed at or selected.
- **Empty text goes,** as Miro's does. A text left empty when writing ends is never added, so it isn't an undo step, and one emptied later is deleted.

## Pictures on a canvas

A **picture** is Miro's image: an [image resource](../../graph/images/image-values.md#images-as-resources) shown on the plane, arranged as notes are. It's a note that shows a picture rather than text, so it moves, is selected, lines up, is put in order and is undone as a note is. In the minimap it's grey.

- **Adding one.**
  - Drop pictures from this computer or from the File Browser onto the empty plane;
  - or paste them (Ctrl+V) with the pointer over the plane;
  - or pick one with **Add › Image…**, in the file dialog a background picture uses, from the files or the image resources. It's placed where Add was.

  Dropped files with no picture among them are left to the window, which imports a JIG file. Each picture is imported as the Resource Manager imports one: cleaned up, at most 2,048 pixels on its longer side, and kept once, so it's found in the Resource Manager's Images. An image dragged from there is placed as it is. Several pictures are placed in a row, centred where you let go, and selected.
- **Its size.** It's placed at its own size, one plane unit to a pixel, made smaller if it would fill more than most of the view. While it's selected, its corners scale it, keeping its shape, as Miro's do. It has no side edges.
- **Its right-click** offers View Full Size, Open in Image Viewer, Copy Reference and Save As…, as a Preview's picture does, then Align, Order and Delete.
- **Deleting it,** or undoing it, leaves its resource. Undoing the placing of a picture that was new to the resources deletes that resource too, as one step.
- **Its image deleted** from the Resource Manager still shows. The layout names it, so it's kept in the cache as an image in use is ([graph/images/image-values.md](../../graph/images/image-values.md#kept-while-used)), and undoing the delete brings the resource back. A picture whose image is gone from both says so. The canvas isn't listed among a resource's users, as the layout's areas aren't.

## Annotations on a canvas

Blender's **Annotate** tool draws on the plane.

- **Drawing.** Its tools are at the top of the [toolbar](canvases.md#the-canvass-toolbar-and-sidebar): Select, Annotate, Line, Polygon and Eraser. Or hold D and drag over the empty plane or a note; Alt+D draws a line, and D with a right-drag erases. Strokes are drawn in the pen's colour and thickness.
- **Where they lie.** Strokes lie just under the backmost window, over the notes behind it, and scale with the plane.
- **Kept** with the canvas in one layer. Each stroke drawn or erased is an undo step.

Everything else about them is in [annotations.md](../annotations.md).

## Order on a canvas

Windows, notes, texts and pictures are **one stack**, as everything on Miro's board is: what's in front hides what's behind it, whatever each one is.

A window, note or picture comes to the front when it's used or made, but not when you right-click it (or a window's bar), which leaves it where it is so Order can move it. Right-clicking one (a window's bar) offers **Order ›**. It acts on everything selected, windows and notes together, each keeping its place among the others:

- **Bring to Front** (Ctrl+Shift+]) and **Send to Back** (Ctrl+Shift+[) move past everything else.
- **Bring Forward** (Ctrl+]) and **Send Backward** (Ctrl+[) move one place, past the next one in the stack, as Figma's do. The keys work with the pointer over the plane.

Each is an undo step. Coming to the front when used isn't, just as where a window is isn't.

A canvas from before the stack keeps its notes under its windows until something is reordered. [Annotations](#annotations-on-a-canvas) lie just under the backmost window they touch, so under anything in front of it, and over everything when they touch no window.

## Align and distribute

With two or more selected, right-clicking one (a window's bar) offers **Align ›**. It acts on everything selected, windows and notes together, as Miro's and Figma's do:

- **Align Left**, **Align Centre** and **Align Right** line up their left edges, middles or right edges with the box round them all. **Align Top**, **Align Middle** and **Align Bottom** do the same down the plane. Each keeps its place along the other axis.
- **Distribute Horizontally** and **Distribute Vertically**, with three or more, leave the first and last where they are and make the gaps between them all the same, in the order of their middles.

Each is one undo step, the windows' places together with the notes', since it's asked for as Order is. There are no keys: Figma's Alt+A and Alt+D are Select None and an annotation's line here, as in Blender.

## Frames on a canvas

A **frame** is the Node Editor's frame, and Miro's: a named box round windows, widgets, notes and other frames, to keep part of the canvas together and to go to. It behaves as the Node Editor's does ([graph/model.md](../../graph/model.md#node-display)).

**Ctrl+J**, **Add › Frame**, or **Join in New Frame** on a right-click puts what's selected in a new frame, inside the frame they were all in. With nothing selected, Add puts an empty frame where Add was. Either way, you start naming it.

- **What's in it** is kept: each window, note and frame names the frame it's in. One let go with its middle inside a frame joins it (the innermost, when frames are nested), but nothing leaves its own frame by being dragged: dragged towards its frame's edge, the frame grows. **Alt+P**, or **Remove from Frame** on a right-click, takes the selected out.
- **It fits round what's in it,** 48 clear on each side, as the Node Editor's frame always shrinks to fit. An empty frame keeps its size, and its edges resize it.
- **Moving it.** A drag on its name moves it with what's in it, a frame inside it and what that holds too, and so does lining it up with Align. Deleting it leaves what was in it. Each of these is an undo step, the windows' places with it.
- **It lies behind everything,** the larger frames behind the smaller, so one inside another shows over it. It has no [Order](#order-on-a-canvas). Only its name and, while it's selected, its edges take the pointer. A press inside it belongs to the plane, so a box can select there, and a box selects the frame only when the frame is wholly inside the box.
- **Its name** is in a strip along its top, as tall as a window's title bar and the same size on screen at any zoom, so a window's bar inside never reaches it. Double-click it, or choose **Rename** on its right-click, to rename it. A frame without a name is "Frame". Its right-click also has **Colour ›** (Default, a grey, or a note's palettes), **Align ›** and **Delete**.
- **Going to one.** **View › Go to Frame** lists the frames by name, a frame inside another naming that one ("in Inputs"). The sidebar's **View** tab lists them too, as a tree, as the Node Editor's do, and the [command palette](commands.md#command-palette) finds them as View's items. Picking one selects it alone and fits the view to it.

In the minimap a frame is its outline. An export carries frames as notes.
