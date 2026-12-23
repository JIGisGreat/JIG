"""Archives and encryption: Compress, Extract, Encrypt and Decrypt
(docs/editors/file-browser/README.md# archives-and-encryption), and the age format beneath them."""

import base64
import io
import os
import tarfile
import zipfile

import pytest
from helpers import link as wire
from helpers import make_ops, node, sock
from test_files import SETTINGS, run_root

from jig import age, archives, default_registry
from jig.executor import NodeError
from jig.operations import Invalid

# age's own test of a file encrypted with the passphrase "password" (C2SP CCTV, age/testdata/
# scrypt): what another age wrote, so JIG reads theirs.
CCTV_SCRYPT = base64.b64decode(
    "YWdlLWVuY3J5cHRpb24ub3JnL3YxCi0+IHNjcnlwdCByRjAvTndibFVISFRwZ1FnUnBlNUNRIDEwCmdVakV5bUZLTVZY"
    "UUVLZE1NSEwyNG9ZZXhqRTNUSUMwTzB6R1NxSjJhVVkKLS0tIElPWGlRWVN0a29UMW12WlcydEZPcVpkaFJWdmo1OGVn"
    "QUJ4L3NXZlpRYmMKGzXG5ofdANo6w3msn3QsIf0YWhuePe1znRSsappQEk24Ztg="
)


@pytest.fixture(autouse=True)
def quick_scrypt(monkeypatch):
    """A cheap work factor, so each passphrase takes milliseconds rather than a second."""
    monkeypatch.setattr(age, "WORK_FACTOR", 10)


def sealed(data: bytes, passphrase: str = "pw") -> bytes:
    out = io.BytesIO()
    age.encrypt(io.BytesIO(data), out, passphrase)
    return out.getvalue()


def opened(data: bytes, passphrase: str = "pw") -> bytes:
    out = io.BytesIO()
    age.decrypt(io.BytesIO(data), out, passphrase)
    return out.getvalue()


@pytest.mark.parametrize("size", [0, 1, age.CHUNK - 1, age.CHUNK, age.CHUNK + 1, 3 * age.CHUNK])
def test_age_round_trips_every_size_around_a_chunk(size):
    data = os.urandom(size)
    assert opened(sealed(data)) == data


def test_age_reads_a_file_another_age_wrote_and_its_armoured_text():
    assert opened(CCTV_SCRYPT, "password") == b"age"
    text = base64.b64encode(CCTV_SCRYPT)
    lines = [text[i : i + 64] for i in range(0, len(text), 64)]
    armoured = b"\n".join([age.ARMOUR_BEGIN, *lines, age.ARMOUR_END]) + b"\n"
    assert opened(armoured, "password") == b"age"


def test_age_refuses_a_wrong_passphrase_a_changed_file_and_one_cut_short():
    data = os.urandom(2 * age.CHUNK)
    file = sealed(data)
    with pytest.raises(age.AgeError, match="passphrase is wrong"):
        opened(file, "nope")
    changed = bytearray(file)
    changed[-100] ^= 1
    with pytest.raises(age.AgeError, match="changed"):
        opened(bytes(changed))
    # Cut at a chunk's end, the chunk before isn't the last one, so the cut is found.
    header = len(file) - 2 * (age.CHUNK + age.TAG)
    with pytest.raises(age.AgeError, match="changed|cut short"):
        opened(file[: header + age.CHUNK + age.TAG])
    with pytest.raises(age.AgeError, match="changed"):
        opened(file + b"more")
    # A work factor raised in the header no longer matches its MAC, or takes too long.
    with pytest.raises(age.AgeError, match="too long"):
        opened(file.replace(b" 10\n", b" 23\n", 1))
    with pytest.raises(age.AgeError, match="isn't encrypted with age"):
        opened(b"plain text\n")
    with pytest.raises(ValueError, match="Passphrase is empty"):
        sealed(b"x", "")


@pytest.fixture
def folder(tmp_path):
    """files/photos/: a.txt, sub/b.txt, and a link to a.txt."""
    root = tmp_path / "files" / "photos"
    (root / "sub").mkdir(parents=True)
    (root / "a.txt").write_text("alpha")
    (root / "sub" / "b.txt").write_text("bee")
    (root / "link").symlink_to("a.txt")
    return root


