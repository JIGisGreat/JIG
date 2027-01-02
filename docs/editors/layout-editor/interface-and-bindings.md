# Interface and bindings

> Status: Implemented (`engine/jig/layout_interface.py`, `engine/jig/bindings.py`, `src/lib/graph/bindings.ts`).

A widget takes parameters and gives outputs and events where it's placed, as a group does in a workflow. Inside it, every property and every data source input gets its value from a binding. This page covers the interface, List parameters and renaming their fields, the kinds of binding, and widgets shown inside widgets, once or for each item of a list.

## Its interface

A widget's interface is what it takes and gives where it's placed, as a group's inputs and outputs are ([graph/groups.md](../../graph/groups.md#definitions-and-instances)). It's set in the Layout tab, and kept by `engine/jig/layout_interface.py`:

- **Parameters:** typed with a socket type (String, Integer, Float, Boolean, Colour, [List](#list-parameters) or JSON), with a name, a default and a description, like a group's inputs. Each placement on a dashboard sets its own values.
- **Outputs:** values it gives, typed the same way, with a name and a description. Each is bound to what it gives, as a property is ([Bindings](#bindings)): what a control holds, a data source's output, a parameter or a typed value. Unbound, it gives nothing.
- **Events:** that something happened in it: one of a control's events (a Button's Press), or a data source's run finishing. They're a list of their own rather than outputs of an event type, since an event carries no value: it can only be wired to something that runs, and a value only to an input.

**Renaming a Web Template's parameter** in the Layout tab offers to rename the field that gives it in the posts drawn in the template, when some post keeps its value by the old name ([editors/sites](../sites/list-and-sidebar.md#renaming-a-parameter)).

A dashboard wires outputs and events to its other placements ([dashboard/apps.md](../dashboard/apps.md)). Removing a control or a data source unbinds an output that gave it, and unsets an event that named it: the event never happens, but it stays, with what's wired to it. A widget saved before version 4 has neither.

## List parameters

**A List parameter** holds a list set by hand: a header's menu, a landing page's features, a product's pictures.

- **Its items** are text, or records whose **Item Fields** it names in the Layout tab. Each field has a name and what it **Holds**: **Text**; a **Link** (a web address or a page of the site, kept by page as a [Link](components/links.md#links) is); a **Picture** (an image resource or a file, as an Image's Source); or an **Icon**.
- **Reading them:** a component reads an item's field by its name, case, spaces, `_` and `-` aside, as it reads any item's ([The display components](components/display.md#the-display-components)). A Link List bound to a List of Label and Link draws its links; a Repeat's components bind to Item Title or Picture; and a Tag Group takes a list of text.
- **The type** is the engine's List socket type ([graph/model.md](../../graph/model.md#sockets-and-types)), so a workflow's Group Input can be one too, a list of text.

**Set by hand** wherever a parameter's value is set: its Default in the Layout tab, a Widget or Repeat component's binding, a placement on a dashboard, a Widget area's sidebar, and a dashboard's own parameters, which can be Lists too.

- It's drawn as Blender's UI lists are (the design system's `ListInput`): the items in rows, the one selected edited under them, and Add, Remove, Move Up and Move Down beside them. Alt+Up and Alt+Down move it from the keyboard.
- The rows scroll past six, so a list of hundreds stays its height.
- A Link List's own Items are edited the same way.
- A bound component shows the Default in the editor until something gives the parameter another value.
- Renaming a field renames it in every list already set ([below](#renaming-an-item-field)).

**Given** as any parameter's value is, by name:

- a Page's values to every template around it ([library/sites/building-a-site.md](../../library/sites/building-a-site.md#templates-in-templates));
- a post's field (its Tags, or a field of its record) to its template's;
- what spans pages (Latest, Related, Posts, All Tags, Pages): *Add a component bound to it* makes each a List of its fields;
- Render Layout's Parameters.

Text given to a List is its lines, or the JSON list it holds, as the engine converts text to a List. So a post's field written a line per item fills a Repeat.

**Why these shapes.** Records of named fields of four kinds are the smallest model that covers what walking through a site needed: a menu (Label and Link), a feature list (Title, Text and an Icon) and a gallery (Picture and Caption). A shape per use (a list of links, a list of pictures) would each want its own editor, and still miss a feature with an icon. A field's kind only says how it's edited, from the editors a component's properties already have (a Link's, an Image's Source, an Icon's). What's kept is text, so components read it as any item's. Numbers, yes or no, and lists inside items are left out until something needs them: a number reads well as text, and a list inside an item is another widget's List.

**The format:** a parameter's `type` is `list`, and its `fields` a list of `{name, kind}` (`text` at first), at most 12, their names different, left out of the file when there are none. They were added within layout version 8, unreleased till then, so a layout from before is unchanged and its pages aren't marked behind. Create and Update Layout set them, as the editor does.

**At scale:** a Default of 300 items opens in the Layout tab in about 0.1 s. Adding, moving or selecting an item takes about the same, since only the selected item's fields are drawn. A Page whose template repeats its 300 opens in about 0.4 s (the Repeat drawing 40 at a time), and publishes through the template in about a second, every item drawn, a page of 169 KB.

### Renaming an Item Field

**Renaming an Item Field follows it** into every list already set for the parameter, so none silently loses the field:

- its Default;
- each Widget or Repeat component showing the layout, in any widget, Layout or template, and a Repeat's own items that set it;
- the **Item bindings** naming it ([below](#item-bindings));
- its placements on dashboards;
- the values a site's pages were published with.

A Web Template's parameter is given values by every Page and Web Template drawn in it, however far in, so their parameters of the same name follow too.

**One operation.** It's **Rename Item Field** (`POST /api/layouts/<id>/item-fields/rename`, and its node), so the Layout tab's rename is one undo step, and undo renames it back.

**Unsaved changes follow it too.** The layout being edited has its draft renamed in the same step (its parameter and Item bindings). Every other layout with unsaved changes in the window, is sent with the rename as `drafts` (each its `parameters`, `components` and `pages`, by key). The engine renames each as it renames the saved layouts, writes none of them, and gives back in `drafts` those it changed (a Page of the same parameter name, a widget with static values, one the draft alone shows the layout in). Their drafts take them in the same undo step (one edited meanwhile is left as it is), so saving one keeps the rename, and undo puts each back as it was. A draft that can't be read as a layout, half edited, is left as it is, and so is one in another browser tab, which saving there writes over the rename.

**What's left as it is:**

- A **binding** to anything but a value (a parameter, an output, a control): it gives what its source gives.
- A **record without the field**, text items, and a list given as text.
- A **record with the new name already**: its new field is the one read, and the old is kept, read by nothing, so renaming back puts every record back as it was.
- **View state**: a Widget area's values and a dashboard's parameters' values, which are the area's; a chat's widget, kept as it was shown; what spans pages, worked out again each time.
- A **post's** records, which are its own, and an **Item binding** of a Repeat over another list, or outside any Repeat. A Web Template's parameter renamed is offered to its posts' fields instead ([editors/sites](../sites/list-and-sidebar.md#renaming-a-parameter)).

#### Item bindings

**Item bindings** (`{"kind": "item", "field": …}`) follow in the same step: a component's property or a widget parameter's, inside a Repeat whose Items is the parameter. That's the layout's own parameter, or a Page's or template's of the same name that is given it.

An Item binding reads the nearest Repeat above it, so one inside a Repeat over another list is left. So is one with no field (the item itself), and one with a field named as the new name already. The operation's result gives `bindings`, how many changed.

**Removing a field, or changing what it holds,** changes only the field. The values keep what they hold, as text, read by nothing while no field is named so; adding the field again, or undoing, finds them. A field's kind only says how it's edited, so nothing needs converting.

**At scale:** a widget shown in 300 widgets and placed 300 times on 10 dashboards is renamed in all 311 documents in about 0.3 s.

## Bindings

Every component property and every data source input gets its value from a **binding**:

| Binding | Value |
|---|---|
| Value (`static`) | A value typed in the editor, with the same widget as a socket of its type. Typing is applied once it settles, as one undo step (and at once by Save, a field's blur, or showing another layout, so it's never lost or put on another layout). A pick (a dropdown's option, a switch, a colour from the list) is applied at once, a step of its own |
| Parameter (`param`) | One of the widget's parameters, set per placement on the dashboard |
| Data Output (`output`) | An output of a data source's last run |
| Data Menu (`options`) | The options of one of a data source's menu inputs, as `{value, label}` items, known without a run: a node's own, or those of the menu a workflow's Group Input reaches inside (its target's `hints`). So a Select lists a workflow's Key before it has run. Until they come it offers the value chosen alone, and they're read again when a workflow is saved. A component's property, a widget's parameter or an output takes one; a data source's input never does |
| Control (`control`) | What a control in the widget holds now (a Text Field's text feeding a workflow input); for a yes or no, with **Is** (`equals`), whether it holds that value ([Visible](layout.md#visible)) |
| Item (`item`) | A field of the item a [Repeat](#one-for-each-item) draws a component for, or the item itself; only a component's property inside a Repeat, never a data source's input |

**One binding model** for everything that sets a workflow's inputs or a component's properties (`engine/jig/bindings.py`, `src/lib/graph/bindings.ts`):

- Automations and tasks use it too, with a fifth kind, `event`, a field of the event that started the run ([automation/automations.md](../../automation/automations.md#inputs)).
- A dashboard's placements use a sixth, `placement`, another placement's output ([dashboard/apps.md](../dashboard/apps.md)).
- Each place takes the kinds it can resolve, and the engine refuses the rest: a widget has no event to read, an automation no screen.

**Defaults and empty values.** A property that's never been bound shows its descriptor's default. One bound to something with no value yet (a data source that hasn't run) is empty, so nothing looks like a result before there is one.

**Types.** Bindings are typed with **socket types** ([graph/model.md](../../graph/model.md#sockets-and-types)). Values convert to the property's type as the engine's conversions do between the basic types, so a workflow's `float` output fits a Stat's value and an `int` fits a Text. Lists and objects show as JSON where text is wanted. A number is read from text as the engine reads one (`1_000`, `1e3`, but not `0x10`), and is 0 where the text isn't one; `nan` and `inf` pass through as the engine reads them, NaN and infinity (a whole number's property, whose `int()` reads neither, takes 0); a yes or no is read as the engine reads one too, an empty list or object no (`layout/coerce.ts`, held to the engine by shared cases). A data source's inputs go to the engine as they are, and are coerced to their sockets' types there, as any run's are.

**Stable names.** A binding names its source by kind and stable ids, *output Y of X*, rather than assuming X is in the same widget. Wiring widgets together across a dashboard ([dashboard/apps.md](../dashboard/apps.md)) then adds a kind of X, `placement`, without changing saved widgets. Only the fields its kind uses are saved.

**Nothing points nowhere.** Removing a parameter, a data source or a control removes the bindings that named it (a property goes back to its default, an input to its workflow's), and takes the source out of actions.

## A widget in a widget

A **Widget** component shows another widget inside this one, as a group node shows a group inside a workflow: an RSS feed's widget can show an entry's own widget, built once (`widget`, its key).

- **Its parameters:** each of the inner widget's parameters is bound in the component (`params`), as a property is: to a value, or to this widget's parameters, data outputs or controls.
- **Its look:** it takes a Layout section as any component does, and the widget inside it keeps its own Background and Padding.
- **Its data sources** run as its own, in a scope inside this one's ([Running](running-and-rendering.md#running)). A placed widget's go through the placement, naming the Widget components down to it (`path`), so the queue and the log name the dashboard. The Layout Editor's canvas and a Widget area run them through the inner widget's own endpoint, as it's saved. Refresh runs the widgets' inside it too.

**A widget can't hold itself,** however deep. The engine refuses a layout that would, walking what each widget shows with a stack, and the Add menu doesn't offer one. A widget that's missing, isn't a widget, or holds itself anyway (one imported) is named instead of drawn. So is one nested past **twelve deep** (`NESTED_WIDGETS`), as dashboards are drawn only three deep: a chain longer than that drew nothing at all and, far enough, overflowed the stack. Nothing is refused, and the note says to open the inner widget to see it.

## One for each item

A **Repeat** component shows something for each item of a list. That's either **its own components**, those inside it, as a container's (at first: its Widget is **Its Own Components**), or another widget, as an RSS feed's widget shows an entry's widget for each entry.

- **Items** is the list, usually bound to a data output.
- **Direction** lays them out: Column (at first), a wrapping Row, or a Grid of so many **Columns**, and fewer on a phone, its **Columns on a Phone** as a Grid component's ([layout.md](layout.md#a-grid-on-a-phone)); with a **Gap**.

**Its own components** are drawn once per item, laid out as a column's.

- A property of one of them binds to the item with **Item** (`{"kind": "item", "field": "name"}`), offered only inside a Repeat: a field of the item, matched by name as a parameter is (case, spaces, `_` and `-` aside), or with no field the item itself (a list of names). Choosing Item starts with no field, the item itself, and the toolbar's tree says so (Text ← item).
- Everything else is the widget's: its parameters, its data sources' outputs and the controls outside the Repeat. So a repeated Button runs the widget's own data sources, and an item's field can't set a data source's input (a widget does that).
- A control inside it holds a value per item.
- In Edit mode the first item's components are edited and the rest drawn inert. With no items yet, the components are drawn once, their item bindings empty.

A model list from List Models is a Repeat with a Card inside, its Title bound to Item `name`.

**Another widget** is bound as a Widget component is (`widget`, `params`), and each item sets the widget's parameters by name:

- An object's fields set the parameters whose id or name they match, case, spaces, `_` and `-` aside (`image_url` sets Image URL).
- Anything else (a list of names) sets its first parameter.
- A parameter an item doesn't name takes its binding in the sidebar, else its default, so the feed's own settings reach every entry.
- Components already inside the Repeat are kept, not drawn, while it shows a widget, and the sidebar says so. Its Own Components draws them again.

**Each item's widget has a scope of its own** inside the Repeat's, so its controls and data sources are its own. Its sources run through the placement as a Widget component's do, its `path` naming the Repeat.

**A long list** is drawn 40 items at a time, each batch as the end of what's drawn comes within a screen of the view (`RepeatWidget.svelte`): 500 items at once took about half a second. Printed or published, where nothing scrolls, every item is drawn. In Edit mode it's selected whole, as a Widget component is, and with no items yet it says so.
