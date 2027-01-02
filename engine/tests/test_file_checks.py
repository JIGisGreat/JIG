"""What a file is taken as and what a path is refused for (docs/editors/text-editor/editing.md,
docs/architecture/i18n/engine.md): a file of a type no table knows read as text when its start
is, and a NUL in a path or a name too long said in JIG's words."""

import pytest
from helpers import make_ops
from test_files import SETTINGS

from jig import files
from jig.operations import Invalid


def test_a_file_of_an_unknown_type_is_text_when_its_content_is(tmp_path):
    # QA-125: an extension no table knows (.surql, .zig) is sniffed, so the Text Editor opens it.
    (tmp_path / "dump.surql").write_text("DEFINE TABLE notes;\n-- é\n", encoding="utf-8")
    (tmp_path / "blob.zzq").write_bytes(b"\x00\x01\x02binary")
    (tmp_path / "empty.zzq").write_bytes(b"")
    assert files.describe(tmp_path / "dump.surql")["mime"] == "text/plain"
    assert files.describe(tmp_path / "blob.zzq")["mime"] == ""
    assert files.describe(tmp_path / "empty.zzq")["mime"] == "text/plain"
    # A character cut at the end of what's read is still text.
    (tmp_path / "long.zzq").write_bytes(b"a" * (files.reading.SNIFF - 1) + "é".encode())
    assert files.describe(tmp_path / "long.zzq")["mime"] == "text/plain"


def test_a_listing_opens_no_unknown_file_but_a_files_info_does(tmp_path, monkeypatch):
    # H167 review: sniffing every unknown file of every listing was a thousand opens a page.
    (tmp_path / "dump.surql").write_text("DEFINE TABLE notes;\n")
    opened: list[str] = []
    real = type(tmp_path).open

    def counting(self, *a, **k):
        opened.append(self.name)
        return real(self, *a, **k)

    monkeypatch.setattr(type(tmp_path), "open", counting)
    listed = files.list_folder(tmp_path)
    assert listed[0]["name"] == "dump.surql" and listed[0]["mime"] == ""
    assert files.list_page(tmp_path, recursive=True)[0][0]["mime"] == ""
    assert "dump.surql" not in opened
    assert files.info(tmp_path / "dump.surql")["mime"] == "text/plain"
    assert "dump.surql" in opened


def test_a_nul_in_a_path_is_a_translatable_message():
    from jig.messages import Said

    with pytest.raises(Said) as e:
        files.refused.no_nul("a\0b")
    assert e.value.said()["id"] == "A path can't hold a NUL character"


def test_a_nul_in_a_path_and_a_name_too_long_are_said_in_jigs_words(tmp_path):
    # QA-131: Python's "embedded null byte", and the temporary file's name for a name too long.
    ops = make_ops(tmp_path, SETTINGS)
    (tmp_path / "files").mkdir()
    for call in (lambda: ops.write_file("a\0b.txt", "x"), lambda: ops.file_info("a\0b")):
        with pytest.raises(Invalid, match="A path can't hold a NUL character"):
            call()
    name = "n" * 300 + ".txt"
    with pytest.raises(Invalid, match=f"“{name}” is too long for a file's name") as e:
        ops.write_file(name, "x")
    assert ".jig-tmp" not in str(e.value)
    # A long name that fits is written, its temporary file's name cut to fit too.
    fits = "f" * 250 + ".txt"
    assert ops.write_file(fits, "x").name == fits


def test_a_write_that_fails_names_the_file_not_its_temporary_one(tmp_path, monkeypatch):
    # QA-8: "Permission denied: …/.ro.xlsx.grbiqorc.jig-tmp".
    target = tmp_path / "ro.txt"

    def refused(*_args, **kwargs):
        raise PermissionError(13, "Permission denied", str(tmp_path / ".ro.txt.x.jig-tmp"))

    monkeypatch.setattr("tempfile.mkstemp", refused)
    with pytest.raises(PermissionError) as e:
        files.write_bytes(target, b"x")
    assert e.value.filename == str(target)
