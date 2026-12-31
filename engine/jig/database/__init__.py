"""The database (docs/architecture/database/README.md): SurrealDB, JIG's own server (`server.py`),
which the engine installs and runs, or the user's.

One namespace, `jig`, with two databases: `system` for JIG's own tables (chats) and `user`
for the user's. Calls are made as one of three roles (`Database`): root in `system`, a writer
that owns `user` only, and a reader that can only read `user`. The writer and reader are
defined on each connect with fresh passwords. JIG's own server's folder
is held by one engine at a time: `data/database.lock` is locked while it runs, and a second engine
reports the database as busy (SurrealKV doesn't stop a second process opening it).

Values cross the API and nodes as JSON: record links as `table:key` strings, datetimes as ISO
strings, uuids, durations and decimals as strings, bytes as base64, geometry as GeoJSON. Writes
take those types back as tagged values (`{"$link": "note:a"}`, `{"$datetime": "…"}`, `$uuid`,
`$duration`, `$decimal`, `$bytes`), and a field written with the same plain value it already has
keeps its type, so reading a record and writing it back changes nothing.
"""

from ..file_lock import FileLock
from .batches import delete_all
from .kept import Kept, writes
from .names import (
    COMPARISONS,
    EXPORT_BATCH,
    MAX_LIMIT,
    NAMESPACE,
    READER,
    SYSTEM,
    USER,
    WRITER,
    DatabaseError,
    MissingTable,
    NotFoundError,
    Unavailable,
    field_path,
    message,
    quoted,
    table_name,
)
from .records import Database, dump
from .values import TAGS, format_id, keep_types, kinds, parse_id, plain, surql, typed

__all__ = [
    "COMPARISONS",
    "Database",
    "DatabaseError",
    "EXPORT_BATCH",
    "FileLock",
    "Kept",
    "MAX_LIMIT",
    "MissingTable",
    "NAMESPACE",
    "NotFoundError",
    "READER",
    "SYSTEM",
    "TAGS",
    "USER",
    "Unavailable",
    "WRITER",
    "delete_all",
    "dump",
    "field_path",
    "format_id",
    "keep_types",
    "kinds",
    "message",
    "parse_id",
    "plain",
    "quoted",
    "surql",
    "table_name",
    "typed",
    "writes",
]
