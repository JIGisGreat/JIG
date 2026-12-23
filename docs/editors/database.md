# Database editor

> Status: **Implemented** (`src/lib/editors/database/`). Viewing and editing the database's tables and records. The database itself is in [architecture/database/README.md](../architecture/database/README.md).

The Database editor follows Blender's **Spreadsheet** editor: the data sets on the left, the rows in a table in the middle. Unlike Blender's, it can edit.

## Layout

- **Header:**
  - Menus: **Table** (New Table, Delete Table, Export Database…, Import Database…), **Record** (New Record, Duplicate, Copy ID, Relate…, Show in Graph, Delete) and **View** (Tables, Sidebar, Records, Query, Graph, Columns, Refresh, Area).
  - **Records**, **Query** or **Graph**: what the middle shows.
  - In Graph, **From Selected** and **From Table** ([below](#graph)).
  - In Records, the [search and filter](window/area-header.md#search-and-filter): search over each record's text, once typing settles, and **Conditions**, whose funnel names how many are on ("2 conditions").
  - New Record after the menus; the Tables and Sidebar toggles on the right.
- **Tables (T, left):**
  - **User** with its tables and their record counts (edge tables made by `RELATE` have their own icon), then **System**, JIG's own tables (the chats and their messages), with a lock mark.
  - New Table at the bottom asks for the name in place; Enter makes it.
  - Right-click a table for New Record, Copy Name (for SurrealQL) and Delete, which asks first because its records go with it.
  - SurrealDB can't rename tables, so neither can the editor.
- **Conditions:** the funnel's panel, with a row per condition. Each row is a field, a comparison and a value. The comparisons are is, is not, less than, at most, more than, at least, contains, doesn't contain, exists and is missing. The panel has Add Condition, Reset, and the fields the table's records have. Values are read as what they look like: `12` is a number, `true` a yes, anything else text.
- **Graph (middle):** records and edges, drawn ([below](#graph)).
- **When the database isn't there,** the editor says why and points to Preferences › Database, with Try Again. It may be busy, unreachable or misconfigured, its server may be installing, or data SurrealDB 2 wrote may be moving to 3.

### Records (middle)

- The table's records are shown in the design system's `Table`, compact, with its headings kept in view while scrolling. A wide table scrolls sideways in the area.
- Columns are the fields found in the records shown, id first. Nested objects and lists show as short JSON, links in the accent colour, and vectors as their length and first numbers (`[768] 0.12, 0.03, 0.4, …`).
- Click a column's heading to sort by it. Click again to reverse, and a third time to stop sorting.
- Records come 50 to a page, with Pagination and "51–100 of 240" at the bottom.
- Drag a heading's right edge to set its column's width; the values are cut short to fit. Double-click the edge to fit the column to what it holds again.
- **Columns** (a heading's right-click, and View › Columns) chooses which fields show, as Blender's Spreadsheet lets its columns be chosen (review Q17). Every field shows until hidden, new ones too, and the id always shows. Show All Columns and Fit Column Widths put them back. Widths and hidden columns are kept per table in the area, saved with the layout. A wide table still scrolls sideways.
- Double-click a cell holding a plain value (text, number, true or false) to edit it in place: Enter or leaving it saves, Esc cancels. Other cells open the sidebar.
- Up and Down move the selection. X or Delete deletes; Ctrl+D duplicates.
- Records on the page are selected as every list's are ([window/area-header.md](window/area-header.md#selecting-many)): Ctrl+click, Shift+click, A, or a box from the empty space below. With several selected, the right-click and the Record menu offer Copy IDs and Delete. Delete deletes them all, as one undo step.
- Right-click for the Record menu.

### Query (middle)

- A SurrealQL box (the `CodeEditor`, highlighted as SQL), with Run (Ctrl+Enter).
- Each statement's result shows below, with the time taken: as a table when it's records, and as JSON otherwise. An error shows in its place. Double-click a result row with an id to show that record.
- **Read Only** is on by default. It runs the text as Query, which the database won't let change anything. Turning it off runs the text as Execute, which can change anything in the user database and isn't an undo step. The bar says so.
- The last 15 queries are kept in the area, under Recent.

### Sidebar (N, right)

The sidebar shows the selected record.

- Its id, with Copy, then its fields. Each field has an editor suited to its value: text (a text area for long or multi-line text), a number, a switch, a link to another record with a button that shows it, a date, or JSON for objects and lists. Typed fields show their type (Link, Date…).
- Each field's menu has Remove Field and Copy Value. Add Field adds an empty text field.
- **Raw JSON** shows the whole record in a JSON CodeEditor, with links and dates tagged (`{"$link": "…"}`). Apply replaces the record with it.
- Vectors show their length and the first few numbers, never every number; they're edited in Raw JSON.
- **Edges**, the record's edges out and in ([below](#edges)).

## Edges

Records are linked by edges, each a record of its own in a table of edges ([architecture/database/records.md](../architecture/database/records.md#edges)). The sidebar's **Edges** section lists the record's:

- **Out** (→) and **In** (←): each edge's table, and the record at its other end; click it to show that record. Up to 100 records' edges are listed. Past that it says there are more, which Get Related or Query reaches.
- **A row's menu:** Show Edge (the edge's own record), Copy Edge ID, and Unrelate, which deletes that table's edges between the two records.
- **Relate…** is here, in the Record menu and in a record's right-click. It asks for:
  - an edge table: one there, or a new name, made as a table of edges;
  - whether the edge is from this record or to it;
  - the other record: its table, then one found by what's typed, or its id typed whole.
- **An edge's own record** shows its two ends, From and To, each a link, above its fields. They can't be changed, so they aren't fields there. It has no Edges section.
- Relate and Unrelate are undo steps. `system` records' edges are listed but can't be changed.

## Graph

**Graph** draws records as points, coloured by table, with a legend of the tables. Edges are arrows from one record to the other, named by their table. It's ECharts' force layout, as charts are drawn ([graph/charts.md](../graph/charts.md#the-chart-component)), in the charts' colours. A table keeps its colour as the graph changes.

- **Where it starts:** from the record selected when Graph is chosen, or else the table shown.
  - From a record, it draws the record and the records its edges reach, either way.
  - From a table, it draws its records and the records theirs reach. From a table of edges, it draws its edges between their ends.
  - **From Selected** and **From Table** in the header start again, and so does **Show in Graph** in a record's menu. Picking a table in the Tables panel starts from it.
- **Click** a point, or a line, to show its record in the sidebar, which is the graph's selection. The sidebar's links show the record they lead to there if it's drawn, or else start the graph from it.
- **Double-click** a point to add the records its edges reach. Right-click it for the Record menu's items.
- Drag a point to move it, and drag the empty space to pan. The wheel zooms.
- **At scale:** at most 300 records are drawn, with half the room for a table's own. The bar below says how many records and edges are drawn, and how many more were left out. Edge names show while there are 40 edges or fewer, on their edges at one size whatever the zoom. Past that they're left out, and point names that would overlap are hidden.
- **System** records are drawn the same way, read only: JIG's own things and the edges between them ([architecture/database/records.md](../architecture/database/records.md#jigs-things-linked)). So a project starts a graph of its chats and tasks. A point is named by its record's name or title; an event's and a contact's come from what they keep in `data`.

## Undo and changes

**Undo:** these are undo steps with reverse operations, as tasks are ([window/saving-and-undo.md](window/saving-and-undo.md#undo)): creating, editing, duplicating and deleting records, relating and unrelating them, and creating a table. Undoing a delete puts the record back with its id and its links and dates. Deleting a table, Execute and Import are not steps. Deleting a table asks first, like deleting files ([file-browser/README.md](file-browser/README.md)).

**Following changes:** the editor follows `changed` events from other tabs, workflows, agents and Execute. It reconnects when the database settings change. Changes made to a server by something other than JIG show on Refresh; live queries for them are planned ([architecture/database/README.md](../architecture/database/README.md#open-questions)).

**System** tables show the same way but can't be edited. Chats are changed in the Chat editor. On a wall display every table is read only in the same way, and a query runs as Query ([dashboard/wall-display.md](dashboard/wall-display.md#editors-on-a-wall)).

## Nodes

Every action here is a database operation with a node ([architecture/database/records.md](../architecture/database/records.md#operations)): List Tables, Create Table, Delete Table, Get Record, List Records, Create Record, Update Record, Replace Record, Delete Record, Relate Records, Unrelate, Get Related, Search Records, Query, Execute, Export Database and Import Database. Import Database… asks first about a file that does more than add tables and records, saying what it does ([architecture/database/records.md](../architecture/database/records.md#operations)).

## Departures from Blender

| Behaviour | Blender | JIG | Why |
|---|---|---|---|
| Editing | The Spreadsheet only shows data (mostly geometry) | Records can be created, edited and deleted | The database is the user's data, and the editor is how they correct what an agent stored |
| Query mode | None | A SurrealQL box beside the table view | Some questions don't fit a filter |
| Graph mode | None | The records and their edges, drawn | Edges are what a graph database is for, and a table can't show them |
| Row filters | In the sidebar | In the header's filter panel, as every list's filters are ([window/area-header.md](window/area-header.md#search-and-filter)) | The sidebar shows the selected record |

## Open questions

- None for now.
