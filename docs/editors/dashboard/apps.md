# Dashboard apps

> Status: Implemented: wires, editor descriptors, the Wiring view, Keep Author's State, a dashboard's parameters and sharing an app; editors fed with content, and logic in the wiring.

A dashboard whose widgets are **wired together** is an app: a button runs a workflow and its results show in another widget, a File Browser's selected file feeds a form's input, a Select filters a Tasks board. Dashboards are shared like other resources, so an app made from a few workflows is handed to someone else whole ([Sharing an app](#sharing-an-app)).

This page covers how wiring works and what each placement offers to it, what a viewer's changes do to the author's set-up, a dashboard's parameters, and sharing an app. How wires are kept, edited and decided is on [Wires and logic](wiring.md).

## How wiring works

- **It's the widget's bindings, across the dashboard.** Inside a widget, a property is bound to a data source's output or a control's value ([layout-editor/interface-and-bindings.md](../layout-editor/interface-and-bindings.md#bindings)). Wiring lets the source be another placement's output or one of the dashboard's parameters. It's the same binding, typed with socket types and converted by the engine's conversions.
- **Wiring routes and decides; workflows think.** Wires carry values and events: this press runs that workflow, that output goes there. Between them the wiring has a few **logic nodes**, Compare, Boolean Math and Switch, so what's shown or sent can be decided there without a workflow for it ([Logic in the wiring](wiring.md#logic-in-the-wiring)). They're the node editor's own nodes, doing what they do there. Anything more (maths, text, filters) goes in a workflow on the path, so the wiring never grows into a second, weaker node system.
- **Two views of the same wires.** The wires are stored as bindings on the placements and the logic nodes, addressed by id and socket id, never by names ([Wires](wiring.md#wires)). The Widget tab lists them ([Wiring in the Widget tab](wiring.md#wiring-in-the-widget-tab)), and Edit mode's **Wiring** view draws the placements as nodes with their sockets and links ([The Wiring view](wiring.md#the-wiring-view)). Either edits them.
- **Pushed, not pulled.** A workflow is evaluated by pulling from its Group Output; wiring reacts to what happens (a press, a change, a run finishing). That's a departure from the graph model, recorded in [the departures](README.md#departures-from-blender) and not to be copied into workflows. Wiring that loops back on itself is refused, as cycles are in groups. Each event runs what it reaches once, and value changes wait for typing to settle before they run anything.
- **The author's state and the viewer's.** An area widget keeps its editor (the folder shown, a filter, the header options), so setting it up is setting its default. **Keep Author's State** makes what a viewer changes last only their session ([below](#the-authors-state)).
- **A dashboard's interface.** A dashboard has parameters, like a widget, so one placed inside another (a [nested dashboard](placements.md#nested-dashboards)) is given its values like a group instance ([below](#a-dashboards-parameters)).
- **Showing things.** A workflow behind a button can show what it made, or open an editor, with the Show node, in the window the button was pressed in ([architecture/operations/window.md](../../architecture/operations/window.md#show)). It can tell the user something with Notify, in the tray or as a toast ([#notify](../../architecture/operations/window.md#notify)).

## What each placement offers

- **A workflow form:** its inputs and outputs, Run as an action, and Finished as an event.
- **A widget:** its parameters as inputs, the outputs and events of its interface ([layout-editor/interface-and-bindings.md](../layout-editor/interface-and-bindings.md#its-interface)), and Refresh.
- **An area widget:** what its editor type declares in an **editor descriptor**: a few chosen values, not its whole state.

### Editor descriptors

The window's editor plan declares, per editor type, what an area widget takes (inputs), gives (outputs) and can be asked to do (actions), each a socket id and type (`src/lib/app/editor-sockets.ts`). An input is set into the area's state for the editor, as the editor itself sets it, and an output is read from it, so an editor that isn't shown yet starts from what it was given. The engine has the same ids and types (`editor_sockets.py`), which it checks wires against. An editor type without a descriptor takes and gives nothing.

| Editor | Takes | Gives | Does |
|---|---|---|---|
| File Browser | Folder (shown as Go shows it, onto Back), Show File (its folder shown, it selected) | Folder, Selected File (the first selected) | |
| Tasks | Task List, Search, Tag (the filter's) | Selected Task | |
| Chat | Agent (new chats start with), Message (the message box) | | Send |
| Dashboard | The shown dashboard's [parameters](#a-dashboards-parameters) | | |
| Text Editor | File (opened as Open does), Text (shown as a text of its own) | | |
| Image Viewer | Image (an image or a picture's path) | | |
| Media Player | Media (Media or a file's path) | | |
| Document Viewer, Spreadsheet | File | | |
| 3D Viewer | Geometry (a geometry or a 3D file's path) | | |

## The author's state

**Keep Author's State**, a switch in the sidebar's Dashboard tab (`keep_author`), makes the dashboard an app's. What a viewer changes lasts their session, shared by every area showing it, and the next session starts from what's saved. It's off at first, so a dashboard of one's own keeps what's done to it.

- **What it keeps for the session:** area widgets' editors (the folder shown, a filter, the header options) and workflow forms' typed values. A widget's controls, and the values events send, last the session either way ([Widgets](placements.md#widgets), [Wires](wiring.md#wires)).
- **What's still saved:** Edit mode's changes, which are the author's (placing, moving, the Widget tab's settings and values, wiring), each an undo step as before.
- **Save as Author's State**, under the switch while it's on, saves what's shown now, the area widgets' editors and the forms' values, as what each session starts from, in one undo step. It's there because an area widget is inert in Edit mode: its editor is set up outside it, then saved.
- **Turning it off** saves the area widgets' editors shown, as they are. A form's values typed this session are saved the next time it's typed in.

## A dashboard's parameters

A dashboard has **parameters** (`parameters`), as a widget has ([layout-editor/interface-and-bindings.md](../layout-editor/interface-and-bindings.md#its-interface)). Each has an id, a name, a socket type, a default and a description; a List has its items' fields ([layout-editor/interface-and-bindings.md](../layout-editor/interface-and-bindings.md#list-parameters)). Its placements' inputs are bound to them (a `param` binding), and an event can send one, so one dashboard serves many cities, projects or lists. Renaming a List's field renames it in its Default; its values are the area's view state, and keep theirs ([layout-editor/interface-and-bindings.md](../layout-editor/interface-and-bindings.md#renaming-an-item-field)).

- **Defining them:** in Edit mode, the sidebar's Dashboard tab lists them under *Parameters*, with Add Parameter. Each change is an undo step, as any change to the dashboard. Removing one takes the wires that named it, and its inputs go back to their own values. In the Widget tab, an input's button offers **Parameter**; in the Wiring view, they're the Parameters node.
- **Their values** are the area's, as a Widget Viewer's are ([layout-editor/README.md](../layout-editor/README.md)). They're set under *Parameters* in the Dashboard tab outside Edit mode, kept with the area's state, and the default where none is set.
- **Nested,** a Dashboard area widget takes the shown dashboard's parameters as its inputs (its editor descriptor's, from the dashboard it shows), so other placements' outputs are wired into them as into a group instance's. They're set into the nested editor's state, as its sidebar sets them, and kept with the area widget's editor.
- **One session:** a dashboard's session is shared by every area showing it (its forms' results, its widgets' runs, what wires sent), so its parameters' values are too, the last given winning. A dashboard shown in two places with different values shows the last given in both ([open question](README.md#open-questions)).

## Sharing an app

An app is shared as any dashboard is ([library/sharing/README.md](../../library/sharing/README.md)). Its package carries what it places and what its wires run, found by the keys in it: each form's workflow, each widget and the workflows its data sources run, and a nested dashboard and what it places in turn. Wires name placements, never things outside the dashboard, so what a wire runs is always something placed, and carried with it. What an area widget's editor names by id alone (a Chat's agent) isn't carried.

Importing one is importing what it runs, so trust at import lists, under the dashboard, what runs by itself when it's shown and what its wires run after that ([library/sharing/importing.md](../../library/sharing/importing.md#trust-at-import)).

- **Chains are listed whole.** A form that runs when shown, whose Finished runs another form, whose Finished asks a Chat to send, lists all three, each naming the placement whose event leads to it.
- **Presses aren't listed.** A press is the viewer's, so what it runs isn't listed.
- **What runs when shown** arrives running only when asked, unless kept, so its wires run only once the viewer asks too. A widget here whose data sources run when shown is the user's and left as it is, so the wires after it, listed as from *your widget*, are removed unless kept.
