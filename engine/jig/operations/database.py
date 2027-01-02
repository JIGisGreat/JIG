"""The database: tables, records, SurrealQL, export and import
(docs/architecture/database/README.md)."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from .. import (
    database,
    files,
    sharing,
)
from ..database import statements
from ..messages import Message
from .base import (
    Cause,
    Invalid,
    NotFound,
    OperationsBase,
    Unavailable,
    describe,
    user,
)

# What Query says of a statement that would have changed records, sent as `error` with
# `error_said` (docs/architecture/i18n/engine.md#the-engines-messages).
REFUSED = Message("Refused: Query only reads, so nothing was changed. Execute changes records.")


class DatabaseOps(OperationsBase):
    # ── The database (docs/architecture/database/README.md) ─────────────────────────

    # Nodes and the API work in the `user` database. `system` (chats) is read here for the
    # Database editor, and changed only by JIG's own operations.

    @contextmanager
    def _db(self) -> Iterator[None]:
        try:
            yield
        except database.Unavailable as e:
            raise Unavailable(str(e)) from e
        except database.NotFoundError as e:
            raise NotFound(str(e)) from e
        except database.DatabaseError as e:
            raise Invalid(str(e)) from e

    def _db_changed(
        self, message: str, cause: Cause | None, table: str | None = None, **fields: Any
    ) -> None:
        self._done(message, cause, database={"table": table, **fields})
        self._changed(
            "database",
            database=database.USER,
            table=table,
            **fields,
            by=describe(cause or user()),
        )

    @staticmethod
    def _record(r: dict[str, Any]) -> dict[str, Any]:
        """A record as JSON, with `$kinds` naming the fields JSON can't hold
        (`database.kinds`) when there are any."""
        out = database.plain(r)
        if k := database.kinds(r):
            k.pop("id", None)
            if k:
                out["$kinds"] = k
        return out

    async def retry_database(self) -> dict[str, Any]:
        """Try Again: install JIG's own server now if it failed to install a moment ago, rather
        than after a wait; the database as `database_info` gives it."""
        self.database.retry()
        return await self.database_info()

    async def database_info(self) -> dict[str, Any]:
        """Which database, whether it's ready, and both databases' tables."""
        try:
            user_tables = await self.database.tables(database.USER)
            system_tables = await self.database.tables(database.SYSTEM)
        except database.DatabaseError:
            user_tables, system_tables = [], []
        return {
            **self.database.describe(),
            "tables": {database.USER: user_tables, database.SYSTEM: system_tables},
        }

    async def list_tables(self, db: str = database.USER) -> list[dict[str, Any]]:
        with self._db():
            return await self.database.tables(db)

    async def create_table(self, name: str, cause: Cause | None = None) -> str:
        with self._db():
            name = database.table_name(name)
            await self.database.create_table(name)
        self._db_changed(f"Made the table “{name}”", cause, name, action="created")
        return name

    async def delete_table(self, name: str, cause: Cause | None = None) -> int:
        """Delete a table and its records; returns how many records went with it."""
        with self._db():
            name = database.table_name(name)
            count = await self.database.delete_table(name)
        records = f" and its {count} record{'s' if count != 1 else ''}" if count else ""
        self._db_changed(f"Deleted the table “{name}”{records}", cause, name, action="deleted")
        gone = f"post:{name}:"
        await self._translations_gone(lambda t: t.startswith(gone), cause)
        return count

    async def get_record(self, rid: str, db: str = database.USER) -> dict[str, Any] | None:
        with self._db():
            r = await self.database.get(rid, db)
        return self._record(r) if r is not None else None

    async def list_records(
        self, table: str, db: str = database.USER, **options: Any
    ) -> dict[str, Any]:
        """A page of records (`where`, `order`, `desc`, `limit`, `start`, `search`), and how
        many pass the filter."""
        with self._db():
            records, total = await self.database.list(table, db, **options)
        return {"records": [self._record(r) for r in records], "total": total}

    async def create_record(
        self,
        table: str,
        data: dict[str, Any],
        key: Any = None,
        cause: Cause | None = None,
        rid: str | None = None,
    ) -> dict[str, Any]:
        """Add a record to a table, named by `key` or made one; or with the exact id `rid`."""
        with self._db():
            r = self._record(await self.database.create(table, data, key, rid))
        table = r["id"].split(":", 1)[0]
        self._db_changed(f"Added {r['id']}", cause, table, id=r["id"], action="created")
        return r

    async def update_record(
        self, rid: str, data: dict[str, Any], cause: Cause | None = None
    ) -> dict[str, Any]:
        """Merge fields into a record; a null removes the field."""
        with self._db():
            r = self._record(await self.database.update(rid, data))
        table = r["id"].split(":", 1)[0]
        self._db_changed(f"Changed {r['id']}", cause, table, id=r["id"], action="updated")
        return r

    async def replace_record(
        self, rid: str, data: dict[str, Any], cause: Cause | None = None
    ) -> dict[str, Any]:
        with self._db():
            r = self._record(await self.database.replace(rid, data))
        table = r["id"].split(":", 1)[0]
        self._db_changed(f"Replaced {r['id']}", cause, table, id=r["id"], action="updated")
        return r

    async def delete_record(self, rid: str, cause: Cause | None = None) -> dict[str, Any]:
        """Delete a record; returns it as it was, so it can be put back."""
        with self._db():
            r = self._record(await self.database.delete(rid))
        table = r["id"].split(":", 1)[0]
        self._db_changed(f"Deleted {r['id']}", cause, table, id=r["id"], action="deleted")
        await self._translations_gone(f"post:{r['id']}".__eq__, cause)
        return r

    # ── Edges (docs/architecture/database/records.md#edges) ──────────────────────────

    async def relate_records(
        self,
        frm: str,
        table: str,
        to: str,
        data: dict[str, Any] | None = None,
        cause: Cause | None = None,
        rid: str | None = None,
    ) -> dict[str, Any]:
        """An edge in `table` from one record to another, with fields of its own; or with the
        exact id `rid`, to put one back."""
        with self._db():
            e = self._record(await self.database.relate(frm, table, to, data, rid))
        table = e["id"].split(":", 1)[0]
        self._db_changed(
            f"Related {e['in']} to {e['out']} by {e['id']}",
            cause,
            table,
            id=e["id"],
            action="related",
        )
        return e

    async def unrelate_records(
        self, frm: str, table: str, to: str, cause: Cause | None = None
    ) -> list[dict[str, Any]]:
        """Delete `table`'s edges from one record to another (either may be left empty, for
        any); returns them as they were, so they can be put back."""
        with self._db():
            gone = [self._record(e) for e in await self.database.unrelate(frm, table, to)]
        if gone:
            n = len(gone)
            self._db_changed(
                f"Deleted {n} edge{'s' if n != 1 else ''} in “{database.table_name(table)}”",
                cause,
                database.table_name(table),
                ids=[e["id"] for e in gone],
                action="unrelated",
            )
        return gone

    async def related_records(
        self,
        rid: str | list[str],
        direction: str = "out",
        table: str = "",
        depth: int = 1,
        limit: int = 100,
        db: str = database.USER,
        brief: bool = False,
    ) -> dict[str, Any]:
        """The records a record's edges, or several records', lead to (`out`, `in` or `both`),
        of one table of edges or any, out to `depth` steps; the edges followed; and whether any
        were left out, and how many records `limit` left out. `brief` leaves out the records'
        long lists of numbers (embeddings), for what only names them: the Database editor's."""
        with self._db():
            found = await self.database.related(rid, direction, table, depth, limit, db)
        records = [_brief(r) for r in found["records"]] if brief else found["records"]
        return {
            "records": [self._record(r) for r in records],
            "edges": [self._record(e) for e in found["edges"]],
            "more": found["more"],
            "left": found["left"],
        }

    async def search_records(
        self, table: str, field: str, query: Any, limit: int = 10
    ) -> list[dict[str, Any]]:
        with self._db():
            found = await self.database.search(table, field, query, limit)
        return [{**f, "record": self._record(f["record"])} for f in found]

    @staticmethod
    def _statements(results: list[dict[str, Any]]) -> list[dict[str, Any]]:
        out = []
        for r in results:
            ok = r.get("status") == "OK"
            out.append(
                {
                    "ok": ok,
                    "result": database.plain(r.get("result")) if ok else None,
                    "error": None if ok else database.message(Exception(r.get("result"))),
                    "time": r.get("time"),
                }
            )
        return out

    async def query_database(
        self, text: str, variables: dict[str, Any] | None = None
    ) -> list[dict[str, Any]]:
        """SurrealQL that only reads (the database refuses anything else); one entry per
        statement: ok, result or error, time."""
        with self._db():
            out = self._statements(await self.database.query(text, variables))
        # A statement that would change records comes back empty from the reader, as though it
        # had worked: say it was refused, so a model isn't told it worked.
        said = statements.statements(text)
        if len(said) == len(out):
            for one, r in zip(said, out, strict=True):
                if r["ok"] and statements.changes_records(one):
                    r.update(ok=False, result=None, error=str(REFUSED), error_said=REFUSED.said())
        return out

    async def execute_database(
        self, text: str, variables: dict[str, Any] | None = None, cause: Cause | None = None
    ) -> list[dict[str, Any]]:
        """Any SurrealQL, in the `user` database. The text isn't logged: it may hold values
        that should stay out of the log, as variables do."""
        with self._db():
            out = self._statements(await self.database.execute(text, variables))
        n = len(out)
        failed = sum(1 for r in out if not r["ok"])
        self._db_changed(
            f"Ran {n} SurrealQL statement{'s' if n != 1 else ''}"
            + (f", {failed} failed" if failed else ""),
            cause,
            action="executed",
        )
        return out

    async def export_database(
        self,
        path: str | Path,
        cause: Cause | None = None,
        if_exists: str = "overwrite",
        padding: int = 3,
        delimiter: str = ".",
    ) -> str:
        """Write the `user` database to a `.surql` file. If the file is there, `if_exists`
        overwrites it, numbers the new one's name or stops (`overwrite`, `number`, `error`).
        Returns where."""
        if if_exists not in ("overwrite", "number", "error"):
            raise Invalid(
                "If Exists is overwrite, number or error, not {if_exists}",
                if_exists=repr(if_exists),
            )
        target = self.path(path)
        self._keep_out(cause, target)
        with self._db():
            text = await self.database.export()
        with self._fs():
            if if_exists == "number":
                target = files.numbered(target, padding, delimiter)
            elif if_exists == "error" and target.exists():
                raise FileExistsError(f"{target} exists and If Exists is Error")
        made = self._made(target)
        with self._fs():
            files.write_text(target, text)
        self._files_changed(f"Exported the database to {target}", cause, target, made=made)
        return str(target)

    async def database_file_acts(
        self, path: str | Path, cause: Cause | None = None
    ) -> dict[str, Any]:
        """What a `.surql` file does beyond tables and records, as a backup's database is
        checked (`sharing.restorable`), the tables here counted as it finds them, and a record
        created as one inserted: Import Database runs it as it is, so the editor says so before
        it does (docs/architecture/database/records.md#operations). `acts` is empty for a file
        that does nothing else, and `said` its message."""
        text = self.read_text_file(path, cause=cause).text
        with self._db():
            here = {t["name"] for t in await self.database.tables()}
        try:
            sharing.restorable(text, here, creating=True)
        except sharing.PackageError as e:
            return {"acts": str(e), "said": e.said()}
        return {"acts": "", "said": None}

    async def import_database(self, path: str | Path, cause: Cause | None = None) -> int:
        """Run a `.surql` file into the `user` database, all or nothing. Returns how many
        statements ran."""
        text = self.read_text_file(path, cause=cause).text
        with self._db():
            n = await self.database.import_(text)
        self._db_changed(
            f"Imported {self.path(path).name} into the database", cause, action="imported"
        )
        return n


# A list of more numbers than this is an embedding or the like, left out of a brief record.
BRIEF_NUMBERS = 16


def _brief(r: dict[str, Any]) -> dict[str, Any]:
    return {
        k: v
        for k, v in r.items()
        if not (
            isinstance(v, list)
            and len(v) > BRIEF_NUMBERS
            and all(isinstance(x, (int, float)) for x in v)
        )
    }
