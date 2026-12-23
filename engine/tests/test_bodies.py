"""How big a request's body may be (docs/architecture/deployment/access.md#request-sizes): small
before signing in, read as it comes so an endless body is cut off, and larger where a file is
sent. Each limit is tried with a small body over a lowered one."""

from __future__ import annotations

import asyncio
import inspect

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from test_sessions import clock, engine, paths_in, set_up  # noqa: F401  (fixtures)

from jig import bodies
from jig.app import create_app
from jig.paths import Paths


@pytest.fixture
def small(monkeypatch):
    monkeypatch.setattr(bodies, "MOST_OPEN", 100)
    monkeypatch.setattr(bodies, "MOST_BODY", 1000)
    monkeypatch.setattr(bodies, "MOST_UPLOAD", 5000)


def test_before_signing_in_a_body_is_small(engine, small):  # noqa: F811
    with TestClient(engine()) as c:
        sign_in = {"username": "x" * 200, "password": "p", "code": "000000"}
        r = c.post("/api/account/sign-in", json=sign_in)
        assert r.status_code == 413 and "at most 100 bytes" in r.json()["detail"]
        # Sent in chunks, with no length given, it's cut off too.
        chunks = (b'{"setup_code": "' + b"x" * 50 for _ in range(5))
        r = c.post("/api/account/setup/code", content=chunks)
        assert r.status_code == 413


def test_signed_in_a_body_is_limited_and_a_file_more(tmp_path, small):
    c = TestClient(create_app(paths=Paths.under(tmp_path), environ={}, log_stderr=False))
    assert c.put("/api/files/text", json={"path": "a.txt", "text": "x" * 2000}).status_code == 413
    assert c.put("/api/files/text", json={"path": "a.txt", "text": "x" * 500}).status_code == 200
    r = c.put("/api/files/raw", params={"path": "b.bin"}, content=b"x" * 3000)
    assert r.status_code == 200
    r = c.put("/api/files/raw", params={"path": "c.bin"}, content=b"x" * 6000)
    assert r.status_code == 413 and not (tmp_path / "files" / "c.bin").exists()
    # An import's file is written as it comes, never held: its own limit, not this one.
    r = c.post("/api/import/upload", params={"name": "a.jig"}, content=b"x" * 6000)
    assert r.status_code == 200


def test_an_endless_body_is_cut_off_at_the_limit(small):
    """Read as it comes: the endpoint is answered 413 once past the limit, and no more is read."""
    read = 0

    async def endless():
        nonlocal read
        read += 1
        return {"type": "http.request", "body": b"x" * 64, "more_body": True}

    async def app(scope, receive, send):
        while True:  # an endpoint reading its whole body
            await receive()

    sent: list[dict] = []

    async def send(message):
        sent.append(message)

    scope = {"type": "http", "method": "POST", "path": "/api/account/sign-in", "headers": []}
    asyncio.run(bodies.limited(app)(scope, endless, send))
    assert sent[0]["status"] == 413 and read == 2
    # A length said up front over it is refused before any is read.
    read = 0
    headers = [(b"content-length", b"99999999999")]
    asyncio.run(bodies.limited(app)({**scope, "headers": headers}, endless, send))
    assert read == 0 and sent[2]["status"] == 413


def test_every_endpoint_that_reads_a_body_itself_is_listed(tmp_path):
    """An endpoint taking a file's bytes is in `UPLOADS` or `STREAMED`, or it's held to the JSON
    limit; and the open ones are setup's, sign-in's and the first-start notice's."""
    app = create_app(paths=Paths.under(tmp_path), environ={}, log_stderr=False)
    listed = bodies.UPLOADS | bodies.STREAMED
    for route in app.routes:
        if not isinstance(route, APIRoute):
            continue
        source = inspect.getsource(route.endpoint)
        if "request.body()" in source or "request.stream()" in source:
            for method in route.methods or ():
                assert (method, route.path) in listed, route.path
    assert {p for _, p in bodies.OPENED} == {
        "/api/account/sign-in",
        "/api/account/setup/code",
        "/api/account/setup/authenticator",
        "/api/account/setup",
        "/api/notice",
    }
