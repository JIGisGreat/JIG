"""JIG's trash (docs/editors/file-browser/trash.md): deleting moves into it, and it's listed,
restored, deleted from for good, emptied and swept."""

import asyncio
import errno
import json
import os
import time

import pytest
from fastapi.testclient import TestClient
from helpers import link, make_ops, node, sock
from test_files import SETTINGS, run_root

from jig.app import create_app
from jig.files import trash
from jig.operations import Invalid, NotFound
from jig.operations.errors import Unconfirmed
from jig.paths import Paths


def test_a_deleted_folder_goes_to_the_trash_and_comes_back_with_its_project_pointers(tmp_path):
    ops = make_ops(tmp_path, SETTINGS)
    seen = []
    ops.listeners.add(seen.append)
    base = tmp_path / "files"
    base.mkdir(exist_ok=True)
    folder = base / "work" / "big"
    folder.mkdir(parents=True)
    for i in range(3000):
        (folder / f"f{i}.txt").write_text(str(i))
    p = ops.create_project({"name": "Work", "paths": [str(folder / "f1.txt"), str(base / "x")]})

    started = time.perf_counter()
    item = ops.trash_file("work/big", contents=True)
    took = time.perf_counter() - started
    assert took < 1.0, took  # a rename, whatever's inside
    assert not folder.exists()
    assert item["from"] == str(folder) and item["kind"] == "folder" and item["name"] == "big"
    assert (tmp_path / "data" / "trash" / item["id"] / "big" / "f2999.txt").read_text() == "2999"
    # Its pointers go, as a deletion's do, and the File Browser hears of the folder and the trash.
    assert ops.get_project(p["id"])["paths"] == [str(base / "x")]
    assert any(e["what"] == "files" and str(base / "work") in e["paths"] for e in seen)
    assert any(e["what"] == "trash" for e in seen)

    [listed] = ops.list_trash()
    assert listed["id"] == item["id"] and listed["folder"] == str(base / "work")
    assert "pointers" not in listed and listed["deleted"]

    # Restored where it was, the folders it was in made again, its pointers back.
    (base / "work").rmdir()
    [back] = ops.restore_from_trash(item["id"])
    assert back == folder and len(os.listdir(folder)) == 3000
    assert str(folder / "f1.txt") in ops.get_project(p["id"])["paths"]
    assert ops.list_trash() == []
    assert os.listdir(tmp_path / "data" / "trash") == []
    with pytest.raises(NotFound):
        ops.restore_from_trash(item["id"])


def test_restoring_where_something_is_now_keeps_both(tmp_path):
    ops = make_ops(tmp_path, SETTINGS)
    base = tmp_path / "files"
    base.mkdir(exist_ok=True)
    (base / "notes.txt").write_text("old")
    item = ops.trash_file("notes.txt")
    (base / "notes.txt").write_text("new")
    [back] = ops.restore_from_trash([item["id"]])
    assert back == base / "notes.001.txt" and back.read_text() == "old"
    assert (base / "notes.txt").read_text() == "new"


def test_delete_for_good_empty_and_the_sweep(tmp_path):
    ops = make_ops(tmp_path, SETTINGS)
    base = tmp_path / "files"
    base.mkdir(exist_ok=True)
    for n in "abc":
        (base / f"{n}.txt").write_text(n)
    a, b, c = (ops.trash_file(f"{n}.txt") for n in "abc")
    assert ops.delete_from_trash([a["id"]]) == 1
    assert {i["name"] for i in ops.list_trash()} == {"b.txt", "c.txt"}

    # Past 30 days it's swept; a record left without its item, past a day, too.
    record = tmp_path / "data" / "trash" / f"{b['id']}.json"
    old = json.loads(record.read_text())
    old["deleted"] = "2000-01-01T00:00:00+00:00"
    record.write_text(json.dumps(old))
    stray = tmp_path / "data" / "trash" / "stray.json"
    stray.write_text("{}")
    os.utime(stray, (0, 0))
    assert asyncio.run(ops.sweep_trash()) == 1
    assert [i["name"] for i in ops.list_trash()] == ["c.txt"] and not stray.exists()

    assert ops.empty_trash() == 1
    assert ops.list_trash() == [] and not (base / "c.txt").exists()
    # Permanently skips the trash.
    (base / "d.txt").write_text("d")
    ops.delete_file("d.txt", permanently=True)
    assert not (base / "d.txt").exists() and ops.list_trash() == []
    assert c  # (deleted by Empty Trash)


def test_what_can_only_be_deleted_for_good_is_refused_to_ask(tmp_path):
    ops = make_ops(tmp_path, SETTINGS)
    base = tmp_path / "files"
    base.mkdir(exist_ok=True)
    (base / "a.txt").write_text("a")
    item = ops.trash_file("a.txt")
    # In the trash already: browsing into it and deleting there.
    with pytest.raises(Unconfirmed, match="trash already"):
        ops.trash_file(item["path"])
    # Holding a trash: the files folder holds its own.
    with pytest.raises(Unconfirmed, match="holds JIG's trash"):
        ops.trash_file(str(tmp_path / "data"), contents=True)
    with pytest.raises(Invalid, match="isn't empty"):
        (base / "full").mkdir()
        (base / "full" / "x").write_text("x")
        ops.trash_file("full")
    with pytest.raises(NotFound, match="Nothing at"):
        ops.trash_file("missing.txt")


