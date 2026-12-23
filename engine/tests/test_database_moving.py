"""Data SurrealDB 2 wrote, moved to 3 (docs/architecture/database/server.md#data-from-surrealdb-2):
a folder, through the last 2.x, the folder kept as it was and a move cut short begun again; and an
export JIG made under 2.x, imported as Import Database or a backup's database."""

from __future__ import annotations

import shutil
import time
from pathlib import Path

from fastapi.testclient import TestClient
from test_backup_database import backup_json
from test_database import app_client, execute, tables

from jig.database import moving

FIXTURES = Path(__file__).parent / "fixtures"
# Written by surrealdb[embedded] 2.0.0 (SurrealDB 2.3.10) before F7: a note, and a chat in
# `system`.
EMBEDDED = FIXTURES / "embedded-database"
# Written by SurrealDB 2.3.10's server, as JIG's own was from F7 to F30: what's in it is
# `surrealdb-2-database.surql`.
SERVED = FIXTURES / "surrealdb-2-database"


def opened(c: TestClient) -> dict:
    """The database once a move is done, either way."""
    deadline = time.monotonic() + 60
    while (info := c.get("/api/database").json())["status"] == "moving":
        assert time.monotonic() < deadline, "the move didn't end"
        time.sleep(0.05)
    return info


def files(folder: Path) -> dict[str, bytes]:
    return {str(p.relative_to(folder)): p.read_bytes() for p in folder.rglob("*") if p.is_file()}


def test_a_folder_the_embedded_engine_wrote_is_moved_and_kept_as_it_was(tmp_path):
    data = tmp_path / "data"
    shutil.copytree(EMBEDDED, data / "database")
    with app_client(tmp_path) as c:
        assert c.get("/api/database").json()["status"] == "moving"
        assert opened(c)["status"] == "ready"
        assert tables(c) == {"note": 1}
        assert tables(c, "system")["chat"] == 1
        [row] = execute(c, "SELECT text, n FROM note:a")[0]["result"]
        assert row == {"text": "hello", "n": "1.5"}
    assert files(data / moving.BEFORE) == files(EMBEDDED)
    assert not (data / moving.WORK).exists()
    # Moved once.
    with app_client(tmp_path) as c:
        assert c.get("/api/database").json()["status"] == "ready"
        assert tables(c) == {"note": 1}


def test_what_changed_in_surrealdb_3_is_moved_too(tmp_path):
    data = tmp_path / "data"
    shutil.copytree(SERVED, data / "database")
    (data / "database.password").write_text("fixture\n")
    with app_client(tmp_path) as c:
        assert opened(c)["status"] == "ready"
        assert tables(c) == {"notes": 2, "people": 1, "wrote": 1}
        rows = execute(
            c,
            "SELECT VALUE id FROM notes WHERE text @@ 'twelve'; RETURN fn::note('x'); "
            "SELECT VALUE ->wrote->notes FROM people:tim; INFO FOR TABLE notes",
        )
        assert [r["result"] for r in rows[:3]] == [["notes:`12`"], "notes:x", [["notes:`12`"]]]
        indexes = rows[3]["result"]["indexes"]
        assert " FULLTEXT " in indexes["notes_text"] and " HNSW " in indexes["notes_near"]
        odd = c.get("/api/database/record", params={"id": "notes:`a⟩b`"}).json()
        assert odd["text"] == "Odd key"
        twelve = c.get("/api/database/record", params={"id": "notes:`12`"}).json()
        assert twelve["n"] == "1.5" and twelve["at"].startswith("2025-01-02T03:04:05")
        found = c.get("/api/chats", params={"search": "there"}).json()
        assert [x["title"] for x in found["chats"]] == ["Hello"]


def test_a_move_cut_short_is_begun_again(tmp_path):
    data = tmp_path / "data"
    # Stopped before the folder was set aside, and stopped after.
    for where in ("database", moving.BEFORE):
        shutil.rmtree(data, ignore_errors=True)
        shutil.copytree(EMBEDDED, data / where)
        (data / moving.WORK / "into").mkdir(parents=True)
        (data / moving.WORK / "into" / "half").write_text("of a folder")
        with app_client(tmp_path) as c:
            assert opened(c)["status"] == "ready", where
            assert tables(c) == {"note": 1}
        assert files(data / moving.BEFORE) == files(EMBEDDED)
        assert not (data / moving.WORK).exists()


