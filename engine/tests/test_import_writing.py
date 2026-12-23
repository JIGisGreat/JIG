"""What an import does as it writes and checks files (docs/library/sharing/importing.md)."""

from __future__ import annotations

import json

import pytest
from helpers import state, uploaded
from test_import_export import client, doc
from test_package_zips import WF, make_zip

from jig import sharing


def test_an_import_that_fails_while_writing_documents_lists_what_was_written(tmp_path, monkeypatch):
    c = client(tmp_path)
    ops = state(c).ops
    written = ops._write_imported

    def second_fails(kind, pid, thing, found, was):
        if pid == "y":
            raise OSError("No room left")
        written(kind, pid, thing, found, was)

    monkeypatch.setattr(ops, "_write_imported", second_fails)
    other = json.dumps(doc("y", "Y")).encode()
    path = make_zip(tmp_path / "p.jig", {"workflows/x.json": WF, "workflows/y.json": other})
    with pytest.raises(OSError, match="No room"):
        c.post("/api/import", json={"allow_untrusted": True, **uploaded(c, path.read_bytes())})
    assert c.get("/api/workflows/x").status_code == 200
    [listed] = c.get("/api/imports").json()["imports"]
    assert "x" in {t["id"] for t in listed["things"]}
    assert c.delete(f"/api/imports/{listed['id']}").status_code == 200
    assert c.get("/api/workflows/x").status_code == 404
    # Nothing written, nothing listed.
    monkeypatch.setattr(ops, "_write_imported", lambda *a: (_ for _ in ()).throw(OSError("No")))
    with pytest.raises(OSError, match="No"):
        c.post("/api/import", json={"allow_untrusted": True, **uploaded(c, path.read_bytes())})
    assert c.get("/api/imports").json()["imports"] == []


def test_hashing_runs_off_the_event_loop_and_not_on_the_pass_that_only_asks(tmp_path, monkeypatch):
    import threading

    c = client(tmp_path)
    c.put("/api/workflows/x", json=doc("x", "Mine"))
    path = make_zip(tmp_path / "p.jig", {"workflows/x.json": WF})
    seen: list[bool] = []
    real = sharing.check_files

    def noting(found):
        seen.append(threading.current_thread().name.startswith("asyncio_"))
        real(found)

    monkeypatch.setattr(sharing, "check_files", noting)
    body = uploaded(c, path.read_bytes())
    asking = c.post("/api/import", json={"allow_untrusted": True, "conflict": "ask", **body})
    assert asking.json()["conflicts"] and seen == []
    done = c.post("/api/import", json={"allow_untrusted": True, "conflict": "replace", **body})
    assert done.status_code == 200 and seen == [True]
