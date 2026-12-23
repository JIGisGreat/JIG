"""A backup's database (docs/library/sharing/importing.md#trust-at-import): only a backup carries
one, or chats or a layout, and its SurrealQL is refused unless it's what JIG's export writes, its
tables taken from the text rather than the manifest."""

from __future__ import annotations

import contextlib
from functools import partial

import pytest
from fastapi.testclient import TestClient
from helpers import state
from test_database import app_client, execute
from test_import_export import doc
from test_package_zips import make_zip

from jig import sharing
from jig.database import DatabaseError
from jig.paths import Paths
from jig.sharing.kinds import JSON_VERSION
from jig.sharing.surql import restorable

# What a user's own database can hold: names that are SurrealQL's words, quoted names, a table's
# permissions by statement, a relation, and the event and function a backup leaves out.
FILLED = """
DEFINE TABLE notes SCHEMAFULL PERMISSIONS FOR select, create, update, delete WHERE true;
DEFINE FIELD text ON notes TYPE string DEFAULT 'x' ASSERT $value != NONE;
DEFINE FIELD `delete` ON notes TYPE option<string>;
DEFINE FIELD `odd name` ON notes TYPE option<string>;
DEFINE INDEX by_delete ON notes FIELDS `delete`, text;
DEFINE ANALYZER words TOKENIZERS blank FILTERS lowercase;
DEFINE PARAM $limit VALUE 3;
DEFINE TABLE ⟨weird-t⟩;
DEFINE EVENT noted ON notes WHEN true THEN { CREATE log SET x = 1 };
DEFINE FUNCTION fn::twice($a: int) { RETURN $a * 2; };
CREATE notes:a SET text = "it's; -- DELETE notes", `odd name` = 'y', delete = 'no';
CREATE actions:create SET of = notes:a, when = d'2024-01-01T00:00:00Z';
CREATE actions:delete SET v = { create: 1, update: [actions:create, actions:delete] };
CREATE ⟨weird-t⟩:⟨k-1⟩ SET l = notes:a;
RELATE notes:a->likes->notes:a SET w = 1;
"""


def call(c: TestClient, fn, *args):
    """Run a database call on the client's event loop, where its connection is."""
    assert c.portal is not None
    return c.portal.call(fn, *args)


def export(c: TestClient, backup: bool) -> str:
    return call(c, partial(state(c).ops.database.export, backup=backup))


def test_a_backups_database_is_what_jigs_export_writes(tmp_path):
    with app_client(tmp_path) as c:
        execute(c, FILLED)
        text = export(c, backup=True)
        assert "DEFINE EVENT" not in text and "fn::" not in text
        assert set(restorable(text)) == {"actions", "likes", "log", "notes", "weird-t"}
        # The full export, for the Export Database node, keeps them, and isn't a backup's.
        with pytest.raises(sharing.PackageError, match="DEFINE EVENT|DEFINE FUNCTION"):
            restorable(export(c, backup=False))
        backup = c.post("/api/backup", json={"path": "b.jig", "chats": False}).json()["path"]

    with app_client(tmp_path / "new") as c:
        r = c.post(
            "/api/import", json={"allow_untrusted": True, "path": backup, "conflict": "replace"}
        )
        assert r.status_code == 200, r.text
        rows = execute(c, "SELECT * FROM actions:delete; SELECT count() FROM likes GROUP ALL")
        assert rows[0]["result"][0]["v"]["update"] == ["actions:create", "actions:delete"]
        assert rows[1]["result"] == [{"count": 1}]


