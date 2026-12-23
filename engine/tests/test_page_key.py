"""The page's key (docs/architecture/sign-in/sessions.md#sessions): a session is its cookie and
its page's key together, the cookie alone reading only pictures by their address."""

from __future__ import annotations

import dataclasses

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from test_sessions import KEY, clock, engine, paths_in, set_up  # noqa: F401  (fixtures)

from jig.account import Sessions


def test_the_cookie_alone_is_no_session(engine, tmp_path, clock):  # noqa: F811
    """A browser sends JIG's cookie to every port of its name, so another program's page there
    has it: without the page's key it reads only pictures, by their address."""
    paths = paths_in(tmp_path)
    with TestClient(engine()) as c:
        set_up(c, paths)
        key = c.headers.pop(KEY)
        assert key and key not in paths.sessions.read_text()
        r = c.get("/api/workflows")
        assert r.status_code == 401 and not r.json()["signed_in"]
        assert c.post("/api/cache/clear").status_code == 401
        state = c.get("/api/account").json()
        assert not state["signed_in"] and state["locked"] is None
        assert c.get("/api/health").json() == {"ok": True}
        with pytest.raises(WebSocketDisconnect) as closed, c.websocket_connect("/api/events") as ws:
            ws.receive_json()
        assert closed.value.code == 4401
        # A key of another session's, or one made up, is no better.
        assert c.get("/api/workflows", headers={KEY: "x" * 43}).status_code == 401
        # Pictures by their address: an image file, never a text one or JIG's own.
        paths.files.mkdir(parents=True, exist_ok=True)
        (paths.files / "a.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        (paths.files / "a.txt").write_text("words")
        assert c.get("/api/files/raw", params={"path": "a.png"}).status_code == 200
        assert c.get("/api/files/raw", params={"path": "a.txt"}).status_code == 401
        account = str(paths.account).replace(".json", ".png")
        assert c.get("/api/files/raw", params={"path": account}).status_code != 200
        assert c.request("PUT", "/api/files/raw", params={"path": "a.png"}).status_code == 401
        # One path, named once and inside the files folder: a repeated one is read as its first by
        # the check and as its last by the route, so it's refused, as is a path outside.
        twice = "/api/files/raw?path=a.png&path=a.txt"
        assert c.get(twice).status_code == 401
        outside = tmp_path / "outside.png"
        outside.write_bytes(b"\x89PNG\r\n\x1a\n")
        assert c.get("/api/files/raw", params={"path": str(outside)}).status_code == 401
        assert c.get("/api/files/raw", params={"path": "../outside.png"}).status_code == 401
        assert c.get("/api/files/pdf/page", params={"path": str(outside)}).status_code == 401
        inside = {"path": str(paths.files / "a.png")}
        assert c.get("/api/files/raw", params=inside).status_code == 200
        # With the key, as a header or as the WebSocket's second subprotocol, it's the session.
        assert c.get("/api/workflows", headers={KEY: key}).status_code == 200
        with c.websocket_connect("/api/events", subprotocols=["jig", f"jig-session.{key}"]) as ws:
            assert ws.accepted_subprotocol == "jig"
            assert ws.receive_json()["type"] == "hello"


def test_a_session_from_before_the_key_signs_in_again(tmp_path):
    """Sessions kept before the page's key have none, which nothing pairs with."""
    store = Sessions(tmp_path / "sessions.json")
    token, key, session = store.start("a browser", "127.0.0.1")
    assert store.paired(session, key) and not store.paired(session, "")
    assert not store.paired(session, key[:-1] + ("A" if key[-1] != "A" else "B"))
    old = dataclasses.replace(session, key="")
    assert not store.paired(old, key) and not store.paired(old, "")


def test_the_key_in_the_address_reads_media_only(engine, tmp_path, clock, caplog):  # noqa: F811
    """A video's or a sound's address can't send a header: with the cookie, the key as `key=` is
    the session for a read of a picture's or media's path, wherever it is, and nothing else."""
    import logging

    paths = paths_in(tmp_path)
    with TestClient(engine()) as c:
        set_up(c, paths)
        key = c.headers.pop(KEY)
        paths.files.mkdir(parents=True, exist_ok=True)
        (paths.files / "a.txt").write_text("words")
        outside = tmp_path / "outside.mp4"
        outside.write_bytes(b"not really video")
        # Outside the files folder and not a picture: refused alone, read with the key.
        assert c.get("/api/files/raw", params={"path": str(outside)}).status_code == 401
        read = c.get("/api/files/raw", params={"path": str(outside), "key": key})
        assert read.status_code == 200 and read.content == b"not really video"
        assert read.headers["referrer-policy"] == "no-referrer"
        assert c.get("/api/files/raw", params={"path": "a.txt", "key": key}).status_code == 200
        # A wrong key, another session's or none, a key named twice: no better than the cookie's.
        for given in ({"key": "x" * 43}, {"key": ""}):
            assert (
                c.get("/api/files/raw", params={"path": str(outside), **given}).status_code == 401
            )
        twice = f"/api/files/raw?path={outside}&key={key}&key={key}"
        assert c.get(twice).status_code == 401
        # Only a read of those paths: not another endpoint, not a write, not a WebSocket.
        assert c.get("/api/workflows", params={"key": key}).status_code == 401
        assert c.get("/api/account/sessions", params={"key": key}).status_code == 401
        assert (
            c.request("PUT", "/api/files/raw", params={"path": "b.png", "key": key}).status_code
            == 401
        )
        assert c.delete("/api/files/raw", params={"path": "a.txt", "key": key}).status_code == 401
        with (
            pytest.raises(WebSocketDisconnect) as closed,
            c.websocket_connect(f"/api/events?key={key}") as ws,
        ):
            ws.receive_json()
        assert closed.value.code == 4401
        # The key isn't kept in the log, the access log's lines included.
        address = f"/api/files/raw?path=a&key={key}&b=1"
        record = logging.LogRecord(
            "uvicorn.access",
            logging.INFO,
            "",
            0,
            '%s - "%s %s HTTP/%s" %d',
            ("c", "GET", address, "1.1", 200),
            None,
        )
        for hiding in logging.getLogger("uvicorn.access").filters:
            if isinstance(hiding, logging.Filter):
                hiding.filter(record)
        assert key not in record.getMessage() and "key=…&b=1" in record.getMessage()
        assert key not in caplog.text and key not in (paths.logs / "jig.log").read_text()


def test_a_files_picture_is_the_cookies_only_in_the_files_folder(engine, tmp_path, clock):  # noqa: F811
    """Each address that reads a file by its path: the cookie alone reads one in the files folder
    and no other, which takes the key, as a header or in the address."""
    paths = paths_in(tmp_path)
    with TestClient(engine()) as c:
        set_up(c, paths)
        key = c.headers.pop(KEY)
        paths.files.mkdir(parents=True, exist_ok=True)
        inside = paths.files / "clip.mp4"
        outside = tmp_path / "away.mp4"
        inside.write_bytes(b"x")
        outside.write_bytes(b"x")
        for address in ("/api/media/thumbnail", "/api/media/frame", "/api/geometry/thumbnail"):
            # Past the gate, a file that isn't a picture is the route's to answer, not a 401.
            ok = c.get(address, params={"path": str(inside)}).status_code
            assert ok != 401, address
            assert c.get(address, params={"path": str(outside)}).status_code == 401, address
            assert c.get(address, params={"path": "../away.mp4"}).status_code == 401, address
            given = {"path": str(outside), "key": key}
            assert c.get(address, params=given).status_code != 401, address
            assert c.get(address, params={"path": str(outside), "key": "x" * 43}).status_code == 401
            twice = f"{address}?path={inside}&path={outside}"
            assert c.get(twice).status_code == 401, address
        # The pictures that go by a name, not a path, are still the cookie's.
        assert c.get("/api/media/proxies/none").status_code != 401
