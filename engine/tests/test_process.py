"""The Terminal and Run Command, sharing `process/` (docs/editors/terminal.md).
Sudo is tested against a stand-in `sudo` on PATH that asks the askpass helper as the real one
does, so no password is ever tried on the machine running the tests."""

import json
import os
import stat
import time

import pytest
from fastapi.testclient import TestClient
from helpers import link, node, sock
from test_activity import activity
from test_operations import doc, root, run

from jig import process
from jig.app import create_app
from jig.paths import Paths

FAKE_SUDO = """#!/bin/sh
# Like sudo: -n fails without a ticket; -A runs $SUDO_ASKPASS for the password.
if [ "$1" = "-n" ]; then echo "sudo: a password is required" >&2; exit 1; fi
shift 2
pw=$("$SUDO_ASKPASS") || { echo "sudo: no password was provided" >&2; exit 1; }
if again=$("$SUDO_ASKPASS"); then echo "asked twice" >&2; exit 2; fi
[ "$pw" = "hunter2" ] || { echo "sudo: 1 incorrect password attempt" >&2; exit 1; }
unset JIG_SUDO_PASSWORD SUDO_ASKPASS
exec "$@"
"""


def client(tmp_path, **environ: str) -> TestClient:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    sudo = bin_dir / "sudo"
    sudo.write_text(FAKE_SUDO)
    sudo.chmod(sudo.stat().st_mode | stat.S_IXUSR)
    env = {"PATH": f"{bin_dir}:{os.environ['PATH']}", "SHELL": "/bin/sh", **environ}
    return TestClient(
        create_app(static_dir=tmp_path, paths=Paths.under(tmp_path), environ=env, log_stderr=False)
    )


def command(c: TestClient, values: dict, items: list | None = None, folder: bool = False) -> dict:
    """Run one Run Command; outputs are {out, err, code}, with {folder} if asked, or {error}."""
    n = node("n", "system.run_command", values=values)
    if items:
        n["items"] = {
            "variables": [{"id": i, "name": name, "type": "string"} for i, name, _ in items]
        }
        n["values"].update({i: v for i, _, v in items})
    d = doc(
        "cmd",
        "Commands",
        root(
            [n],
            [
                link("n", "stdout", "out", "out"),
                link("n", "stderr", "out", "err"),
                link("n", "exit_code", "out", "code"),
                *([link("n", "folder", "out", "folder")] if folder else []),
            ],
            [
                sock("out", "string"),
                sock("err", "string"),
                sock("code", "int"),
                *([sock("folder", "string")] if folder else []),
            ],
        ),
    )
    return run(c, d)


def read_until(ws, text: str) -> str:
    seen = b""
    while text.encode() not in seen:
        message = ws.receive()
        if message.get("bytes"):
            seen += message["bytes"]
    return seen.decode(errors="replace")


def test_command_lines():
    assert process.command_line("ls -la 'my folder'", ["x y"], False) == [
        "ls",
        "-la",
        "my folder",
        "x y",
    ]
    assert process.command_line("echo $1 | wc -c", ["hi"], True) == [
        "/bin/sh",
        "-c",
        "echo $1 | wc -c",
        "sh",
        "hi",
    ]
    with pytest.raises(process.CommandError):
        process.command_line("  ", [], False)
    with pytest.raises(process.CommandError):
        process.command_line("echo 'unclosed", [], False)