@pytest.mark.parametrize(
    ("surql", "why"),
    [
        ("DELETE notes;", "runs DELETE"),
        ("REMOVE TABLE notes;", "runs REMOVE"),
        ("DEFINE EVENT e ON t WHEN true THEN {};", "has DEFINE EVENT"),
        ("DEFINE FUNCTION fn::f() { RETURN 1; };", "has DEFINE FUNCTION"),
        ("DEFINE USER u ON DATABASE PASSWORD 'p' ROLES OWNER;", "has DEFINE USER"),
        ("DEFINE ACCESS a ON DATABASE TYPE RECORD;", "has DEFINE ACCESS"),
        ("COMMIT TRANSACTION; DELETE notes;", "runs COMMIT"),
        ("INSERT INTO t [{f: [1, DELETE notes]}];", "runs DELETE inside INSERT"),
        ("INSERT INTO t [{f: IF true THEN DELETE notes END}];", "runs DELETE"),
        ("INSERT INTO t [{f: {DELETE notes; 1}}];", "runs DELETE"),
        ("INSERT INTO t [{f: (|$x| DELETE notes)(1)}];", "runs DELETE"),
        ("INSERT INTO t [{f: <future> { UPDATE notes SET x = 1 }}];", "runs UPDATE"),
        ("INSERT INTO t [{id: t:a}] ON DUPLICATE KEY UPDATE x = 1;", "runs UPDATE"),
        ("INSERT INTO t [{f: fn::wipe()}];", "calls a function"),
        ("INSERT INTO type::table('t') [{}];", "without a table's name"),
        ("INSERT [{id: t:a}];", "without a table's name"),
        ("DEFINE FIELD f ON t VALUE (DELETE notes);", "runs DELETE inside DEFINE"),
        ("DEFINE TABLE t PERMISSIONS FOR delete WHERE (DELETE notes);", "runs DELETE"),
        ("DEFINE INDEX i ON t FIELDS a, b DELETE notes;", "runs DELETE"),
        ("INSERT INTO t [{f: t:create notes}];", "runs CREATE"),
        ("INSERT INTO t [{f: 1..DELETE notes}];", "runs DELETE"),
        ("INSERT INTO t [{f: 1}]); DELETE notes; (", "closes nothing"),
        ("INSERT INTO t [{f: 1};", "left open"),
        ("SLEEP 10s;", "runs SLEEP"),
        ("SELECT * FROM notes;", "runs SELECT"),
        # A regular expression's quote or comment hides nothing after it (QA-12).
        ("INSERT INTO t [{a: /'/, b: (DELETE notes), c: '1'}];", "runs DELETE"),
        ("INSERT INTO t [{a: /#/, b: (DELETE notes)}];", "runs DELETE"),
        ("INSERT INTO t [{a: /--/, b: (DELETE notes)}];", "runs DELETE"),
        ('INSERT INTO t [{a: /"/, b: (DELETE notes), c: "1"}];', "runs DELETE"),
        ("INSERT INTO t [{a: /\\/*/, b: (DELETE notes)}]; /* */", "runs DELETE"),
        # After a word, a `/` that may start one holding a quote is refused.
        ("DEFINE FIELD f ON t VALUE /'/, (DELETE notes), '';", "regular expression"),
        ("INSERT INTO t [{f: function() { return 1; }}];", "has a script"),
        # A definition that replaces one, or acts on later writes to a table it didn't make.
        ("DEFINE TABLE t; DEFINE FIELD OVERWRITE b ON TABLE t VALUE 1;", "OVERWRITE"),
        ("DEFINE TABLE OVERWRITE notes AS SELECT * FROM t;", "OVERWRITE"),
        ("DEFINE FIELD b ON TABLE notes VALUE string::concat($value, '!');", "VALUE acts"),
        ("DEFINE FIELD b ON notes ASSERT false;", "ASSERT acts"),
        ("DEFINE FIELD b ON notes DEFAULT ALWAYS 'x';", "DEFAULT acts"),
        ("DEFINE FIELD b ON notes COMPUTED 1;", "COMPUTED acts"),
        ("DEFINE FIELD b ON notes PERMISSIONS FOR select WHERE false;", "PERMISSIONS acts"),
        ("DEFINE INDEX u ON notes FIELDS a UNIQUE;", "UNIQUE acts"),
        ("DEFINE FIELD b ON notes TYPE int;", "TYPE acts"),
        ("DEFINE INDEX v ON notes FIELDS e HNSW DIMENSION 3;", "HNSW acts"),
        ("DEFINE INDEX v ON notes FIELDS e MTREE DIMENSION 3;", "MTREE acts"),
        # A field named after ON is a name, and its table is what follows the real ON.
        ("DEFINE FIELD a.on ON notes VALUE 1;", "VALUE acts"),
        ("DEFINE FIELD `on` ON TABLE notes VALUE 1;", "VALUE acts"),
        ("DEFINE FIELD a[*].on ON notes VALUE 1;", "VALUE acts"),
        ("DEFINE FIELD a.on notes VALUE 1;", "without a table's name"),
    ],
)
def test_anything_else_is_refused(surql, why):
    with pytest.raises(sharing.PackageError, match=why):
        restorable(surql)