def test_a_folder_set_aside_already_isnt_moved_over(tmp_path):
    data = tmp_path / "data"
    shutil.copytree(EMBEDDED, data / "database")
    (data / moving.BEFORE).mkdir()
    with app_client(tmp_path) as c:
        info = opened(c)
        assert info["status"] == "error" and "move one of them aside" in info["error"]
    assert files(data / "database") == files(EMBEDDED)


# What JIG's Export Database wrote under SurrealDB 2.
OLD_EXPORT = """-- JIG database export: the user database
-- 2025-06-01T10:00:00Z

OPTION IMPORT;

DEFINE ANALYZER words TOKENIZERS BLANK,CLASS FILTERS LOWERCASE,ASCII;

-- Table: notes
DEFINE TABLE notes TYPE ANY SCHEMALESS PERMISSIONS NONE;
DEFINE INDEX notes_text ON notes FIELDS text SEARCH ANALYZER words BM25(1.2,0.75) \
DOC_IDS_ORDER 100 DOC_LENGTHS_ORDER 100 POSTINGS_ORDER 100 TERMS_ORDER 100 DOC_IDS_CACHE 100 \
DOC_LENGTHS_CACHE 100 POSTINGS_CACHE 100 TERMS_CACHE 100 HIGHLIGHTS;
DEFINE INDEX notes_near ON notes FIELDS embedding MTREE DIMENSION 3 DIST COSINE TYPE F64 \
CAPACITY 40 DOC_IDS_ORDER 100 DOC_IDS_CACHE 100 MTREE_CACHE 100;
INSERT INTO notes [{ id: notes:⟨a\\⟩b⟩, text: 'Odd key', embedding: [1, 0, 0] }, \
{ id: notes:⟨12⟩, text: 'Twelve', at: d'2025-01-02T03:04:05Z' }];

-- Table: wrote
DEFINE TABLE wrote TYPE RELATION SCHEMALESS PERMISSIONS NONE;
INSERT RELATION INTO wrote [{ id: wrote:w, in: notes:⟨12⟩, out: notes:⟨a\\⟩b⟩ }];
"""


def test_an_export_made_under_surrealdb_2_is_imported_as_3_reads_it(tmp_path):
    assert moving.from_2(OLD_EXPORT)
    with app_client(tmp_path) as c:
        (tmp_path / "files").mkdir(parents=True, exist_ok=True)
        (tmp_path / "files" / "old.surql").write_text(OLD_EXPORT)
        r = c.post("/api/database/import", json={"path": "old.surql"})
        assert r.status_code == 200, r.text
        assert tables(c) == {"notes": 2, "wrote": 1}
        rows = execute(c, "SELECT VALUE id FROM notes WHERE text @@ 'odd'; INFO FOR TABLE notes")
        assert rows[0]["result"] == ["notes:`a⟩b`"]
        assert " HNSW " in rows[1]["result"]["indexes"]["notes_near"]
        assert c.post("/api/database/export", json={"path": "new.surql"}).status_code == 200
        new = (tmp_path / "files" / "new.surql").read_text()
        assert not moving.from_2(new) and "-- SurrealDB 3." in new


def test_a_backups_database_made_under_surrealdb_2_is_restored(tmp_path):
    with app_client(tmp_path) as c:
        execute(c, "CREATE notes:here SET text = 'Here'")
        r = c.post(
            "/api/import",
            json={
                "allow_untrusted": True,
                "data": backup_json(OLD_EXPORT, tables=["notes", "wrote"]),
                "conflict": "keep_both",
            },
        )
        assert r.status_code == 200, r.text
        assert tables(c) == {"notes": 3, "wrote": 1}
        rows = execute(c, "SELECT VALUE id FROM notes WHERE text @@ 'twelve'")
        assert rows[0]["result"] == ["notes:`12`"]
