# Nodes and links

> Status: Implemented; Planned: hiding socket values, and a warning when a workflow has no Group Output.

This page covers how the Node Editor draws a node: its header, colour, width, panels and state after a run, Run to Here, and the previews of its output. Then it covers links, multi-input sockets, frames used as bookmarks, and what's planned.

## Nodes

A node's header has, from the left:

- collapse;
- an icon for its kind;
- its title: its label, or its type's or group's name (double-click or F2 to rename);
- the group buttons, on a group instance;
- its state from the last run that reached it;
- **Run to Here** (▶), shown on the node under the pointer and on selected ones.

What each part does:

- **Icon:** the node type's own (`icon` in its descriptor, [graph/nodes/writing-nodes.md](../../graph/nodes/writing-nodes.md#shape)), else its category's, as the header's colour is its category's (`icons.ts`, `node-editor.css`). A group instance shows its group's icon, in the colour chosen with it, unless that wouldn't stand out on the header ([window/forms.md](../window/forms.md#icons)). The sidebar's Group Icon sets it for every instance of the group ([graph/groups.md](../../graph/groups.md#definitions-and-instances)).
- **Colour:** the category's, unless the node has its own: Node › Colour in its right-click menu (presets and Custom…) or Header Colour in the sidebar (`ui.colour`, the field a frame's colour uses).
- **Width:** drag either side edge to widen a node, as in Blender; the height stays automatic.
  - Dragging the left edge keeps the right one where it is.
  - A node is never narrower than its type's width, nor more than three times it.
  - The width is kept with the node (`ui.width`), so copies keep it, and each drag is one undo step (Resize Node).
  - Only the node dragged changes, as in Blender, even with others selected.
  - Sockets on the edge are above it, so taking one still draws a link.
- **Tooltips:** a socket's name, type and description show over its whole row (the socket, its field and its name), as Blender shows them over an input's field. A control in the row with a tooltip of its own (a suggested value's) shows that instead. The Node tab's fields show the same, linked ones too.
- **Panels** fold a node's inputs, as Blender's do ([graph/nodes/menus-and-panels.md](../../graph/nodes/menus-and-panels.md#panels)). Click a panel's header to open or fold it. Its toggle (Coat's weight) is in the header, and its contents are greyed while that's off or 0. A folded panel's links meet at its header.
- **Zones**, Repeat and For Each, are a pair of nodes with a tinted region behind them and their loop's body ([graph/zones/inspecting-and-editing.md](../../graph/zones/inspecting-and-editing.md#in-the-node-editor)).
- **Group instances** look like a stack of nodes, as Blender's do, with a header colour no category uses. Group Input and Output are plain grey. The workflow's own Input node has no fields: once the workflow has parameters, a line on it, *Set its values in the sidebar (N) › Workflow*, opens the sidebar on that tab, where each parameter's value is set (Blender keeps a modifier's inputs in its panel, not on the Group Input).
- **State:** the run time, or a database icon when its result is in the cache ([graph/execution/caching-and-live-runs.md](../../graph/execution/caching-and-live-runs.md#caching)). The icon is plain when this run put the result there, and has a bolt when this run reused it, in which case the node never showed as running.
  - **Skipped routes.** A node on a route a switch didn't take is dimmed and says *skipped*, with its links, until the next run or until the header's dimming button clears it ([graph/execution/running.md](../../graph/execution/running.md#lazy-inputs)). A group instance is dimmed when everything in it was skipped; otherwise the links out of its outputs whose values were skipped are dimmed.
  - Right-click › **Clear Cached Result** forgets the result (for a group instance, its nodes'), so the next run makes a new one.
  - Muted nodes say so.
- **Run to Here** runs the node and what it needs, cached results reused as usual, and shows its outputs in the node ([graph/execution/running.md](../../graph/execution/running.md#run-to-here)). Later runs that reach the node bring them up to date. It's for building a workflow in steps: run up to a point, look, carry on, and the steps already run come from the cache.

### Output previews

A node can show what it gives: its streamed text (a Chat's reply as it's written), the outputs Run to Here gave it, or a Preview node's value. This is under a fold, as Blender's node previews have Shift+H. Folded, it's one line: the last line being written while the node streams, else what's there in a few words ("Reply · 1,240 characters", "3 items", short text as it is). Click it, or press Shift+H for the selected nodes, to open or fold it.

- **Folded by default**, except on a Preview node, whose value is all it's for. Opening or folding is kept with the node (`ui.preview`, [graph/model.md](../../graph/model.md#node-display)) and is one undo step (Toggle Node Preview). In a group that can't be changed (linked, or a locked workflow), a click opens it there only, without changing the node.
- **Kept between runs.** A node keeps what it showed, and its state, until a run reaches it again. So running to one node doesn't wipe what the others show, and results can be compared. A run clears its own nodes' state and streamed text as it starts. Run to Here's outputs are cleared when the node runs again or as new ones arrive. Errors go with the next run.
- **Not drawn while folded,** so a big graph of chat nodes stays as quick as one without them.
- **Results in Info keep their type too.** What Run to Here or a Viewer gave is listed in Info as its socket's type draws it (a chart drawn, a picture shown, a colour as a swatch), as a Run's results are.
- **A Preview or Viewer that has nothing says why:** it was on a route a switch didn't take, its input doesn't feed the Output, the last run only went up to the viewer, or *Not evaluated: <node> failed* when the run stopped at a failed node.
- **Values are shown by their type**: a colour as a swatch, a chat history as a conversation, an image as its picture ([graph/images/image-values.md](../../graph/images/image-values.md#preview)), a chart drawn ([graph/charts.md](../../graph/charts.md#preview)), and anything else as text.

**Only the nodes in view are drawn**, and their links (Svelte Flow's `onlyRenderVisibleElements`). So selecting every node of a big graph, hiding sockets on them or letting them go changes only what's on screen. With 481 nodes, Select All takes 47 ms instead of 160, and showing a workspace with them 0.7 s instead of 1.1.

A node is drawn once when it comes onto the canvas, to measure it, so Home, frames and pushing nodes aside know every node's size. A node that changes size while out of view (Ctrl+H on a selection reaching past the edges) keeps its old size until it's back in view, and Home and a frame around it fit that.

A dragged node out of view is drawn only while one of its links is in view, as at any other time. Left to itself, Svelte Flow draws every node being dragged, in another order than the rest, so the nodes held by their links were moved in the page as a drag began and ended, and every element in them styled again: letting go of 1,000 nodes styled 29,000 elements in 570 ms while developing, and now 5,700 in 110 ms, its links drawn again.

## Links

A link is coloured by the type of the output it comes from, as Blender's wires are.

- **Into an input of another type** that converts the value (an Integer into a Float), it blends from the output's colour to the input's along the way, as Blender's do.
- **Into Any**, which takes a value as it is, it keeps its one colour.

It curves as Blender's noodles do: a curve whose ends leave each socket sideways, reaching a tenth of the distance between them across for each step of **Noodle Curving** (Preferences › Themes › Node Editor, 0 to 10, 4 by default as in Blender). At 0 links are straight. The link being dragged from a socket curves the same way (`noodle.ts`).

**While nodes move** (a drag, G, or a frame bringing its members), their links are drawn by the editor itself, every link that looks the same as one path (`MovingLinks.svelte`), and go back to Svelte Flow when the move ends. Svelte Flow made each of them again at every step of the move, which for 1,800 links was most of the step's time: moving 1,000 nodes with G now takes about 220 ms a step while developing, from 380. They look and sit as they do otherwise; a dragged node keeps its cursor, as in Blender, since Svelte Flow's closed hand made every element in 1,000 nodes be styled again as the drag began and ended.

## Multi-input sockets

A multi-input socket ([graph/nodes/special-sockets.md](../../graph/nodes/special-sockets.md#multi-input-sockets)) is drawn as a **pill**: a column with a rounded cap at the top and the bottom, two thirds of a row tall per link (one row when empty), so the node grows a little as links are added. Each link ends at the middle of its own slot, in order from the top.

Dropping a link onto it (a new link, or one picked up from elsewhere) puts it in the gap between links nearest the pointer, as in Blender: above the pill is first, below it is last.

- While dragging, a line shows the gap it will go in.
- The pill catches links dropped a little above, below and to either side of it, so the ends are as easy to hit as the middle.
- **Dragging a link off a slot** picks it up, as dragging off any input does (`pickup.ts`), and the slots below close the gap. Dropping it back on the same pill moves it, which is how links are reordered on the canvas.
- **Sidebar, Node tab:** each multi-input lists its links in order, by the source's node title and socket name, with move up, move down and remove. Clicking a row selects the source node.
- Collapsed, the node draws the socket as an ordinary one, and its links meet there.
- Ctrl+right-drag (cut links) and muting work on its links as on any other.

## Frames as bookmarks

Frames double as bookmarks for a big graph. **View › Go to Frame** lists the group's frames by label: an unlabelled one is "Frame", and a frame inside another names it ("in Inputs"). The sidebar's **View** tab lists them too, as a tree. Picking one selects it alone and fits the view to it, as Frame Selected would.

## Planned

- **Hide socket values** ([graph/model.md](../../graph/model.md#node-display)).
- A warning when a workflow has no Group Output ([graph/execution/running.md](../../graph/execution/running.md#group-output-semantics)).
