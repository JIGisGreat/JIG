# Lists, objects, tables and text

> Status: **Implemented**: the Data pack's list, JSON and CSV nodes, and the Text pack's regular expressions. How a node is written is [graph/nodes/README.md](../graph/nodes/README.md), and every pack is listed in [packs.md](packs.md).

## Lists

**Get List Item** (Format, List or Text, Index → Value, Index, Found) and **List Length** (Format, List or Text → Length) are in Utilities › List (`nodes/data/lists.py`). They take a list in one of four ways, picked by their **Format** input. Format can be linked, as any menu can.

- **List:** a JSON list, linked (such as Split String's, Load Folder's Contents or a model's parsed reply). Unlinked, it has no items.
- **JSON:** **Text** holding a JSON list. It's first unwrapped from a Markdown code fence, as Parse JSON does. Empty text has no items. JSON that isn't a list fails the node.
- **Lines:** **Text** with an item per line. Empty lines (or ones of only spaces) are left out. The others are kept as written.
- **Markdown:** the items of **Text**'s Markdown lists, bulleted (`-`, `*`, `+`) or numbered (`1.`, `1)`), in order. Their markers and a task's checkbox (`[ ]`, `[x]`) are left out. Lines indented under an item, a nested list among them, are part of it, unindented. Headings and paragraphs between lists are left out.

List is shown for the List format, and Text for the others, as [a menu hides what it doesn't use](../graph/nodes/menus-and-panels.md#inputs-a-menu-uses).

- **Index** counts from 0, and back from the end when negative (−1 is the last item), as Get JSON Value's does.
- **Index out** is where the item is, counted from the start: −1 on a list of five gives 4. So a computed index, such as a Random Value's up to List Length, comes out beside its item.
- **No item.** An index with no item gives Found off, an empty Value (nothing for List, empty text for the others) and Index as given.
- **Item types.** A JSON list's item is whatever it holds. A text list's item is text.

Three more nodes make JSON lists, for List-format inputs and other nodes that take a list (Filter by Regex, an agent's tools as JSON):

- **Make List** (Values → List): the values linked into its [multi-input socket](../graph/nodes/special-sockets.md#multi-input-sockets), of any type, in their links' order. Unlinked, the list is empty.
- **Join Lists** (Lists → List): the lists linked in, one after another. An unlinked or empty one adds nothing. A value that isn't a list fails the node, naming which.
- **Parse List** (Format, Text → List): text read as its **Format** says: JSON, Lines or Markdown, as above (Lines by default). So a text list can be joined or filtered as a JSON list is.

### Departures from Blender

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| What a list is | Geometry nodes' lists hold values of one socket type | A JSON list, or text read as a list by Format | Lists in JIG come from files, models and JSON, often written as text; a list socket type can come later |
| Found | Get List Item gives the type's default past the end | Found says whether there was an item, as Get JSON Value's does | An empty item and no item read alike otherwise |
| Index out | Get List Item gives only the item | It also gives the item's index, counted from the start | The index beside its item, without leading the computed index around the node |
| Making a list | The List node gives Count items, each its Value field evaluated at the item's index | Make List takes any number of links, one item each | Without fields, a list is made from the values it holds |

## Objects

The JSON nodes (Utilities › JSON, `nodes/data/json_values.py`) build and read JSON objects and lists. They reach into a value by a **path** of keys and list positions separated by dots (`items.0.name`). A position counts back from the end when negative, as a list node's Index does.

Besides Parse JSON, JSON to String, Get JSON Value and Make Object, there are:

- **Set JSON Value** (Value, Path, New Value → Value) gives a copy of Value with New Value at Path.
  - Its **Type** property (String, Float, Integer, Boolean or JSON) is New Value's type, as Blender's Store Named Attribute has a Data Type.
  - A key that's missing is added, with objects made for the rest of the path. A part under something that isn't an object or list replaces it with an object.
  - A list takes a position it has, or the one past its last to add an item. Any other position fails the node.
  - Empty Path replaces the whole value. An unlinked Value is an empty object.
- **Remove JSON Value** (Value, Path → Value, Found) gives a copy without the key or list item at Path; the items after it move up. Nothing there gives Value as it was, and Found off.
- **Separate Object** (Object → Keys, Values) gives its keys and its values as two lists, in the same order, as Separate XYZ gives a vector's parts. An unlinked Object gives two empty lists. A value that isn't an object fails the node.
- **Merge Objects** (Objects, Deep → Object) joins the objects linked into its multi-input socket, in their links' order. A later field replaces an earlier one with the same key. With **Deep** on, an object over an object is merged rather than replaced. An unlinked one adds nothing. A value that isn't an object fails the node.

Set and Remove copy only the objects and lists along the path, and share the rest. So a value is never changed under another node that holds it, and setting one field in 100,000 rows takes well under a millisecond.

### Departures from Blender

Blender's nodes have no objects. The nearest are its attributes, set by name with Store Named Attribute and read with Named Attribute.

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| Setting by a path | Store Named Attribute sets one attribute by its name | Set JSON Value sets a value at any depth by its path, and Remove JSON Value removes one | A model's JSON, and what other nodes take, nests |

## CSV

The CSV nodes (Utilities › CSV, `nodes/data/csv_text.py` and `tables.py`, their reading and comparisons shared with the spreadsheet's in `table_rows.py`) read CSV text as a **table**, a JSON list of rows, and write one back.

With a header, each row is an object keyed by its columns' names. So the list and JSON nodes work on rows as they do on any list of objects: List Length counts them, Get List Item takes one, Join Lists adds more, and Set JSON Value changes a cell by its path (`3.price`).

Filter Rows, Sort Rows and Get Column take a list of objects from anywhere: a model's JSON reply, say, or a spreadsheet's sheet as Read Spreadsheet reads it. Write Spreadsheet writes one as a sheet ([documents/spreadsheets.md](documents/spreadsheets.md#reading-spreadsheets)).

- **Parse CSV** (Text, Delimiter, Header, Numbers → Rows, Columns) reads CSV as the `csv` module reads it. Quoted cells with delimiters and new lines in them are included, and a byte-order mark is left out.
  - **Delimiter** is the character between cells, a comma by default. `\t` is a tab. Empty finds which of comma, tab, semicolon and bar the text uses.
  - With **Header** (on by default), the first row names the columns. An unnamed one is named Column and its number from 1, and a repeated one gets its number after it (`name 2`). **Columns** lists the names in order. Without Header, each row is a list, and Columns is empty.
  - Rows shorter than the others are filled with empty cells. Cells past the header get columns of their own.
  - With **Numbers** (on by default), a column whose cells are all numbers or empty has numbers, its empty cells nothing. An integer with a leading zero (`01234`, a postcode or an id) is text, so its column stays text.
  - Empty lines are left out. Load File gives a file's text to read. Import CSV brings a CSV file into a spreadsheet ([documents/spreadsheets.md](documents/spreadsheets.md#sorting-and-filtering)).
- **CSV to String** (Rows, Delimiter, Header, Formulas → String) writes a table as CSV, quoting cells that need it.
  - Rows that are objects give the columns, in the order their keys first appear. With Header, their names are written first. A row that's a list is written as it is.
  - A cell that isn't text is written as JSON (`true`, `[1, 2]`), and an empty one as nothing. So Parse CSV reads back what it wrote.
  - **Formulas**, off by default, keeps text that starts as a formula would (`=`, `+`, `-`, `@`, a tab or a carriage return) as it is. Off, such text gets `'` before it (`'=HYPERLINK(…)`), so a spreadsheet opening the file shows it as text rather than running it, as a table from a model or a web page could. A number, even one written as text (`-5`), is written as it is either way. Parse CSV reads the `'` back as part of the text.
  - Save Text saves it.
- **Get Column** (Rows, Column → Values) gives a column's cells, as a list in the rows' order. **Column** is a name; for rows that are lists, it's a position counted from 0 (back from the end when negative). A row without the column gives nothing.
- **Filter Rows** (Rows, Column, Operation, Value, Ignore Case → Rows, Rejected) gives the rows whose cell passes a test, in order, and those that don't.
  - **Operation** is Equal, Not Equal, Less Than, Less Than or Equal, Greater Than, Greater Than or Equal, Contains, Starts With, Ends With, Is Empty or Is Not Empty. Value and Ignore Case are hidden for the last two.
  - A cell and Value are compared as numbers when both are, else as text. An empty cell is neither less nor greater than anything, as a spreadsheet's filters have it.
- **Sort Rows** (Rows, Column, Descending → Rows) sorts rows by a column: numbers by value, before text in alphabetical order (ignoring case), and empty cells last either way. Rows with equal cells keep their order.

Reading 100,000 rows takes about 0.4 s, and filtering, sorting or writing them less than 0.2 s each. **Chart**, at the end of the menu, draws a table as a chart ([graph/charts.md](../graph/charts.md#the-chart-node)).

### Departures from Blender

Blender's Import CSV node reads a file into a point cloud, a point per row and an attribute per column.

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| What it reads | A file, by its path | Text, such as Load File's | Text from a model, a request or a file reads alike, and files are read by the file nodes |
| What a table is | A point cloud with an attribute per column | A JSON list of rows, objects keyed by column | The list and JSON nodes then work on tables; JIG has no geometry |
| Column types | Integer, float or boolean, by what the column holds | Numbers by what the column holds, the rest text | Text with a leading zero, such as a postcode, stays as written |
| Filtering, sorting and writing | Done on geometry by other nodes | Filter Rows, Sort Rows and CSV to String | Without geometry, a table needs its own |

## Regular expressions

Blender has no regular expressions. JIG's text nodes use Python's (`re`). A pattern matches anywhere unless it uses `^` and `$`. An invalid one fails the node with the reason.

- **Match Regex** (String, Pattern, Ignore Case, Multiline → Found, Match, Groups, Matches, Count):
  - Multiline makes `^` and `$` match at each line;
  - Match is the first match;
  - Groups are the first match's groups: a list, or by name when the pattern names them with `(?P<name>…)`;
  - Matches is every match.
- **Filter by Regex:** its Type property is *String*, keeping the lines that match, or *List*, keeping the items of a JSON list that match (such as Load Folder's Contents; items that aren't strings are matched as JSON). Invert keeps what doesn't match. It outputs the result and how many were kept.
- **Replace String** has Regex (Find is a pattern and Replace can use its groups, `\1` or `\g<name>`) and Ignore Case inputs, both off by default.

## Open questions

- None for now.
