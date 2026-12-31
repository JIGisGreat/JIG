"""The database's connection: the lock one engine holds, a server address, calls made at once
each as its own role, a call cancelled mid-flight, and reconnecting
(docs/architecture/database/server.md#connection-and-roles)."""

from __future__ import annotations

import asyncio
import threading
import time

from helpers import state
from test_database import add, app_client, tables

from jig.database import releases
from jig.runtimes.install import InstallError


def _until(c, status: str) -> dict:
    deadline = time.monotonic() + 30
    while (info := c.get("/api/database").json())["status"] != status:
        assert time.monotonic() < deadline, info
        time.sleep(0.05)
    return info


def test_a_second_engine_on_the_same_data_finds_the_database_busy(tmp_path):
    with app_client(tmp_path) as c:
        add(c, "notes", {"text": "x"})
        with app_client(tmp_path) as other:
            info = other.get("/api/database").json()
            assert info["status"] == "busy" and "another JIG engine" in info["error"]
            res = other.post("/api/database/list", json={"table": "notes"})
            assert res.status_code == 503 and "JIG_HOME" in res.text
        assert tables(c) == {"notes": 1}
    # Once the first has stopped, the lock is free.
    with app_client(tmp_path) as c:
        assert tables(c) == {"notes": 1}


def test_a_server_address_that_isnt_one_is_reported(tmp_path):
    with app_client(tmp_path, {"JIG_DATABASE_URL": "ftp://nowhere"}) as c:
        info = c.get("/api/database").json()
        assert info["kind"] == "server" and info["status"] == "error"
        assert "ws://" in info["error"]


def test_calls_made_at_once_each_run_as_their_own_role(tmp_path):
    """One connection, signed in per call: a read-only Query running beside writes must
    neither write nor stop them."""
    import asyncio

    with app_client(tmp_path) as c:
        ops = state(c).ops

        async def together():
            writes = [ops.create_record("notes", {"n": i}) for i in range(20)]
            reads = [ops.query_database("CREATE notes SET sneaky = true") for _ in range(20)]
            system = [ops.database.one("root", "SELECT * FROM chat") for _ in range(5)]
            return await asyncio.gather(*writes, *reads, *system)

        assert c.portal is not None
        c.portal.call(together)
        assert tables(c) == {"notes": 20}
        listed = c.post("/api/database/list", json={"table": "notes", "where": {"sneaky": True}})
        assert listed.json()["total"] == 0


def test_changing_the_setting_reconnects(tmp_path):
    with app_client(tmp_path) as c:
        add(c, "notes", {"text": "Kept"})
        put = c.put("/api/environment/JIG_DATABASE_URL", json={"value": "ftp://elsewhere"})
        assert put.status_code == 200
        assert c.post("/api/database/list", json={"table": "notes"}).status_code == 503
        assert c.get("/api/database").json()["status"] == "error"
        c.delete("/api/environment/JIG_DATABASE_URL")
        assert c.get("/api/database").json()["status"] == "ready"
        assert tables(c) == {"notes": 1}


def test_a_call_cancelled_as_its_answer_comes_leaves_the_connection_working(tmp_path, monkeypatch):
    """A call cancelled mid-flight waits for its answer, which the server goes on making, and
    the next call works. (The 1.x client stopped reading answers for good when one came for a
    call already cancelled, so every call after it waited for ever, B47.)"""
    import asyncio
    import contextlib

    from surrealdb.connections import async_ws

    with app_client(tmp_path) as c:
        ops = state(c).ops
        add(c, "notes", {"text": "Connected"})

        async def race():
            call = asyncio.ensure_future(ops.database.one("root", "RETURN 1"))
            read = vars(async_ws)["decode"]

            def decode(data, **how):
                # Cancelled just as its answer is read, before it's handed over.
                monkeypatch.setattr(async_ws, "decode", read)
                call.cancel()
                return read(data, **how)

            monkeypatch.setattr(async_ws, "decode", decode)
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await call
            return await asyncio.wait_for(ops.database.one("root", "RETURN 2"), 5)

        assert c.portal is not None
        assert c.portal.call(race) == 2