@pytest.mark.parametrize("format", [f for f, _ in archives.FORMATS])
def test_a_folder_compresses_with_itself_at_the_top_and_extracts_back_beside_it(
    folder, tmp_path, format
):
    ops = make_ops(tmp_path, SETTINGS)
    archive = ops.compress("photos", format)
    assert archive == folder.parent / f"photos.{format}"
    os.rename(folder, folder.parent / "was")
    where, contents = ops.extract(archive.name)
    assert where == folder and contents == [folder]
    assert (folder / "sub" / "b.txt").read_text() == "bee"
    assert (folder / "link").is_symlink() and (folder / "link").read_text() == "alpha"
    # Again, the folder is there: an error, before anything is written, unless Overwrite.
    (folder / "a.txt").write_text("changed")
    with pytest.raises(Exception, match="exists and Overwrite is off"):
        ops.extract(archive.name)
    assert (folder / "a.txt").read_text() == "changed"
    (folder / "mine.txt").write_text("kept")
    ops.extract(archive.name, overwrite=True)
    assert (folder / "a.txt").read_text() == "alpha" and (folder / "mine.txt").exists()
    assert not [p for p in folder.parent.iterdir() if p.name.endswith(".jig-tmp")]


def test_several_compress_into_one_archive_each_at_its_top(folder, tmp_path):
    # Q-26d: Compress with several selected; the node takes them as More.
    base = folder.parent
    (base / "notes.md").write_text("N")
    ops = make_ops(tmp_path, SETTINGS)
    archive = ops.compress(["photos", "notes.md"], "zip")
    assert archive == base / "Archive.zip"
    with zipfile.ZipFile(archive) as z:
        names = set(z.namelist())
    assert {"photos/a.txt", "photos/sub/b.txt", "notes.md"} <= names
    (base / "elsewhere").mkdir()
    (base / "elsewhere" / "notes.md").write_text("other")
    with pytest.raises(ValueError, match="named 'notes.md'"):
        ops.compress(["notes.md", "elsewhere/notes.md"], "zip", name="clash.zip")
    assert not (base / "clash.zip").exists()
    # Names are told apart without case, as an archive extracted on Windows or macOS would be.
    (base / "elsewhere" / "NOTES.md").write_text("upper")
    with pytest.raises(ValueError, match="named 'notes.md'"):
        ops.compress(["notes.md", "elsewhere/NOTES.md"], "zip", name="case.zip")
    # What's inside another given is left to it, each given once: one copy, its own name.
    archive = ops.compress(["photos/a.txt", "photos", "photos"], "zip")
    assert archive == base / "photos.zip"
    with zipfile.ZipFile(archive) as z:
        listed = z.namelist()
    assert "a.txt" not in listed and listed.count("photos/a.txt") == 1
    out, _ = run_root(
        [
            node(
                "c",
                "file.compress",
                values={
                    "path": "photos",
                    "more": ["notes.md"],
                    "format": "tar",
                    "name": "both.tar",
                },
            )
        ],
        [wire("c", "path", "out", "path")],
        [sock("path", "string")],
        tmp_path,
        ops=ops,
    )
    with tarfile.open(out["path"]) as t:
        assert {"photos", "notes.md"} <= set(t.getnames())


def test_an_archive_of_many_things_extracts_into_a_folder_named_for_it(tmp_path):
    base = tmp_path / "files"
    base.mkdir()
    with zipfile.ZipFile(base / "notes.zip", "w") as z:
        z.writestr("a.md", "A")
        z.writestr("b/c.md", "C")
    ops = make_ops(tmp_path, SETTINGS)
    where, contents = ops.extract("notes.zip")
    assert where == base / "notes" and contents == [base / "notes" / "a.md", base / "notes" / "b"]
    where, _ = ops.extract("notes.zip", "elsewhere/deeper")
    assert where == base / "elsewhere" / "deeper" and (where / "b" / "c.md").read_text() == "C"


def test_nothing_is_extracted_outside_the_folder(tmp_path):
    base = tmp_path / "files"
    base.mkdir()
    with zipfile.ZipFile(base / "evil.zip", "w") as z:
        z.writestr("fine.txt", "ok")
        z.writestr("../escaped.txt", "no")
    link = zipfile.ZipInfo("out")
    link.external_attr = 0o120777 << 16
    with zipfile.ZipFile(base / "link.zip", "w") as z:
        z.writestr(link, "../../outside")
    with tarfile.open(base / "evil.tar", "w") as t:
        info = tarfile.TarInfo("../escaped")
        t.addfile(info, io.BytesIO(b""))
    ops = make_ops(tmp_path, SETTINGS)
    for name in ("evil.zip", "link.zip", "evil.tar"):
        with pytest.raises(Exception, match="outside the folder|extracted safely"):
            ops.extract(name, "into")
    assert not (tmp_path / "escaped.txt").exists() and not (base / "into" / "fine.txt").exists()
    (base / "not.zip").write_text("text")
    with pytest.raises(Exception, match="isn't an archive"):
        ops.extract("not.zip")


