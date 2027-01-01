"""JIG's trash (docs/editors/file-browser/trash.md): deleting moves into it, and it's listed,
restored, deleted from for good, emptied and swept."""

import asyncio
import errno
import json
import os
import time
import zipfile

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


def test_a_forged_record_reaches_nothing_outside_its_own_folder(tmp_path):
    """The files folder's trash is in the files folder, where runs write: nothing there that a
    trash operation didn't put moves JIG's own files, and runs can't write it."""
    ops = make_ops(tmp_path, SETTINGS)
    run = {"kind": "run", "id": "r"}
    base = ops.paths.files
    secret = ops.paths.config / "secret.txt"
    secret.parent.mkdir(parents=True, exist_ok=True)
    secret.write_text("s")

    # A run can't write, make, move or delete in either trash by the file operations.
    base.mkdir(parents=True, exist_ok=True)
    (base / "a.txt").write_text("a")
    for refused in (
        lambda: ops.make_folder(".jig-trash/abc", run),
        lambda: ops.write_file(".jig-trash/abc.json", "{}", cause=run),
        lambda: ops.move_file("a.txt", ".jig-trash", cause=run),
        lambda: ops.copy_file("a.txt", ".jig-trash", cause=run),
        lambda: ops.delete_file(".jig-trash", True, run, permanently=True),
        lambda: ops.write_file(str(ops.paths.trash / "abc.json"), "{}", cause=run),
    ):
        with pytest.raises(Invalid, match="only the user does"):
            refused()
    with zipfile.ZipFile(base / "forged.zip", "w") as z:
        z.writestr(".jig-trash/abc.json", "{}")
    with pytest.raises(Invalid, match="only the user does"):
        ops.extract("forged.zip", ".", cause=run)
    assert not ops.paths.files_trash.exists()

    # Written by other means (a program a run starts), it's no item at all.
    def forge(id, **fields):
        (ops.paths.files_trash / id).mkdir(parents=True, exist_ok=True)
        record = {"id": id, "from": str(base / "loot.txt"), "deleted": "2026-01-01", **fields}
        (ops.paths.files_trash / f"{id}.json").write_text(json.dumps(record))

    forge("abc", name=os.path.relpath(secret, ops.paths.files_trash / "abc"))
    forge("abs", name=str(secret))
    forge("dots", name="..")
    (ops.paths.files_trash / "linked").symlink_to(ops.paths.config)
    (ops.paths.files_trash / "linked.json").write_text(
        json.dumps({"id": "linked", "name": "secret.txt", "from": str(base / "loot.txt")})
    )
    assert ops.list_trash() == []
    for id in ("abc", "abs", "dots", "linked"):
        with pytest.raises(NotFound):
            ops.restore_from_trash(id, run)
    assert secret.read_text() == "s" and not (base / "loot.txt").exists()

    # A stray named for the folder above is only a file to remove.
    (ops.paths.files_trash / "...json").write_text("{}")
    for entry in os.scandir(ops.paths.files_trash):
        os.utime(entry.path, (0, 0), follow_symlinks=False)
    ops.empty_trash()
    assert (base / "a.txt").exists() and secret.read_text() == "s"
    assert os.listdir(ops.paths.files_trash) == []


def test_empty_trash_leaves_a_move_under_way(tmp_path):
    ops = make_ops(tmp_path, SETTINGS)
    bin = ops.paths.trash
    (bin / "moving").mkdir(parents=True)
    (bin / "moving.json").write_text('{"id": "moving", "name": "a", "from": "/a"}')
    assert ops.empty_trash() == 0
    assert (bin / "moving").is_dir() and (bin / "moving.json").is_file()


def test_restoring_several_says_which_failed_and_announces_the_rest(tmp_path):
    ops = make_ops(tmp_path, SETTINGS)
    base = tmp_path / "files"
    (base / "sub").mkdir(parents=True)
    (base / "a.txt").write_text("a")
    (base / "sub" / "b.txt").write_text("b")
    a, b = ops.trash_file("a.txt"), ops.trash_file("sub/b.txt")
    (base / "sub").rmdir()
    (base / "sub").write_text("a file where b's folder was")
    seen = []
    ops.listeners.add(seen.append)
    with pytest.raises(Invalid, match=r"Restored 1 of 2. Couldn't restore b.txt"):
        ops.restore_from_trash([a["id"], b["id"]])
    assert (base / "a.txt").read_text() == "a"
    assert {"trash", "files"} <= {e["what"] for e in seen}
    assert [i["name"] for i in ops.list_trash()] == ["b.txt"]


def test_the_latest_deleted_is_first_whatever_its_time_zone(tmp_path):
    ops = make_ops(tmp_path, SETTINGS)
    base = tmp_path / "files"
    base.mkdir(exist_ok=True)
    # As an autumn night's clocks go back: the later moment reads earlier as text.
    for name, when in (
        ("first", "2026-11-01T01:30:00-04:00"),
        ("then", "2026-11-01T01:10:00-05:00"),
    ):
        (base / name).write_text(name)
        record = ops.paths.trash / f"{ops.trash_file(name)['id']}.json"
        record.write_text(json.dumps({**json.loads(record.read_text()), "deleted": when}))
        trash._forget(ops.paths.trash)
    assert [i["name"] for i in ops.list_trash()] == ["then", "first"]


def test_a_runs_delete_that_can_only_be_for_good_names_the_nodes_input(tmp_path, monkeypatch):
    ops = make_ops(tmp_path, SETTINGS)
    base = tmp_path / "files"
    base.mkdir(exist_ok=True)
    (base / "big.txt").write_text("x" * 100)

    def rename(src, dst):
        raise OSError(errno.EXDEV, "Invalid cross-device link")

    monkeypatch.setattr(trash.os, "rename", rename)
    monkeypatch.setattr(trash, "COPY_LIMIT", 50)
    with pytest.raises(Unconfirmed, match="Permanently input"):
        ops.trash_file("big.txt", cause={"kind": "run"})
    with pytest.raises(Unconfirmed) as e:
        ops.trash_file("big.txt")
    assert "Permanently" not in str(e.value)
