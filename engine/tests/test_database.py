"""The database and its operations (docs/architecture/database/README.md). Its nodes and its
connection have files of their own."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from pathlib import Path

from fastapi.testclient import TestClient
from helpers import state

from jig import database
from jig.app import create_app
from jig.paths import Paths

DEFAULTS = Path(__file__).resolve().parents[1] / "jig" / "defaults"


def app_client(tmp_path, environ: dict | None = None) -> TestClient:
    return TestClient(
        create_app(
            static_dir=tmp_path / "none",
            paths=Paths.under(tmp_path),
            environ={} if environ is None else environ,
            log_stderr=False,
        )
    )


def add(c: TestClient, table: str, data: dict, key=None) -> dict:
    res = c.post("/api/database/records", json={"table": table, "data": data, "key": key})
    assert res.status_code == 200, res.text
    return res.json()


def tables(c: TestClient, db: str = "user") -> dict[str, int]:
    """The tables with anything in them: start-up defines the chats' empty ones in `system`."""
    listed = c.get("/api/database").json()["tables"][db]
    return {t["name"]: t["count"] for t in listed if t["count"] or db == "user"}


def execute(c: TestClient, text: str, variables: dict | None = None) -> list[dict]:
    res = c.post("/api/database/execute", json={"query": text, "variables": variables or {}})
    assert res.status_code == 200, res.text
    return res.json()["statements"]


def test_record_ids_are_read_and_written_as_surrealql_writes_them():
    for text, key in (
        ("note:a", "a"),
        ("note:12", 12),
        ("note:⟨a b⟩", "a b"),
        ("note:⟨12⟩", "12"),
        ("note:⟨odd \\⟩ one⟩", "odd ⟩ one"),
        ("note:`odd \\` one⟩`", "odd ` one⟩"),
        ("note:`a\\\\b`", "a\\b"),
        ('note:[1, "x"]', [1, "x"]),
        ("note:k3x9:with:colons", "k3x9:with:colons"),
        ("note:1hvmvtflqbuph2cdhjq2", "1hvmvtflqbuph2cdhjq2"),
    ):
        rid = database.parse_id(text)
        assert (rid.table_name, rid.id) == ("note", key)
        assert database.parse_id(database.format_id(rid)).id == key
    assert database.format_id(database.parse_id("note:k3x9:with:colons")) == (
        "note:`k3x9:with:colons`"
    )
    # Made ids often start with a digit, and SurrealDB writes them bare.
    assert database.format_id(database.parse_id("note:1hvm")) == "note:1hvm"
    assert database.format_id(database.parse_id("note:⟨12⟩")) == "note:`12`"
    # SurrealDB 2's `⟨…⟩` is read still; written, a name is in backticks, as 3's `⟨…⟩` can't
    # hold a `⟩`.
    odd = database.parse_id("note:⟨a\\⟩`b⟩")
    assert database.format_id(odd, literal=True) == "`note`:`a⟩\\`b`"
    for bad in ("", "note", "note:", "1note:a", "no te:a"):
        try:
            database.parse_id(bad)
        except database.DatabaseError:
            continue
        raise AssertionError(f"{bad!r} was taken")


def test_values_cross_as_json_and_come_back_with_their_types():
    from surrealdb import RecordID

    when = datetime(2026, 10, 5, 9, 30, tzinfo=UTC)
    u = uuid.UUID("0189a6b2-0000-7000-8000-000000000000")
    value = {"link": RecordID("note", "a"), "at": when, "u": u, "list": [RecordID("t", 1)]}
    p = database.plain(value)
    assert p == {
        "link": "note:a",
        "at": "2026-10-05T09:30:00Z",
        "u": str(u),
        "list": ["t:1"],
    }
    assert database.kinds(value) == {"link": "link", "at": "datetime", "u": "uuid"}
    back = database.typed({"link": {"$link": "note:a"}, "at": {"$datetime": p["at"]}, "n": 1})
    assert back == {"link": RecordID("note", "a"), "at": when, "n": 1}
    # Written back as read, a field keeps its type; a changed one takes the new value.
    kept = database.keep_types({**p, "n": 2}, value)
    assert kept["link"] == RecordID("note", "a") and kept["at"] == when and kept["n"] == 2
    assert database.keep_types({"link": "note:b"}, value) == {"link": "note:b"}