def test_run_command_outputs_what_the_program_wrote(tmp_path):
    with client(tmp_path) as c:
        r = command(c, {"command": "cat", "stdin": "from input\n"})
        assert r["outputs"] == {"out": "from input\n", "err": "", "code": 0}
        r = command(c, {"command": "echo out; echo err >&2; exit 3", "shell": True, "timeout": 0.0})
        assert r["outputs"] == {"out": "out\n", "err": "err\n", "code": 3}
        # Arguments pass as they are, spaces and all.
        r = command(c, {"command": "printf %s|", "arguments": ["a b", "c"]})
        assert r["outputs"]["out"] == "a b|c|"
        # It runs in the files folder, or a folder in it.
        (tmp_path / "files" / "sub").mkdir(parents=True)
        assert command(c, {"command": "pwd"})["outputs"]["out"].strip() == str(tmp_path / "files")
        r = command(c, {"command": "pwd", "folder": "sub"}, folder=True)
        assert r["outputs"]["out"].strip() == str(tmp_path / "files" / "sub")
        # Folder is where it ran, to link to the next step's (B35).
        assert r["outputs"]["folder"] == str(tmp_path / "files" / "sub")
        r = command(c, {"command": "pwd", "folder": "missing"})
        assert "doesn't exist" in r["outputs"]["error"]
        assert (
            "no program named" in command(c, {"command": "no-such-program-x"})["outputs"]["error"]
        )


def test_run_command_streams_and_fails_on_error_when_asked(tmp_path):
    with client(tmp_path) as c:
        body = c.post(
            "/api/run",
            json={
                "workflow": doc(
                    "cmd",
                    "Commands",
                    root(
                        [
                            node(
                                "n",
                                "system.run_command",
                                values={"command": "echo one; echo two >&2", "shell": True},
                            )
                        ],
                        [link("n", "exit_code", "out", "code")],
                        [sock("code", "int")],
                    ),
                )
            },
        ).json()
        streamed = ""
        with c.websocket_connect(f"/api/runs/{body['run']}") as ws:
            while (e := ws.receive_json())["type"] != "done":
                if e["type"] == "node_stream":
                    streamed += e["text"]
        assert "one\n" in streamed and "two\n" in streamed
        r = command(c, {"command": "echo broke >&2; exit 4", "shell": True, "fail_on_error": True})
        assert "exited with 4: broke" in r["outputs"]["error"]


def test_variables_reach_the_command_but_not_the_log(tmp_path):
    with client(tmp_path) as c:
        r = command(
            c,
            {"command": "echo ${#GREETING}", "shell": True},
            items=[("it1", "GREETING", "s3cret-value")],
        )
        assert r["outputs"]["out"] == "12\n"
        assert "s3cret-value" not in (tmp_path / "logs" / "activity.jsonl").read_text()
        r = command(c, {"command": "true"}, items=[("it1", "NOT A NAME", "x")])
        assert "variable 'NOT A NAME'" in r["outputs"]["error"]


def test_timeouts_and_cancelling_stop_the_program(tmp_path):
    with client(tmp_path) as c:
        started = time.monotonic()
        r = command(c, {"command": "sleep 30", "timeout": 0.5})
        assert "took longer than 0.5 s" in r["outputs"]["error"]
        assert time.monotonic() - started < 10

        marker = tmp_path / "files" / "started"
        d = doc(
            "cmd",
            "Commands",
            root(
                [
                    node(
                        "n",
                        "system.run_command",
                        values={"command": f"touch {marker}; sleep 30", "shell": True},
                    )
                ],
                [link("n", "exit_code", "out", "code")],
                [sock("code", "int")],
            ),
        )
        body = c.post("/api/run", json={"workflow": d}).json()
        while not marker.exists():
            time.sleep(0.05)
        c.post(f"/api/runs/{body['run']}/cancel")
        with c.websocket_connect(f"/api/runs/{body['run']}") as ws:
            while (e := ws.receive_json())["type"] != "done":
                pass
        assert e["status"] == "cancelled"
        assert time.monotonic() - started < 15


