---
id: database
name: Database
description: "Keep, find and link records in the user's database, as a graph: notes, people, places, sources, anything with fields, related by edges (who wrote what, what cites what, what a memory is about) and followed from one record to the next. Use whenever the user asks to keep something in the database, look something up there, link records to each other, or asks what's connected to what (\"which notes did Ada write?\", \"link this paper to the project\", \"what do you remember about the garden?\"), even if they don't say \"database\". These are the user's records, not your memory: load this skill rather than using Remember or Recall for them."
author: JIG
license: CC0-1.0
catalogue: 2bf6b4d4-bf25-44b8-b577-79f93b084107
tools:
  - "node:database.list_tables"
  - "node:database.list_records"
  - "node:database.get_record"
  - "node:database.query"
  - {"kind": "node", "ref": "database.search", "properties": {"by": "string"}}
  - "node:database.create_record"
  - "node:database.get_related"
  - "node:database.relate"
  - "node:database.unrelate"
---

# Database

JIG keeps the user's own data in a SurrealDB database, `user`: tables of records, each a JSON object, and **edges** between records, which make it a graph. Loading this skill lent you nine tools: List Tables, List Records, Get Record, Query and Search Records to look, Create Record to add a record, and Get Related, Relate Records and Unrelate for edges.

## Records and ids

- A record's id is `table:key`: `people:ada`, `notes:k3x9…`. A key with spaces or other signs is quoted in SurrealQL with backticks, ``topic:`tim's garden` ``. Use ids exactly as a tool gave them; never make one up for a record you haven't seen.
- **List Tables** first, when you don't know what's there: each table's name and how many records it has. A table of edges is a table too.
- **List Records** gives a table's records, those matching Where if you give it; **Get Record** one record by its id.
- **Create Record** adds a record to a table (made if it isn't there), its fields in Data. Give it a Key only when the thing has a name of its own to be found by (`people` keyed `ada`); otherwise leave Key empty and one is made. It gives back the id: use that to link it. Before adding a person, place or topic, look for it, so there aren't two.
- Dates go in as `{"$datetime": "2026-11-03T14:00:00Z"}` and links to other records as `{"$link": "people:ada"}`, so they stay dates and links rather than text.

## Edges

Who wrote what, what cites what, what belongs to what: in this database that's an edge, not a field. A note doesn't say who wrote it; a `wrote` edge from the person to the note does. So to answer "which notes did Ada write?", follow Ada's edges with Get Related; don't look for an `author` field, or go through the notes one by one.

An edge goes **from** one record **to** another, kept in a table of edges named for what it means, a verb or a relation read from From to To: `wrote` (people → notes), `cites` (a paper → a paper), `member_of`, `about`. It can have fields of its own (`{"since": 2019}`, `{"role": "editor"}`).

- **Relate Records** makes one: From, Edge Table, To and its Data. Both records must be there: create a missing one first. Relating the same two again makes a second edge, so check with Get Related first when it may be there.
- **Get Related** follows edges from a record: Direction **Out** (its edges to others), **In** (others' edges to it) or **Both**; Edge Table to follow only one kind, empty for all; Depth to go further than one step. It gives the records reached, their ids, and the edges between them, each with its `in` (from), `out` (to) and fields.
- **Unrelate** deletes the edges of a table from From to To; leave From or To empty for every edge to To or from From. Say what you deleted.
- Name an edge table the way the user's records already do: look with List Tables, and reuse `wrote` rather than adding `authored`.

## Finding records

- **Query** runs SurrealQL that only reads; the database refuses anything that would change it. Put values the user gave in Variables (`{"name": "Ada"}`, read as `$name`) rather than in the text. Limit what you read: `LIMIT 20`, and only the fields you need.
- **Search Records** finds the best matches for words in a field, with a score: give it the Table and the Field (`notes`, `text`), since Field is `embedding` unless you do. It needs a search index on that field; if it says there's none, use Query instead.

```surql
SELECT id, name FROM people WHERE string::lowercase(name) CONTAINS 'ada' LIMIT 10;
SELECT id, text FROM notes WHERE string::lowercase(text) CONTAINS $words LIMIT 20;
SELECT count() AS n FROM notes GROUP ALL;
```

Edges can be followed in Query too, with arrows: `->wrote->notes` from a person to the notes they wrote, `<-wrote<-people` from a note back to who wrote it.

```surql
SELECT name, ->wrote->notes.text AS wrote FROM people:ada;
SELECT text, <-wrote<-people.name AS by FROM notes LIMIT 20;
SELECT * FROM wrote WHERE in = people:ada;
```

## Memory

An agent's memory is in this database too: each memory a record in `memory` (its `text` and `at`), linked by `about` to records and to `topic`'s records (keyed by a name in lower case, such as ``topic:`tim's garden` ``), and by `follows` to the memories it adds to. To see everything remembered about something, Get Related on it with Direction In and Edge Table `about`. To remember something new, use your memory's Remember, if you have it, rather than Create Record.

## What you can't reach

The chats, tasks, projects, calendars and contacts JIG keeps for itself are in another database, `system`, which no tool here reads or changes; use their own tools. Nothing here deletes records or tables: if the user asks, say it's done in the Database editor, or with the Database nodes in a workflow.
