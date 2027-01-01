"""Several files deleted at once (docs/editors/file-browser/trash.md#into-the-trash): one log line
and announcement, through the operation, the endpoint and Delete File or Folder's More."""

from fastapi.testclient import TestClient
from helpers import link, make_ops, node, sock
from test_files import SETTINGS, run_root

from jig.app import create_app
from jig.paths import Paths


def test_several_deleted_at_once_are_announced_and_logged_once(tmp_path):
    ops = make_ops(tmp_path, SETTINGS)
    seen = []
    ops.listeners.add(seen.append)
    base = tmp_path / "files"
    (base / "d" / "sub").mkdir(parents=True)
    for i in range(20):
        (base / "d" / f"f{i}.txt").write_text(str(i))
    (base / "d" / "sub" / "a.bin").write_bytes(b"x" * 7)
    p = ops.create_project({"name": "W", "paths": [str(base / "d" / "f1.txt")]})
    logged = len(ops.log.entries)

    paths = [f"d/f{i}.txt" for i in range(20)] + [
        "d/sub",
        "d/sub/a.bin",
        "d/gone",
        str(tmp_path / "data"),
    ]
    done = ops.delete_files(paths, contents=True)
    # What's inside another goes with it, and what can't go is said, the rest going.
    assert len(done["deleted"]) == 21 == len(done["items"])
    assert [x["path"] for x in done["failed"]] == [str(base / "d" / "gone")]
    assert [x["path"] for x in done["for_good"]] == [str(tmp_path / "data")]
    assert [e["message"] for e in list(ops.log.entries)[logged:]] == ["Moved 21 items to the trash"]
    assert [e["what"] for e in seen if e["what"] in ("files", "trash")] == ["files", "trash"]
    assert ops.get_project(p["id"])["paths"] == []
    # A folder's size is what's in it.
    [folder] = [i for i in ops.list_trash() if i["kind"] == "folder"]
    assert folder["size"] == 7

    (base / "d" / "x").write_text("x")
    done = ops.delete_files(["d/x"], permanently=True)
    assert done["deleted"] == [str(base / "d" / "x")] and done["items"] == []
    assert ops.log.entries[-1]["message"] == f"Deleted {base / 'd' / 'x'}"


def test_the_delete_node_and_endpoint_take_several(tmp_path):
    app = create_app(paths=Paths.under(tmp_path), settings=SETTINGS, environ={}, log_stderr=False)
    c = TestClient(app)
    for n in "abc":
        c.put("/api/files/text", json={"path": f"{n}.txt", "text": n})
    r = c.post("/api/files/delete", json={"paths": ["a.txt", "nothing"]})
    assert r.status_code == 200 and len(r.json()["items"]) == 1
    assert "nothing" in r.json()["failed"][0]["path"] and r.json()["failed"][0]["error"]
    ops = make_ops(tmp_path, SETTINGS)
    delete = node("d", "file.delete", values={"path": "b.txt", "more": ["c.txt"]})
    out, _ = run_root(
        [delete], [link("d", "path", "out", "r")], [sock("r", "string")], tmp_path, ops=ops
    )
    assert out["r"].endswith("b.txt") and not (tmp_path / "files" / "c.txt").exists()
