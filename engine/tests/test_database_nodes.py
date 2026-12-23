"""The database's nodes: records made, found and changed, Embed, and Export and Import
(docs/architecture/database/records.md#operations)."""

from __future__ import annotations

import json

import httpx2 as httpx
from helpers import state
from test_database import add, app_client, execute, tables
from test_operations import one

from jig.providers import ollama


def test_export_and_import_nodes_take_a_folder_and_a_file_and_say_where(tmp_path):
    with app_client(tmp_path) as c:
        add(c, "notes", {"text": "kept"}, "n1")
        where = {"folder": "backup", "file": "db.surql"}
        first = one(c, "database.export", where, "path")["outputs"]["r"]
        assert first == str(tmp_path / "files" / "backup" / "db.surql")
        numbered = one(c, "database.export", {**where, "if_exists": "number"}, "file_name")
        assert numbered["outputs"]["r"] == "db.001.surql"
        refused = one(c, "database.export", {**where, "if_exists": "error"}, "path")
        assert "If Exists is Error" in refused["outputs"]["error"]
        # A whole path in File works with Folder empty.
        execute(c, "REMOVE TABLE notes")
        n = one(c, "database.import", {"file": first}, "statements", "int")
        assert n["outputs"]["r"] > 0 and tables(c) == {"notes": 1}
        folder = one(c, "database.export", {**where, "if_exists": "number"}, "folder")
        assert folder["outputs"]["r"] == str(tmp_path / "files" / "backup")


def test_nodes_make_find_and_change_records(tmp_path):
    with app_client(tmp_path) as c:
        made = one(
            c,
            "database.create_record",
            {"table": "notes", "key": "n1", "data": {"text": "From a workflow"}},
            "id",
        )
        assert made["outputs"]["r"] == "notes:n1"
        listed = one(
            c,
            "database.list_records",
            {"table": "notes", "where": {"text": "From a workflow"}},
            "records",
            "json",
        )
        assert listed["outputs"]["r"][0]["id"] == "notes:n1"
        got = one(c, "database.get_record", {"id": "notes:nothing"}, "found", "bool")
        assert got["outputs"]["r"] is False
        result = one(
            c,
            "database.query",
            {
                "query": "SELECT VALUE text FROM notes WHERE id = $id",
                "variables": {"id": {"$link": "notes:n1"}},
            },
            "result",
            "json",
        )
        assert result["outputs"]["r"] == ["From a workflow"]
        refused = one(
            c, "database.update_record", {"id": "notes:zz", "data": {"a": 1}}, "record", "json"
        )
        assert "no record notes:zz" in refused["outputs"]["error"]
        # Changes made by a workflow say so.
        entries = c.get("/api/log").json()["entries"]
        added = next(e for e in entries if e["message"] == "Added notes:n1")
        assert added["by"]["kind"] == "run" and added["by"]["label"] == "Create Record"
        changed = one(c, "database.update_record", {"id": "notes:n1", "data": {"a": 1}}, "id")
        assert changed["outputs"]["r"] == "notes:n1"
        replaced = one(c, "database.replace_record", {"id": "notes:n1", "data": {"b": 2}}, "id")
        assert replaced["outputs"]["r"] == "notes:n1"
        count = one(c, "database.delete_table", {"name": "notes"}, "count", "int")
        assert count["outputs"]["r"] == 1
        # It outputs the table it acted on too, to link to the next step (B35).
        one(c, "database.create_table", {"name": "notes"}, "name")
        named = one(c, "database.delete_table", {"name": "notes"}, "name")
        assert named["outputs"]["r"] == "notes"


def test_embed_gets_a_vector_from_ollama(tmp_path, monkeypatch):
    """Asked not to cut the text, so one too long for the model is known, then asked again cut,
    as Ollama cuts one by default, with a warning that only its beginning was embedded."""
    sent: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        sent.append(body)
        assert request.url.path == "/api/embed"
        if body["input"] == "Long" and body.get("truncate") is False:
            said = {"error": "the input length exceeds the context length"}
            return httpx.Response(400, json=said)
        return httpx.Response(
            200, json={"embeddings": [[0.1, 0.2, 0.3]], "prompt_eval_count": 2048}
        )

    monkeypatch.setattr(ollama, "TRANSPORT", httpx.MockTransport(handler))
    with app_client(tmp_path) as c:
        out = one(c, "ai.embed", {"model": "nomic-embed-text", "text": "Hello"}, "vector", "json")
        assert out["outputs"]["r"] == [0.1, 0.2, 0.3]
        assert sent == [
            {
                "model": "nomic-embed-text",
                "input": "Hello",
                "keep_alive": 300,  # Keep Models Loaded, for an Ollama on this machine
                "truncate": False,
            }
        ]
        assert not [e for e in state(c).log.entries if e["level"] == "warning"]
        out = one(c, "ai.embed", {"model": "nomic-embed-text", "text": "Long"}, "vector", "json")
        assert out["outputs"]["r"] == [0.1, 0.2, 0.3]
        assert [b.get("truncate") for b in sent[1:]] == [False, None]
        warned = [e["message"] for e in state(c).log.entries if e["level"] == "warning"]
        assert warned == [
            "The text was longer than the model takes, so only its first 2,048 tokens were "
            "embedded: split it to embed the rest"
        ]
