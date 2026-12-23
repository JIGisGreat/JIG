"""3D files' thumbnails (docs/editors/file-browser/previews.md#3d-files): drawn by the editor, kept
in the cache for the file as it is, a 204 until they're drawn, and swept as the cache's geometry
is."""

from __future__ import annotations

import asyncio
import os
import time

from fastapi.testclient import TestClient
from test_geometry import CUBE, PNG, geometry_ops  # noqa: F401  (fixtures)

from jig.app import create_app
from jig.paths import Paths


def test_a_thumbnail_is_kept_for_the_file_as_it_is(tmp_path):
    paths = Paths.under(tmp_path)
    app = create_app(static_dir=tmp_path / "none", paths=paths, log_stderr=False)
    with TestClient(app) as c:
        paths.files.mkdir(parents=True, exist_ok=True)
        (paths.files / "cube.obj").write_text(CUBE)
        asked = {"path": "cube.obj", "size": 128}
        r = c.get("/api/geometry/thumbnail", params=asked)
        assert r.status_code == 204 and r.headers["cache-control"] == "no-store"
        assert c.put("/api/geometry/thumbnail", params=asked, content=PNG).status_code == 200
        r = c.get("/api/geometry/thumbnail", params=asked)
        assert r.status_code == 200 and r.content == PNG
        assert r.headers["content-type"] == "image/png"
        assert "immutable" in r.headers["cache-control"]
        # Another size is another thumbnail.
        r = c.get("/api/geometry/thumbnail", params={**asked, "size": 256})
        assert r.status_code == 204
        # Once the file changes, it's drawn again.
        (paths.files / "cube.obj").write_text(CUBE + "\n")
        assert c.get("/api/geometry/thumbnail", params=asked).status_code == 204


def test_only_a_png_of_a_3d_file_is_kept(tmp_path):
    paths = Paths.under(tmp_path)
    app = create_app(static_dir=tmp_path / "none", paths=paths, log_stderr=False)
    with TestClient(app) as c:
        paths.files.mkdir(parents=True, exist_ok=True)
        (paths.files / "cube.obj").write_text(CUBE)
        (paths.files / "notes.txt").write_text("hello")
        r = c.put("/api/geometry/thumbnail", params={"path": "cube.obj"}, content=b"<svg/>")
        assert r.status_code == 400
        r = c.put("/api/geometry/thumbnail", params={"path": "notes.txt"}, content=PNG)
        assert r.status_code == 400
        r = c.get("/api/geometry/thumbnail", params={"path": "gone.glb"})
        assert r.status_code == 404
        assert not list(paths.geometry_thumbnails.glob("*.png"))


def test_thumbnails_nothing_used_are_swept(ops, monkeypatch):
    async def nothing(prefix):
        return set()

    monkeypatch.setattr(ops.zone_state, "naming", nothing)  # no database here
    ops.paths.files.mkdir(parents=True, exist_ok=True)
    (ops.paths.files / "cube.obj").write_text(CUBE)
    ops.keep_geometry_thumbnail("cube.obj", 64, PNG)
    (kept,) = ops.paths.geometry_thumbnails.glob("*.png")
    old = time.time() - 2 * 60 * 60
    os.utime(kept, (old, old))
    asyncio.run(ops.sweep_geometry())
    assert not kept.exists()
