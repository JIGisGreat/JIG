"""Tables, records, search, SurrealQL, and export and import, over the connection."""

from __future__ import annotations

import json
import re
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any

from . import moving
from .edges import _Edges
from .names import (
    _INT,
    COMPARISONS,
    EXPORT_BATCH,
    MAX_LIMIT,
    USER,
    DatabaseError,
    MissingTable,
    NotFoundError,
    _ident,
    failed,
    field_path,
    message,
    table_name,
)
from .releases import VERSION
from .values import _iso, _kind, format_id, keep_types, parse_id, surql, typed

# How long a Query, and an Execute, may run, in seconds, before it is stopped.
QUERY_SECONDS = 60
EXECUTE_SECONDS = 600


class Database(_Edges):
    """The database's calls, each made as the role it needs (`_Connection`)."""

    # ── Tables ────────────────────────────────────────────────────────────────

    async def tables(self, database: str = USER) -> list[dict[str, Any]]:
        which = self._which(database)
        info = await self.one(which, "INFO FOR DB") or {}
        names = sorted((info.get("tables") or {}).keys())
        if not names:
            return []
        counts = await self.run(
            which,
            "; ".join(f"SELECT count() FROM {_ident(n)} GROUP ALL" for n in names),
        )
        out = []
        for name, r in zip(names, counts, strict=False):
            rows = r.get("result") if r.get("status") == "OK" else None
            count = rows[0].get("count", 0) if isinstance(rows, list) and rows else 0
            definition = (info.get("tables") or {}).get(name, "")
            out.append(
                {
                    "name": name,
                    "count": count,
                    "relation": " TYPE RELATION" in definition,
                    "schemafull": " SCHEMAFULL" in definition,
                }
            )
        return out

    async def table_exists(self, name: str, database: str = USER) -> bool:
        info = await self.one(self._which(database), "INFO FOR DB") or {}
        return name in (info.get("tables") or {})

    async def create_table(self, name: str) -> None:
        name = table_name(name)
        if await self.table_exists(name):
            raise DatabaseError("there's already a table “{name}”", name=name)
        await self.one("writer", f"DEFINE TABLE {_ident(name)} SCHEMALESS")

    async def delete_table(self, name: str) -> int:
        name = table_name(name)
        if not await self.table_exists(name):
            raise NotFoundError("no table “{name}”", name=name)
        rows = await self.one("writer", f"SELECT count() FROM {_ident(name)} GROUP ALL")
        await self.one("writer", f"REMOVE TABLE {_ident(name)}")
        return rows[0].get("count", 0) if rows else 0

    # ── Records ───────────────────────────────────────────────────────────────

    async def get(self, rid: Any, database: str = USER) -> dict[str, Any] | None:
        rid = parse_id(rid)
        try:
            rows = await self.one(self._which(database), "SELECT * FROM $id", {"id": rid})
        except MissingTable:
            return None
        return rows[0] if rows else None

    async def list(
        self,
        table: str,
        database: str = USER,
        where: Any = None,
        order: str = "",
        desc: bool = False,
        limit: int = 50,
        start: int = 0,
        search: str = "",
    ) -> tuple[list[dict[str, Any]], int]:
        """A page of a table's records and how many pass the filter; none of one never made."""
        table = table_name(table)
        conditions, variables = _conditions(where)
        if search.strip():
            conditions.append("string::lowercase(<string> $this) CONTAINS $search")
            variables["search"] = search.strip().lower()
        variables["table"] = table
        cond = f" WHERE {' AND '.join(conditions)}" if conditions else ""
        limit = max(1, min(int(limit or 50), MAX_LIMIT))
        start = max(0, int(start or 0))
        ordering = f" ORDER BY {field_path(order)} {'DESC' if desc else 'ASC'}" if order else ""
        results = await self.run(
            self._which(database),
            f"SELECT * FROM type::table($table){cond}{ordering} LIMIT {limit} START {start};"
            f"SELECT count() FROM type::table($table){cond} GROUP ALL",
            variables,
        )
        errors = [failed(r.get("result")) for r in results if r.get("status") == "ERR"]
        if errors:
            if all(isinstance(e, MissingTable) for e in errors):
                return [], 0
            raise errors[0]
        records = results[0].get("result") or []
        counted = results[1].get("result") or []
        return records, (counted[0].get("count", 0) if counted else 0)

    async def create(
        self, table: str, data: dict[str, Any], key: Any = None, rid: Any = None
    ) -> dict[str, Any]:
        """Add a record. `key` names it (digits make a number key, as `note:12` does); `rid`
        gives the whole id instead, exactly, to put a deleted record back."""
        content = {k: typed(v) for k, v in (data or {}).items() if k != "id"}
        if rid not in (None, ""):
            rid = parse_id(rid)
            table, key = rid.table_name, rid.id
        else:
            table = table_name(table)
            if isinstance(key, str) and _INT.match(key):
                key = int(key)
        variables: dict[str, Any] = {"table": table, "data": content}
        if key not in (None, ""):
            target = "type::record($table, $key)"
            variables["key"] = key
        else:
            target = "type::table($table)"
        rows = await self.one("writer", f"CREATE {target} CONTENT $data", variables)
        return rows[0]

    async def update(self, rid: Any, data: dict[str, Any]) -> dict[str, Any]:
        """Merge fields in; a null removes the field."""
        rid = parse_id(rid)
        current = await self.get(rid)
        if current is None:
            raise NotFoundError("no record {rid}", rid=format_id(rid))
        changes = keep_types({k: v for k, v in (data or {}).items() if k != "id"}, current)
        rows = await self.one("writer", "UPDATE $id MERGE $data", {"id": rid, "data": changes})
        return rows[0]

    async def replace(self, rid: Any, data: dict[str, Any]) -> dict[str, Any]:
        rid = parse_id(rid)
        current = await self.get(rid)
        if current is None:
            raise NotFoundError("no record {rid}", rid=format_id(rid))
        content = keep_types({k: v for k, v in (data or {}).items() if k != "id"}, current)
        rows = await self.one("writer", "UPDATE $id CONTENT $data", {"id": rid, "data": content})
        return rows[0]

    async def delete(self, rid: Any) -> dict[str, Any]:
        rid = parse_id(rid)
        try:
            rows = await self.one("writer", "DELETE $id RETURN BEFORE", {"id": rid})
        except MissingTable:
            rows = []
        if not rows:
            raise NotFoundError("no record {rid}", rid=format_id(rid))
        return rows[0]

    # ── Search ────────────────────────────────────────────────────────────────

    async def search(
        self, table: str, field: str, query: Any, limit: int = 10
    ) -> list[dict[str, Any]]:
        """The records nearest a vector (`distance`, nearest first) or best matching text
        (`score`, best first), by the field's index."""
        table = table_name(table)
        path = field_path(field)
        limit = max(1, min(int(limit or 10), MAX_LIMIT))
        info = await self.one("writer", f"INFO FOR TABLE {_ident(table)}") or {}
        indexes = list((info.get("indexes") or {}).values())
        if isinstance(query, str):
            if not any(f" FIELDS {field} FULLTEXT " in d for d in indexes):
                raise DatabaseError(
                    "Searching “{table}.{field}” by text needs a search index on it. Make one "
                    "with Execute: DEFINE ANALYZER IF NOT EXISTS words TOKENIZERS blank,class "
                    "FILTERS lowercase,snowball(english); DEFINE INDEX {field}_search ON {table} "
                    "FIELDS {field} FULLTEXT ANALYZER words BM25",
                    table=table,
                    field=field,
                )
            rows = await self.one(
                "writer",
                f"SELECT *, search::score(1) AS __score FROM type::table($table) "
                f"WHERE {path} @1@ $q ORDER BY __score DESC LIMIT {limit}",
                {"table": table, "q": query},
            )
            return [{"record": _without(r, "__score"), "score": r.get("__score")} for r in rows]
        vector = query
        if not isinstance(vector, list) or not all(
            isinstance(x, (int, float)) and not isinstance(x, bool) for x in vector
        ):
            raise DatabaseError("a vector search needs a list of numbers")
        hnsw = any(f" FIELDS {field} HNSW " in d for d in indexes)
        knn = f"<|{limit},40|>" if hnsw else f"<|{limit},COSINE|>"
        rows = await self.one(
            "writer",
            f"SELECT *, vector::distance::knn() AS __distance FROM type::table($table) "
            f"WHERE {path} {knn} $q ORDER BY __distance",
            {"table": table, "q": [float(x) for x in vector]},
        )
        return [
            {"record": _without(r, "__distance"), "distance": r.get("__distance")} for r in rows
        ]

    # ── SurrealQL ─────────────────────────────────────────────────────────────

    async def query(self, text: str, variables: dict[str, Any] | None = None) -> list[dict]:
        """SurrealQL that can only read, run as a viewer of `user`."""
        return await self.run("reader", text, typed(variables or {}), limit=QUERY_SECONDS)

    async def execute(self, text: str, variables: dict[str, Any] | None = None) -> list[dict]:
        """Any SurrealQL, in `user` only."""
        return await self.run("writer", text, typed(variables or {}), limit=EXECUTE_SECONDS)

    # ── Export and import ─────────────────────────────────────────────────────

    async def export(self, backup: bool = False) -> str:
        """The `user` database as SurrealQL: its definitions, then its records. For a `backup`,
        without what a backup's import refuses: functions, events, and analyzers that call a
        function (docs/library/sharing/importing.md#trust-at-import)."""
        return await dump(lambda text: self.one("writer", text), "the user database", backup)

    async def import_(self, text: str) -> int:
        """Run an export (or any SurrealQL) into `user`, all or nothing, one JIG made under
        SurrealDB 2 read as 3 reads it (`upgraded`). Returns how many statements ran. Its
        analyzers are defined first, on their own: SurrealDB 3 can't build an index on a table
        with records with an analyzer defined in the same transaction."""
        text = await self.upgraded(text)
        analyzers = _ANALYZER.findall(text)
        n = await self._all_or_nothing("\n".join(analyzers)) if analyzers else 0
        return n + await self._all_or_nothing(_ANALYZER.sub("", text))

    async def _all_or_nothing(self, text: str) -> int:
        results = await self.run("writer", f"BEGIN TRANSACTION;\n{text}\n;COMMIT TRANSACTION;")
        errors = [str(r.get("result")) for r in results if r.get("status") == "ERR"]
        # A transaction the SurrealQL cancels itself is no error; one that failed is said by
        # its error, rather than by the statements it stopped.
        errors = [e for e in errors if "cancelled transaction" not in e]
        if said := [e for e in errors if not _STOPPED.search(e)] or errors:
            raise DatabaseError("Nothing was imported: {error}", error=message(Exception(said[0])))
        return len(results)

    async def upgraded(self, text: str) -> str:
        """An export JIG made under SurrealDB 2, as JIG exports it under 3 (`moving.converted`);
        anything else as it is."""
        if not moving.from_2(text):
            return text
        what = text.partition("\n")[0].removeprefix(f"{moving.EXPORT}: ").strip()
        new, old = await self.converters()
        return await moving.converted(text, new, old, lambda one: dump(one, what))


