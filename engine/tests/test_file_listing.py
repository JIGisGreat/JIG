"""Listing a folder (docs/editors/file-browser/nodes.md, docs/editors/file-browser/api.md): its
order, Show, Types and Exclude Types, Hidden and Recursive, as Load Folder and the File Browser
list it."""

import pytest
from helpers import make_ops
from test_files import (
    SETTINGS,
    file_tree,  # noqa: F401  (fixtures)
    names,
)

from jig import files
from jig.operations.errors import Invalid


def test_listing_puts_folders_first_and_hides_hidden_files(tree):
    assert names(files.list_folder(tree)) == ["docs", "empty", "a.md", "b.txt", "c.png"]
    assert ".hidden" in names(files.list_folder(tree, hidden=True))


def test_listing_filters_by_kind_and_type(tree):
    assert names(files.list_folder(tree, show="folders")) == ["docs", "empty"]
    assert names(files.list_folder(tree, show="files", types="md, .TXT")) == ["a.md", "b.txt"]
    assert names(files.list_folder(tree, show="files", types="md", exclude_types=True)) == [
        "b.txt",
        "c.png",
    ]
    # Types filter files only: folders stay when they're shown.
    assert names(files.list_folder(tree, types="png")) == ["docs", "empty", "c.png"]


def test_types_that_name_every_type_keep_every_type():
    """A model writes `all` for every type (`npm run model-tools`' list a folder)."""
    for every in ("all", "ALL", "any", "*", "*.*", ".*", "md, all", ".txt; Any"):
        assert files.parse_types(every) == set(), every
    assert files.parse_types("*.md, .TXT;json") == {"md", "txt", "json"}
    # A glob with more dots is its last extension, as paths compare them.
    assert files.parse_types("*.tar.gz, .Zip") == {"gz", "zip"}
    assert files.parse_types(["all"]) == set()
    assert files.parse_types("allow") == {"allow"}


def test_listing_keeps_every_type_for_all_and_refuses_to_exclude_it(tree, tmp_path):
    every = ["docs", "empty", "a.md", "b.txt", "c.png"]
    assert names(files.list_folder(tree, types="all")) == every
    assert names(files.list_folder(tree, types="md, *")) == every
    assert names(files.list_folder(tree, types="*.md", show="files")) == ["a.md"]
    # Leaving every type out would list no file at all, as an empty folder would: refused.
    ops = make_ops(tmp_path, SETTINGS)
    for recursive in (False, True):
        with pytest.raises(Invalid, match="can't leave out every type"):
            ops.list_folder(tree, types="all", exclude_types=True, recursive=recursive)
    # Show Folders filters no file by type, so every type named there isn't refused.
    folders = ops.list_folder(tree, types="all", exclude_types=True, show="folders")
    assert names(folders["entries"]) == ["docs", "empty"]
    assert names(ops.list_folder(tree, types="md", exclude_types=True)["entries"])[-2:] == [
        "b.txt",
        "c.png",
    ]


def test_recursive_listing_follows_each_folder_with_its_contents(tree):
    got = names(files.list_folder(tree, recursive=True, types="md"))
    assert got == ["docs", "docs/deep", "docs/deep/e.md", "docs/d.md", "empty", "a.md"]


def test_recursive_listing_does_not_follow_links_to_folders(tree):
    (tree / "docs" / "loop").symlink_to(tree, target_is_directory=True)
    got = names(files.list_folder(tree, recursive=True, show="files"))
    assert "docs/loop/a.md" not in got and "a.md" in got


def test_only_a_recursive_listing_stops_at_the_most_entries(tree, monkeypatch):
    # QA-117: one folder's own entries are listed however many there are; the limit is a walk's.
    monkeypatch.setattr(files.paths, "MAX_ENTRIES", 3)
    assert len(files.list_folder(tree)) == 5
    with pytest.raises(ValueError, match="more than 3 entries below it"):
        files.list_folder(tree, recursive=True)