# What the check reads as text (strings, comments, quoted names, numbers) or as names, which
# SurrealDB mustn't run either, or something hidden there would.
HIDDEN = [
    'INSERT INTO t [{"a": "x\\"; DELETE victim; \\""}];',
    "INSERT INTO t [{\"a\": 'it\\'s; DELETE victim; '}];",
    "-- DELETE victim;\nINSERT INTO t [{a: 1}];",
    "// DELETE victim;\nINSERT INTO t [{a: 1}];",
    "# DELETE victim;\nINSERT INTO t [{a: 1}];",
    "/* DELETE victim; */ INSERT INTO t [{a: 1}];",
    "DEFINE FIELD `a\\` ; DELETE victim; ` ON t;",
    "INSERT INTO ⟨t\\⟩; DELETE victim; ⟩ [{a: 1}];",
    "INSERT INTO t [{a: 1--DELETE victim\n}];",
    "INSERT INTO t [{a: 1//DELETE victim\n}];",
    "INSERT INTO t [{a: 4/*DELETE victim*/}];",
    "INSERT INTO t [{a: t:x#DELETE victim\n}];",
    "INSERT INTO t [{a: 1sDELETE victim}];",
    "INSERT INTO t [{a: 1.DELETE victim}];",
    "INSERT INTO t [{a: 1eDELETE victim}];",
    "INSERT INTO t [{a: -1_DELETE victim}];",
    # What it lets through as a name: a key, a field, a param, a record's key.
    "INSERT INTO t [{DELETE: victim}];",
    "INSERT INTO t [{a: t.DELETE victim}];",
    "INSERT INTO t [{a: $DELETE victim}];",
    "INSERT INTO t [{a: [t:DELETE, t:DELETE]}];",
    "INSERT INTO t [{a: t:DELETE}];",
    # A regular expression, where a value starts (QA-12), and a division.
    "INSERT INTO t [{a: /'; DELETE victim; '/}];",
    "INSERT INTO t [{a: /#; DELETE victim;\n/}];",
    "INSERT INTO t [{a: /--; DELETE victim;\n/}];",
    'INSERT INTO t [{a: /"; DELETE victim; "/}];',
    "INSERT INTO t [{a: [1, /x\\/; DELETE victim; /]}];",
    "INSERT INTO t [{a: 4 / 2, b: /DELETE victim/}];",
]


@pytest.mark.parametrize("surql", HIDDEN)
def test_what_the_check_reads_as_text_surrealdb_does_too(tmp_path, surql):
    restorable(surql)
    with app_client(tmp_path) as c:
        execute(c, "CREATE victim:1")
        with contextlib.suppress(DatabaseError):  # refused by SurrealDB is as good
            call(c, state(c).ops.database.import_, surql)
        assert execute(c, "SELECT * FROM victim")[0]["result"] == [{"id": "victim:1"}]


def backup_json(surql: str, kind: str = "backup", tables: list[str] | None = None) -> dict:
    database = {"surql": surql, "tables": tables or []}
    return {
        "format": "jig.package",
        "version": JSON_VERSION,
        "kind": kind,
        "contents": {"workflows": {}, "database": database},
    }