def test_null_and_sets_read_as_json_and_written_back_as_themselves():
    """NULL is a field holding null, NONE no field at all; JSON has null for both. A set is a
    list in JSON. Written back as read, each stays what it was (F30a)."""
    from surrealdb import Null, SurrealSet

    value = {"gone": Null, "tags": SurrealSet(["a", "b"]), "deep": {"n": Null}}
    p = database.plain(value)
    assert p == {"gone": None, "tags": ["a", "b"], "deep": {"n": None}}
    kept = database.keep_types(p, value)
    assert kept["gone"] is Null and kept["deep"]["n"] is Null
    assert isinstance(kept["tags"], SurrealSet)
    assert database.keep_types({"gone": 1, "tags": ["c"]}, value) == {"gone": 1, "tags": ["c"]}
    assert database.surql(value) == '{"gone": NULL, "tags": <set>["a", "b"], "deep": {"n": NULL}}'


def test_names_are_checked_before_they_reach_surrealql():
    assert database.field_path("author.name") == "`author`.`name`"
    for bad in ("x; REMOVE TABLE y", "", "1a", "a..b"):
        for check in (database.table_name, database.field_path):
            try:
                check(bad)
            except database.DatabaseError:
                continue
            raise AssertionError(f"{bad!r} was taken")


def test_tables_and_records_are_made_changed_and_deleted(tmp_path):
    with app_client(tmp_path) as c:
        info = c.get("/api/database").json()
        assert info["kind"] == "own" and info["status"] == "ready"
        assert info["location"] == str(tmp_path / "data" / "database")
        assert c.post("/api/database/tables", json={"name": "notes"}).json() == {"name": "notes"}
        assert c.post("/api/database/tables", json={"name": "notes"}).status_code == 400
        assert c.post("/api/database/tables", json={"name": "bad name"}).status_code == 400

        a = add(c, "notes", {"text": "First", "n": 1}, key="a")
        assert a == {"id": "notes:a", "text": "First", "n": 1}
        b = add(c, "notes", {"text": "Second", "n": 2, "about": {"$link": "notes:a"}})
        assert b["about"] == "notes:a" and b["$kinds"] == {"about": "link"}
        assert tables(c) == {"notes": 2}

        got = c.get("/api/database/record", params={"id": "notes:a"}).json()
        assert got["text"] == "First"
        assert c.get("/api/database/record", params={"id": "notes:zz"}).status_code == 404

        # Update merges; null removes a field.
        changed = c.patch(
            "/api/database/record", params={"id": "notes:a"}, json={"n": None, "tag": "x"}
        ).json()
        assert changed == {"id": "notes:a", "text": "First", "tag": "x"}
        # Replace keeps the link it was given back as read.
        replaced = c.put(
            "/api/database/record", params={"id": b["id"]}, json={**b, "text": "2nd"}
        ).json()
        assert replaced["$kinds"] == {"about": "link"} and replaced["text"] == "2nd"
        linked = execute(c, "SELECT about.text AS t FROM $id", {"id": {"$link": b["id"]}})
        assert linked[0]["result"] == [{"t": "First"}]

        gone = c.delete("/api/database/record", params={"id": "notes:a"}).json()
        assert gone["text"] == "First"
        assert c.delete("/api/database/record", params={"id": "notes:a"}).status_code == 404
        # Undo puts it back with its id, exactly: a text key that looks like a number stays text.
        assert add(c, "notes", {"text": "First", "tag": "x"}, key="a")["id"] == "notes:a"
        assert add(c, "notes", {}, key="12")["id"] == "notes:12"
        put_back = c.post("/api/database/records", json={"id": "notes:⟨12⟩", "data": {"t": 1}})
        assert put_back.json() == {"id": "notes:`12`", "t": 1}
        execute(c, "DELETE notes:12; DELETE notes:`12`")

        # A NULL field read and written back stays NULL, rather than becoming NONE and going.
        execute(c, "CREATE notes:z SET text = 'Z', gone = NULL")
        z = c.get("/api/database/record", params={"id": "notes:z"}).json()
        assert z["gone"] is None
        c.put("/api/database/record", params={"id": "notes:z"}, json={**z, "text": "Zed"})
        keys = execute(c, "SELECT VALUE object::keys($this) FROM notes:z")[0]["result"]
        assert sorted(keys[0]) == ["gone", "id", "text"]
        execute(c, "DELETE notes:z")

        assert c.delete("/api/database/tables/notes").json() == {"count": 2}
        assert tables(c) == {}
        assert c.delete("/api/database/tables/notes").status_code == 404


