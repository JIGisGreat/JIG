"""A container's console and Run in Container
(docs/editors/containers/logs-and-console.md#the-console): a process run in a container through
Docker's exec API, its stream taken over after a 101, as a Terminal session of its own kind or to
its end for a node. Every request reaches the stand-in (`docker_api.py`, its exec API
`docker_exec.py`); the hijack itself is tried through httpx2's own HTTP/1.1 over an in-memory
connection, so no socket is opened."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import httpcore2
import httpx2
import pytest
from docker_api import WEB, ok
from docker_api import stand_in as stand_in
from helpers import link, node, sock, state
from test_activity import activity
from test_operations import client, doc, root, run
from test_process import read_until

from jig.containers import client as docker_client
from jig.containers import discovery, execs

SHELL = execs.SHELL


def until_event(ws, kind: str) -> dict[str, Any]:
    while (m := ws.receive()).get("text") is None or json.loads(m["text"])["type"] != kind:
        pass
    return json.loads(m["text"])


def listed(c) -> dict[str, dict[str, Any]]:
    return {t["id"]: t for t in ok(c.get("/api/terminals"))["terminals"]}


def test_a_console_runs_a_shell_in_the_container_both_ways(tmp_path, docker):
    with client(tmp_path) as c:
        made = ok(c.post("/api/containers/containers/web/console", json={"cols": 100, "rows": 30}))
        assert made["name"] == "web (container)" and made["kind"] == "container"
        assert made["container"] == {"id": WEB, "name": "web"} and made["running"]
        (e,) = docker.execs.values()
        assert e.body["Cmd"] == SHELL and e.body["Tty"] and e.body["AttachStdin"]
        assert "TERM=xterm-256color" in e.body["Env"]
        assert "User" not in e.body and "WorkingDir" not in e.body
        # Started at the area's size, and resized to it once started.
        assert e.start_body == {"Detach": False, "Tty": True, "ConsoleSize": [30, 100]}
        assert made["id"] in listed(c)

        with c.websocket_connect(f"/api/terminals/{made['id']}") as ws:
            hello = ws.receive_json()
            assert hello["type"] == "hello" and hello["container"]["name"] == "web"
            ws.send_json({"type": "input", "data": "echo marker-42\r"})
            read_until(ws, "marker-42\r\n$ ")
            ws.send_json({"type": "resize", "cols": 120, "rows": 40})
            ws.send_json({"type": "input", "data": "stty size\r"})
            read_until(ws, "40 120")
        assert (40, 120) in e.sizes and (30, 100) in e.sizes

        # Another area gets what was written before; a second console is numbered.
        with c.websocket_connect(f"/api/terminals/{made['id']}") as ws:
            ws.receive_json()
            assert "marker-42" in ws.receive()["bytes"].decode()
            again = ok(c.post("/api/containers/containers/web/console", json={}))
            assert again["name"] == "web (container).001"
            ws.send_json({"type": "input", "data": "exit 3\r"})
            assert until_event(ws, "exit")["code"] == 3
        ended = listed(c)[made["id"]]
        assert ended["running"] is False and ended["exit_code"] == 3 and not ended["stopped"]
    messages = [m.get("message", "") for m in activity(tmp_path)]
    assert "Opened web (container) (shell) in container web" in messages


def test_a_command_a_user_and_a_folder_are_asked_for(tmp_path, docker):
    with client(tmp_path) as c:
        body = {"command": "psql -U app", "user": "postgres:1000", "folder": "/srv/app"}
        made = ok(c.post("/api/containers/containers/web/console", json=body))
        assert made["shell"] == "psql" and made["cwd"] == "/srv/app" and made["user"]
        (e,) = docker.execs.values()
        assert e.body["Cmd"] == ["psql", "-U", "app"]
        assert e.body["User"] == "postgres:1000" and e.body["WorkingDir"] == "/srv/app"


def test_a_console_ends_when_its_container_stops(tmp_path, docker):
    with client(tmp_path) as c:
        made = ok(c.post("/api/containers/containers/web/console", json={}))
        with c.websocket_connect(f"/api/terminals/{made['id']}") as ws:
            ws.receive_json()
            ok(c.post("/api/containers/containers/web/stop", json={}))
            assert until_event(ws, "exit")["code"] == 137
        ended = listed(c)[made["id"]]
        assert ended["running"] is False and ended["stopped"] is True


def test_closing_a_console_closes_its_stream(tmp_path, docker):
    with client(tmp_path) as c:
        made = ok(c.post("/api/containers/containers/web/console", json={}))
        (e,) = docker.execs.values()
        with c.websocket_connect(f"/api/terminals/{made['id']}") as ws:
            ws.receive_json()
            assert ok(c.delete(f"/api/terminals/{made['id']}")) == {"ok": True}
            assert until_event(ws, "closed")
        assert e.wire is not None and e.wire.closed and not e.running
        assert made["id"] not in listed(c)
    assert "Closed web (container)" in [m.get("message", "") for m in activity(tmp_path)]


def test_a_console_into_jigs_own_container_is_a_shell_as_jig(tmp_path, docker):
    # JIG's own is allowed under the Terminal's rule: a shell there is the Terminal's shell.
    with client(tmp_path) as c:
        assert ok(c.post("/api/containers/containers/jig/console", json={}))["running"]


def test_what_a_console_is_refused(tmp_path, docker):
    with client(tmp_path) as c:
        stopped = c.post("/api/containers/containers/db/console", json={})
        assert stopped.status_code == 400 and "isn't running" in stopped.json()["detail"]
        assert c.post("/api/containers/containers/nothing/console", json={}).status_code == 404
        relative = c.post("/api/containers/containers/web/console", json={"folder": "app"})
        assert relative.status_code == 400 and "/app" in relative.json()["detail"]
        user = c.post("/api/containers/containers/web/console", json={"user": "a b"})
        assert user.status_code == 400
        assert not docker.execs and not listed(c)


def test_a_console_needs_both_the_terminals_rule_and_the_containers(tmp_path, docker):
    # Containers on beyond this machine, the Terminal not: no console.
    with client(tmp_path, {"JIG_HOST": "0.0.0.0", "JIG_CONTAINERS": "1"}) as c:
        r = c.post("/api/containers/containers/web/console", json={})
        assert r.status_code == 503 and "JIG_TERMINAL=1" in r.json()["detail"]
    # The Terminal on, containers not.
    with client(tmp_path, {"JIG_HOST": "0.0.0.0", "JIG_TERMINAL": "1"}) as c:
        r = c.post("/api/containers/containers/web/console", json={})
        assert r.status_code == 503 and "JIG_CONTAINERS=1" in r.json()["detail"]
    with client(tmp_path, {"JIG_CONTAINERS": "0"}) as c:
        assert c.post("/api/containers/containers/web/console", json={}).status_code == 503
    with client(tmp_path, {"JIG_HOST": "0.0.0.0", "JIG_TERMINAL": "1", "JIG_CONTAINERS": "1"}) as c:
        assert ok(c.post("/api/containers/containers/web/console", json={}))["running"]
    assert len(docker.execs) == 1


def inside(c, values: dict, variables: dict | None = None) -> dict[str, Any]:
    """One Run in Container's outputs: {out, err, code}, or {error}."""
    n = node("n", "system.run_in_container", values=dict(values))
    if variables:
        n["items"] = {
            "variables": [
                {"id": f"v{i}", "name": k, "type": "string"} for i, k in enumerate(variables)
            ]
        }
        n["values"].update({f"v{i}": v for i, v in enumerate(variables.values())})
    links = [
        link("n", o, "out", r)
        for o, r in (("stdout", "out"), ("stderr", "err"), ("exit_code", "code"))
    ]
    socks = [sock("out", "string"), sock("err", "string"), sock("code", "int")]
    return run(c, doc("ric", "Run in Container", root([n], links, socks)))["outputs"]


