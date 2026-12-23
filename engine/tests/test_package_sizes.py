"""Sizes (docs/library/sharing/packages.md#what-a-package-cant-do): a package can't make Inspect or
Import run out of memory, time or room. A prompt's front matter can't use YAML aliases or run
long; a document is read whole only up to a limit, and all of them together; an entry can't
unpack to far more than it takes in the zip; a file is copied to disk a piece at a time; and an
import whose files won't fit is refused before anything is written."""

from __future__ import annotations

import hashlib
import importlib
import json
import shutil
import time
import zipfile
from pathlib import Path

import pytest
from helpers import uploaded
from test_import_export import client, doc

from jig import prompts, sharing
from jig.prompts.files import MAX_FRONT
from jig.sharing import zips
from jig.sharing.kinds import JSON_VERSION

# The module: `sharing.entries` is its function.
entries = importlib.import_module("jig.sharing.entries")

# A few hundred bytes that a walk would take as a billion strings.
BOMB = "---\nname: Laughs\na: &a [lol, lol, lol, lol, lol, lol, lol, lol, lol]\n"
for i in range(1, 9):
    BOMB += f"{chr(97 + i)}: &{chr(97 + i)} [{', '.join([f'*{chr(96 + i)}'] * 9)}]\n"
BOMB += "---\nHello\n"


def package(path: Path, inside: dict[str, bytes], deflate: bool = False) -> Path:
    """A package's zip, every entry listed in its manifest."""
    listed = {
        p: {"size": len(b), "sha256": hashlib.sha256(b).hexdigest()} for p, b in inside.items()
    }
    head = {"format": "jig.package", "version": 3, "kind": "share", "entries": listed}
    kind = zipfile.ZIP_DEFLATED if deflate else zipfile.ZIP_STORED
    with zipfile.ZipFile(path, "w", kind) as z:
        z.writestr("manifest.json", json.dumps(head))
        for p, b in inside.items():
            z.writestr(p, b)
    return path


def test_a_prompts_front_matter_cant_use_aliases_or_run_long(tmp_path):
    assert prompts.front_problem(BOMB) == "aliases"
    assert prompts.parse(BOMB) == ({}, "Hello\n")  # in the library, read as having none
    assert prompts.front_problem("---\nname: A * b\ndescription: Q&A\n---\nHi") == ""
    long = "---\nname: Long\ndescription: " + "x" * MAX_FRONT + "\n---\nHi"
    assert prompts.front_problem(long) == "long"
    # Refused as a prompt's file, in a zip and in a JSON package, before anything is written.
    md = tmp_path / "laughs.md"
    md.write_text(BOMB)
    with pytest.raises(sharing.PackageError, match="aliases"):
        sharing.open_file(md)
    with pytest.raises(sharing.PackageError, match="'laughs'.*aliases"):
        sharing.open_file(package(tmp_path / "p.jig", {"prompts/laughs.md": BOMB.encode()}))
    c = client(tmp_path / "here")
    data = {"format": "jig.package", "version": JSON_VERSION, "contents": {"prompts": {"l": BOMB}}}
    got = c.post("/api/import/inspect", json={"data": data})
    assert got.status_code == 400 and "aliases" in got.text


def test_a_catalogue_is_read_from_front_matter_in_linear_time():
    assert sharing.catalogues_in("prompts", "---\nname: P\ncatalogue: 'c1'\n---\nHi") == {"c1"}
    assert sharing.catalogues_in("skills", "---\nname: S\ncatalogue: c2\n---\nDo") == {"c2"}
    # Not in the body, and fast where the search it replaced took quadratic time.
    slow = "---\nname: P\n---\ncatalogue: " + "a" * 50_000 + " " * 50_000 + "b\n"
    start = time.perf_counter()
    assert sharing.catalogues_in("prompts", slow) == set()
    assert time.perf_counter() - start < 1


