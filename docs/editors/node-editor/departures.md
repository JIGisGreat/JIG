# Departures

> Status: Implemented.

The Node Editor copies Blender's node editor. This table lists where it departs on purpose, and why. The pages that describe each behaviour are [Header, toolbar and sidebar](header-and-sidebar.md), [Nodes and links](nodes-and-links.md) and [Editing and placing nodes](editing.md).

## Departures from Blender

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| The node's description in the sidebar | In the tooltip over the Add menu's entry only | Its first sentence on the Node tab, the rest and its sockets' folded below | A node's description says what it needs and gives; models read the same text as tools ([ai/tools/nodes-as-tools.md](../../ai/tools/nodes-as-tools.md)) |
| Link-drag search and inputs a menu hides | Entries that also set the menu, so the socket is used | Inputs the new node's menus hide are left out | Fewer entries, and the menu is one click away on the node; may follow Blender later |
| The Add menu's top level | A menu per kind of node (Input, Geometry, Texture, Utilities…), Group and Layout last | Ten domains by what they're for (Utilities, Logic, Data, Documents, Media, 3D, AI, Communication, Resources, Design), Group and Layout under Utilities | JIG has hundreds of nodes for many jobs, and a menu per kind grew to 19, some three levels deep; a domain at a time is easier to find one's way around |
| The Add menu's headings | Blender's own groups | Blender's where JIG has its nodes; Compare and Boolean Math in Logic, not Utilities › Math, and Field in Logic; the shader headings in 3D after Material, named Shader Input, Shader Colour and so on | Choosing and comparing are one job, and the shader headings sit beside Geometry's own Read, Write and Sample |
| The Add menu's shape | A menu with submenus that cascade, a heading's nodes in columns in some | A mega menu: the domains down the side, the one chosen laid out whole in columns, a details panel for the node pointed at | A domain of 100 nodes or more (Media, 3D) is a long walk through submenus; laid out whole it's read at a glance, and the panel says what a node does before it's placed |
| Searching the Add menu | A node's name, and the items of its menus ("Math ▸ Add") | A node's name, and other words its node pack gives it (`search=`) | Nodes that do more than their names say are found by what people look for: File Info tells whether a file exists, which is how it was asked for |
| The Quick Menu | Quick Favourites (Q): a menu of any commands and menus added from their right-click | The Quick Menu (Alt+Q): a pie of eight, commands and in the Node Editor node types too | A node editor's most common act is placing a node, and a pie of them is a flick away; Alt so the key works in editors where Q is typed |
| Linking would create a cycle | Allowed, link drawn red | Link refused, and the status bar says why when it's let go on a socket (a loop, or types with no conversion) | Cycles can never evaluate, and refusing them is simpler than carrying invalid links through the document and engine |
| A socket type change makes a link invalid | Link kept, drawn red | Link removed, with a notice | Same reason. Revisit if keeping invalid links visible turns out to matter. Relinking a reroute to a different type does the same to the links after it. |
| Group Input/Output at the top level | Always "Group Input" / "Group Output" | "Input" / "Output" | At the top level they are the workflow's parameters and results, not a group's interface |
| Viewer | Re-evaluates continuously while active | Ctrl+Shift+click runs once, up to the viewer only | Runs are explicit in JIG (AI nodes are slow), and a branch can be checked without running what comes after it |
| Frame shrink | An option | Always on for frames with nodes in them | Simpler; an empty frame can still be sized by hand |
| Toolbar (T) | Tools for the editor | The annotate tools, then a list of node types to add | Makes nodes easy to find while learning; Select and Annotate are the tools JIG's node editor has to pick |
| Reordering a multi-input's links | Drag the link ends | Drag the link ends, or move them up and down in the sidebar | Joins of many inputs (tools, prompt parts) are easier to sort as a list |
| Run to Here | None: the viewer shows a value, nothing runs part of a tree on request | ▶ on a node runs up to it and shows its outputs | Workflows run explicitly and some steps are slow (AI); building one a step at a time, with the cache keeping what's done, is the point |
| Nodes dropped on others | Overlap | Push the others aside | Overlapping nodes hide sockets and links; asked for by the user |
| Dragging a reroute | Draws a link out of it; G moves it | Its centre draws a link, its rim and a ring around it move it (G too) | Reroutes are small, and moving them is what they're most often taken hold of for |
| Linked inputs in the sidebar's Properties | Not shown | Shown greyed out, with a link button naming what feeds them that selects it | Every input is in one list in the node's order, and it says where a value comes from |
| Skipped routes | None: a node tree is evaluated as a whole, and nothing shows what a Switch left out | Dimmed until the next run, cleared by a header button lit while they are, apart from the cache | A route not taken is a run's result to look at, not a cached value, so it isn't cleared with the cache; asked for by the user |
| Node colour | Tints the whole node | Colours the header | The body keeps the theme's colours, so widgets stay readable |
| Minimap | None | View › Minimap, off by default | Big graphs are easier to find one's way around with it; asked for by the user |
| Frames as bookmarks | None: frames are only labelled boxes | View › Go to Frame and the sidebar's View tab list them, and picking one fits the view to it | A big workflow's frames name its parts, so they're the natural places to jump to; asked for by the user |
| Output previews | Node previews (shader images), shown per node | Every output a node shows (streamed text, Run to Here's, a Preview's value) folds to a line, folded by default but on a Preview node | A chat reply or a long value can be taller than the node; asked for by the user |
| Runs | None: a render is one job | A count by Run queues that many runs, each its own, the seeds moving for each | From ComfyUI's batch count, for many samples of one workflow; Blender has no queue |
| Format String's inputs | Edited by hand in the sidebar | Made, renamed and removed as `{placeholder}`s are typed, matched by name so links stay with theirs; by hand only while Format is linked ([graph/nodes/item-lists.md](../../graph/nodes/item-lists.md)) | A template's inputs are already written in its text; asked for by the user |
