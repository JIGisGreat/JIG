# Multi-input, on-demand and lazy sockets

> Status: **Implemented**.

Most sockets take one value and are always worked out. This page covers the sockets that differ: multi-input sockets, which take any number of links in order; on-demand outputs, which a node makes only when something uses them; lazy inputs, whose upstream nodes run only when the node asks for them; and inputs and outputs that take fields.

## Multi-input sockets

Blender's Join Geometry has one tall input that takes any number of links, in order. JIG's joining nodes work the same way:

```python
@node("text.join", label="Join Strings", category="Text", version=2)
class JoinStrings(Node):
    strings = Input(str, multi=True)
    delimiter = Input(str)
    string = Output(str)

    def run(self, strings: list[str], delimiter: str) -> dict:
        return {"string": delimiter.join(strings)}
```

- **`Input(type, multi=True)`** takes any number of links. `run` receives a list of their values, in the socket's order, each converted to the socket's type. With no links it receives an empty list. The descriptor marks it `"multi": true`, with `[]` as its default.
- **It has no widget.** Values come only from links, as in Blender, and an empty join is an empty list. This is the second exception to every input having a widget ([../../PHILOSOPHY.md](../../PHILOSOPHY.md#graph-principles), principle 1).
- **The order is the links' order.** It's saved on each link (`order` in [../model.md](../model.md#workflow-document)). In the editor it's changed by where a link is dropped, or in the sidebar ([editors/node-editor/nodes-and-links.md](../../editors/node-editor/nodes-and-links.md#multi-input-sockets)). Links saved without an `order` come after those with one, in the order they're listed.
- **The same output can be linked more than once,** at different places in the order.
- **Muted**, a node passes its multi-input socket's first link through, as Blender does.
- **Each link is its own slot.** The compiler keeps them apart (`strings#0`, `strings#1`, … in the plan), so conversions, reroutes, groups and muting work per link as they do for any input.
- **A list into a socket of text is its items.** A List or JSON list linked straight into a multi-input socket of text, such as Join Strings' Strings from Split String or Make List, gives one value for each of its items, in its place among the links, so strings `a`, then a list of `b` and `c`, then `d` join as `a`, `b`, `c`, `d`. Each item is made text as JSON is: text as it is, a null as empty text, anything else, a list inside the list too, as its JSON text. A list that crossed a group's text socket on the way is already one string there, and a muted node's first link passes through as one value. Sockets of other types take a list as one value: Make List nests it and Join Lists joins it (`spreads` in `engine/jig/conversions.py`).
- **Join Strings joins exactly what it's given.** An empty string stays in the list, so it has a delimiter on each side. To leave empty ones out, filter them before the join.
- **Nodes that join use it:** Join Strings, Join Tools, Join Skills, Make List, Join Lists, Merge Objects and Concatenate, and later Join Messages. Join Strings had two fixed inputs. Version 2 replaced them, and saved workflows are migrated ([../model.md](../model.md#versions-and-migration)).

## On-demand outputs

Some outputs cost more than the rest of a node: a file's contents, each entry's metadata. Blender's geometry nodes ask `output_is_required()` and skip outputs nothing uses. JIG's nodes can too:

```python
@node("file.load", label="Load File", category="File", cache=False)
class LoadFile(Node):
    file = Input(str)
    name = Output(str)
    contents = Output(str, on_demand=True)

    def run(self, file: str) -> dict:
        path = self.ctx.path(file)
        return {
            "name": path.name,
            "contents": path.read_text() if self.ctx.output_required("contents") else None,
        }
```

- **`ctx.output_required(id)`** is true when something in the run may use the output. That's a link from it to:
  - a node that runs or may still run (not one on a route a switch has already passed over, [../execution/running.md](../execution/running.md#lazy-inputs));
  - the Group Output;
  - a Preview.

  It's also true when the run is a Run to Here that stops at this node ([../execution/running.md](../execution/running.md#run-to-here)), which shows every output. Previews still never make a node run ([../execution/running.md](../execution/running.md#previews-are-observers)). But an output a Preview watches is computed when its node runs anyway, so the Preview shows it.
- **`Output(..., on_demand=True)`** says the node may leave the output out (it's `None`) when it isn't required. Without it, `run` must return every output.
- **Cached by what's required.** A result made without an on-demand output can't stand in for one with it. So the result cache keys such a node on which of its on-demand outputs are required too ([../execution/caching-and-live-runs.md](../execution/caching-and-live-runs.md#caching)).
- **The descriptor** marks them `"on_demand": true`.

Load File's Contents and Load Folder's Entries are on demand. So a workflow can load any kind of file (to rename or move it, say) and only has to deal with what's in it when it uses it ([editors/file-browser/nodes.md](../../editors/file-browser/nodes.md)).

## Lazy inputs

A switch should run only the route it picks ([../execution/running.md](../execution/running.md#lazy-inputs)). Blender's geometry nodes have lazy inputs for this, and ComfyUI has `check_lazy_status`. JIG's nodes say which inputs they need:

```python
@node("logic.switch", label="Switch", category="Logic", search=("if", "else", "branch"))
class Switch(Node):
    switch = Input(bool)
    false = Input(TypeFrom("data_type"), lazy=True)
    true = Input(TypeFrom("data_type"), lazy=True)
    ...

    def needs(self, data_type: str, switch: bool, false, true) -> list:
        return ["true" if switch else "false"]
```

- **`Input(..., lazy=True)`** and **`Items(..., lazy=True)`** (each item lazy) mark them. What feeds a lazy input runs only if `needs()` asks for it. A multi-input socket or an output list can't be lazy.
- **`needs()`** is called when the other inputs are ready. It gets what `run` gets, but with every lazy input `None`, and an item list's names with `None` values. It has no `self.ctx`. A lazy menu's options are checked only once it's pulled.

  It returns a list of the lazy inputs to pull: an input's id, or `(list id, item name)` for an item. Index Switch returns `[("items", names[index])]`.

  A node with lazy inputs must have it. An error in it fails the node and is logged, as one in `run` is. So does returning anything else, or naming something that isn't one of its lazy inputs.
- **Asked again.** By default `needs()` is called once, and what it didn't ask for is skipped at once. A node with `needs_again = True` has it called again each time what it asked for has arrived, with those values in place of `None`, until it asks for nothing it hasn't pulled. This is how ComfyUI calls `check_lazy_status`: a node can pull one input, look at it, and pull another. What it never asked for is skipped once it's decided. `self.pulled` names the lazy inputs pulled so far, as `needs()` names them, since a value pulled may be `None` too. First Non-Empty pulls its items one at a time:

  ```python
  def needs(self, data_type: str, items: dict[str, Any]) -> list:
      for name, value in items.items():
          if ("items", name) not in self.pulled:
              return [("items", name)]
          if not empty(value):
              break
      return []
  ```
- **`run`** then gets the pulled inputs' values and `None` for the rest, so a node never reads one it didn't ask for. A widget value behind a lazy input is `None` too unless it was pulled.
- **The descriptor** marks them `"lazy": true`.

## Fields

A node that works on numbers, vectors or Booleans can take a [field](../fields.md) as Blender's do: a calculation worked out for each element of a geometry.

- **`Input(..., field=True)`** takes a field as well as one value. Its `run` gets the field's description, a dict, and gives one of its own when one comes in (`jig/fields/`' operations make it).
- **`Input(..., field_on="geometry")`** takes a field worked out on the geometry another input names, Blender's `field_on`: Sample Index's Value. It never makes an output a field ([../fields.md](../fields.md#sampling)).
- **`Output(..., field="dependent")`** is a field when an input that takes one is given one. **`field="source"`** is always a field (Position). The compiler refuses a field into an input without `field=True`, and the editor draws the socket shapes from these ([../fields.md](../fields.md#where-a-field-goes)).
- **The descriptor** marks them `"field": true` and `"field": "dependent"` or `"source"`.