def test_an_entry_that_unpacks_to_far_more_than_it_takes_is_refused(tmp_path):
    big = json.dumps({**doc("x", "X"), "padding": " " * (4 * zips.CHUNK)}).encode()
    path = package(tmp_path / "p.jig", {"workflows/x.json": big}, deflate=True)
    with pytest.raises(sharing.PackageError, match="far more than it takes"):
        sharing.open_file(path)
    # Stored, it takes its size, and reads.
    with sharing.open_file(package(tmp_path / "q.jig", {"workflows/x.json": big})) as pkg:
        assert "x" in pkg.contents["workflows"]


def test_documents_are_read_whole_only_up_to_a_limit(tmp_path, monkeypatch):
    wf = json.dumps(doc("x", "X")).encode()
    path = package(tmp_path / "p.jig", {f"workflows/w{i}.json": wf for i in range(4)})
    monkeypatch.setattr(entries, "MAX_DOCUMENTS", 3 * len(wf))
    with pytest.raises(sharing.PackageError, match="documents come to more than"):
        sharing.open_file(path)
    monkeypatch.setattr(entries, "MAX_DOCUMENTS", 2**30)
    monkeypatch.setattr(zips, "MAX_READ", len(wf) - 1)
    with pytest.raises(sharing.PackageError, match="too big to read"):
        sharing.open_file(path)
    # A bare JSON file has its limit too.
    bare = tmp_path / "x.json"
    bare.write_bytes(wf)
    monkeypatch.setattr(entries, "MAX_JSON", len(wf) - 1)
    with pytest.raises(sharing.PackageError, match="too big to be a JIG file"):
        sharing.open_file(bare)


SKILL = b"---\nname: Big\ndescription: Has a file\n---\nRead data.bin.\n"
DATA = bytes(range(256)) * 4096  # 1 MiB


def test_files_are_copied_to_disk_a_piece_at_a_time(tmp_path, monkeypatch):
    # Smaller than the file: reading it whole is refused, so it can't have been.
    monkeypatch.setattr(zips, "MAX_READ", len(DATA) // 2)
    inside = {"skills/big/SKILL.md": SKILL, "skills/big/data.bin": DATA}
    source = uploaded(c := client(tmp_path), package(tmp_path / "p.jig", inside).read_bytes())
    assert c.post("/api/import", json={"allow_untrusted": True, **source}).status_code == 200
    assert (tmp_path / "data" / "skills" / "big" / "data.bin").read_bytes() == DATA
    # And compared with what's here by its hash, so the same package again is unchanged.
    source = uploaded(c, (tmp_path / "p.jig").read_bytes())
    seen = c.post("/api/import/inspect", json=source).json()
    assert [x["id"] for x in seen["unchanged"]] == ["big"]


def test_an_import_whose_files_wont_fit_is_refused(tmp_path, monkeypatch):
    inside = {"skills/big/SKILL.md": SKILL, "skills/big/data.bin": DATA}
    source = uploaded(c := client(tmp_path), package(tmp_path / "p.jig", inside).read_bytes())
    real = shutil.disk_usage
    monkeypatch.setattr(shutil, "disk_usage", lambda p: real(p)._replace(free=len(DATA)))
    got = c.post("/api/import", json={"allow_untrusted": True, **source})
    assert got.status_code == 400 and "free" in got.text
    assert not (tmp_path / "data" / "skills" / "big").exists()


def test_reset_copies_files_a_piece_at_a_time_as_import_does(tmp_path, monkeypatch):
    monkeypatch.setattr(zips, "MAX_READ", len(DATA) // 2)
    inside = {"skills/big/SKILL.md": SKILL, "skills/big/data.bin": DATA}
    source = uploaded(c := client(tmp_path), package(tmp_path / "p.jig", inside).read_bytes())
    assert c.post("/api/import", json={"allow_untrusted": True, **source}).status_code == 200
    kept = tmp_path / "data" / "skills" / "big" / "data.bin"
    kept.write_bytes(b"changed")
    (imp,) = c.get("/api/imports").json()["imports"]
    got = c.post(f"/api/imports/{imp['id']}/reset", json={"things": ["skills/big"]})
    assert got.status_code == 200, got.text
    assert kept.read_bytes() == DATA
