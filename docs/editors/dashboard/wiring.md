# Wires and logic

> Status: Implemented.

A dashboard app's wires connect its placements: one placement's output feeds another's input, and one's event runs something on another. This page covers how wires are kept and carried, editing them in the sidebar's Widget tab and in the Wiring view, and the logic nodes that decide what's shown or sent. What wiring is for is on [Dashboard apps](apps.md).

## Wires

**A placement keeps its own wires.**

- **Its `bindings`** set its inputs, by socket id. A `placement` binding takes another placement's output: it names the placement's id and the output's socket id, over its typed value. A `param` binding takes one of the dashboard's [parameters](apps.md#a-dashboards-parameters).
- **Its `actions`** say what each of its events does to a placement. An action runs something there (Run on a form, Refresh on a widget, an area widget's action), or sends a value to one of its inputs (a typed value, or another placement's output, read when the event happens). A form's event is Finished; a widget's are its interface's.
- **Removing a placement** removes the wires that named it.
- **A logic node** keeps its own too, its inputs' bindings, which a `placement` binding may name like a placement's output ([below](#logic-in-the-wiring)).

**Values.** While a dashboard is shown, its wires are carried, once however many areas show it. A value reaches the inputs bound to it as it changes, converted as bindings are: a form's fields and a widget's parameters show it. What it runs waits for typing to settle (0.4 s). A widget's data sources that run by themselves run again, and an area widget's editor is given it as the editor would set it (the first value at once). A form reads its inputs when it runs.

**Events.** An event sends its values first, so what it runs reads them. Then it runs what it names, each thing once in all that event leads to, through the runs it starts: a form's Run, a widget's Refresh, or an area widget's action, by the editor shown (Chat's Send sends its message box). A widget sent a value, and not refreshed, runs its data sources again.

- The viewer's events run by hand, as Run does; a run by itself leads to runs by themselves.
- Runs go through the placements, so the log names the dashboard and the placement.
- A value an event sends lasts the session, until the viewer types over it or the placement goes.

**Checks.** Update Dashboard refuses a wire it adds that reaches nothing (a placement, input, output, event or action that isn't there, or types that don't convert) or that loops. Through a placement, a loop is followed as it would run:

- a form's outputs and Finished change only when it runs;
- a widget's outputs and data sources' events change when its parameters change or it's refreshed, never its controls' events, which only the viewer causes;
- an area widget's outputs change with anything set or asked of it.

So a press that runs a form whose result goes back into the same widget isn't a loop. A form's input may take its own output, read at its next run, though the editor doesn't offer that, as it's rarely meant.

**A loop made later is found.** An interface that changes after the wires were made (a widget's events or inputs) can make wiring that reads its own result. A shown dashboard asks the engine to check its saved wires again for loops, when it's shown and whenever layouts, workflows or dashboards change (`GET /api/dashboards/{id}/wires`, the Check Dashboard Wires node, `dashboard_wires.loop_in`, walked with a stack as wires added are). If they loop, a toast names the wire (*wiring “Form” to “Weather” loops back on itself*) and no value runs anything until it's fixed. As a safety net for what the engine can't see, a placement a changed value has run 12 times in 10 seconds is stopped, with a toast, until the dashboard is shown again (`loop-guard.ts`).

Wires already saved aren't checked again, so a workflow changed since doesn't stop the dashboard changing; one to what's gone does nothing. Only the placements new wires reach are asked what they offer, so a change that adds no wire asks none. Wires put back as they were saved (an undo or redo, a duplicated dashboard, a deleted one made again: `restore` in the API) aren't checked either, except for loops.

**Showing and hiding:** a widget's component whose [Visible](../layout-editor/layout.md#visible) is bound to one of its parameters is shown and hidden by what's wired to that parameter: another placement's Switch, a Button's Press sending Set, a Compare on a number, or on a text such as a Select's value ([below](#logic-in-the-wiring)). Inside one widget, a Switch or a Choice shows and hides its components without wiring.

## Wiring in the Widget tab

Under the selected placement's settings, the sidebar's Widget tab lists its wires:

- **Inputs:** each input's button picks where it comes from, as a binding's does in the Layout Editor:
  - its own value (a widget's parameter, set here; a form's, typed in the form; an area widget's, its editor's);
  - **Placement**, another placement's output, from those whose type converts;
  - **Parameter**, one of the [dashboard's parameters](apps.md#a-dashboards-parameters).
- **Events:** each event lists what it does, and + adds an action. It can be any placement's Run, Refresh or editor's actions, or Set, which sends a value to one of its inputs: a value typed here, another placement's output or a parameter.
- **Wired from elsewhere** lists the wires other placements keep that name it.

A wire's other end is named, and the button beside it selects that placement, so a chain is followed through the tab. Update Dashboard refuses a wire that loops or reaches nothing, as [above](#wires), and says why.

## The Wiring view

In Edit mode, View › Wiring (or the Wiring button in the header) shows the dashboard's placements, and its [logic nodes](#logic-in-the-wiring), as nodes in place of the grid. They're drawn in Svelte Flow as the node editor has them: the title, then outputs and events on the right, then inputs and actions on the left. Events and actions are diamonds, since they carry no value, and so are their links, dashed.

A wire is a link: an output to the input bound to it, or an event to what it runs or to the input it sends a value to (what it sends is set in the Widget tab). The dashboard's parameters are a **Parameters** node left of the rest, as a group's Group Input, each an output an input is bound to.

- **Drawing a link** from an output (a parameter's too) to an input binds the input, in place of what it had, and only where the type converts. Drawing one from an event to an action or an input adds what the event does; an input is sent its default. **Ctrl+right-drag** cuts the links it crosses, as Blender's knife does. Each is an undo step, and Update Dashboard refuses a wire that loops, [as above](#wires).
- **Clicking a node** selects its placement, so the sidebar's Widget tab shows it and its wiring. Its right-click is the grid's, and `X` removes it. A logic node is selected and removed the same way, its right-click offering Remove.
- **Logic nodes** are added from Add › Logic (Shift+A), in the view's middle, clear of the nodes there. Added from the grid, the view turns to Wiring.
- **Where the nodes are** starts, as the view opens, from what feeds what: a column for each step along the wires, what gives left of what takes, each column in the grid's order. A node moved stays where it's put, until **View › Arrange** lays every node out from the wires again, as the view opens. Its place is kept in the area's state with the view, not in the dashboard, since the grid is where a placement really is.

## Logic in the wiring

A dashboard's **logic nodes** (`logic`) decide what's shown or sent without a workflow for it:

- **Compare:** two numbers (less than, equal…), or two texts, equal or not.
- **Boolean Math:** And, Or, Not, Xor.
- **Switch:** one of two values of its Type, by a boolean.

They're the node editor's own nodes, drawn from the engine's descriptors, and each sits only in the Wiring view, never on the grid.

- **Kept** in the dashboard's `logic` list (`dashboard_logic.py`), each with an id from the placements' ids, so a `placement` binding names either. Each keeps its node type, its properties (Switch's Type, Compare's Data Type), its inputs' own values and its inputs' bindings, to a placement's output, another logic node's or a parameter. Removing one takes the wires that read it, as one undo step; removing a placement takes its logic nodes' bindings to it.
- **Set in place.** An input not wired shows its value as a node's widget, and Switch shows its Type and Compare its Data Type, each change an undo step through Update Dashboard. As on a node, an input its menu's value doesn't use is hidden unless it's wired, and a menu offers only what that value offers ([nodes/menus-and-panels.md](../../graph/nodes/menus-and-panels.md#options-a-menu-offers)): a String Compare shows its texts' A and B, and Equal and Not Equal.
- **Text across placements.** A Compare of Data Type String decides by a text another placement gives. For example, wire a Select's or a Choice's value in one widget into A, set B to Weekly, and wire the result into another placement's Visible parameter or a Switch: that placement shows only while Weekly is picked. It compares letter for letter, as the node compares ([math.md](../../nodes/math.md#compare)), and as a binding's Is compares a control's value inside one widget ([Visible](../layout-editor/layout.md#visible)).
- **Worked out as values change.** While the dashboard is shown, each logic node's outputs are worked out from its inputs, in order along the wires, once per change, and carried as a placement's output is (`wiring-logic.ts`). That's the editor's twin of each node's `run`, held to it by the cases both read (`wiring-logic-cases.json`).
- **Converted as a run converts.** An input's value is made its socket's type as the engine's `coerce()` makes it (`layout/coerce.ts`, held to it by `coerce-cases.json`): text of a number as Python reads one (`1_000`, `1e3`, `inf`, `nan`, but not `0x10`), and a yes or no as Python's `bool` reads it (an empty list or object is no), a word for one too (`yes`, `on`). Where the node would fail, as a Float Compare given text that isn't a number (on either side, or both), or an operation it hasn't, the logic node gives nothing, and what it feeds takes its default. The shared cases hold raw values too, converted on each side before the node works them out.
- **Text as a run writes it.** A value made text is written as Python's `str()` writes it (`True`, `None`, `['a', 1]`, `{'k': False}`, `2.5e-05`), not as JSON, so a Compare in String mode of a yes and `true` is false. A whole number is written as one (`2`), since a value that comes as JSON can't say it was `2.0`. A widget's own text, bound to a value, still shows a list or an object as JSON.
- **Pushed, still.** A logic node has no events and isn't sent values by them. Its inputs are bound, and what it gives changes when they do. Update Dashboard checks its wires as a placement's: the types convert, it's one of the three, and wiring through it that loops is refused. It refuses a property or an input its node hasn't, and a choice that isn't one of the node's options (a Data Type, an operation).