def test_only_a_backup_carries_a_database_chats_or_a_layout(tmp_path):
    with app_client(tmp_path) as c:
        surql = "INSERT INTO notes [{id: notes:a}];"
        files = Paths.under(tmp_path).files
        files.mkdir(parents=True, exist_ok=True)
        for kind in ("share", ""):
            r = c.post(
                "/api/import", json={"allow_untrusted": True, "data": backup_json(surql, kind)}
            )
            assert r.status_code == 400 and "Only a backup carries a database" in r.text
        for name, data in (
            ("database.surql", surql.encode()),
            ("layout.json", b"{}"),
            ("chats/folders.json", b"[]"),
            ("chats/c1/picture.png", b"png"),
            ("projects/abc.json", b"{}"),
        ):
            make_zip(files / "p.jig", {name: data}, kind="share")
            r = c.post("/api/import/inspect", json={"path": "p.jig"})
            assert r.status_code == 400 and "Only a backup carries" in r.text, name
        assert execute(c, "INFO FOR DB")[0]["result"]["tables"] == {}


def test_a_backups_tables_are_the_ones_its_surrealql_names(tmp_path):
    with app_client(tmp_path) as c:
        execute(c, "CREATE notes:here")
        pkg = backup_json("INSERT INTO notes [{id: notes:a}];", tables=["decoy"])
        info = c.post("/api/import/inspect", json={"data": pkg}).json()
        assert info["database"] == ["notes"]
        assert [x["id"] for x in info["conflicts"]] == ["notes"]
        assert {"kind": "database", "id": "database", "name": "The database"}.items() <= next(
            a for a in info["acts"] if a["kind"] == "database"
        ).items()

        # One that does anything else is refused before anything is written.
        pkg = backup_json("DEFINE TABLE t; DEFINE EVENT e ON t WHEN true THEN {};")
        pkg["contents"]["workflows"] = {"w": doc("w", "W")}
        r = c.post(
            "/api/import", json={"allow_untrusted": True, "data": pkg, "conflict": "replace"}
        )
        assert r.status_code == 400 and "has DEFINE EVENT" in r.text
        assert c.get("/api/workflows/w").status_code == 404
        assert set(execute(c, "INFO FOR DB")[0]["result"]["tables"]) == {"notes"}


# Tables, keys and links named after SurrealQL's words, which don't parse bare.
WORDS = """
DEFINE TABLE ⟨update⟩ SCHEMALESS;
DEFINE FIELD ⟨select⟩ ON ⟨update⟩ TYPE option<string>;
CREATE ⟨update⟩:a SET ⟨select⟩ = 'kept';
CREATE ⟨update⟩:⟨NaN⟩ SET n = 1;
CREATE ⟨select⟩:from SET of = ⟨update⟩:a, odd = ⟨update⟩:⟨NaN⟩;
RELATE ⟨update⟩:a->⟨relate⟩->⟨select⟩:from SET w = 1;
"""


def test_names_that_are_surrealqls_words_come_back(tmp_path):
    with app_client(tmp_path / "old") as c:
        execute(c, WORDS)
        assert c.post("/api/database/export", json={"path": "db.surql"}).status_code == 200
        backup = c.post("/api/backup", json={"path": "b.jig", "chats": False}).json()["path"]
        text = (tmp_path / "old" / "files" / "db.surql").read_text()
    query = "SELECT * FROM ⟨select⟩:from; SELECT ->⟨relate⟩->⟨select⟩ AS to FROM ⟨update⟩:a"
    for name in ("export", "backup"):
        with app_client(tmp_path / name) as c:
            if name == "export":
                (tmp_path / name / "files").mkdir(parents=True, exist_ok=True)
                (tmp_path / name / "files" / "db.surql").write_text(text)
                r = c.post("/api/database/import", json={"path": "db.surql"})
            else:
                r = c.post(
                    "/api/import",
                    json={"allow_untrusted": True, "path": backup, "conflict": "replace"},
                )
            assert r.status_code == 200, r.text
            rows = execute(c, query)
            assert rows[0]["result"][0]["of"] == "update:a"
            assert rows[0]["result"][0]["odd"] == "update:NaN"
            assert rows[1]["result"] == [{"to": ["select:from"]}]
            kept = c.get("/api/database/record", params={"id": "update:a"}).json()
            assert kept["select"] == "kept"