def test_run_in_container_gives_its_output_and_exit_code(tmp_path, docker):
    with client(tmp_path) as c:
        got = inside(c, {"container": "web", "command": "echo hello 'two words'"})
        assert got == {"out": "hello two words\n", "err": "", "code": 0}
        (e,) = docker.execs.values()
        assert e.body["Cmd"] == ["echo", "hello", "two words"] and not e.body["Tty"]
        assert not e.body["AttachStdin"] and e.start_body == {"Detach": False, "Tty": False}

        values = {
            "container": "web",
            "command": "echo",
            "arguments": ["$HOME", "a b"],
            "folder": "/srv",
            "user": "1000",
        }
        assert inside(c, values, {"MODE": "secret-value"})["out"] == "$HOME a b\n"
        e = list(docker.execs.values())[-1]
        assert e.body["Env"] == [e.mark, "MODE=secret-value"] and e.mark
        assert e.body["WorkingDir"] == "/srv" and e.body["User"] == "1000"

        line = {"container": "web", "command": "ls | wc -l", "shell": True, "arguments": [1]}
        assert inside(c, line)["out"] == "sh ran: ls | wc -l with ['1']\n"
        assert list(docker.execs.values())[-1].body["Cmd"][:2] == ["/bin/sh", "-c"]

        failing: dict[str, Any] = {"container": "web", "command": "fail"}
        assert inside(c, failing) == {"error": "the command exited with 3: it broke"}
        failing["fail_on_error"] = False
        assert inside(c, failing) == {"out": "partly\n", "err": "it broke\n", "code": 3}
    messages = [m.get("message", "") for m in activity(tmp_path)]
    assert "Ran “echo” in container web, which exited with 0" in messages
    assert "secret-value" not in json.dumps(activity(tmp_path))


