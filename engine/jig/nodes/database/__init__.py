"""Database nodes (docs/architecture/database/records.md#operations): what the Database editor does,
through the same operations (docs/architecture/operations/README.md), so workflows and agents can
keep notes, memory and anything else in tables and find it again.

They work in the `user` database. Records are named by id (`table:key`, e.g. `note:k3x9`).
Values are JSON: links between records are `table:key` strings and dates ISO strings; to write
one as a link or a date rather than text, give it tagged: `{"$link": "note:a"}`,
`{"$datetime": "2026-10-05T09:00:00Z"}`. Fields written back as they were read keep their type."""

from . import edges, queries, records

MODULES = (records, edges, queries)
