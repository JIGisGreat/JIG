"""Files (docs/editors/file-browser/README.md): the files module, the file operations and their
endpoints, and the folders kept safe while developing."""

import hashlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from helpers import make_ops
from test_files import (
    SETTINGS,
    file_tree,  # noqa: F401  (fixtures)
)

from jig import age, files
from jig.app import create_app
from jig.paths import Paths


def test_places_name_the_files_folder_home_and_jigs_own_folder_app(tmp_path, monkeypatch):
    # Under JIG_HOME (Docker, where it's also HOME) App is that folder, and the user's home
    # isn't listed twice.
    jig = Paths.under(tmp_path / "jig")
    assert jig.app == tmp_path / "jig"
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "jig")
    names = [(p["name"], p["path"]) for p in files.places(jig.files, jig.app)][:3]
    assert names[:2] == [("Home", str(jig.files)), ("App", str(jig.app))]
    assert names[2][0] in ("Computer", "C:")
    # Spread over the platform's folders, App is data, and the user's home is named for them.
    spread = Paths(
        tmp_path / "c" / "jig",
        tmp_path / "d" / "jig",
        tmp_path / "k",
        tmp_path / "f",
        tmp_path / "l",
    )
    assert spread.app == spread.data
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "robin")
    assert files.places(spread.files, spread.app)[2] == {
        "id": "home",
        "name": "robin",
        "path": str(tmp_path / "robin"),
        "icon": "lucide:user",
    }
    # A home folder called home would read as a second Home: it's named by its path.
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "Home")
    assert files.places(spread.files, spread.app)[2]["name"] == str(tmp_path / "Home")


def test_metadata_describes_files_and_folders(tree):
    md = files.describe(tree / "a.md")
    assert md["kind"] == "file" and md["extension"] == "md" and md["stem"] == "a"
    assert md["size"] == len("# A\nalpha\nbeta\n") and md["mime"] == "text/markdown"
    assert md["modified"][:2] == "20" and not md["hidden"]
    folder = files.describe(tree / "docs")
    assert folder["kind"] == "folder" and folder["items"] == 2 and folder["size"] is None
    assert files.extension(".bashrc") == "" and files.extension("x.tar.gz") == "gz"
    assert files.info(tree / "nope") == {
        "exists": False,
        "path": str(tree / "nope"),
        "name": "nope",
    }


def test_read_text_refuses_binary(tree):
    with pytest.raises(files.NotText, match="isn't text.*image/png"):
        files.read_text(tree / "c.png")


# One text in each way a file can be encoded that detection tells apart.
DETECTED = [
    (b"\xef\xbb\xbfcaf\xc3\xa9\r\n", "utf-8-bom", "café\r\n"),
    ("café\n".encode("utf-16-le"), None, None),  # no byte-order mark: NULs, so not text
    (b"\xff\xfe" + "café\n".encode("utf-16-le"), "utf-16le", "café\n"),
    (b"\xfe\xff" + "café\n".encode("utf-16-be"), "utf-16be", "café\n"),
    ("café “quoted”\n".encode(), "utf-8", "café “quoted”\n"),
    ("café “quoted” 5€\n".encode("cp1252"), "windows-1252", "café “quoted” 5€\n"),
    (b"caf\xe9 \x81\n", "iso-8859-1", "café \x81\n"),  # 0x81 isn't in Windows-1252
]


@pytest.mark.parametrize(("data", "encoding", "text"), DETECTED)
def test_encodings_are_detected_on_reading_and_kept_on_saving(tmp_path, data, encoding, text):
    path = tmp_path / "t.txt"
    path.write_bytes(data)
    if encoding is None:
        with pytest.raises(files.NotText, match="isn't text"):
            files.read_text(path)
        return
    assert files.read_text(path) == (text, encoding)
    files.write_text(path, text, encoding=encoding)
    assert path.read_bytes() == data


def test_a_text_is_read_in_the_encoding_asked_for(tmp_path):
    path = tmp_path / "t.txt"
    path.write_bytes("Привет\n".encode("cp1251"))
    assert files.read_text(path).encoding == "windows-1252"  # what its bytes look like
    assert files.read_text(path, "windows-1251") == ("Привет\n", "windows-1251")
    path.write_bytes("café\n".encode("utf-16-le"))  # UTF-16 without its mark, when asked
    assert files.read_text(path, "utf-16le").text == "café\n"
    path.write_bytes(b"caf\xe9")
    with pytest.raises(files.NotText, match="isn't UTF-8 text"):
        files.read_text(path, "utf-8")
    with pytest.raises(ValueError, match="Unknown encoding “latin-9”"):
        files.read_text(path, "latin-9")