async def dump(one: Callable[[str], Awaitable[Any]], what: str, backup: bool = False) -> str:
    """A database as SurrealQL, definitions then records (`Database.export`). `one` runs a
    statement in that database and returns its result."""
    info = await one("INFO FOR DB") or {}
    lines = [
        f"{moving.EXPORT}: {what}",
        f"-- SurrealDB {VERSION}, {_iso(datetime.now(UTC))}",
        "",
        "OPTION IMPORT;",
        "",
    ]
    for section in ("params", "analyzers") if backup else ("params", "functions", "analyzers"):
        for definition in (info.get(section) or {}).values():
            if not (backup and "fn::" in definition):
                lines.append(f"{definition};")
    tables = sorted((info.get("tables") or {}).items())
    for name, definition in tables:
        lines += ["", f"-- Table: {name}", f"{definition};"]
        tinfo = await one(f"INFO FOR TABLE {_ident(name)}") or {}
        for section in ("fields", "indexes") if backup else ("fields", "indexes", "events"):
            for d in (tinfo.get(section) or {}).values():
                lines.append(f"{d};")
    for name, _ in tables:
        start = 0
        while True:
            rows = await one(f"SELECT * FROM {_ident(name)} LIMIT {EXPORT_BATCH} START {start}")
            if not rows:
                break
            edges = [r for r in rows if "in" in r and "out" in r and _kind(r["in"]) == "link"]
            plain_rows = [r for r in rows if not any(r is e for e in edges)]
            if plain_rows:
                lines.append(f"INSERT INTO {_ident(name)} {surql(plain_rows)};")
            if edges:
                lines.append(f"INSERT RELATION INTO {_ident(name)} {surql(edges)};")
            start += len(rows)
            if len(rows) < EXPORT_BATCH:
                break
    return "\n".join(lines) + "\n"


