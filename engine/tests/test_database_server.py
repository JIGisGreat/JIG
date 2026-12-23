"""JIG's own database server (docs/architecture/database/server.md#jigs-own-server): installed once,
checked; and run over the data folder with a root password kept beside it. Data SurrealDB 2 wrote
is moved in test_database_moving.py."""

from __future__ import annotations

import asyncio
import hashlib
import io
import os
import socket
import stat
import tarfile

import httpx2 as httpx
import pytest
from conftest import INSTALL, INSTALLED
from helpers import state
from test_database import add, app_client, tables

from jig import web
from jig.database import releases, server
from jig.runtimes.install import InstallError


def test_delete_everything_keeps_the_root_password(tmp_path):
    with app_client(tmp_path) as c:
        add(c, "notes", {"text": "Gone"})
        assert c.post("/api/delete-everything", json={"confirm": "Delete Everything"}).is_success
    with app_client(tmp_path) as c:
        assert c.get("/api/database").json()["status"] == "ready"
        assert tables(c) == {}


def test_the_root_password_is_made_once_and_kept_private(tmp_path):
    with app_client(tmp_path) as c:
        assert c.get("/api/database").json()["status"] == "ready"
    kept = tmp_path / "data" / "database.password"
    first = kept.read_text()
    assert stat.S_IMODE(kept.stat().st_mode) == 0o600 and len(first.strip()) >= 32
    with app_client(tmp_path) as c:
        assert c.get("/api/database").json()["status"] == "ready"
    assert kept.read_text() == first


def test_the_server_is_given_only_what_a_program_needs_of_the_environment(monkeypatch):
    monkeypatch.setenv("SURREAL_CAPS_ALLOW_ALL", "true")
    monkeypatch.setenv("OPENAI_API_KEY", "not the server's")
    monkeypatch.setenv("LC_ALL", "en_CA.UTF-8")
    env = server._env(SURREAL_BIND="127.0.0.1:1")
    assert "SURREAL_CAPS_ALLOW_ALL" not in env and "OPENAI_API_KEY" not in env
    assert env["PATH"] == os.environ["PATH"] and env["LC_ALL"] == "en_CA.UTF-8"
    assert env["SURREAL_ONLINE_VERSION_CHECK"] == "false" and env["SURREAL_BIND"] == "127.0.0.1:1"


def test_a_server_is_shown_without_its_password_and_stops_reading_when_stopped(tmp_path):
    async def run():
        binary = releases.installed(tmp_path)
        assert binary is not None
        s = await server.start(binary, tmp_path / "db", "not-for-the-log")
        try:
            assert "not-for-the-log" not in repr(s)
            assert s.reading is not None and not s.reading.done()
        finally:
            await s.stop()
        assert s.reading.done()

    asyncio.run(run())


def test_a_port_taken_before_the_server_binds_it_is_tried_once_more(tmp_path, monkeypatch):
    with socket.socket() as taken:
        taken.bind(("127.0.0.1", 0))
        taken.listen()
        ports = [taken.getsockname()[1]]
        free = server.free_port
        monkeypatch.setattr(server, "free_port", lambda: ports.pop() if ports else free())

        async def run():
            binary = releases.installed(tmp_path)
            assert binary is not None
            s = await server.start(binary, tmp_path / "db", "password")
            await s.stop()
            return s.port

        assert asyncio.run(run()) != taken.getsockname()[1] and not ports


def test_the_pinned_releases_are_whole():
    for release in (releases.CURRENT, releases.MOVING):
        assert len(release.assets) == 5
        for a in (*release.assets.values(), release.licence):
            assert len(a.sha256) == 64 and a.size > 0
            assert a.url.endswith(f"/v{release.version}/{a.name}")
        assert all(release.version in a.name for a in release.assets.values())


# ── Installing ───────────────────────────────────────────────────────────────


def _tgz(files: dict[str, bytes]) -> bytes:
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:gz") as tar:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size, info.mode = len(data), 0o755
            tar.addfile(info, io.BytesIO(data))
    return out.getvalue()


def _serve(
    monkeypatch, release: bytes, licence: bytes = b"BSL 1.1", wrong: bool = False
) -> releases.Release:
    """A release for this machine and its licence, served as GitHub would; installed by the
    releases' own `install`, as conftest.py shares one install."""
    parts = {"surreal.tgz": release, releases.LICENCE: licence}
    sha = {n: hashlib.sha256(d).hexdigest() for n, d in parts.items()}
    if wrong:
        sha["surreal.tgz"] = "0" * 64

    def handle(request: httpx.Request) -> httpx.Response:
        name = request.url.path.rsplit("/", 1)[-1]
        return httpx.Response(200, content=parts[name]) if name in parts else httpx.Response(404)

    monkeypatch.setattr(web, "TRANSPORT", httpx.MockTransport(handle))
    mine = releases.Asset("surreal.tgz", len(release), sha["surreal.tgz"], "9.9.9")
    return releases.Release(
        "9.9.9",
        dict.fromkeys(releases.CURRENT.assets, mine),
        releases.Asset(releases.LICENCE, len(licence), sha[releases.LICENCE], "9.9.9"),
        "surrealdb",
    )


def test_installing_downloads_checks_and_keeps_the_licence(tmp_path, monkeypatch):
    release = _serve(monkeypatch, _tgz({"surreal": b"#!/bin/sh\n", "extra": b"not taken"}))
    folder = tmp_path / "runtimes" / "surrealdb"
    program = asyncio.run(INSTALL(folder, release))
    assert program == releases.program(folder) and INSTALLED(folder, release) == program
    assert os.access(program, os.X_OK)
    assert {p.name for p in folder.iterdir()} == {"surreal", releases.LICENCE, releases.INFO}
    assert (folder / releases.LICENCE).read_bytes() == b"BSL 1.1"
    # Nothing is left beside it.
    assert {p.name for p in folder.parent.iterdir()} == {"surrealdb", "surrealdb.lock"}


def test_a_release_that_isnt_what_was_published_isnt_installed(tmp_path, monkeypatch):
    release = _serve(monkeypatch, _tgz({"surreal": b"#!/bin/sh\n"}), wrong=True)
    folder = tmp_path / "runtimes" / "surrealdb"
    with pytest.raises(InstallError, match="checksum"):
        asyncio.run(INSTALL(folder, release))
    assert not folder.exists() and INSTALLED(folder, release) is None


def test_an_older_release_installed_is_replaced(tmp_path, monkeypatch):
    folder = tmp_path / "surrealdb"
    folder.mkdir()
    (folder / "surreal").write_text("old")
    (folder / releases.INFO).write_text('{"version": "2.0.0"}')
    release = _serve(monkeypatch, _tgz({"surreal": b"new"}))
    assert INSTALLED(folder, release) is None
    asyncio.run(INSTALL(folder, release))
    assert (folder / "surreal").read_bytes() == b"new"


def test_a_lost_password_is_said(tmp_path):
    with app_client(tmp_path) as c:
        c.get("/api/database")
    (tmp_path / "data" / "database.password").write_text("not it\n")
    with app_client(tmp_path) as c:
        info = c.get("/api/database").json()
        assert info["status"] == "error" and "database.password" in info["error"]


def test_a_server_that_stopped_on_its_own_is_started_again(tmp_path):
    with app_client(tmp_path) as c:
        add(c, "notes", {"text": "Kept"})
        running = state(c).ops.database.server
        assert running is not None
        running.process.kill()
        assert c.portal is not None
        c.portal.call(running.process.wait)
        assert tables(c) == {"notes": 1}
        assert state(c).ops.database.server is not running
