# Node definitions

> Status: **Implemented**. How nodes are written in Python. The node packs' development guide, *Adding a node* ([engine/jig/nodes/CLAUDE.md](../../../engine/jig/nodes/CLAUDE.md)), is the checklist. The nodes JIG comes with are in [nodes/](../../nodes/packs.md), a document per pack or family.

A **node** is a Python class in the engine. It declares its inputs and outputs as sockets and has a `run` method that turns the inputs' values into the outputs'. The engine describes every node to the editor, and the editor draws them all the same way from those descriptions, so nothing about a node is written twice.

These pages are for someone writing a node. They cover how a node is declared, the kinds of socket it can have, the lists of sockets a user edits, the widgets its inputs show, and how its inputs follow its menus and fold into panels.

## Its pages

- [Writing a node](writing-nodes.md): the shape of a node class, its options, why every input is a socket, properties that change the sockets, and what `run` can reach through `self.ctx`.
- [Item lists](item-lists.md): lists of sockets the user edits, numbered lists, lists that are a menu's options, lists of outputs, and lists of fields to pick.
- [Multi-input, on-demand and lazy sockets](special-sockets.md): sockets that take many links, outputs made only when used, inputs pulled only when asked for, and fields.
- [Input widgets](input-widgets.md): suggestions, paths, dates, factors and curves.
- [Menus, connections and panels](menus-and-panels.md): inputs a menu hides, options and names a menu gives, a model kind from a menu, inputs a connection uses, and panels.

The departures from Blender and the open questions are below.

## Departures from Blender

### Items as a menu

From [Items as a menu](item-lists.md#items-as-a-menu).

| Blender | JIG | Why |
|---|---|---|
| A menu's value is the item's identifier, and nothing else picks an item | The id is what's saved, but a run takes an item's name as well | Models and people typing a value give names: an id would tell a model nothing. |
| A menu socket links only to other menus | A menu converts to and from text, as every menu in JIG does, so a text can pick an item by name; read as text, a menu of items gives the item's id | Every other menu in JIG converts, and a model's text choosing an item is the useful case. |
| Each item has a description, shown as its option's tooltip | Items have none yet | Not yet built. |
| Items are added only in the sidebar | The node has an Add Item button too, as Index Switch has | Adding an option shouldn't need the sidebar open, and the two switches work alike. |
| The switches are of Menu too, a menu passed on with its options | Every type but Menu (and Any), Switch's, Index Switch's and Menu Switch's alike | A Menu socket's options come from what it's linked to, which a switch's two or more sockets can't share yet; text picks an item by name instead. |

### Factors

From [Factors](input-widgets.md#factors).

| Blender | JIG | Why |
|---|---|---|
| A `PIXEL` number is a plain field | A slider over its bounds, as a factor is | A picture's Blur is a slider in the window's backgrounds; the nodes that set one draw it the same. |

### Curves

From [Curves](input-widgets.md#curves).

| Blender | JIG | Why |
|---|---|---|
| A curve is a node's property, drawn on it, never linked | An input with the widget, linked like any other: a group or workflow can expose it, JSON converts to it | Every input is a socket (rule 1); a curve a workflow's caller sets is a grade they choose |
| The view's zoom and the selected points are saved with the curve | Kept by the widget while it's shown | They're how it's being looked at, not what it does, as the canvas's view is per area |

### Panels

From [Panels](menus-and-panels.md#panels).

| Blender | JIG | Why |
|---|---|---|
| A panel's toggle is a Boolean | A Float or an Integer too, its widget in the header | MaterialX's layers are weighted, not switched: OpenPBR's Coat Weight is how much coat there is |
| A panel's state is the node's, saved with it | The same, but in a linked or locked group, in the area alone and unsaved | Such a group can't be changed, and its inputs are still to be read, as its output previews open there |

## Open questions

- **Node packs from outside the repository** (review Q4): packs made in JIG are signed packages of groups and workflows ([nodes/packs.md](../../nodes/packs.md#packs-made-in-jig)). Whether they're also found in online repositories (a web server with a manifest of what it offers, perhaps with an account and an API key) is still open.