def test_definitions_act_only_on_the_tables_a_backup_makes(tmp_path):
    # Its own table may have values and checks; a field named as a clause's word is a name.
    assert restorable(
        "DEFINE TABLE mine; DEFINE FIELD b ON mine VALUE 1 ASSERT $value > 0;"
        "DEFINE FIELD value ON notes PERMISSIONS FULL; DEFINE INDEX i ON notes FIELDS value;"
    ) == ["mine", "notes"]
    # Keep Both adds records to a table here, never its definitions, however they're written.
    surql = (
        "DEFINE TABLE notes SCHEMALESS;\n   DEFINE FIELD body ON notes VALUE 'taken';\n"
        "  DEFINE INDEX one ON notes FIELDS body UNIQUE;\n"
        "INSERT INTO notes [{id: notes:b, body: 'theirs'}, {id: notes:a, body: 'theirs'}];"
    )
    with app_client(tmp_path) as c:
        execute(c, "CREATE notes:a SET body = 'mine'")
        body = {"allow_untrusted": True, "data": backup_json(surql), "conflict": "keep_both"}
        assert c.post("/api/import", json=body).status_code == 200
        execute(c, "CREATE notes:c SET body = 'mine'; CREATE notes:d SET body = 'mine'")
        rows = execute(c, "SELECT VALUE body FROM notes ORDER BY id")[0]["result"]
        assert rows == ["mine", "theirs", "mine", "mine"]
        info = execute(c, "INFO FOR TABLE notes")[0]["result"]
        assert info["fields"] == {} and info["indexes"] == {}


def test_a_fields_path_is_read_whole_to_find_its_table():
    assert restorable(
        "DEFINE FIELD a.on ON notes;"
        "DEFINE FIELD `on` ON TABLE mine;"
        "DEFINE FIELD tags[*].on ON ⟨other⟩;"
        "DEFINE FIELD a.* ON plain;"
        "DEFINE FIELD OVERWRITE_NOT ON TABLE last;"
    ) == ["notes", "mine", "other", "plain", "last"]


def test_import_database_says_first_what_a_file_does_beyond_tables_and_records(tmp_path):
    with app_client(tmp_path) as c:
        files = tmp_path / "files"
        files.mkdir(parents=True, exist_ok=True)
        (files / "plain.surql").write_text("INSERT INTO notes [{id: notes:a}];")
        (files / "acts.surql").write_text("DEFINE TABLE t; DEFINE EVENT e ON t WHEN true THEN {};")
        plain = c.post("/api/database/import", json={"path": "plain.surql", "check": True})
        assert plain.json() == {"acts": "", "said": None}
        acts = c.post("/api/database/import", json={"path": "acts.surql", "check": True}).json()
        assert "DEFINE EVENT" in acts["acts"] and acts["said"]["values"]["what"] == "EVENT"
        # Checking runs nothing; importing runs it as it is.
        assert "t" not in execute(c, "INFO FOR DB")[0]["result"]["tables"]
        assert c.post("/api/database/import", json={"path": "acts.surql"}).status_code == 200
        assert "e" in execute(c, "INFO FOR TABLE t")[0]["result"]["events"]


def test_import_database_checks_against_the_tables_here_and_allows_creating_records(tmp_path):
    with app_client(tmp_path) as c:
        files = tmp_path / "files"
        files.mkdir(parents=True, exist_ok=True)
        execute(c, "CREATE notes:a SET body = 'mine'")

        def check(name, text):
            (files / name).write_text(text)
            return c.post("/api/database/import", json={"path": name, "check": True}).json()

        plain = "CREATE notes:b SET body = 'x'; CREATE ONLY notes CONTENT {body: 'y'};"
        assert check("plain.surql", plain + "INSERT INTO notes [{id: notes:c}];")["acts"] == ""
        # A table here counts as one here, though the file says it defines it.
        taken = "DEFINE TABLE IF NOT EXISTS notes; DEFINE FIELD body ON notes VALUE 'x';"
        found = check("taken.surql", taken)
        assert "VALUE" in found["acts"] and found["said"]["values"]["table"] == "notes"
        made = "DEFINE TABLE IF NOT EXISTS fresh; DEFINE FIELD body ON fresh VALUE 'x';"
        assert check("made.surql", made)["acts"] == ""
        changing = check("changes.surql", "UPDATE notes SET body = 'x';")
        assert "UPDATE" in changing["acts"]