def test_records_are_listed_filtered_sorted_searched_and_paged(tmp_path):
    with app_client(tmp_path) as c:
        for i in range(12):
            add(c, "items", {"name": f"Item {i}", "n": i, "kind": "odd" if i % 2 else "even"})

        def page(**body):
            res = c.post("/api/database/list", json={"table": "items", **body})
            assert res.status_code == 200, res.text
            out = res.json()
            return [r["n"] for r in out["records"]], out["total"]

        assert page(order="n", limit=5) == ([0, 1, 2, 3, 4], 12)
        assert page(order="n", limit=5, start=10) == ([10, 11], 12)
        assert page(order="n", desc=True, limit=3) == ([11, 10, 9], 12)
        assert page(order="n", where={"kind": "odd"}, limit=3) == ([1, 3, 5], 6)
        assert page(
            order="n",
            where=[
                {"field": "n", "op": ">=", "value": 9},
                {"field": "kind", "op": "!=", "value": "odd"},
            ],
        ) == ([10], 1)
        assert page(order="n", search="ITEM 1") == ([1, 10, 11], 3)
        assert page(where=[{"field": "missing_field", "op": "exists"}]) == ([], 0)
        bad = c.post("/api/database/list", json={"table": "items", "order": "n; DELETE items"})
        assert bad.status_code == 400
        assert tables(c) == {"items": 12}
        # A table never made is empty, as in SurrealDB 2; 3 refuses to read one.
        never = c.post("/api/database/list", json={"table": "never", "order": "n"}).json()
        assert (never["records"], never["total"]) == ([], 0)
        assert c.get("/api/database/record", params={"id": "never:a"}).status_code == 404
        assert c.delete("/api/database/record", params={"id": "never:a"}).status_code == 404


def test_search_by_vector_and_by_text(tmp_path):
    with app_client(tmp_path) as c:
        add(c, "docs", {"text": "Cats sleep all day", "embedding": [1.0, 0.0, 0.0]}, key="cats")
        add(c, "docs", {"text": "Dogs run in parks", "embedding": [0.0, 1.0, 0.0]}, key="dogs")
        add(c, "docs", {"text": "Kittens are young cats", "embedding": [0.9, 0.1, 0.0]}, key="kit")

        def search(field, query, limit=2):
            res = c.post(
                "/api/database/search",
                json={"table": "docs", "field": field, "query": query, "limit": limit},
            )
            return res

        # Without an index: compared with every record.
        near = search("embedding", [1.0, 0.05, 0.0]).json()["results"]
        assert [r["record"]["id"] for r in near] == ["docs:cats", "docs:kit"]
        assert near[0]["distance"] < near[1]["distance"]
        # With one: the same answer, from the index.
        execute(c, "DEFINE INDEX vec ON docs FIELDS embedding HNSW DIMENSION 3 DIST COSINE")
        near = search("embedding", [1.0, 0.05, 0.0]).json()["results"]
        assert [r["record"]["id"] for r in near] == ["docs:cats", "docs:kit"]

        no_index = search("text", "cats")
        assert no_index.status_code == 400 and "DEFINE INDEX text_search" in no_index.text
        execute(
            c,
            "DEFINE ANALYZER words TOKENIZERS blank,class FILTERS lowercase,snowball(english);"
            "DEFINE INDEX text_search ON docs FIELDS text FULLTEXT ANALYZER words BM25",
        )
        found = search("text", "cat", limit=5).json()["results"]
        assert {r["record"]["id"] for r in found} == {"docs:cats", "docs:kit"}
        assert all(isinstance(r["score"], float) for r in found)
        assert search("embedding", ["not", "numbers"]).status_code == 400