def test_sudo_takes_its_password_from_a_variable(tmp_path):
    with client(tmp_path, SUDO_PASSWORD="hunter2", WRONG="nope") as c:
        # The command runs, and doesn't get the variable holding the password.
        r = command(
            c,
            {
                "command": "echo ${SUDO_PASSWORD-gone} ${JIG_SUDO_PASSWORD-gone}",
                "shell": True,
                "sudo": True,
                "password_variable": "SUDO_PASSWORD",
            },
        )
        assert r["outputs"] == {"out": "gone gone\n", "err": "", "code": 0}
        # A wrong password is tried once: the helper doesn't answer twice.
        r = command(c, {"command": "true", "sudo": True, "password_variable": "WRONG"})
        assert r["outputs"]["code"] == 1 and "incorrect password" in r["outputs"]["err"]
        # Without a password, sudo mustn't need one.
        r = command(c, {"command": "true", "sudo": True})
        assert r["outputs"]["code"] == 1 and "password is required" in r["outputs"]["err"]
        r = command(c, {"command": "true", "sudo": True, "password_variable": "UNSET"})
        assert "UNSET isn't set" in r["outputs"]["error"]
        # The password variable is only read with Sudo on.
        r = command(c, {"command": "true", "password_variable": "SUDO_PASSWORD"})
        assert r["outputs"]["code"] == 0
    logged = (tmp_path / "logs" / "activity.jsonl").read_text()
    assert "hunter2" not in logged
    ran = [e for e in activity(tmp_path) if "Ran “echo” with sudo" in e.get("message", "")]
    assert ran and ran[0]["by"]["kind"] == "run"


def test_a_terminal_runs_a_shell_and_keeps_its_output(tmp_path):
    with client(tmp_path) as c:
        assert c.get("/api/terminals").json()["available"] is True
        term = c.post("/api/terminals", json={"cols": 100, "rows": 30}).json()
        assert term["name"] == "Terminal" and term["cwd"] == str(tmp_path / "files")
        second = c.post("/api/terminals", json={}).json()
        assert second["name"] == "Terminal.001"

        with c.websocket_connect(f"/api/terminals/{term['id']}") as ws:
            assert ws.receive_json()["type"] == "hello"
            ws.send_json({"type": "input", "data": "stty size; echo marker-$((6*7))\n"})
            out = read_until(ws, "marker-42")
            assert "30 100" in out
            ws.send_json({"type": "resize", "cols": 120, "rows": 40})
            ws.send_json({"type": "input", "data": "mkdir -p inner && cd inner && stty size\n"})
            assert "40 120" in read_until(ws, "40 120")
            if os.path.exists("/proc/self/cwd"):
                while (m := ws.receive()).get("text") is None or json.loads(m["text"])[
                    "type"
                ] != "cwd":
                    pass
                assert json.loads(m["text"])["cwd"] == str(tmp_path / "files" / "inner")

        # Another area connecting gets what was written before.
        with c.websocket_connect(f"/api/terminals/{term['id']}") as ws:
            assert ws.receive_json()["type"] == "hello"
            assert "marker-42" in ws.receive()["bytes"].decode()
            # QA-22: the backlog's end, until which the area answers none of its queries.
            assert ws.receive_json()["type"] == "replayed"
            ws.send_json({"type": "clear"})
            assert ws.receive_json()["type"] == "clear"
            ws.send_json({"type": "input", "data": "exit 5\n"})
            while (m := ws.receive()).get("text") is None or json.loads(m["text"])[
                "type"
            ] != "exit":
                pass
            assert json.loads(m["text"])["code"] == 5

        listed = {t["id"]: t for t in c.get("/api/terminals").json()["terminals"]}
        assert listed[term["id"]]["running"] is False and listed[second["id"]]["running"]
        assert c.delete(f"/api/terminals/{second['id']}").json() == {"ok": True}
        assert c.delete(f"/api/terminals/{second['id']}").status_code == 404
    messages = [e.get("message", "") for e in activity(tmp_path)]
    assert any(m.startswith("Opened Terminal (sh)") for m in messages)
    assert "Closed Terminal.001" in messages


def test_a_terminal_prompt_shows_its_folder(tmp_path):
    # 0ccd: sh's own prompt is "$ ", so where you are showed only in the header; it's
    # `user@jig:folder`, styled.
    with client(tmp_path) as c:
        term = c.post("/api/terminals", json={}).json()
        with c.websocket_connect(f"/api/terminals/{term['id']}") as ws:
            ws.receive_json()
            read_until(ws, f"{tmp_path / 'files'}\x1b[0m $ ")
            ws.send_json({"type": "input", "data": "mkdir -p inner && cd inner\n"})
            read_until(ws, f"{tmp_path / 'files' / 'inner'}\x1b[0m $ ")
    with client(tmp_path, PS1="mine> ") as c:
        term = c.post("/api/terminals", json={}).json()
        with c.websocket_connect(f"/api/terminals/{term['id']}") as ws:
            ws.receive_json()
            read_until(ws, "mine> ")


