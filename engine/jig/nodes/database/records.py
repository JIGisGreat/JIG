"""Tables and records."""

from typing import Any

from ...messages import Message
from ...node import Input, Node, Output, node
from ...operations.errors import WrongType
from ...suggest import suggestions


@suggestions("database.tables")
async def table_names(settings: Any, ops: Any) -> list[dict[str, Any]]:
    return [
        {"value": t["name"], "label": t["name"], "detail": Message("Records: {n}", n=t["count"])}
        for t in await ops.list_tables()
    ]


TABLE = "A table in the user database (List Tables has them)"
RECORD = "A record's id, table:key, e.g. note:k3x9"
WHERE = (
    'Only records matching: {"field": value} for equal fields, or a list of '
    '{"field", "op", "value"} with op =, !=, <, <=, >, >=, contains, not contains, exists or '
    "missing"
)
VARIABLES = 'Values the query reads as $name, e.g. {"name": "Ada"}'


def table_read(values: dict[str, Any]) -> list[dict]:
    """A table's records read, or a record's (`id`, table:key): the engine counts them as read
    from outside when visitors to a site fill the table (untrusted-content.md)."""
    table = str(values.get("table") or values.get("id") or "").strip().split(":", 1)[0]
    return [{"check": "table", "table": table}] if table else []


@node("database.list_tables", label="List Tables", category="Database", cache=False)
class ListTables(Node):
    """The user database's tables: each one's name and how many records it has."""

    tables = Output("json")
    names = Output("json")

    async def run(self) -> dict:
        found = await self.ctx.ops.list_tables()
        return {
            "tables": [{"name": t["name"], "count": t["count"]} for t in found],
            "names": [t["name"] for t in found],
        }


@node(
    "database.create_table",
    label="Create Table",
    category="Database",
    side_effects="Creates a table",
)
class CreateTable(Node):
    """Make an empty table. Tables are also made by adding a record to one that doesn't exist,
    so this is for when it should exist before it has records. Outputs its name."""

    table = Input(str, id="name", name="Name", default="notes", description="The table's name")
    name = Output(str)

    async def run(self, name: str) -> dict:
        return {"name": await self.ctx.ops.create_table(name, self.ctx.cause)}


@node(
    "database.delete_table",
    label="Delete Table",
    category="Database",
    side_effects="Deletes a table and its records",
)
class DeleteTable(Node):
    """Delete a table with all its records. Outputs how many records went with it."""

    table = Input(str, id="name", name="Name", suggest="database.tables", description=TABLE)
    name = Output(str)
    count = Output(int)

    async def run(self, name: str) -> dict:
        return {"name": name, "count": await self.ctx.ops.delete_table(name, self.ctx.cause)}


@node("database.get_record", label="Get Record", category="Database", cache=False)
class GetRecord(Node):
    """One record by id. Found is false, and Record empty, when there's no such record."""

    record_id = Input(str, id="id", name="ID", description=RECORD)
    record = Output("json")
    found = Output(bool)

    @classmethod
    def outside(cls, values: dict[str, Any], outputs: dict[str, Any] | None) -> list[dict]:
        return table_read(values)

    async def run(self, id: str) -> dict:
        r = await self.ctx.ops.get_record(id)
        return {"record": r or {}, "found": r is not None}


@node("database.list_records", label="List Records", category="Database", cache=False)
class ListRecords(Node):
    """A table's records that match Where, sorted by Order By, from Start up to Limit. Total is
    how many match, of which Records holds a page."""

    table = Input(str, default="", suggest="database.tables", description=TABLE)
    where = Input("json", default={}, description=WHERE)
    order = Input(str, name="Order By", default="", description="A field to sort by")
    desc = Input(bool, name="Descending", description="Sort from highest to lowest")
    limit = Input(int, default=50, min=1, max=1000, description="The most records to give")
    start = Input(
        int, default=0, min=0, description="How many matching records to skip, for the next page"
    )
    records = Output("json")
    count = Output(int)
    total = Output(int)

    @classmethod
    def outside(cls, values: dict[str, Any], outputs: dict[str, Any] | None) -> list[dict]:
        return table_read(values)

    async def run(
        self, table: str, where: Any, order: str, desc: bool, limit: int, start: int
    ) -> dict:
        found = await self.ctx.ops.list_records(
            table, where=where, order=order.strip(), desc=desc, limit=limit, start=start
        )
        return {
            "records": found["records"],
            "count": len(found["records"]),
            "total": found["total"],
        }


@node(
    "database.create_record",
    label="Create Record",
    category="Database",
    side_effects="Adds a record",
)
class CreateRecord(Node):
    """Add a record to a table (made if it doesn't exist). Key names it; empty, one is made.
    Outputs the record and its id."""

    table = Input(str, default="notes", suggest="database.tables", description=TABLE)
    key = Input(str, default="", description="The part of the id after the colon; empty: made")
    data = Input("json", default={}, description="The record's fields")
    record = Output("json")
    record_id = Output(str, id="id", name="ID")

    async def run(self, table: str, key: str, data: Any) -> dict:
        r = await self.ctx.ops.create_record(table, fields_of(data), key.strip(), self.ctx.cause)
        return {"record": r, "id": r["id"]}


@node(
    "database.update_record",
    label="Update Record",
    category="Database",
    side_effects="Changes a record",
)
class UpdateRecord(Node):
    """Set the fields given and keep the rest. A field set to null is removed. Outputs the
    record as it is now, and its id."""

    record_id = Input(str, id="id", name="ID", description=RECORD)
    data = Input("json", default={}, description="The fields to set")
    record = Output("json")
    record_id_out = Output(str, id="id", name="ID")

    @classmethod
    def outside(cls, values: dict[str, Any], outputs: dict[str, Any] | None) -> list[dict]:
        return table_read(values)

    async def run(self, id: str, data: Any) -> dict:
        r = await self.ctx.ops.update_record(id, fields_of(data), self.ctx.cause)
        return {"record": r, "id": r["id"]}


@node(
    "database.replace_record",
    label="Replace Record",
    category="Database",
    side_effects="Replaces a record",
)
class ReplaceRecord(Node):
    """Replace all of a record's fields with Data, keeping its id. Outputs the record and its
    id."""

    record_id = Input(str, id="id", name="ID", description=RECORD)
    data = Input("json", default={}, description="All the record's fields")
    record = Output("json")
    record_id_out = Output(str, id="id", name="ID")

    @classmethod
    def outside(cls, values: dict[str, Any], outputs: dict[str, Any] | None) -> list[dict]:
        return table_read(values)

    async def run(self, id: str, data: Any) -> dict:
        r = await self.ctx.ops.replace_record(id, fields_of(data), self.ctx.cause)
        return {"record": r, "id": r["id"]}


@node(
    "database.delete_record",
    label="Delete Record",
    category="Database",
    side_effects="Deletes a record",
)
class DeleteRecord(Node):
    """Delete a record. Outputs its id, and the record as it was."""

    record_id = Input(str, id="id", name="ID", description=RECORD)
    deleted = Output(str, id="id", name="ID")
    record = Output("json")

    @classmethod
    def outside(cls, values: dict[str, Any], outputs: dict[str, Any] | None) -> list[dict]:
        return table_read(values)

    async def run(self, id: str) -> dict:
        r = await self.ctx.ops.delete_record(id, self.ctx.cause)
        return {"id": r["id"], "record": r}


def fields_of(value: Any) -> dict[str, Any]:
    if value in (None, ""):
        return {}
    if not isinstance(value, dict):
        raise WrongType("expected an object of fields, not {type}", type=type(value).__name__)
    return value