def test_query_only_reads_and_execute_stays_in_the_user_database(tmp_path):
    with app_client(tmp_path) as c:
        ops = state(c).ops
        add(c, "notes", {"text": "Mine"}, key="a")
        # JIG's own tables, as chats will be.
        assert c.portal is not None
        c.portal.call(ops.database.one, "root", "CREATE chat:1 SET title = 'Private'")
        assert tables(c, "system") == {"chat": 1}

        def query(text, variables=None):
            res = c.post("/api/database/query", json={"query": text, "variables": variables or {}})
            assert res.status_code == 200, res.text
            return res.json()["statements"]

        read = query("SELECT text FROM notes; SELECT count() FROM notes GROUP ALL")
        assert [s["result"] for s in read] == [[{"text": "Mine"}], [{"count": 1}]]
        assert (
            query("SELECT * FROM notes WHERE text = $t", {"t": "Mine"})[0]["result"][0]["id"]
            == "notes:a"
        )
        # Writes are refused by the database, whatever the text.
        for text in (
            "UPDATE notes:a SET text = 'Changed'",
            "DELETE notes",
            "CREATE notes:b SET text = 'New'",
            "DEFINE INDEX i ON notes FIELDS text",
            "REMOVE TABLE notes",
        ):
            (said,) = query(text)
            assert not said["ok"] and said["error"], text
        # A write the database answers with no records is said to be refused, not to have worked.
        read, deleted = query("SELECT text FROM notes; -- a;\nDELETE notes WHERE text = ';'")
        assert read["ok"] and not deleted["ok"] and deleted["error"].startswith("Refused:")
        # In the language shown, as the engine's other messages are.
        assert deleted["error_said"] == {"id": deleted["error"], "values": {}}
        assert tables(c) == {"notes": 1}
        assert c.get("/api/database/record", params={"id": "notes:a"}).json()["text"] == "Mine"

        # Execute changes anything in `user`, and nothing in `system`.
        out = execute(c, "UPDATE notes:a SET text = 'Changed'; USE DB system; DELETE chat;")
        assert out[0]["ok"] and out[0]["result"][0]["text"] == "Changed"
        assert tables(c, "system") == {"chat": 1}
        # A statement that fails says so in its place; text that doesn't parse runs nothing.
        failed = execute(c, "RETURN 1; THROW 'Nope'")
        assert failed[0]["ok"] and failed[1] == {
            **failed[1],
            "ok": False,
            "error": "An error occurred: Nope",
        }
        bad = c.post("/api/database/execute", json={"query": "SELECT * FROM notes WHERE ("})
        assert bad.status_code == 400 and "Parse error" in bad.text
        # The system database is read in the editor, not changed.
        listed = c.post("/api/database/list", json={"table": "chat", "database": "system"}).json()
        assert listed["records"][0]["title"] == "Private"


def test_changes_are_logged_and_announced_and_the_query_text_is_not(tmp_path):
    with app_client(tmp_path) as c:
        events = []
        state(c).ops.listeners.add(events.append)
        add(c, "notes", {"text": "x"}, key="a")
        execute(c, "UPDATE notes:a SET secret = 'hunter2'")
        assert [(e["what"], e.get("action"), e.get("table")) for e in events] == [
            ("database", "created", "notes"),
            ("database", "executed", None),
        ]
        log = json.dumps(c.get("/api/log").json())
        assert "Added notes:a" in log and "Ran 1 SurrealQL statement" in log
        assert "hunter2" not in log


def test_an_export_brings_back_tables_records_indexes_and_relations(tmp_path):
    first, second = tmp_path / "first", tmp_path / "second"
    with app_client(first) as c:
        add(c, "people", {"name": "Ada", "born": {"$datetime": "1815-12-10T00:00:00Z"}}, "ada")
        add(c, "people", {"name": "Odd ⟨one⟩", "tags": ["x", "y"], "n": 1.5}, "⟨odd⟩ key")
        add(c, "topics", {"title": "Engines"}, 1)
        execute(
            c,
            "DEFINE INDEX name ON people FIELDS name;"
            "RELATE people:ada->wrote_about->topics:1 SET year = 1843",
        )
        out = c.post("/api/database/export", json={"path": "backup/db.surql"}).json()
        assert out["path"] == str(first / "files" / "backup" / "db.surql")
        text = (first / "files" / "backup" / "db.surql").read_text()
        assert "INSERT RELATION INTO `wrote_about`" in text
        (second / "files").mkdir(parents=True)
        (second / "files" / "db.surql").write_text(text)
    with app_client(second) as c:
        assert c.post("/api/database/import", json={"path": "db.surql"}).status_code == 200
        assert tables(c) == {"people": 2, "topics": 1, "wrote_about": 1}
        ada = c.get("/api/database/record", params={"id": "people:ada"}).json()
        assert ada["born"] == "1815-12-10T00:00:00Z" and ada["$kinds"] == {"born": "datetime"}
        odd = c.get("/api/database/record", params={"id": "people:`⟨odd⟩ key`"}).json()
        assert odd["name"] == "Odd ⟨one⟩" and odd["tags"] == ["x", "y"]
        walked = execute(c, "SELECT ->wrote_about->topics.title AS t FROM people:ada")
        assert walked[0]["result"] == [{"t": ["Engines"]}]
        info = execute(c, "INFO FOR TABLE people")[0]["result"]
        assert "name" in info["indexes"]

        # A file that fails part-way imports nothing.
        (second / "files" / "bad.surql").write_text("CREATE fresh:1 SET a = 1;\nTHROW 'no';")
        bad = c.post("/api/database/import", json={"path": "bad.surql"})
        assert bad.status_code == 400 and "Nothing was imported" in bad.text
        assert "fresh" not in tables(c)
