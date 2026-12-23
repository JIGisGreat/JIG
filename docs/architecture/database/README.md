# Database

> Status: Implemented (`engine/jig/database/`). Planned: live queries on a server, so changes made outside JIG show at once.

JIG keeps what the user writes by hand as files, and what piles up as records in a database: chat history, agent memory, embeddings for retrieval, and the user's own tables. The database is SurrealDB. By default JIG installs and runs a SurrealDB server of its own, so there's nothing to set up; it can use a server of the user's instead.

Everything in the database is reached through operations, each with a node, and shown in the Database editor ([editors/database.md](../../editors/database.md)). Chats are kept in the `system` database ([ai/agents/chats.md](../../ai/agents/chats.md)), and JIG's own things are linked to each other there ([JIG's things linked](records.md#jigs-things-linked)).

## Its pages

- [The server](server.md): why a database, SurrealDB, the server JIG runs and one of the user's, moving data from SurrealDB 2, and the connection and its roles.
- [Records and operations](records.md): the two databases, what a record is and how its values look as JSON, the operations and their nodes, edges between records, and JIG's own things linked.
- [Departures and open questions](#departures-from-surrealdbs-defaults), below: where JIG departs from SurrealDB's defaults, and what's still open.

## Departures from SurrealDB's defaults

| Behaviour | SurrealDB | JIG | Why |
|---|---|---|---|
| Two engines on one folder | SurrealKV opens it twice | A lock file; the second reports busy | Two writers would damage it |
| A server's root password | Given at each start, used only if no root user exists yet | Made once, kept in `data/database.password` | The root user is kept in the folder |
| Checking online for a new version | On | Off | JIG pins the release it runs |
| HTTP connections | Supported | Taken as the WebSocket endpoint | Roles need a session |
| Relating records | Either end may be missing | Both must be there | An edge to nothing is a mistake, and draws as one |
| Reading a table never made | An error (since 3.0) | No records, as in SurrealDB 2 | A table is made by its first record, so until then it's empty, not wrong |
| Ids at the API | Typed objects in the SDKs | `table:key` text, typed values tagged on the way in | Nodes and the editor work in JSON |

## Open questions

- **Schemas in the editor:** forms for a table's fields and indexes, beside SurrealQL, to make schemas approachable (review Q15). Until then, SurrealQL only.
- **Live queries on a server**, so the editor shows changes made outside JIG. Subscribe for each table shown, or poll? Polling only asks while a table is shown. Subscribing would let a change made elsewhere trigger an automation (review Q16). Not settled; decide with event triggers.