def test_an_archive_that_unpacks_to_far_more_than_it_takes_is_refused(tmp_path, monkeypatch):
    # QA-25: a 300 KB zip became 300 MB. Small limits here, so nothing big is written.
    monkeypatch.setattr(archives, "CHUNK", 1024)
    base = tmp_path / "files"
    base.mkdir()
    with zipfile.ZipFile(base / "bomb.zip", "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("zeros", bytes(400_000))
    with tarfile.open(base / "bomb.tar.gz", "w:gz") as t:
        info = tarfile.TarInfo("zeros")
        info.size = 400_000
        t.addfile(info, io.BytesIO(bytes(400_000)))
    with zipfile.ZipFile(base / "fine.zip", "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("text.txt", os.urandom(30_000).hex())
    ops = make_ops(tmp_path, SETTINGS)
    for name in ("bomb.zip", "bomb.tar.gz"):
        with pytest.raises(Exception, match="far more than it takes"):
            ops.extract(name, "into")
    assert not (base / "into").exists()
    ops.extract("fine.zip", "fine")
    assert (base / "fine" / "text.txt").stat().st_size == 60_000
    # And all of it, however it's packed.
    monkeypatch.setattr(archives, "MAX_SIZE", 50_000)
    with tarfile.open(base / "big.tar", "w") as t:
        for i in range(3):
            info = tarfile.TarInfo(f"part{i}")
            info.size = 20_000
            t.addfile(info, io.BytesIO(os.urandom(20_000)))
    for name in ("big.tar", "fine.zip"):
        with pytest.raises(Exception, match="more than 0 GB|far more"):
            ops.extract(name, "big")
    assert not (base / "big").exists()


def zip_with_links(path, members):
    """A zip of `members`, each (name, text, is_link), a link stored as its target as zip does."""
    with zipfile.ZipFile(path, "w") as z:
        for name, text, is_link in members:
            info = zipfile.ZipInfo(name)
            if is_link:
                info.external_attr = 0o120777 << 16
            z.writestr(info, text)


@pytest.mark.parametrize(
    "members",
    [
        # Each link looks inside where it's stored, but followed one after another they climb out.
        [("d/l", "..", True), ("d/l/l2", "..", True), ("d/l/l2/escaped.txt", "no", False)],
        # One that looks inside until a later link changes where it leads.
        [("x", "y/..", True), ("y", ".", True)],
    ],
)
def test_links_followed_one_after_another_dont_lead_outside(tmp_path, members):
    into = tmp_path / "a" / "b" / "into"
    zip_with_links(tmp_path / "chain.zip", members)
    with pytest.raises(ValueError, match="outside the folder"):
        archives.unpack(tmp_path / "chain.zip", into)
    assert not list(tmp_path.rglob("escaped.txt"))


def test_a_link_inside_the_folder_is_kept_and_written_through(tmp_path):
    zip_with_links(
        tmp_path / "ok.zip",
        [("real/", "", False), ("alias", "real", True), ("alias/note.txt", "hi", False)],
    )
    archives.unpack(tmp_path / "ok.zip", tmp_path / "into")
    assert (tmp_path / "into" / "alias").is_symlink()
    assert (tmp_path / "into" / "real" / "note.txt").read_text() == "hi"


def test_an_archive_written_inside_the_folder_it_holds_leaves_itself_out(folder, tmp_path):
    ops = make_ops(tmp_path, SETTINGS)
    archive = ops.compress("photos", "zip", "photos")
    with zipfile.ZipFile(archive) as z:
        assert "photos/photos.zip" not in z.namelist() and "photos/sub/b.txt" in z.namelist()
    with pytest.raises(Exception, match="exists and Overwrite is off"):
        ops.compress("photos", "zip", "photos")


def test_encrypt_and_decrypt_a_file_and_a_folder(folder, tmp_path):
    ops = make_ops(tmp_path, SETTINGS)
    base = folder.parent
    sealed_file = ops.encrypt_file("photos/a.txt", "pw", "safe")
    assert sealed_file == base / "safe" / "a.txt.age"
    assert opened(sealed_file.read_bytes()) == b"alpha"
    assert ops.decrypt_file(sealed_file, "pw") == base / "safe" / "a.txt"
    assert (base / "safe" / "a.txt").read_text() == "alpha"

    sealed_folder = ops.encrypt_file("photos", "pw")
    assert sealed_folder == base / "photos.tar.age"
    back = ops.decrypt_file("photos.tar.age", "pw", "restored")
    assert back == base / "restored" / "photos" and (back / "sub" / "b.txt").read_text() == "bee"
    assert (back / "link").is_symlink()

    # A wrong passphrase writes nothing, and what's there is kept without Overwrite.
    with pytest.raises(Exception, match="passphrase is wrong"):
        ops.decrypt_file("photos.tar.age", "nope", "other")
    assert not (base / "other").exists()
    with pytest.raises(Exception, match="exists and Overwrite is off"):
        ops.decrypt_file("photos.tar.age", "pw", "restored")
    (back / "extra.txt").write_text("gone")
    ops.decrypt_file("photos.tar.age", "pw", "restored", overwrite=True)
    assert not (back / "extra.txt").exists()
    # A file that doesn't end in .age needs a name for what it decrypts to.
    (base / "secret.bin").write_bytes(sealed(b"x"))
    with pytest.raises(Exception, match="give what it decrypts to a Name"):
        ops.decrypt_file("secret.bin", "pw")
    assert ops.decrypt_file("secret.bin", "pw", name="secret.txt").read_text() == "x"
    assert not [p for p in base.rglob("*") if ".jig-tmp" in p.name]


def test_the_nodes_compress_extract_encrypt_and_decrypt_and_keep_the_passphrase_out_of_the_log(
    folder, tmp_path
):
    ops = make_ops(tmp_path, SETTINGS)
    out, events = run_root(
        [
            node("c", "file.compress", values={"path": "photos", "format": "tar.gz"}),
            node("x", "file.extract", values={"to_folder": "unpacked"}),
            node("e", "file.encrypt", values={"passphrase": "hunter2", "to_folder": "safe"}),
            node("d", "file.decrypt", values={"passphrase": "hunter2", "to_folder": "back"}),
        ],
        [
            wire("c", "path", "x", "path"),
            wire("x", "contents", "out", "contents"),
            wire("c", "path", "e", "path"),
            wire("e", "path", "d", "path"),
            wire("d", "path", "out", "d"),
        ],
        [sock("contents", "json"), sock("d", "string")],
        tmp_path,
        ops=ops,
    )
    base = folder.parent
    assert out["contents"] == [str(base / "unpacked" / "photos")]
    assert out["d"] == str(base / "back" / "photos.tar.gz")
    assert (base / "back" / "photos.tar.gz").read_bytes() == (base / "photos.tar.gz").read_bytes()
    assert "hunter2" not in repr(events) and "hunter2" not in repr(ops.log.entries)
    with pytest.raises(NodeError, match="passphrase is wrong"):
        run_root(
            [
                node(
                    "d",
                    "file.decrypt",
                    values={"path": "safe/photos.tar.gz.age", "passphrase": "x"},
                )
            ],
            [wire("d", "path", "out", "p")],
            [sock("p", "string")],
            tmp_path,
        )


def test_a_folder_starting_with_the_files_folders_name_is_an_error_not_files_files(
    folder, tmp_path
):
    """Every path a node or the File Browser gives is resolved one way, so Compress into
    files/backups is told to leave files/ off rather than making files/files/backups."""
    ops = make_ops(tmp_path, SETTINGS)
    base = folder.parent
    with pytest.raises(Invalid, match="so give 'backups'"):
        ops.compress("photos", "zip", folder="files/backups")
    with pytest.raises(Invalid, match="so leave it empty"):
        ops.compress("files", "zip")
    assert not (base / "files").exists()
    assert ops.compress("photos", "zip", folder="backups") == base / "backups" / "photos.zip"
    # The nodes' If Exists: Number saves beside it, Error refuses.
    numbered = ops.compress("photos", "zip", folder="backups", if_exists="number")
    assert numbered == base / "backups" / "photos.001.zip"
    with pytest.raises(Invalid, match="If Exists is Error"):
        ops.compress("photos", "zip", folder="backups", if_exists="error")
    # Once the files folder has a folder of its own name, that's where such a path goes.
    (base / "files").mkdir()
    assert ops.compress("photos", "zip", folder="files/b") == base / "files" / "b" / "photos.zip"


def test_file_nodes_say_what_else_searching_finds_them_by():
    nodes = {d["id"]: d for d in default_registry().descriptor()["nodes"]}
    assert "exists" in nodes["file.info"]["search"]
    assert nodes["file.delete"]["label"] == "Delete File or Folder"
    assert "unzip" in nodes["file.extract"]["search"]
    assert "search" not in nodes["math.math"]


def test_only_compress_takes_more_and_a_format():
    """Extract, Encrypt and Decrypt's request hasn't Compress's More and Format."""
    from jig.api import files as api

    assert {"more", "format"} <= set(api.Compress.model_fields)
    assert not {"more", "format"} & set(api.Archive.model_fields)