def test_saving_a_character_the_encoding_lacks_says_which_and_writes_nothing(tmp_path):
    path = tmp_path / "t.txt"
    path.write_bytes(b"old")
    with pytest.raises(files.NotEncodable, match="“😀” on line 2 isn't in Western"):
        files.write_text(path, "café\nhi 😀", encoding="windows-1252")
    assert path.read_bytes() == b"old"


def test_move_refuses_to_overwrite_unless_asked_and_never_into_itself(tree):
    with pytest.raises(FileExistsError, match="Overwrite is off"):
        files.move(tree / "a.md", tree / "b.txt")
    files.move(tree / "a.md", tree / "b.txt", overwrite=True)
    assert (tree / "b.txt").read_text().startswith("# A")
    with pytest.raises(ValueError, match="inside itself"):
        files.move(tree / "docs", tree / "docs" / "deep" / "docs")


def test_delete_needs_contents_for_a_folder_with_things_in_it(tree):
    with pytest.raises(OSError, match="isn't empty"):
        files.delete(tree / "docs")
    files.delete(tree / "empty")
    files.delete(tree / "docs", contents=True)
    assert not (tree / "docs").exists() and not (tree / "empty").exists()


def test_writes_to_one_file_at_once_do_not_fail_and_keep_permissions(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    target = tmp_path / "f.txt"
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda i: files.write_text(target, f"v{i}"), range(40)))
    assert target.read_text().startswith("v") and len(list(tmp_path.iterdir())) == 1
    target.chmod(0o640)
    files.write_text(target, "again")
    assert target.stat().st_mode & 0o777 == 0o640


def test_join_takes_a_folder_and_a_name_or_a_whole_path(tmp_path):
    base = tmp_path / "files"
    assert files.join(base, "", "a.txt") == base / "a.txt"
    assert files.join(base, "notes", "a.txt") == base / "notes" / "a.txt"
    assert files.join(base, "notes", "/etc/hosts") == files.resolve(base, "/etc/hosts")
    assert files.join(base, str(tmp_path), "x/y.txt") == tmp_path / "x" / "y.txt"
    # A folder starting with the files folder's own name, as a model writes the files folder, is
    # told to leave it off, unless there's such a folder.
    with pytest.raises(ValueError, match="so leave it empty for the files folder itself"):
        files.join(base, "files", "a.txt")
    with pytest.raises(ValueError, match="so give 'notes'"):
        files.join(base, "files/notes", "a.txt")
    (base / "files").mkdir(parents=True)
    assert files.join(base, "files", "a.txt") == base / "files" / "a.txt"