def test_run_in_container_keeps_10_mb_and_stops_waiting(tmp_path, docker):
    with client(tmp_path) as c:
        ops = state(c).ops
        flood = c.portal.call(ops.run_in_container, "web", "flood")  # type: ignore[union-attr]
        assert len(flood.stdout) == execs.MAX_OUTPUT and flood.cut == ["stdout"]
        assert flood.stdout.endswith("y")
        said = inside(c, {"container": "web", "command": "sleep 100", "timeout": 0.2})["error"]
        assert said.endswith("the command took longer than 0.2 s, so JIG ended it")
        e = list(docker.execs.values())[-1]
        assert e.wire is not None and e.wire.closed


def test_run_in_container_is_refused_what_it_cant_run(tmp_path, docker):
    with client(tmp_path) as c:
        assert "isn't running" in inside(c, {"container": "db"})["error"]
        assert "no container" in inside(c, {"container": "nothing"})["error"]
        bad = inside(c, {"container": "web"}, {"NOT A NAME": "x"})
        assert "isn't an environment" in bad["error"]
        assert "/app" in inside(c, {"container": "web", "folder": "srv"})["error"]
    with client(tmp_path, {"JIG_HOST": "0.0.0.0"}) as c:
        assert "JIG_CONTAINERS=1" in inside(c, {"container": "web"})["error"]
    assert not docker.execs


class Wire(httpcore2.AsyncNetworkStream):
    """A connection to the daemon in memory: the request read as HTTP/1.1, answered 101 with
    the first output in the same read, then each write echoed back."""

    def __init__(self) -> None:
        self.inbox: asyncio.Queue[bytes] = asyncio.Queue()
        self.sent = bytearray()
        self.upgraded = False
        self.closed = False

    async def read(self, max_bytes: int, timeout: float | None = None) -> bytes:
        return await self.inbox.get()

    async def write(self, buffer: bytes, timeout: float | None = None) -> None:
        if not buffer:  # as httpcore's own streams, an empty write sends nothing
            return
        if self.upgraded:
            self.inbox.put_nowait(b"" if buffer == b"bye" else b"echo:" + buffer)
            return
        self.sent += buffer
        head, _, body = bytes(self.sent).partition(b"\r\n\r\n")
        if b"Content-Length: 27" in head and len(body) == 27:
            self.upgraded = True
            self.inbox.put_nowait(
                b"HTTP/1.1 101 UPGRADED\r\nContent-Type: application/vnd.docker.raw-stream\r\n"
                b"Connection: Upgrade\r\nUpgrade: tcp\r\n\r\n$ "
            )

    async def aclose(self) -> None:
        self.closed = True


def test_the_stream_is_taken_over_after_a_101_through_httpx2(monkeypatch):
    wire = Wire()

    class Backend(httpcore2.AsyncNetworkBackend):
        async def connect_unix_socket(self, path, timeout=None, socket_options=None):
            return wire

    async def main() -> None:
        transport = httpx2.AsyncHTTPTransport(uds="/nowhere/docker.sock")
        transport._pool._network_backend = Backend()  # type: ignore[attr-defined]
        socket = discovery.Socket("/nowhere/docker.sock", "docker", [])
        async with httpx2.AsyncClient(transport=transport, base_url="http://docker") as http:
            api = docker_client.Api(socket, http)
            async with execs.attach(api, "e" * 64, "web", True) as stream:
                assert await execs.read(stream) == b"$ "  # read with the headers
                await stream.write(b"ls\r")
                assert await execs.read(stream) == b"echo:ls\r"
                await stream.write(b"bye")
                assert await execs.read(stream) == b""
        head = bytes(wire.sent).split(b"\r\n\r\n")[0]
        assert head.startswith(b"POST /exec/" + b"e" * 64 + b"/start HTTP/1.1")
        assert b"Upgrade: tcp" in head and b"Connection: Upgrade" in head
        assert wire.closed

    asyncio.run(main())


@pytest.mark.parametrize("status", [404, 409])
def test_a_start_not_upgraded_is_refused(status, docker):
    async def main() -> None:
        socket = discovery.Socket("/var/run/docker.sock", "docker", [])
        answer = httpx2.Response(status, json={"message": "No such exec instance"})
        transport = httpx2.MockTransport(lambda request: answer)
        async with httpx2.AsyncClient(transport=transport, base_url="http://docker") as http:
            api = docker_client.Api(socket, http)
            wanted = docker_client.Missing if status == 404 else docker_client.Refused
            with pytest.raises(wanted, match="web couldn't run it: No such exec instance"):
                async with execs.attach(api, "e" * 64, "web", True):
                    pass

    asyncio.run(main())
