# Records and operations

> Status: Implemented (`engine/jig/database/`, `database/edges.py`, `linking.py`).

Everything in JIG's database is a record in a table. This page covers the two databases and who may change each, what a record is and how its values look as JSON, the operations on records and the nodes for them, edges that link one record to another, and how JIG links its own things in the `system` database.

## Two databases

Everything is in one SurrealDB namespace, `jig`, with two databases:

| Database | Holds | Changed by |
|---|---|---|
| `system` | JIG's own tables: `chat` and `message` ([ai/agents/chats.md](../../ai/agents/chats.md); temporary chats are kept here too, flagged, until they're left or swept, [ai/agents/chats.md](../../ai/agents/chats.md#temporary-chats)); `branch` with the `follows` edges, `summary` with the `summarizes` edges, and `message_chunk` with the `chunk_of` edges ([ai/context.md](../../ai/context.md#history-as-a-graph), [search by meaning](../../ai/context.md#search-by-meaning)); `event`, calendars' events ([communication/calendar/calendars.md](../../communication/calendar/calendars.md)); `contact`, address books' contacts, with `contact_count` counting them ([communication/contacts.md](../../communication/contacts.md#address-books)); `doc_page` and `doc_chunk`, JIG's docs embedded for search, made again from the docs when they're missing ([editors/docs.md](../../editors/docs.md#search)); `zone_state`, State zones' state kept between runs ([graph/zones/kinds.md](../../graph/zones/kinds.md#the-state-kept)); and `project`, `collection`, `task_list` and `task`, standing in for what's kept as files, with the edges between JIG's things ([below](#jigs-things-linked)) | Only JIG's own operations (New Chat, Append to Chat, Create Event…). The Database editor shows it read-only |
| `user` | The user's tables, and those their workflows and agents make: notes, memory, scraped pages, embeddings | The database operations, so the editor, nodes and agents alike |

The split means a Delete Table node or an agent's query can't touch chat history, while the user can still look at everything. The database itself enforces it, not a check of the SurrealQL ([Connection and roles](server.md#connection-and-roles)).

**Agent memory** is ordinary `user` tables, filled and searched by default workflows built on the database nodes. So the user can see, edit and delete what an agent remembers. It's kept in `memory`, linked by `about` to records and to `topic`'s names, and by `follows` to other memories ([ai/agents/agents.md](../../ai/agents/agents.md#memory)).

## Records

- **A record** is a JSON object with an id, `table:key`, e.g. `note:k3x9…`. The id is written as SurrealDB 3 writes it: `note:12` (a number key), ``note:`a b` `` (any text), `note:[1, 2]`. One written as SurrealDB 2 did, `note:⟨a b⟩`, is read too. The key is made for it unless given.
- **Values at the API and in nodes are JSON**, with SurrealDB's own types as text:

  | Type | As JSON | Written back as |
  |---|---|---|
  | Record link | `"note:a"` | `{"$link": "note:a"}` |
  | Datetime | `"2026-10-05T09:30:00Z"` | `{"$datetime": "…"}` |
  | UUID, duration, decimal | Their text | `{"$uuid": …}`, `{"$duration": "1h"}`, `{"$decimal": "1.50"}` |
  | Bytes | Base64 | `{"$bytes": "…"}` |
  | Geometry | GeoJSON | GeoJSON |
  | Vector | A list of numbers | A list of numbers |
  | Set | A list | A list, kept a set when written back unchanged |
  | NULL | `null` | `null`, kept NULL when written back unchanged |

  - A record from the API names its typed fields in `$kinds` (`{"author": "link", "at": "datetime"}`). So the editor can show a link as a link and a date as a date.
  - **A field written back with the same text it was read as keeps its type.** So reading a record, changing one field and replacing it doesn't turn its links and dates into strings. To make a new link or date, tag it.
  - A field set to `null` is removed (SurrealDB's NONE), unless it held NULL already. NULL is a field holding null, NONE is no field at all, and JSON has `null` for both.
  - Graph edges are records in tables of their own, made, followed and deleted by the edge operations ([below](#edges)).
- Tables are **schemaless** by default. Fields, types and indexes are defined with SurrealQL in Execute.
- A query result is a list of records, or values for queries that return values.

## Operations

The operations are all in `database/`, behind `Operations` like every other data change ([operations/README.md](../operations/README.md)). Each has an endpoint and a node, listed in `PARITY`.

Each change is logged with its cause and announced as a `changed` event (`what: "database"`), with the database, the table, the record and the `action`: `created`, `updated`, `deleted`, `related`, `unrelated`, `executed` or `imported`. Execute's text isn't logged, only how many statements ran, because it may hold values that should stay out of the log.

| Operation | Node | Does |
|---|---|---|
| List tables | List Tables | Names and record counts |
| Create table, delete table | Create Table, Delete Table | Delete removes its records; it asks first in the editor, and the node outputs the table's name and how many records went. Tables can't be renamed (SurrealDB has no way to) |
| Get record | Get Record | One record by id; Found is false when there's none, its table too |
| List records | List Records | A table's records matching Where (`{field: value}`, or a list of `{field, op, value}` with `=`, `!=`, `<`, `<=`, `>`, `>=`, `contains`, `not contains`, `exists`, `missing`), sorted, a page from Start up to Limit (at most 1,000), and how many match; a table never made has none |
| Create, update, replace, delete record | Create Record, Update Record (sets the fields given; null removes one), Replace Record, Delete Record | One record each. Create takes a table (made if it isn't there) and an optional key; undo puts a deleted record back with exactly its id. Each node outputs the record and its id |
| Relate, unrelate, follow | Relate Records, Unrelate, Get Related | Edges between records ([below](#edges)) |
| Search | Search Records | **By Vector:** the nearest records by a field of embeddings, each with its `distance`, nearest first, using the field's HNSW index if it has one and comparing with every record (cosine) if not. **By Text:** the best matches by a field's full-text index, each with its `score`; without an index it says the SurrealQL that makes one |
| Query | Query | SurrealQL that only **reads**, with variables; outputs the last statement's result and every statement's |
| Execute | Execute | Any SurrealQL in `user`, with variables; has side effects |
| Export, import | Export Database, Import Database | The `user` database to or from a `.surql` file ([file dialog](../../editors/file-browser/file-dialog.md)), for backups and moving between engines. Both take a Folder and a File, as the file nodes do, and output the file's Path, Folder and File Name; Export's If Exists overwrites, numbers the name or stops ([editors/file-browser/nodes.md](../../editors/file-browser/nodes.md)) |

- **Nodes work in `user`.** Chat operations are the only way into `system`.
- **Side effects:** every node that changes records declares them, so an agent's calls to them are approved like any other ([ai/tools/approving.md](../../ai/tools/approving.md)). Query is the read-only way to run SurrealQL.
- **Names are checked** before they reach SurrealQL. Table names are letters, digits and underscores, starting with a letter. Field names are too, with dots for nested ones (`author.name`). Values always go as variables.
- **SurrealQL that doesn't parse** runs nothing and is an error (HTTP 400). A statement that fails at run time is reported in its place, with the others' results.
- **Export** writes, in order: a header naming the SurrealDB it came from; `OPTION IMPORT`; the database's definitions (parameters, functions, analyzers); each table's definition with its fields, indexes and events; then the table's records as `INSERT` (edges as `INSERT RELATION`) in batches of 500.
  - Table names and the keys of links are quoted, `` `update`:`a` ``, so a name that's a SurrealQL word (`update`, `select`) comes back as it went.
  - This format is JIG's own, the same for its own server and a user's.
  - A backup's export leaves out the functions and events, and analyzers that call a function, since a backup's import refuses them ([library/sharing/importing.md](../../library/sharing/importing.md#what-only-a-backup-carries)).
- **Import** runs the file in one transaction: if any statement fails, nothing is imported.
  - Its analyzers are defined first, on their own. SurrealDB 3 can't build an index on a table that has records with an analyzer defined in the same transaction, and Keep Both and an import into a filled table need that.
  - An export JIG made under SurrealDB 2 is first read as 3 reads it ([Data from SurrealDB 2](server.md#data-from-surrealdb-2)).
  - Import Database runs the user's own file as it is; a backup's database is checked first ([library/sharing/importing.md](../../library/sharing/importing.md#what-only-a-backup-carries)). The Database editor's Table › Import Database… checks the file the same way first (`check` in `POST /api/database/import`), against the tables already here, so a definition acting on one that exists is found though the file says `IF NOT EXISTS`, and a statement that only creates a record counts as adding one: one that does more than add tables and records (events, functions, a field's value worked out on later writes, any other statement) is run only once the user, told what it does and that it runs with every right over their database, chooses Run as It Is. The Import Database node runs it as it is, as its own side effect is asked about.
- **Embeddings** come from the Embed node ([ai/models/replies-and-embeddings.md](../../ai/models/replies-and-embeddings.md#embeddings)): text in, a vector out, through its model's connection.

## Edges

An edge links one record to another. It's a record of its own in a table of edges: its `in` is the record it's from, its `out` the one it's to, and it has fields of its own (when, how sure, why). It's SurrealDB's own `RELATE`, so `->wrote->notes` in Query follows the edges made here. The code is in `database/edges.py`.

| Operation | Node | Does |
|---|---|---|
| Relate | Relate Records | From, Edge Table and To, and the edge's fields. Both records must be there. A table of edges not there yet is made as one (`TYPE RELATION`), so the Database editor marks it. Outputs the edge and its id. Relating the same two records again makes a second edge |
| Unrelate | Unrelate | Deletes an edge table's edges from From to To; with From or To empty, every one to To or from From. Outputs the edges as they were, and how many. One edge by its id is deleted by Delete Record |
| Get related | Get Related | The records an ID's edges lead to, and Also From's ids' (the API's `id` a list): **Out**, **In** or **Both**; one Edge Table's or every one's; out to a Depth of up to 10, each record once, a cycle followed no further. Outputs the records reached, in order, their ids, the edges between them, More, true when Limit (at most 1,000) or a step with over 10,000 edges left some out, and Left Out, the records Limit left. An empty ID with no Also From is refused |

- **Undo.** Each change in the Database editor is an undo step. Undoing Relate deletes the edge. Undoing Unrelate puts each edge back with its id and fields (`POST /api/database/relate` with `id`), as a deleted record is put back.
- **A record's edges go with it.** SurrealDB deletes them when either end is deleted, and undoing the delete puts back only the record.
- **An edge to a record that isn't there is left out** of what Get Related gives, the Edges section and the Graph view. Such an edge is one made by Execute or an import before its record, or, in `system`, a link to something gone, which stays while the field naming it does ([below](#jigs-things-linked)). Query still finds it.
- **The editor asks for records brief** (`brief` at the API): long lists of numbers, such as embeddings, are left out, as it only names them.
- **In `system` too.** Get Related reads either database (`database` at the API), for the Graph view. Relate and Unrelate change `user` only, like every other node.
- **Agents** are lent Relate Records, Unrelate and Get Related, with the nodes that read and Create Record, by the Database skill ([ai/skills/documents-and-data.md](../../ai/skills/documents-and-data.md#the-database-skill)).
- **Each step is one query per direction**, `->edge` or `<-edge` from every record reached so far. That follows SurrealDB's own links rather than scanning the table.

## JIG's things linked

JIG's own things are related to each other in `system`. So the Graph view draws a project with its chats and tasks, a task with its subtasks and the chats it links to, and an event with the contacts who come to it (`linking.py`, kept by `operations/linking.py`).

- **What's kept as files stands in as a record.** A project or collection (`project`, `collection`), a task list (`task_list`) and each of its tasks (`task`) has a record keyed as the thing is (`project:<id>`, `task:<id>`), so a project's pointers are already their ids. The record holds what names the thing (a name or title; a task's list, status, Finished and due date) and `file`, the path of the file it's kept in. The file stays the source of truth.
- **Edges are worked out from links JIG already keeps,** never kept on their own:
  - `holds`, from a project or collection to each chat, task and task list it points to, and to each collection in it, from the collection's own parents;
  - `runs_in`, from a chat to its Project;
  - `in_list`, `subtask_of` and `links_to`, from a task to its list, its parent, and the chats and tasks among its links; `links_to` from an event's links too;
  - `list_of`, from a chat's own list to the chat;
  - `attends`, from a contact to each event with one of its email addresses as organizer or attendee.
- **Kept as things change.** Everything is compared with what's there at start-up, and when the database is another one. After that, whatever each change announces (a list, a project, a chat, an event or contact, or a calendar's or address book's) is compared a moment later, so changes made together go together. A change to some tasks, or deleting them, names those tasks, and only they and their subtasks are compared, not their whole list. Only what differs is written. A failure is reported once in Info, and everything is looked at again with the next change.
- **Read-only,** as the rest of `system` is: an edge changes when what it's worked out from does. A link to something gone stays while the field naming it does, and leads nowhere.
- **At scale,** 2,000 tasks in 50 lists, 500 chats, 3,000 events and 1,000 contacts are compared in about a second at start-up, in the background. A list, chat, event or contact changed takes 3 to 15 ms, and a calendar of 3,000 events synced about 0.3 s. A calendar's events are looked at in the database, and only those with links or people read, so one of 50,000 just imported takes under two seconds, in the background. In a list of 10,000 tasks, a task changed or deleted takes about 8 ms, and the whole list about 1.5 s.