def test_file_endpoints_browse_read_write_and_change_files(tree, tmp_path, monkeypatch):
    app = create_app(paths=Paths.under(tmp_path), settings=SETTINGS, environ={}, log_stderr=False)
    c = TestClient(app)
    listing = c.get("/api/files", params={"show": "files", "types": "md"}).json()
    assert listing["folder"]["path"] == str(tree) and [e["name"] for e in listing["entries"]] == [
        "a.md"
    ]
    assert c.get("/api/files", params={"path": "nope"}).status_code == 404
    # A page of them, with how many there are, as Load Folder's Limit and Total.
    page = c.get("/api/files", params={"offset": 1, "limit": 2}).json()
    assert [e["name"] for e in page["entries"]] == ["empty", "a.md"]
    assert page["total"] == 5 and page["offset"] == 1

    read = c.get("/api/files/text", params={"path": "a.md"}).json()
    assert read["text"].startswith("# A") and read["encoding"] == "utf-8"
    assert c.get("/api/files/text", params={"path": "c.png"}).status_code == 400
    r = c.put("/api/files/text", json={"path": "w.txt", "text": "Été", "encoding": "utf-16le"})
    assert (tree / "w.txt").read_bytes() == b"\xff\xfe" + "Été".encode("utf-16-le")
    read = c.get("/api/files/text", params={"path": "w.txt", "encoding": "utf-16be"})
    assert read.status_code == 200 and read.json()["encoding"] == "utf-16be"  # as asked
    r = c.put("/api/files/text", json={"path": "w.txt", "text": "😀", "encoding": "koi8-r"})
    assert r.status_code == 400 and "isn't in Cyrillic (KOI8-R)" in r.json()["detail"]
    assert {"id": "utf-8", "label": "UTF-8"} in c.get("/api/files/encodings").json()["encodings"]
    r = c.put("/api/files/text", json={"path": "new/n.md", "text": "hi"})
    assert r.json()["info"]["size"] == 2 and (tree / "new" / "n.md").read_text() == "hi"
    r = c.put("/api/files/text", json={"path": "new/n.md", "text": "x", "overwrite": False})
    assert r.status_code == 409

    r = c.put("/api/files/raw", params={"path": "up.bin"}, content=b"\0\1\2")
    assert r.status_code == 200 and (tree / "up.bin").read_bytes() == b"\0\1\2"
    assert c.put("/api/files/raw", params={"path": "up.bin"}, content=b"\3").status_code == 409
    r = c.put("/api/files/raw", params={"path": "up.bin", "number": True}, content=b"\3")
    assert r.json()["path"] == str(tree / "up.001.bin")  # numbered, the first kept
    # Expect: written back only over what the editor last saw, as an undo is (H97).
    seen = c.get("/api/files/hash", params={"path": "up.bin"}).json()["hash"]
    assert seen == hashlib.sha256(b"\0\1\2").hexdigest()
    # The bytes and their hash in one read, so they can't be two versions' (review of H97).
    r = c.get("/api/files/raw", params={"path": "up.bin", "sha256": True})
    assert r.content == b"\0\1\2" and r.headers["x-sha256"] == seen
    assert r.headers.get_list("content-security-policy")[0] == "sandbox"
    assert "x-sha256" not in c.get("/api/files/raw", params={"path": "up.bin"}).headers
    (tree / "up.bin").write_bytes(b"a node's")
    back = {"path": "up.bin", "overwrite": True, "expect": seen}
    r = c.put("/api/files/raw", params=back, content=b"\x09")
    assert r.status_code == 409 and r.json()["detail"]["code"] == "changed"
    assert (tree / "up.bin").read_bytes() == b"a node's"  # left as it is
    back["expect"] = hashlib.sha256(b"a node's").hexdigest()
    r = c.put("/api/files/raw", params=back, content=b"\x09")
    assert r.json()["sha256"] == hashlib.sha256(b"\x09").hexdigest()
    assert (tree / "up.bin").read_bytes() == b"\x09"
    gone = {"path": "gone.bin", "overwrite": True, "expect": seen}
    assert c.put("/api/files/raw", params=gone, content=b"x").status_code == 409
    r = c.get("/api/files/raw", params={"path": "c.png"})
    assert r.headers["content-type"] == "image/png" and r.content.startswith(b"\x89PNG")
    # In byte ranges, so a widget's Video or Audio seeks (B89); the same headers.
    (tree / "clip.mp4").write_bytes(bytes(range(256)) * 40)
    r = c.get("/api/files/raw", params={"path": "clip.mp4"}, headers={"range": "bytes=5000-5009"})
    assert r.status_code == 206 and r.content == (bytes(range(256)) * 40)[5000:5010]
    assert r.headers["content-range"] == "bytes 5000-5009/10240"
    assert r.headers["content-type"] == "video/mp4" and r.headers["accept-ranges"] == "bytes"
    assert r.headers.get_list("content-security-policy")[0] == "sandbox"
    assert c.get("/api/files/raw", params={"path": "clip.mp4"}).content[:3] == b"\0\1\2"
    assert c.get("/api/files/raw", params={"path": "gone.mp4"}).status_code == 404
    assert c.get("/api/files/raw", params={"path": "docs"}).status_code == 400

    assert c.post("/api/files/copy", json={"path": "b.txt", "name": "b2.txt"}).status_code == 200
    r = c.post("/api/files/move", json={"path": "b2.txt", "folder": "docs"})
    assert r.json()["path"] == str(tree / "docs" / "b2.txt")
    assert c.post("/api/files/folder", json={"path": "made"}).status_code == 200
    info = c.get("/api/files/info", params={"path": "docs", "count": True}).json()
    assert info["inside"] == 4
    assert c.delete("/api/files", params={"path": "docs"}).status_code == 400
    assert c.delete("/api/files", params={"path": "docs", "contents": True}).status_code == 200
    assert not (tree / "docs").exists()

    # Archives and encryption: the File Browser's right-click items.
    monkeypatch.setattr(age, "WORK_FACTOR", 10)
    r = c.post("/api/files/compress", json={"path": "made", "format": "tar.gz"})
    assert r.json()["path"] == str(tree / "made.tar.gz")
    r = c.post("/api/files/encrypt", json={"path": "made", "passphrase": "pw"})
    assert r.json()["path"] == str(tree / "made.tar.age")
    r = c.post(
        "/api/files/decrypt", json={"path": "made.tar.age", "passphrase": "x", "folder": "o"}
    )
    # The refusals the browser answers itself have codes, not only English.
    assert r.status_code == 400 and r.json()["detail"]["code"] == "wrong_passphrase"
    r = c.post("/api/files/decrypt", json={"path": "made.tar.age", "passphrase": "pw"})
    detail = r.json()["detail"]
    assert r.status_code == 409 and detail["code"] == "taken"
    assert detail["path"] == str(tree / "made") and "Overwrite is off" in detail["message"]
    r = c.post("/api/files/extract", json={"path": "made.tar.gz", "overwrite": True})
    assert r.json() == {"path": str(tree / "made"), "contents": [str(tree / "made")]}

    formats = c.get("/api/files/archives").json()
    assert formats["formats"][0] == {"id": "zip", "label": "Zip (.zip)"}
    assert ".tar.bz2" in formats["extensions"]

    places = c.get("/api/files/places").json()
    assert places["places"][0] == {
        "id": "files",
        "name": "Home",
        "path": str(tree),
        "icon": "lucide:house",
    }
    ops = app.state.ops
    assert any(
        e["message"].endswith("to the trash") and e["by"]["kind"] == "user" for e in ops.log.entries
    )


