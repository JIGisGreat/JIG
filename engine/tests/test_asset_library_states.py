"""Asset libraries' states, and Delete Everything's reach (docs/library/assets.md)."""

from __future__ import annotations

from test_agents import client
from test_asset_libraries import ok


def test_a_library_is_added_once_and_says_why_it_has_nothing(tmp_path):
    import os
    import stat

    with client(tmp_path / "home") as c:
        lib = tmp_path / "lib"
        lib.mkdir()
        body = {"name": "Lib", "path": str(lib)}
        assert ok(c.post("/api/asset-libraries", json=body))["id"] == "lib"
        again = c.post("/api/asset-libraries", json={**body, "name": "Again"})
        assert again.status_code == 400 and "already an asset library" in again.text
        assert [x["id"] for x in ok(c.get("/api/asset-libraries"))["libraries"]] == [
            "essentials",
            "lib",
        ]

        def mine() -> dict:
            return ok(c.get("/api/asset-libraries"))["libraries"][1]

        # An empty folder, deleted since: not found, and it says why.
        assert mine()["found"] and mine()["problems"] == []
        lib.rmdir()
        assert not mine()["found"] and mine()["problems"] == ["the folder isn't there"]
        # A package that's gone says the file isn't.
        (tmp_path / "x.jig").write_bytes(b"x")
        ok(c.patch("/api/asset-libraries/lib", json={"path": str(tmp_path / "x.jig")}))
        (tmp_path / "x.jig").unlink()
        assert mine()["problems"] == ["the file isn't there"]
        # A folder JIG can't read.
        shut = tmp_path / "shut"
        shut.mkdir()
        ok(c.patch("/api/asset-libraries/lib", json={"path": str(shut)}))
        shut.chmod(0)
        try:
            if not os.access(shut, os.R_OK):  # not as root
                assert any("can't be read" in p for p in mine()["problems"])
        finally:
            shut.chmod(stat.S_IRWXU)


def test_delete_everything_removes_the_asset_libraries_and_their_cached_copies(tmp_path):
    with client(tmp_path / "home") as c:
        lib = tmp_path / "lib"
        lib.mkdir()
        ok(c.post("/api/asset-libraries", json={"name": "Lib", "path": str(lib)}))
        copies = tmp_path / "home" / "cache" / "library-copies"
        copies.mkdir(parents=True, exist_ok=True)
        (copies / "stale").write_bytes(b"x")
        done = c.post("/api/delete-everything", json={"confirm": "Delete Everything"})
        assert done.is_success, done.text
        assert [x["id"] for x in ok(c.get("/api/asset-libraries"))["libraries"]] == ["essentials"]
        assert lib.is_dir() and not (copies / "stale").exists()