def test_only_jig_pages_can_connect_to_a_terminal(tmp_path):
    """The same rules as every request (access.py, tested in test_access.py), on the socket."""
    from starlette.websockets import WebSocketDisconnect

    with client(tmp_path, JIG_ALLOWED_HOSTS="jig.example.com") as c:
        term = c.post("/api/terminals", json={}).json()
        url = f"/api/terminals/{term['id']}"
        refused = [
            {"origin": "https://evil.example"},  # another site's page
            # A site whose name resolves to this machine (DNS rebinding): Origin and Host agree.
            {"origin": "http://evil.example:8730", "host": "evil.example:8730"},
            # A listed name over HTTPS, with no proxy saying so (test_access.py).
            {"origin": "https://jig.example.com", "host": "127.0.0.1:8730"},
        ]
        for headers in refused:
            with pytest.raises(WebSocketDisconnect) as e, c.websocket_connect(url, headers=headers):
                pass
            assert e.value.code == 4403
        allowed = [
            {"origin": "http://localhost:5199", "host": "localhost:5199"},  # the dev server
            # Behind a domain name, whether or not the proxy passes the name on as Host.
            {"origin": "http://jig.example.com", "host": "jig.example.com"},
            {"origin": "http://jig.example.com", "host": "127.0.0.1:8730"},
        ]
        for headers in allowed:
            with c.websocket_connect(url, headers=headers) as ws:
                assert ws.receive_json()["type"] == "hello"


def test_the_terminal_is_off_when_listening_beyond_this_machine(tmp_path):
    with client(tmp_path, JIG_HOST="0.0.0.0") as c:
        listed = c.get("/api/terminals").json()
        assert listed["available"] is False and "JIG_TERMINAL=1" in listed["why"]
        assert listed["why_said"]["values"] == {"host": "0.0.0.0", "setting": "JIG_TERMINAL"}
        assert c.post("/api/terminals", json={}).status_code == 400
    with client(tmp_path, JIG_HOST="0.0.0.0", JIG_TERMINAL="1") as c:
        assert c.get("/api/terminals").json()["available"] is True
    assert process.terminal_allowed({"JIG_HOST": "::1"}) == (True, None)
    assert process.terminal_allowed({"JIG_HOST": "localhost"}) == (True, None)


def test_the_terminal_goes_by_the_address_bound_not_one_saved(tmp_path):
    from jig.environment import Environment, InvalidVariable

    # A loopback address saved in Preferences isn't where it listens.
    (tmp_path / "config").mkdir(exist_ok=True)
    settings = Paths.under(tmp_path).settings
    settings.write_text('{"environment": {"JIG_HOST": "127.0.0.1", "JIG_PORT": "1"}}')
    with client(tmp_path, JIG_HOST="0.0.0.0") as c:
        assert c.get("/api/terminals").json()["available"] is False
    assert "127.0.0.1" not in settings.read_text() and "JIG_PORT" not in settings.read_text()
    env = Environment(tmp_path / "other.json", {"JIG_HOST": "0.0.0.0"})
    for name in ("JIG_HOST", "JIG_PORT"):
        with pytest.raises(InvalidVariable, match="system's environment"):
            env.set(name, "127.0.0.1")
        with pytest.raises(InvalidVariable):
            env.remove(name)
        assert env.describe(name)["system_only"]


def test_suggested_variables_are_names_only(tmp_path):
    with client(tmp_path, SUDO_PASSWORD="hunter2") as c:
        items = c.get("/api/suggest/variables").json()["items"]
        assert {"value": "SUDO_PASSWORD", "label": "SUDO_PASSWORD"} in items
        assert "hunter2" not in json.dumps(items)
