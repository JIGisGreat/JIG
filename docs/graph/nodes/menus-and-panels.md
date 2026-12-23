# Menus, connections and panels

> Status: **Implemented**.

A node with many inputs shows only what matters. This page covers how an input says it follows a menu on the same node (hidden for some values, offering only some options, or named for each value), how a model input's picker follows a menu of kinds, how an input says which connections use it, and how a node folds its inputs in panels.

## Inputs a menu uses

Some inputs matter only for some values of a menu on the same node. Save Text's Delimiter and Padding matter only when If Exists is Number. The input says so, as Blender's node declarations do with `usage_by_menu`: `Input(str, usage_by_menu=("if_exists", "number"))`, or a list of values (`["append", "prepend"]`).

- **Hidden for the other values.** The node and the sidebar's Node tab hide the input for the menu's other values, as Blender hides the inputs its menus don't use. They show it again when a value that uses it is picked. Its value is kept meanwhile.
- **Shown while linked.** While the menu is linked it could be any value, so everything is shown. An input that's linked itself stays shown too, so its link stays attached.
- **Not picked for you.** A hidden input isn't offered where the editor picks an input for you: a node dropped on a link, or link-drag search.
- **The menu can be a property** too (Combine XYZ's Z and W follow its Dimensions).
- **Outputs too.** An output can say the same: `Output(float, usage_by_menu=("operation", ["length"]))`. Vector Math shows Value only for the operations that give one, and Vector for the rest, as Blender's does.

The run still gets every input. Hiding is only how the node looks, and a node reads only what its menu's value uses. An input that must be linked (one with no widget, such as a geometry) needn't be while its menu's value leaves it unused, the menu being a property or an unlinked input. So Mesh Boolean's Mesh 1 is asked for only by Difference.

Many nodes use it, among them the save nodes, Map Range, Integer Math, the vector nodes, the list nodes, HTTP Request, the Media nodes and Python Script.

## Options a menu offers

Some menus offer only some of their options for some values of another menu on the same node. Blender's Compare offers only Equal and Not Equal when its Data Type is String. The input says so: `Input("enum", options=[…], options_by_menu=("data_type", {"string": ["equal", "not_equal"]}))`. Values the mapping leaves out get every option. The other menu is a property or an enum input, as for [inputs a menu uses](#inputs-a-menu-uses). The registry refuses a mapping that names options or values the menus don't have.

The node, the Node tab and a dashboard's wiring offer only those options, for the other menu's value as set on the node. A value set before, or linked, that isn't offered is shown as the first option that is, and the node takes it so (Compare's Equal). So what's shown is what's done. The value is kept, and offered again when the other menu goes back. Compare uses it ([nodes/math.md](../../nodes/math.md#compare)).

## Names a menu gives

Some sockets mean something else for each value of a menu: Separate Colour's first output is Red in RGB and Hue in HSV. The socket says so, as Blender relabels a socket by its node's mode: `Output("image", names_by_menu=("mode", {"hsv": "Hue", "hsl": "Hue", "ycc": "Y"}))`. Values the mapping leaves out get the socket's own name. The menu is an enum input or a property, and an input can say the same.

- **Drawn for the value set.** The node and the Node tab draw the name for the menu's value as set on the node, linked or not, as a model kind from a menu is followed ([below](#a-model-kind-from-a-menu)).
- **Its id stays,** so its links and values do when the menu changes. An interface socket made from it is named as it's shown.

Separate Colour and Combine Colour use it ([../images/editing.md](../images/editing.md#compositing)).

## A model kind from a menu

A model input's picker offers the models of its kind, its subtype ([ai/models/connections.md](../../ai/models/connections.md#the-model-value)). Where the node asks for the kind, the picker follows that menu instead. `Input("model", subtype_by_menu="kind")` names an enum input of the node whose values are model kinds. The editor gives the field the kind set on the node, so picking Embedding lists the embedding models and shows the default embedding model when the field is empty. An empty value (List Models' Any) offers every kind.

Model Connection's Model follows its Kind. With Image, it offers to swap the node for Image Model Info, since JIG's image models are files that no model value names ([ai/models/connections.md](../../ai/models/connections.md#the-model-value)).

The menu's value as set on the node is what's followed, linked or not: what a link will bring isn't known until the run.

## Inputs a connection uses

A setting of a model call matters only to the services that send it. Anthropic's models take no temperature, and only Ollama takes a context length. The input says so with `connections`, the kinds of connection that use it: `Input(float, id="temperature", connections=("ollama", "openai", "google"))`.

- **Dimmed, not hidden.** While the node's model input (its first `model` socket) isn't linked, the editor works out its connection: from the id the value names, the default of its kind, or the connection listing a bare name. It dims an input whose kinds don't include that connection's, on the node and in the Node tab. Its tooltip says which service doesn't use it.
- **The value stays.** Unlike an input a menu doesn't use, it stays shown and keeps its value. So a node keeps its settings when its model changes back.
- **Agents too.** The Agents editor dims an agent's setting the same way, from the hints its behaviour's inputs take ([ai/models/nodes.md](../../ai/models/nodes.md#options)).
- **In a field list,** the Add menu offers such an input last, under the connection's name (*Ollama doesn't use*), still to be picked, as the model may change.

The run still gets the value, and each connection's adapter sends only what its service takes. Blender has nothing like it: its nodes don't reach outside services.

## Panels

A node with many inputs folds them in **panels**, as Blender's do (Principled BSDF's Subsurface, Specular, Coat…). The node declares them in order, `@node(..., panels=(Panel("coat", "Coat", toggle="coat_weight"),))`, and each input names its own, `Input(float, panel="coat")`. An input that names none is drawn outside them.

Registration refuses:

- an input or list naming a panel the node doesn't have;
- an output or zone list in a panel;
- a panel with no inputs or list;
- a toggle that isn't a Boolean, Float or Integer input in its panel.

The descriptor has `panels` (`id`, `name`, `toggle`, `description`), and each input and list its `panel`. MaterialX's nodes fold theirs by its folders ([nodes/materials.md](../../nodes/materials.md#panels)). A group's interface has panels of its own ([../groups.md](../groups.md#panels)).

**JIG's own large nodes** fold their less used inputs, each node's panels listed in its document: Chat and Agent (their Options list in Advanced), HTTP Request (its Secret Headers list in Advanced), Save Media, Extract Frames, Render Notes, Send Mail, Save Draft, Find Messages, Make PDF, Encrypt PDF and Run Command (its Environment list in Advanced), whose Sudo is its panel's toggle. A panel only draws. An input's id, its place among the descriptor's inputs and its links stay, so a workflow saved before a panel was added loads as it was (`PANELLED` in `test_node_panels.py`).

- **Drawn** in Blender's order: the outputs, properties and inputs outside any panel; then each panel, a header with an arrow and its name, and under it its outputs and inputs; then the empty sockets that add one. Clicking the header opens or folds it.
- **A toggle** is drawn in the header in place of the name, its widget named for the panel and its socket on the header's edge. It's an on or off, or a weight, as OpenPBR's Coat Weight is. While it's off or 0, and not linked (its value then isn't known), the panel's sockets and widgets are greyed, as Blender's are, on the node and in the Node tab. The greying is only drawn: they can still be linked, have a link picked up off them, and be edited. An input greyed for its link too is greyed once.
- **Folded by default,** as Blender's are, and kept open per node in its `ui.panels` (`{"coat": true}`, [../model.md](../model.md#node-display)). Opening or folding one is an undo step. In a group that can't be changed (linked or locked) it opens and folds for the area alone, as an output preview does.
- **Links stay.** A folded panel's linked sockets are drawn on its header, so their links meet there, as Blender's do. The rest aren't drawn. Hide Unused (Ctrl+H) leaves out a panel with nothing linked.
- **Item lists.** An input list names its panel too, `Items(..., panel="advanced")`. Its items, its empty socket and its Add button are drawn in the panel as its inputs are: on its header only while linked, greyed by the toggle, and left out by Hide Unused with them. A panel holding a list is drawn for its Add row, even when nothing else in it is shown.
- **The Node tab** puts each panel's values under a fold of its own, opened and folded with the node's, its toggle in the fold's header, and a list in the panel after them.

Where panels depart from Blender is in [Departures from Blender](README.md#panels).