def test_a_socket_waiting_on_its_queue_still_notices_it_closed():
    """The engine stops by closing its sockets; a handler waiting for something to send must
    end then, or the engine never stops and keeps the database locked."""
    import asyncio
    from typing import cast

    from fastapi import WebSocket

    from jig.api import while_open

    class Socket:
        async def receive(self):
            await asyncio.sleep(0.05)
            return {"type": "websocket.disconnect", "code": 1012}

    async def forever():
        await asyncio.Event().wait()

    asyncio.run(asyncio.wait_for(while_open(cast(WebSocket, Socket()), forever()), 2))


def test_a_first_start_installs_the_server_in_the_background(tmp_path, monkeypatch):
    """The engine answers while SurrealDB downloads, database calls say so at once, and the
    database opens when it's done, without a call, and says so (F7h, B51)."""
    shared, release, installs = releases.installed, threading.Event(), []
    monkeypatch.setattr(releases, "installed", lambda f: shared(f) if installs[-1:] else None)

    async def install(folder):
        await asyncio.to_thread(release.wait, 30)
        installs.append(folder)
        return shared(folder)

    monkeypatch.setattr(releases, "install", install)
    try:
        with app_client(tmp_path) as c:
            assert c.get("/api/database").json()["status"] == "installing"
            events = []
            state(c).ops.listeners.add(events.append)
            res = c.post("/api/database/list", json={"table": "notes"})
            assert res.status_code == 503 and "Installing SurrealDB" in res.text
            release.set()
            deadline = time.monotonic() + 30
            # Announced when it's done, for the Database editor to read it again.
            while not any(e["what"] == "database" for e in events):
                assert time.monotonic() < deadline
                time.sleep(0.05)
            assert c.get("/api/database").json()["status"] == "ready" and len(installs) == 1
    finally:
        release.set()


def test_a_failed_install_isnt_tried_again_on_every_call(tmp_path, monkeypatch):
    """Offline, calls are told why at once rather than each downloading again, and the failure
    is announced; Try Again (`POST /api/database/retry`) tries now (F7h, B51)."""
    tries = []
    monkeypatch.setattr(releases, "installed", lambda _f: None)

    async def install(_folder):
        tries.append(1)
        raise InstallError("offline")

    monkeypatch.setattr(releases, "install", install)
    with app_client(tmp_path) as c:
        assert "offline" in _until(c, "error")["error"]
        for _ in range(3):
            res = c.post("/api/database/list", json={"table": "notes"})
            assert res.status_code == 503 and "offline" in res.text
        assert len(tries) == 1
        events = []
        state(c).ops.listeners.add(events.append)
        assert c.post("/api/database/retry").json()["status"] == "installing"
        _until(c, "error")
        assert events == [
            {"type": "changed", "what": "database", "database": "user", "action": "settled"}
        ]
        # Try Again starts the waits over: 30 seconds, then 60 after this failure.
        assert len(tries) == 2 and state(c).ops.database._wait == 60


def test_a_dropped_socket_is_signed_in_again_by_the_next_call(tmp_path):
    """The client opens a dropped socket again by itself, signed out: the next call signs in,
    as each role, rather than answering "Anonymous access not allowed"."""
    with app_client(tmp_path) as c:
        ops = state(c).ops
        add(c, "notes", {"text": "x"})

        async def dropped(between: bool):
            conn = ops.database._session.conn
            await conn.socket.close()
            if between:
                # Opened again, signed out, before the session next looks.
                await conn.connect()
            await ops.database.one("root", "SELECT * FROM chat")
            await ops.create_record("notes", {"text": "y"})
            return await ops.query_database("SELECT * FROM notes")

        assert c.portal is not None
        c.portal.call(dropped, False)
        c.portal.call(dropped, True)
        assert tables(c) == {"notes": 3}