# An analyzer's definition in an export, a line of its own.
_ANALYZER = re.compile(r"^DEFINE ANALYZER [^\n]*;[ \t]*$", re.M)
# What SurrealDB says of the statements after one that failed in a transaction.
_STOPPED = re.compile(r"failed transaction|Cannot COMMIT")


def _without(record: dict[str, Any], key: str) -> dict[str, Any]:
    return {k: v for k, v in record.items() if k != key}


def _conditions(where: Any) -> tuple[list[str], dict[str, Any]]:
    """Filters as SurrealQL: `{field: value}` for equality, or a list of `{field, op, value}`
    (op: =, !=, <, <=, >, >=, contains, not contains, exists, missing)."""
    if where in (None, "", {}, []):
        return [], {}
    if isinstance(where, str):
        try:
            where = json.loads(where)
        except ValueError as e:
            raise DatabaseError("the filter should be JSON") from e
    if isinstance(where, dict):
        where = [{"field": k, "op": "=", "value": v} for k, v in where.items()]
    if not isinstance(where, list):
        raise DatabaseError("the filter should be an object or a list of conditions")
    out, variables = [], {}
    for i, c in enumerate(where):
        if not isinstance(c, dict):
            raise DatabaseError("each condition should be {field, op, value}")
        path = field_path(c.get("field"))
        op = str(c.get("op") or "=").strip().lower()
        if op == "exists":
            out.append(f"{path} != NONE")
            continue
        if op == "missing":
            out.append(f"{path} = NONE")
            continue
        if op not in COMPARISONS:
            raise DatabaseError(
                "no comparison {op}: use {comparisons}",
                op=repr(op),
                comparisons=", ".join(COMPARISONS),
            )
        variables[f"v{i}"] = typed(c.get("value"))
        out.append(f"{path} {COMPARISONS[op]} $v{i}")
    return out, variables
