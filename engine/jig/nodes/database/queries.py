"""Searching and querying, and export and import."""

from pathlib import Path
from typing import Any

from ...node import Input, Node, Output, Property, TypeFrom, node
from ...operations.errors import Failed
from ..common import FILE, FOLDER, if_exists_inputs, join, saved
from .records import TABLE, VARIABLES, fields_of, table_read

SEARCH_BY = [("json", "Vector"), ("string", "Text")]


@node("database.search", label="Search Records", category="Database", cache=False)
class SearchRecords(Node):
    """Find records like a query. By Vector: the nearest by a field holding embeddings (from
    Embed), each with its distance, nearest first; an HNSW index on the field makes it fast.
    By Text: the best matches for words in a field with a search index, each with its score,
    best first."""

    by = Property(options=SEARCH_BY, name="By")
    table = Input(str, default="", suggest="database.tables", description=TABLE)
    field = Input(str, default="embedding", description="The field to search")
    query = Input(
        TypeFrom("by"),
        hide_value=False,
        description="By Vector: a list of numbers, from Embed. By Text: the words to find",
    )
    limit = Input(int, default=10, min=1, max=1000, description="The most records to give")
    results = Output("json", description="Each match: its record and its distance or score")
    records = Output("json")
    count = Output(int)

    @classmethod
    def outside(cls, values: dict[str, Any], outputs: dict[str, Any] | None) -> list[dict]:
        return table_read(values)

    async def run(self, by: str, table: str, field: str, query: Any, limit: int) -> dict:
        found = await self.ctx.ops.search_records(table, field.strip(), query, limit)
        return {
            "results": found,
            "records": [f["record"] for f in found],
            "count": len(found),
        }


@node("database.query", label="Query", category="Database", cache=False)
class Query(Node):
    """Run SurrealQL that only reads; the database refuses anything that would change it.
    Result is the last statement's result, Results every statement's."""

    query = Input(
        str,
        default="SELECT * FROM notes LIMIT 10",
        multiline=True,
        description="SurrealQL that only reads, such as SELECT * FROM notes WHERE done = false",
    )
    variables = Input("json", default={}, description=VARIABLES)
    result = Output("json")
    results = Output("json")

    @classmethod
    def outside(cls, values: dict[str, Any], outputs: dict[str, Any] | None) -> list[dict]:
        # A table a site's forms fill, named in it, is visitors' words (untrusted-content.md).
        return [{"check": "query", "query": str(values.get("query") or "")}]

    async def run(self, query: str, variables: Any) -> dict:
        statements = await self.ctx.ops.query_database(query, fields_of(variables))
        return _answer(statements)


@node(
    "database.execute",
    label="Execute",
    category="Database",
    side_effects="Can change anything in the user database",
)
class Execute(Node):
    """Run any SurrealQL in the user database: define fields and indexes, relate records,
    change many at once. Result is the last statement's result, Results every statement's."""

    query = Input(
        str,
        default="",
        multiline=True,
        description="SurrealQL to run. It can change anything in the user database",
    )
    variables = Input("json", default={}, description=VARIABLES)
    result = Output("json")
    results = Output("json")

    @classmethod
    def outside(cls, values: dict[str, Any], outputs: dict[str, Any] | None) -> list[dict]:
        # A table a site's forms fill, named in it, is visitors' words (untrusted-content.md).
        return [{"check": "query", "query": str(values.get("query") or "")}]

    async def run(self, query: str, variables: Any) -> dict:
        statements = await self.ctx.ops.execute_database(
            query, fields_of(variables), self.ctx.cause
        )
        return _answer(statements)


@node(
    "database.export",
    label="Export Database",
    category="Database",
    version=2,
    side_effects="Writes a file",
)
class ExportDatabase(Node):
    """Write the user database, its tables' definitions and records, to a SurrealQL file, for
    a backup or another engine. If the file is there, If Exists overwrites it, saves under the
    next numbered name or stops with an error. Outputs the file written: its path, folder and
    name."""

    folder = Input(str, subtype="dir_path", description=FOLDER)
    file = Input(
        str, default="database.surql", subtype="file_path", folder="folder", description=FILE
    )
    if_exists, delimiter, padding = if_exists_inputs()
    written = Output(str, id="path", name="Path")
    folder_out = Output(str, id="folder", name="Folder")
    file_name = Output(str)

    async def run(
        self, folder: str, file: str, if_exists: str, delimiter: str, padding: int
    ) -> dict:
        path = await self.ctx.ops.export_database(
            join(self.ctx, folder, file), self.ctx.cause, if_exists, padding, delimiter
        )
        return saved(Path(path))


@node(
    "database.import",
    label="Import Database",
    category="Database",
    version=2,
    side_effects="Adds to or changes the user database",
)
class ImportDatabase(Node):
    """Run a SurrealQL file, such as an export, in the user database. All of it or, if any
    statement fails, none of it. Outputs how many statements ran, and the file: its path,
    folder and name."""

    folder = Input(str, subtype="dir_path", description=FOLDER)
    file = Input(
        str, default="database.surql", subtype="file_path", folder="folder", description=FILE
    )
    statements = Output(int)
    read = Output(str, id="path", name="Path")
    folder_out = Output(str, id="folder", name="Folder")
    file_name = Output(str)

    async def run(self, folder: str, file: str) -> dict:
        path = join(self.ctx, folder, file)
        n = await self.ctx.ops.import_database(path, self.ctx.cause)
        return {"statements": n, **saved(Path(path))}


def _answer(statements: list[dict[str, Any]]) -> dict:
    for s in statements:
        if not s["ok"]:
            raise Failed(s["error"])
    results = [s["result"] for s in statements]
    return {"result": results[-1] if results else None, "results": results}
