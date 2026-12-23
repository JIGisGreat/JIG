"""Find Anything's files and folders by name (docs/architecture/operations/window.md#find-anything):
each folder's names walked once and kept, walked again as files change in it."""

from __future__ import annotations

import asyncio
import os
import time

from helpers import state
from test_agents import client
from test_find_anything import find, names
from test_projects import add, make

from jig.files import names as names_module
from jig.files.names import Names, walk


def tree(root) -> None:
    for rel in (
        "Garden plan.md",
        "photos/garden.png",
        "photos/2025/garden-spring.jpg",
        "notes/.hidden-garden.md",
        ".git/garden",
        "node_modules/garden/index.js",
        "deep/a/b/c/d/e/f/garden-deep.txt",
    ):
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("x")


def test_a_walk_is_nearest_first_to_its_depth_without_hidden_or_skipped(tmp_path):
    tree(tmp_path)
    found, cut = walk(str(tmp_path))
    paths = [os.path.relpath(os.path.join(n.folder, n.name), tmp_path) for n in found]
    assert not cut
    assert paths.index("Garden plan.md") < paths.index("photos/garden.png")
    assert paths.index("photos/garden.png") < paths.index("photos/2025/garden-spring.jpg")
    assert not any("hidden" in p or ".git" in p or "node_modules" in p for p in paths)
    # Six folders down, and no further.
    assert "deep/a/b/c/d/e" in paths and "deep/a/b/c/d/e/f" not in paths
    assert next(n for n in found if n.name == "photos").is_folder
    # At most so many, nearest first, and said to be cut.
    few, cut = walk(str(tmp_path), most=3)
    assert cut and [n.name for n in few] == ["Garden plan.md", "deep", "notes"]


def test_a_link_to_a_folder_is_found_but_not_walked(tmp_path):
    (tmp_path / "real").mkdir()
    (tmp_path / "real" / "inside.txt").write_text("x")
    os.symlink(tmp_path, tmp_path / "real" / "loop")
    found, _ = walk(str(tmp_path))
    assert sorted(n.name for n in found) == ["inside.txt", "loop", "real"]


def test_names_are_kept_and_walked_again_once_changed_or_old(tmp_path):
    (tmp_path / "one.txt").write_text("x")
    now = [0.0]
    kept = Names(clock=lambda: now[0])

    async def go() -> None:
        assert [n.name for n in (await kept.under(str(tmp_path))).names] == ["one.txt"]
        (tmp_path / "two.txt").write_text("x")
        # Kept, so not seen yet.
        assert len((await kept.under(str(tmp_path))).names) == 1
        # Told of a change inside: walked before it answers.
        kept.changed([str(tmp_path / "two.txt")])
        assert len((await kept.under(str(tmp_path))).names) == 2
        # Old: answered as kept, walked again behind it.
        (tmp_path / "three.txt").write_text("x")
        now[0] += names_module.AGE + 1
        assert len((await kept.under(str(tmp_path))).names) == 2
        await asyncio.sleep(0.2)
        assert len((await kept.under(str(tmp_path))).names) == 3
        # A change elsewhere, or beside it, isn't its.
        kept.changed([str(tmp_path) + "-other/x"])
        assert not kept._kept[str(tmp_path)].stale

    asyncio.run(go())


def test_more_folders_than_are_kept_are_walked_once_each(tmp_path, monkeypatch):
    roots = [str(tmp_path / f"r{i}") for i in range(names_module.FOLDERS + 1)]
    for r in roots:
        os.mkdir(r)
    walked: list[str] = []
    monkeypatch.setattr(names_module, "walk", lambda root: (walked.append(root), ([], False))[1])
    kept = Names()

    async def search() -> None:
        for r in roots:
            await kept.under(r)
        kept.trim(roots)

    async def go() -> None:
        await search()
        await search()
        # Another folder searched drops the least lately searched of the others.
        await kept.under(str(tmp_path))
        kept.trim([str(tmp_path)])

    asyncio.run(go())
    assert walked == roots + [str(tmp_path)] and roots[0] not in kept._kept


def test_a_change_during_a_walk_is_seen_by_the_next_search(tmp_path, monkeypatch):
    (tmp_path / "one.txt").write_text("x")
    now = [0.0]
    kept = Names(clock=lambda: now[0])
    real = names_module.walk

    def walk_then_save(root):
        got = real(root)
        (tmp_path / "two.txt").write_text("x")  # saved once the walk has listed the folder
        kept.changed([str(tmp_path / "two.txt")])
        monkeypatch.setattr(names_module, "walk", real)
        time.sleep(0.1)  # and still walking as it's searched
        return got

    async def go() -> None:
        await kept.under(str(tmp_path))
        now[0] += names_module.AGE + 1
        monkeypatch.setattr(names_module, "walk", walk_then_save)
        await kept.under(str(tmp_path))  # old: walked again behind it
        while not (tmp_path / "two.txt").exists():
            await asyncio.sleep(0.01)
        assert len((await kept.under(str(tmp_path))).names) == 2

    asyncio.run(go())


def test_files_and_folders_are_found_by_name_in_the_files_folder(tmp_path):
    with client(tmp_path) as c:
        files = state(c).ops.paths.files
        tree(files)
        got = find(c, "garden")
        found = names(got, "file")
        assert found[0] == "garden.png" and "Garden plan.md" in found
        assert "garden-spring.jpg" in found and ".hidden-garden.md" not in found
        r = next(r for r in got["results"] if r["name"] == "garden.png")
        assert r["key"] == r["id"] == r["path"] == str(files / "photos" / "garden.png")
        assert r["folder"] == str(files / "photos") and r["description"].endswith("photos")
        assert r["extension"] == "png" and r["mime"] == "image/png"
        assert names(find(c, "photos", kinds="folder"), "folder") == ["photos"]

        # What JIG makes is found at once.
        res = c.put(
            "/api/files/text", json={"path": str(files / "notes" / "garden diary.md"), "text": "x"}
        )
        assert res.status_code == 200, res.text
        assert "garden diary.md" in names(find(c, "diary", kinds="file"))


def test_in_a_project_its_folders_and_files_are_searched(tmp_path):
    with client(tmp_path) as c:
        here, there = tmp_path / "here", tmp_path / "there"
        tree(here)
        tree(there)
        (tmp_path / "loose garden.txt").write_text("x")
        p = make(c, name="Allotment")
        add(c, p["key"], paths=[str(here), str(tmp_path / "loose garden.txt")])
        h = {"x-jig-project": p["key"]}
        got = find(c, "garden", headers=h, kinds="file")
        assert {r["path"] for r in got["results"]} >= {
            str(here / "photos" / "garden.png"),
            str(tmp_path / "loose garden.txt"),
        }
        assert not any(r["path"].startswith(str(there)) for r in got["results"])
        # The folder it points to is found too.
        assert names(find(c, "here", headers=h, kinds="folder"), "folder") == ["here"]
        # Outside it, every project's.
        assert str(here / "photos" / "garden.png") in {
            r["path"] for r in find(c, "garden")["results"]
        }