def test_a_write_that_makes_folders_announces_the_folder_it_lands_in(tmp_path):
    ops = make_ops(tmp_path, SETTINGS)
    seen = []
    ops.listeners.add(seen.append)
    base = tmp_path / "files"
    base.mkdir()
    ops.write_file("a/b/c.txt", "x")
    assert str(base) in seen[-1]["paths"]  # a browser showing files/ sees the new "a"
    ops.make_folder("d/e")
    assert str(base) in seen[-1]["paths"]
    ops.write_file("a/b/c.txt", "y")
    assert str(base) not in seen[-1]["paths"]


def test_the_files_folder_is_made_at_the_first_start(tmp_path):
    c = TestClient(
        create_app(paths=Paths.under(tmp_path), settings=SETTINGS, environ={}, log_stderr=False)
    )
    assert (tmp_path / "files").is_dir()
    assert c.get("/api/files").json()["entries"] == []


def test_while_developing_home_and_the_folders_above_it_are_never_deleted_moved_or_replaced(
    tmp_path, monkeypatch
):
    from pathlib import Path

    from jig.operations import Invalid

    # A home of the test's own, so a guard that failed would reach only scratch files.
    home = tmp_path / "home"
    (home / "notes").mkdir(parents=True)
    (home / "notes" / "a.txt").write_text("keep")
    monkeypatch.setenv("HOME", str(home))
    for p in (home, home / "notes" / "..", tmp_path, Path("/")):
        assert files.protected(p), p
    assert not files.protected(home / "notes")

    other = tmp_path / "other"
    other.mkdir()
    for refused in (
        lambda: files.delete(home, contents=True),
        lambda: files.delete(tmp_path, contents=True),
        lambda: files.move(home, tmp_path / "elsewhere"),
        lambda: files.move(other, home, overwrite=True),
        lambda: files.copy(other, home, overwrite=True),
    ):
        with pytest.raises(PermissionError, match="home folder"):
            refused()
    # `~` as a path, as a node or the File Browser gives it: refused, with why.
    ops = make_ops(tmp_path / "jig", SETTINGS)
    with pytest.raises(Invalid, match="home folder"):
        ops.delete_file("~", contents=True)
    assert (home / "notes" / "a.txt").read_text() == "keep"

    # A link to it is only a link, and what's inside it is the user's to delete.
    (tmp_path / "to-home").symlink_to(home)
    files.delete(tmp_path / "to-home")
    assert not (tmp_path / "to-home").exists() and home.is_dir()
    files.delete(home / "notes", contents=True)
    assert not (home / "notes").exists()

    # On a disk that ignores case, as macOS's and Windows' do, home by another spelling.
    from jig.files import changing

    with monkeypatch.context() as m:
        m.setattr(changing, "_same", lambda a, b: str(a).lower() == str(b).lower())
        for p in (home, tmp_path):
            assert files.protected(Path(str(p).upper())), p
        assert not files.protected(Path(str(home / "notes").upper()))

    # A user's own JIG (no JIG_PROTECT_HOME) deletes what they ask, as Blender does.
    monkeypatch.delenv("JIG_PROTECT_HOME")
    assert not files.protected(home) and not files.protected(Path("/"))
    files.delete(home)
    assert not home.exists()
