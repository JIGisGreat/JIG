# Node Editor

> Status: Implemented; Planned: hiding socket values, and a warning when a workflow has no Group Output.

The Node Editor is the editor for workflows. A workflow is a graph of nodes joined by links, and the Node Editor is where it's built, run and looked at. It follows Blender's node editor: its menus, its keys and how nodes are placed, edited and grouped.

The graph it edits is described in [graph/model.md](../../graph/model.md), and groups in [graph/groups.md](../../graph/groups.md). These pages cover the editor itself.

## Its pages

- [Header, toolbar and sidebar](header-and-sidebar.md): the header's menus, the workflow browser, Run and the cache; the toolbar's tools and nodes; the sidebar's Node, View and Group tabs; and several workflows open at once.
- [Nodes and links](nodes-and-links.md): how a node is drawn, its state after a run, Run to Here, output previews, links and multi-input sockets, frames as bookmarks, and what's planned.
- [Editing and placing nodes](editing.md): the node menu, moving, copying, duplicating, renaming, swapping and deleting; placing nodes onto links and others, the grid and minimap; the Add menu and the Quick Menu.
- [Keymap](keymap.md): every shortcut in the Node Editor.
- [Departures](departures.md): where the Node Editor departs from Blender, and why.
