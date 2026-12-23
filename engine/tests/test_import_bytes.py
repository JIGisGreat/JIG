"""The bytes imported are the bytes checked (docs/library/sharing/signing.md#fingerprints): a file
is read once, into a copy of JIG's own that's hashed, inspected, imported and kept with its record;
an import given Inspect's fingerprint refuses a file that changed since. Reset brings things back
under the import's Keep ticks, and dropped files don't pile up."""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import time

import pytest
from helpers import changed, signed_file, state, uploaded
from test_import_export import client, doc
from test_import_list import listed, ok
from test_import_list import package as json_package
from test_package_sizes import package as zipped

from jig.operations.base import Invalid


def workflow(name: str) -> bytes:
    return json.dumps(doc("calm", name)).encode()


def uploads(c) -> list[str]:
    folder = state(c).ops.paths.cache / "uploads"
    return sorted(p.name for p in folder.iterdir()) if folder.is_dir() else []


def test_a_file_is_read_once_and_what_was_read_is_imported_and_kept(tmp_path):
    c = client(tmp_path / "here")
    path = zipped(tmp_path / "Calm.jig", {"workflows/calm.json": workflow("Calm")})
    before = path.read_bytes()
    ops = state(c).ops
    with ops.open_package(path) as pkg:
        # Changed on disk once it's open: what was read is what's imported.
        zipped(path, {"workflows/calm.json": workflow("Swapped")})
        assert pkg.fingerprint == hashlib.sha256(before).hexdigest()
        asyncio.run(ops.import_package(pkg, "keep_both", allow_untrusted=True))
    assert ops.library.load("calm").name == "Calm"
    [imp] = listed(c)
    assert imp["name"] == "Calm.jig" and imp["fingerprint"] == pkg.fingerprint
    kept = ops.paths.imports / imp["id"] / "original.jig"
    assert kept.read_bytes() == before
    assert uploads(c) == []  # the copy goes when it's closed


def test_an_import_given_inspects_fingerprint_refuses_another_file(tmp_path):
    c = client(tmp_path / "here")
    path = tmp_path / "calm.json"
    path.write_text(json.dumps(json_package(workflows={"calm": doc("calm", "Calm")})))
    seen = ok(c.post("/api/import/inspect", json={"path": str(path)}))
    # Swapped between Inspect and Import.
    path.write_text(json.dumps(json_package(workflows={"calm": doc("calm", "Swapped")})))
    body = {"path": str(path), "conflict": "keep_both", "fingerprint": seen["fingerprint"]}
    got = c.post("/api/import", json={"allow_untrusted": True, **body})
    assert got.status_code == 400 and "fingerprint" in got.text
    assert c.get("/api/workflows/calm").status_code == 404 and listed(c) == []
    assert uploads(c) == []
    # The file's own, as people paste one, is taken.
    now = hashlib.sha256(path.read_bytes()).hexdigest()
    ok(
        c.post(
            "/api/import",
            json={"allow_untrusted": True, **body} | {"fingerprint": f"SHA256: {now.upper()}"},
        )
    )
    assert ok(c.get("/api/workflows/calm"))["name"] == "Swapped"
    # Contents sent as JSON have no fingerprint: one given is refused.
    data = {"data": json_package(workflows={"w": doc("w", "W")}), "fingerprint": now}
    assert c.post("/api/import", json={"allow_untrusted": True, **data}).status_code == 400


def test_the_import_file_node_takes_a_fingerprint(tmp_path):
    c = client(tmp_path / "here")
    path = tmp_path / "calm.jig"
    signed_file(c, json_package(workflows={"calm": doc("calm", "Calm")}), path)
    ops = state(c).ops
    wrong = "0" * 64
    with pytest.raises(Invalid, match="fingerprint"):
        asyncio.run(ops.import_file(path, "keep_both", fingerprint=wrong))
    right = hashlib.sha256(path.read_bytes()).hexdigest()
    asyncio.run(ops.import_file(path, "keep_both", fingerprint=right))
    assert ops.library.load("calm") is not None


def test_reset_brings_things_back_under_the_imports_keep_ticks(tmp_path):
    c = client(tmp_path)
    # Here: Calm, and an automation that's on and runs it.
    nightly = {"id": "nightly", "name": "Nightly", "enabled": True}
    nightly |= {"run": {"workflow": "lib:calm:root"}, "triggers": [{"id": "t", "kind": "startup"}]}
    mine = json_package(workflows={"calm": doc("calm", "Calm")}, automations={"nightly": nightly})
    ok(
        c.post(
            "/api/import", json={"allow_untrusted": True, "data": mine, "keep_automations": True}
        )
    )
    changed(c, "calm")
    # A Calm of their own replaces it, ticks off: what runs it here is turned off.
    theirs = json_package(workflows={"calm": doc("calm", "Theirs")})
    done = ok(
        c.post("/api/import", json={"allow_untrusted": True, "data": theirs, "conflict": "replace"})
    )
    assert [h["id"] for h in done["here"]] == ["nightly"]
    assert not ok(c.get("/api/automations/nightly"))["enabled"]
    # Turned back on and Calm changed: Reset turns it off again, as the import did.
    ok(c.patch("/api/automations/nightly", json={"enabled": True}))
    changed(c, "calm")
    imp = next(i for i in listed(c) if not i["keep_automations"])
    ok(c.post(f"/api/imports/{imp['id']}/reset", json={}))
    assert not ok(c.get("/api/automations/nightly"))["enabled"]


def test_dropped_files_are_swept_and_emptied_by_delete_everything(tmp_path):
    c = client(tmp_path)
    old = uploaded(c, workflow("Old"))["upload"]
    new = uploaded(c, workflow("New"))["upload"]
    folder = state(c).ops.paths.cache / "uploads"
    day_ago = time.time() - 25 * 3600
    os.utime(folder / old, (day_ago, day_ago))
    state(c).ops.sweep_uploads()
    assert uploads(c) == [new]
    ok(c.post("/api/delete-everything", json={"confirm": "delete everything"}))
    assert uploads(c) == []


def test_a_dropped_prompt_file_is_named_by_its_file(tmp_path):
    c = client(tmp_path)
    source = uploaded(c, b"Say hello.\n", name="Greet.md") | {"name": "Greet.md"}
    seen = ok(c.post("/api/import/inspect", json=source))
    assert "Greet" in json.dumps(seen) and source["upload"] not in json.dumps(seen)
    ok(c.post("/api/import", json={"allow_untrusted": True, **source} | {"conflict": "keep_both"}))
    assert [p.name for p in state(c).ops.prompts.list()] == ["Greet"]
    assert listed(c)[0]["name"] == "Greet.md"
