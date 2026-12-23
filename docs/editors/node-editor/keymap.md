# Keymap

> Status: Implemented.

Every shortcut in the Node Editor. They follow Blender's node editor, and where a key does more than its line says, its line links to where that's covered.

## Shortcuts

| Input | Action |
|---|---|
| `Shift+A` | Add menu at the cursor: a domain at a time, laid out whole ([Placing nodes](editing.md#placing-nodes)); typing searches. The toolbar (T) lists the same nodes to click or drag in. |
| `Alt+Q` | The Quick Menu: a pie of eight commands and node types ([Quick Menu](editing.md#quick-menu)); let go and click, hold and let go toward one, or press its number |
| `X` / `Delete` | Delete selected nodes and links (click a link to select it) |
| `Ctrl+X` | Delete with reconnect ([Editing](editing.md#editing)) |
| `G` | Move the selected nodes with the pointer: click or `Enter` to keep, `Esc` or right-click to cancel, `X` / `Y` to lock an axis ([Editing](editing.md#editing)) |
| `Ctrl+C` / `Ctrl+V` | Copy the selected nodes (the text selected in the editor, if there is any) / paste them centred on the cursor |
| `Shift+D` | Duplicate the selected nodes and move the copies |
| Drag a node's side edge | Widen it ([Nodes](nodes-and-links.md#nodes)) |
| `F2` | Rename the active node |
| `Shift+S` | Swap the active node's type |
| `Shift+Tab` | Snap to the grid while moving nodes |
| Right-click a node | Its menu ([Editing](editing.md#editing)); on empty canvas, the header's menus |
| Drop a node on a link | Insert it ([Placing nodes](editing.md#placing-nodes)) |
| Let a new link go in empty space | Search for a node to link it to ([Placing nodes](editing.md#placing-nodes)) |
| Drag a reroute's rim, or just outside it | Move the reroute; its centre draws a new link out of it |
| `Ctrl+right-drag` | Cut every link the stroke crosses |
| `D` + drag / `Alt+D` + drag / `Shift+Alt+D` + click / `D` + right-drag | Annotate: draw freehand / a straight line / a polygon (Enter ends it) / erase ([annotations.md](../annotations.md#in-the-node-editor)) |
| Drag from a linked input | Pick the link up: drop it on an input to move it there, anywhere else to remove it |
| `H` | Collapse or expand selected nodes |
| `Shift+H` | Fold or open the selected nodes' output previews ([Output previews](nodes-and-links.md#output-previews)) |
| `M` | Mute or unmute selected nodes ([graph/model.md](../../graph/model.md#node-display)) |
| `Shift+right-drag` | Add a reroute on every link the stroke crosses |
| `Ctrl+J` / `Alt+P` | Put the selected nodes in a new frame / take them out of their frames |
| `Ctrl+Shift+click` | Link the node's output to the viewer and evaluate up to it ([graph/execution/running.md](../../graph/execution/running.md#previews-are-observers)); again for the next output |
| `Ctrl+H` | Hide or show unused sockets on selected nodes |
| `A` / `Alt+A` / `Ctrl+I` | Select all / none / invert |
| `Home` | Frame all nodes |
| Drag on empty space | Box select |
| Click a node | Select it alone; clicking a field or button on one of several selected nodes uses it and keeps the selection |
| `Shift+click` | Add to or remove from the selection |
| Middle-mouse drag | Pan |
| Scroll | Zoom |
| Drag on a number field | Scrub the value (`Shift` = fine steps, `Ctrl` = snap). As in Blender, the pointer is hidden while dragging and comes back where it was, so a drag goes on past the screen's edge (the browser may say the page has the pointer: `Esc` gives it back) |
| Click on a number field | Type a value, or arithmetic such as `5 * (2+3)` (`Enter` commits, `Esc` cancels; [window/forms.md](../window/forms.md#number-fields)) |
| Click a number field's arrow | Step the value down or up |
| `Ctrl+G` | Make group from the selection, and enter it |
| `Ctrl+Alt+G` | Ungroup the selected group instances |
| `Tab` | Enter the selected group instance, or leave the current group |
| `Ctrl+Tab` | Leave the current group |
| `T` | Toggle the toolbar |
| `N` | Toggle the sidebar; opened with a node selected it shows the Node tab |
| `Ctrl+S` / `Ctrl+Enter` / `Esc` | Save / run (queued if a run is going) / cancel the run. Esc only cancels when no menu or dialog is open |
| `Ctrl+Shift+Enter` | Run Fresh: every node runs again, and the new results are cached ([graph/execution/caching-and-live-runs.md](../../graph/execution/caching-and-live-runs.md#caching)) |

Toggles follow Blender's rule: if any selected node lacks the flag it is set on all of them, otherwise it is cleared on all of them.
