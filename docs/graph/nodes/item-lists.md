# Item lists

> Status: **Implemented**.

Some nodes need a list of sockets the user edits, such as the variables of a prompt template, or a script's results ([output items](#output-items)). Blender does this with **items** (Format String, Menu Switch, Bake): a list the user edits, each entry becoming a socket. JIG copies that. This page covers item lists of inputs, lists numbered by their place, lists that are a menu's options, lists of outputs, and lists of fields picked from a fixed set.

## Declaring items

```python
@node("text.format", label="Format String", category="Text")
class FormatString(Node):
    format = Input(str, multiline=True)
    items = Items(types=["string", "float", "int", "bool", "json"], name="Inputs", follows="format")
    result = Output(str)

    def run(self, format: str, items: dict[str, Any]) -> dict: ...
```

- **Each item** has a stable id, a name and a type from the allowed `types`. Its input socket has the item's id, so links and widget values survive renames. Items are stored on the node instance (`items: {<list id>: [{id, name, type}]}`).
- **`run` receives each list** as a dict of item name → value, in item order. Names in a list are kept unique (`Name`, `Name.001`, … as in Blender).
- **Editing.** Items are edited in the N panel's **Node** tab: add, rename, retype, reorder, remove. As on Group Input, the node shows an empty virtual socket after its items. Linking onto it adds an item named after, and typed like, the linked output.
- **Item sockets are ordinary inputs:** they have widgets, can be linked and are type-checked.
- **Following a text's placeholders.** `Items(..., follows="format")` makes the list follow the `{placeholder}`s of a text input (Format String's Format). As the text changes, in the same undo step, there's an item for each placeholder, in the order they first appear.
  - Items are matched by name, so a link or a value stays with its name wherever the placeholder moves.
  - A name changed in place keeps its item (its type and link): the items whose names are gone are paired with the new names in order. The rest go, hand-added ones too.
  - Text Python can't read yet (a `{` being typed, `{}`) leaves the items as they are. So does a linked input, whose text isn't known until it runs; then the list is edited by hand.

  The editor reads placeholders with `utils/format_string.ts`, the twin of the engine's `prompts.placeholders`, and a test runs both over the same templates. Blender's Format String has no such link: its items are only edited by hand.

  With `reads="prompt"`, the input holds a prompt's key and the list follows that prompt's variables instead (Fill Prompt's Variables). Each item takes its variable's type, and its default as the value. A key that isn't a prompt in the library (yet) leaves the items as they are. A prompt changed in the library is followed the next time one is chosen.
- **`Items(..., hint="Link to add a secret header")`** shows that text dimmed beside the empty socket. It's for a list whose empty socket wouldn't otherwise say what it's for (HTTP Request's Secret Headers, Run Command's Environment). Blender's empty sockets have no label.
- **`Items(..., secret=True)`** keeps every item's value out of the activity records and exports, as `secret=True` does for one socket (Run Command's Environment, [architecture/logging.md](../../architecture/logging.md#values)).
- A list can instead be [numbered](#numbered-items), or be the options of a [menu](#items-as-a-menu).
- **`Items(..., panel="advanced")`** draws an input list in one of the node's [panels](menus-and-panels.md#panels). Its items, its empty socket and its Add button go under the panel's header, and in the Node tab under the panel's fold (Agent's Options).
- **Items are for named values** a node refers to separately (a template's variables). For a list of values of one type that are combined in order, use a [multi-input socket](special-sockets.md#multi-input-sockets).

## Numbered items

Blender's Index Switch has a list of values all of one type, named by their place: 0, 1, 2… JIG's item lists can be the same:

```python
@node("logic.index_switch", label="Index Switch", category="Logic")
class IndexSwitch(Node):
    data_type = Property(options=SWITCHABLE, default="float", name="Type")
    index = Input(int)
    items = Items(types=TypeFrom("data_type"), numbered=True, start=2, lazy=True)
    output = Output(TypeFrom("data_type"))
```

- **`types=TypeFrom("<property>")`** gives every item the property's type, as `TypeFrom` does for one socket ([Socket types driven by a property](writing-nodes.md#socket-types-driven-by-a-property)). The property's options are the types allowed, and an item has no type of its own to pick. When the property changes, the items lose their widget values and the links that no longer fit, as other sockets typed by it do. The engine reads the type from the property, whatever type an item was saved with.
- **`numbered=True`** names the items by their place. They're renamed as they're added, moved and removed, and `run` receives them under those names, in order. A name can't be edited.
  - There's no empty socket to link onto. An **Add Item** button under the items adds one, as on Blender's node. It's hidden while the node's unused sockets are (Ctrl+H), and where the node can't be changed.
  - The N panel's Node tab adds, moves and removes items too.
  - A numbered list can't have fields or follow a text.
- **`start=2`** is how many items a new node has.
- **Index Switch** gives the item at Index, from 0 for the first. An index with no item (past the last, or below 0) gives the type's default, as Blender's does. Its types are Switch's: every type but Any and Menu (`SWITCHABLE`), models and the image-generation parts included. Its items are [lazy](special-sockets.md#lazy-inputs): only what's linked into the item it picks runs.
- **First Non-Empty** gives the first of its numbered items with something in it, and Index, which item gave it, from 0. Something in it means text that isn't only spaces, or a list or JSON that isn't empty (not null, `""`, `[]` or `{}`). When every item is empty, it gives the type's default and Index −1.
  - Its types are those of Switch's that can be empty: strings, JSON, messages, tools and skills.
  - Its items are [lazy](special-sockets.md#lazy-inputs) and pulled one at a time. So an item's route runs only if every item before it gave nothing. That makes a fallback, such as a second model asked only when the first gives no answer.
  - The Add menu finds it under "fallback", "coalesce" and "default".

## Items as a menu

Blender's Menu Switch has items named by hand, and each is an option of its Menu input. JIG's item lists can be the same:

```python
@node("logic.menu_switch", label="Menu Switch", category="Logic")
class MenuSwitch(Node):
    data_type = Property(options=SWITCHABLE, default="float", name="Type")
    menu = Input("enum")
    items = Items(types=TypeFrom("data_type"), menu="menu", start=("A", "B"), lazy=True)
    output = Output(TypeFrom("data_type"))
```

- **`menu="<enum input>"`** makes the items the options of that enum input, in item order. Its first option is its default. The input declares no options or default of its own. A menu value that isn't an item is an error, as for any menu: at compile time for a widget value, and at run time for a linked one. A node with no items has no options, and its menu takes anything.
- **Saved by id, shown and spoken by name.** As in Blender, a menu's value is the item's id. So renaming an item keeps it chosen wherever the menu was set: on the node, a group instance, a workflow input's default, an automation or a task. Everything a person sees shows the item's name. A model is offered the names. A value given by hand or by a model (through the API, a tool call, a text linked to the menu) may be a name too: the run takes an item's id or its name, the id first, and the node's `run` gets the name.
- **The items are edited in the N panel's Node tab** (add, rename, reorder, remove), as Blender's are in its sidebar. Like Blender's, the node has no empty socket to link onto. An **Add Item** button under the items adds one, as on a [numbered](#numbered-items) list. It's hidden while the node's unused sockets are (Ctrl+H) and where the node can't be changed. Removing the chosen item chooses the first item.
- **Exposed, it's a menu of the group.** Link a Group Input's empty socket to Menu, and the group's input is a Menu with the items as its options, as any linked menu gives ([../model.md](../model.md#special-nodes)). Workflow inputs set elsewhere (an automation, a task, an agent's form) offer them too. A model filling the node as a tool is given their names as its choices.
- **`start=("A", "B")`** gives a new node items with those names, as Blender's starts with A and B. `start=2` gives that many, named after `item_name`. A menu list can't be numbered, have fields or follow a text.
- **Menu Switch** gives the chosen item's value, or the type's default when there's no item to choose. Its types are Switch's. Its items are [lazy](special-sockets.md#lazy-inputs), as Index Switch's are.

Where this departs from Blender, and why, is in [Departures from Blender](README.md#items-as-a-menu).

## Output items

Blender's Separate Bundle has a list of output sockets the user edits, as Format String has of inputs. JIG's item lists can be outputs too:

```python
@node("system.python_script", label="Python Script", category="System")
class PythonScript(Node):
    inputs = Items(types=TYPES, item_name="Value")
    stdout = Output(str, name="Standard Output")
    outputs = Items(types=TYPES, item_name="Result", output=True)

    async def run(self, inputs: dict[str, Any], outputs: dict[str, str]) -> dict:
        return {"stdout": printed, "outputs": {name: values[name] for name in outputs}}
```

- **`Items(..., output=True)`** makes each item an output socket, after the node's declared outputs, with the item's id. Items are stored on the node instance as an input list's are. They're edited the same way in the N panel's Node tab (add, rename, retype, reorder, remove).
- **`run` receives the list as a dict of item name → type id**, in item order. It returns the values under the list's id, by name. An item it leaves out is an error, as a missing output is. The executor puts each value under its item's socket.
- **An empty socket after the items:** a link dragged out of it onto an input adds an item named after that input. The item takes the input's type if the list allows it, else the first allowed type that converts to it. Link-drag search offers it too.
- **Output items are outputs like any other:** they link, convert, mute, preview and show in Run to Here, and a node tool gives them among its results ([ai/tools/nodes-as-tools.md](../../ai/tools/nodes-as-tools.md)).
- **Named and typed by hand:** an output list can't be numbered, a menu, have fields or follow a text, and its id can't be an output's.

## Field lists

A node that changes something (Update Task, Update Agent, Update Skill, Update Automation, Update Dashboard, Update Prompt, Update Layout) takes a **Changes** object of the fields to set. An agent fills one easily, but a person can't, and its fields get no widgets. So each such node also has a **Fields** item list. Its items are picked from the fields the node has, rather than named and typed by hand:

```python
fields = Items(
    fields=[
        Input(str, id="title", default="", description="What's to be done"),
        Input(str, id="due", default="", subtype="date", description=DUE),
        Input("enum", id="priority", options=PRIORITY, default="", description="Empty for none"),
    ],
    description=FIELDS,
)
```

- **Each field is an `Input`** with an id of its own and everything an input has: its widget, a menu's options, suggestions, a date's calendar, a number's limits, a description. A picked one is a socket like any other, so Due has its calendar and Assignee its suggestions, as on Create Task.
- **An item is a field.** It's stored as `{id, name, type}` under the field's id, which is its socket's id, so each field is picked once. `run` receives the picked fields as a dict of field id → value, the keys a Changes object has. The registry refuses a field id that's an input's or item list's, and the compiler flags an item that isn't one of the fields.
- **Add Field**, under the node's picked fields, and the N panel's + offer the fields not picked yet, as Blender's Index Switch has Add Item on the node.
  - It's gone once every field is picked, while the node's unused sockets are hidden (Ctrl+H), and where the node can't be changed.
  - A picked field can be moved and removed in the N panel, but not renamed or retyped.
  - There is no empty socket to link onto, as which field a link means isn't known.
  - Its button says Add Field unless the list names its items otherwise (`item_name`).
- **A socket wins over the same field in Changes**, and a field not picked is left as it is. A picked one left empty clears its field: empty text, or null where empty text can't clear it (a task's parent, a catalogue, tags). `common.changes_with` joins the two.
- **An agent fills Changes.** A node tool has only the fields picked when it was chosen as a tool. Each is a parameter described as its input is, and required, since its default would change the field ([ai/tools/nodes-as-tools.md](../../ai/tools/nodes-as-tools.md)). With no field picked, Changes is an object the tool requires, so a call that leaves it out is refused rather than changing nothing and being done. Changes a model wrote as JSON text that doesn't parse is refused with what went wrong and at which character, so the model can mend it.
- **Blender has no field lists.** Its nodes that set data (Set Position, Store Named Attribute) have a socket per value, and Blender doesn't edit data that isn't geometry with nodes. Picking from a fixed list, as Blender's items are added and removed, keeps a node with a dozen fields as small as what it changes.