def test_on_another_disk_it_goes_to_the_files_folders_trash_or_is_copied(tmp_path, monkeypatch):
    ops = make_ops(tmp_path, SETTINGS)
    paths = Paths.under(tmp_path)
    base = tmp_path / "files"
    base.mkdir(exist_ok=True)
    real = os.rename
    across = {paths.trash}

    def rename(src, dst):
        if any(str(dst).startswith(str(b)) for b in across):
            raise OSError(errno.EXDEV, "Invalid cross-device link")
        return real(src, dst)

    monkeypatch.setattr(trash.os, "rename", rename)
    (base / "a.txt").write_text("a")
    item = ops.trash_file("a.txt")
    assert item["path"].startswith(str(paths.files_trash))
    # A hidden folder of its own in the files folder, listed with the rest and restored.
    assert [i["name"] for i in ops.list_trash()] == ["a.txt"]
    ops.restore_from_trash(item["id"])
    assert (base / "a.txt").read_text() == "a"

    # On a disk of its own, copied into the data folder's, then removed.
    across.add(paths.files_trash)
    (base / "d").mkdir()
    (base / "d" / "x.txt").write_text("x" * 100)
    item = ops.trash_file("d", contents=True)
    assert item["path"].startswith(str(paths.trash)) and not (base / "d").exists()
    assert (paths.trash / item["id"] / "d" / "x.txt").read_text() == "x" * 100
    # Too big to copy: asked first, and nothing moved.
    monkeypatch.setattr(trash, "COPY_LIMIT", 50)
    (base / "e").mkdir()
    (base / "e" / "y.txt").write_text("y" * 100)
    with pytest.raises(Unconfirmed, match="too big"):
        ops.trash_file("e", contents=True)
    assert (base / "e" / "y.txt").exists()
    assert len(ops.list_trash()) == 1


def test_the_nodes_delete_into_the_trash_list_restore_and_empty_it(tmp_path):
    ops = make_ops(tmp_path, SETTINGS)
    base = tmp_path / "files"
    base.mkdir(exist_ok=True)
    (base / "a.txt").write_text("a")
    out, _ = run_root(
        [node("d", "file.delete", values={"path": "a.txt"})],
        [link("d", "item", "out", "i")],
        [sock("i", "string")],
        tmp_path,
        ops=ops,
    )
    assert not (base / "a.txt").exists()
    out, _ = run_root(
        [node("l", "file.list_trash")],
        [link("l", "count", "out", "n"), link("l", "items", "out", "items")],
        [sock("n", "int"), sock("items", "json")],
        tmp_path,
        ops=ops,
    )
    assert out["n"] == 1 and out["items"][0]["name"] == "a.txt"
    item = out["items"][0]["id"]
    out, _ = run_root(
        [node("r", "file.restore", values={"item": item})],
        [link("r", "path", "out", "p")],
        [sock("p", "string")],
        tmp_path,
        ops=ops,
    )
    assert out["p"] == str(base / "a.txt") and (base / "a.txt").exists()
    # Permanently, and from the trash for good, and Empty Trash.
    (base / "b.txt").write_text("b")
    out, _ = run_root(
        [
            node("d", "file.delete", values={"path": "a.txt", "permanently": True}),
            node("e", "file.delete", values={"path": "b.txt"}),
            node("g", "file.delete_from_trash"),
        ],
        [
            link("e", "item", "g", "item"),
            link("d", "item", "out", "i"),
            link("g", "item", "out", "g"),
        ],
        [sock("i", "string"), sock("g", "string")],
        tmp_path,
        ops=ops,
    )
    assert out["i"] == "" and ops.list_trash() == [] and not (base / "a.txt").exists()
    (base / "c.txt").write_text("c")
    ops.trash_file("c.txt")
    out, _ = run_root(
        [node("e", "file.empty_trash")],
        [link("e", "count", "out", "n")],
        [sock("n", "int")],
        tmp_path,
        ops=ops,
    )
    assert out["n"] == 1 and ops.list_trash() == []


def test_the_trash_endpoints(tmp_path):
    app = create_app(paths=Paths.under(tmp_path), settings=SETTINGS, environ={}, log_stderr=False)
    c = TestClient(app)
    c.put("/api/files/text", json={"path": "a.txt", "text": "a"})
    r = c.delete("/api/files", params={"path": "a.txt"})
    assert r.status_code == 200
    item = r.json()["trash"]
    listed = c.get("/api/files/trash").json()
    assert listed["kept_days"] == 30 and [i["id"] for i in listed["items"]] == [item["id"]]
    # Deleting there again asks first, with a code the editor answers.
    r = c.delete("/api/files", params={"path": item["path"]})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "confirm"
    r = c.post("/api/files/trash/restore", json={"ids": [item["id"]]})
    assert r.json()["paths"] == [str(tmp_path / "files" / "a.txt")]
    c.delete("/api/files", params={"path": "a.txt"})
    assert c.delete("/api/files/trash").json()["deleted"] == 1
    c.put("/api/files/text", json={"path": "b.txt", "text": "b"})
    item = c.delete("/api/files", params={"path": "b.txt"}).json()["trash"]
    assert c.post("/api/files/trash/delete", json={"ids": [item["id"]]}).json()["deleted"] == 1
    r = c.delete("/api/files", params={"path": "missing", "permanently": True})
    assert r.status_code == 404
