"""Endpoints: the database (docs/architecture/database/README.md). Thin adapters over `Operations`
(docs/architecture/operations/README.md)."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from fastapi import HTTPException as APIError
from pydantic import BaseModel, Field

from .common import Engine, aop


class NewTable(BaseModel):
    name: str


class RecordList(BaseModel):
    table: str
    database: str = "user"
    # `{field: value}`, or a list of `{field, op, value}` (docs/architecture/database/README.md).
    where: Any = None
    order: str = ""
    desc: bool = False
    limit: int = 50
    start: int = 0
    search: str = ""


class NewRecord(BaseModel):
    table: str = ""
    data: dict[str, Any] = Field(default_factory=dict)
    # Name it with this key, or give its whole id (undoing a delete puts the record back with
    # exactly the id it had).
    key: Any = None
    id: str | None = None


class RecordSearch(BaseModel):
    table: str
    field: str
    # A list of numbers for the nearest by vector, or text for a full-text search.
    query: Any
    limit: int = 10


class SurrealQL(BaseModel):
    query: str
    variables: dict[str, Any] = Field(default_factory=dict)


class Relation(BaseModel):
    # `from` is a Python word.
    from_: str = Field("", alias="from")
    table: str = ""
    to: str = ""
    data: dict[str, Any] = Field(default_factory=dict)
    # An edge's whole id: undoing Unrelate puts it back with exactly the id it had.
    id: str | None = None


class Related(BaseModel):
    # A record's id, or several records' to start from them all.
    id: str | list[str]
    database: str = "user"
    direction: str = "out"
    table: str = ""
    depth: int = 1
    limit: int = 100
    # Without long lists of numbers (embeddings): the editor's, which only names them.
    brief: bool = False


class DatabaseFile(BaseModel):
    path: str
    # Export only: overwrite, number or error.
    if_exists: str = "overwrite"
    padding: int = 3
    delimiter: str = "."
    # Import only: say what the file does beyond tables and records, rather than run it.
    check: bool = False


def add(app: FastAPI, e: Engine) -> None:
    ops = e.ops

    # ── The database (docs/architecture/database/README.md) ─────────────────────────

    # Records are named by `id` ("table:key") in the query string, since keys can hold any
    # character. Changes are to the `user` database; `system` is only read here.

    @app.get("/api/database")
    async def database_info() -> dict:
        """Which database, its status, and the tables of `user` and `system`."""
        return await ops.database_info()

    @app.post("/api/database/retry")
    async def retry_database() -> dict:
        """Try Again: install JIG's own server now, rather than after the wait."""
        return await ops.retry_database()

    @app.post("/api/database/tables")
    async def create_table(body: NewTable) -> dict:
        return {"name": await aop(ops.create_table, body.name)}

    @app.delete("/api/database/tables/{table}")
    async def delete_table(table: str) -> dict:
        return {"count": await aop(ops.delete_table, table)}

    @app.post("/api/database/list")
    async def list_records(body: RecordList) -> dict:
        return await aop(
            ops.list_records,
            body.table,
            body.database,
            where=body.where,
            order=body.order,
            desc=body.desc,
            limit=body.limit,
            start=body.start,
            search=body.search,
        )

    @app.get("/api/database/record")
    async def get_record(id: str, database: str = "user") -> dict:
        found = await aop(ops.get_record, id, database)
        if found is None:
            raise APIError(404, f"no record {id}")
        return found

    @app.post("/api/database/records")
    async def create_record(body: NewRecord) -> dict:
        return await aop(ops.create_record, body.table, body.data, body.key, rid=body.id)

    @app.patch("/api/database/record")
    async def update_record(id: str, body: dict[str, Any]) -> dict:
        return await aop(ops.update_record, id, body)

    @app.put("/api/database/record")
    async def replace_record(id: str, body: dict[str, Any]) -> dict:
        return await aop(ops.replace_record, id, body)

    @app.delete("/api/database/record")
    async def delete_record(id: str) -> dict:
        return await aop(ops.delete_record, id)

    @app.post("/api/database/relate")
    async def relate_records(body: Relation) -> dict:
        return await aop(
            ops.relate_records, body.from_, body.table, body.to, body.data, rid=body.id
        )

    @app.post("/api/database/unrelate")
    async def unrelate_records(body: Relation) -> dict:
        return {"edges": await aop(ops.unrelate_records, body.from_, body.table, body.to)}

    @app.post("/api/database/related")
    async def related_records(body: Related) -> dict:
        return await aop(
            ops.related_records,
            body.id,
            body.direction,
            body.table,
            body.depth,
            body.limit,
            body.database,
            body.brief,
        )

    @app.post("/api/database/search")
    async def search_records(body: RecordSearch) -> dict:
        found = await aop(ops.search_records, body.table, body.field, body.query, body.limit)
        return {"results": found}

    @app.post("/api/database/query")
    async def query_database(body: SurrealQL) -> dict:
        return {"statements": await aop(ops.query_database, body.query, body.variables)}

    @app.post("/api/database/execute")
    async def execute_database(body: SurrealQL) -> dict:
        return {"statements": await aop(ops.execute_database, body.query, body.variables)}

    @app.post("/api/database/export")
    async def export_database(body: DatabaseFile) -> dict:
        path = await aop(
            ops.export_database, body.path, None, body.if_exists, body.padding, body.delimiter
        )
        return {"path": path}

    @app.post("/api/database/import")
    async def import_database(body: DatabaseFile) -> dict:
        if body.check:  # what it does beyond tables and records, said before it runs
            return await aop(ops.database_file_acts, body.path)
        return {"statements": await aop(ops.import_database, body.path)}
