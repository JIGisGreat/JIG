"""What a process run in a container leaves running, ended
(docs/editors/containers/logs-and-console.md#ending-what-runs), a container with no shell said
plainly (#no-shell), and the Run tab's runs in the background (#the-run-tab). Every request reaches
the stand-in (`docker_api.py`, its exec API `docker_exec.py`, which runs `ending.SCRIPT` as signals
to the execs its token marks)."""

from __future__ import annotations

import asyncio
from typing import Any

import pytest
from docker_api import WEB, ok
from docker_api import stand_in as stand_in
from helpers import make_ops, state
from test_activity import activity
from test_container_console import inside, listed
from test_container_watch import soon
from test_operations import client
from test_process import read_until

from jig.containers import ending, execs
from jig.operations import container_runs


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    monkeypatch.setattr(ending, "GRACE", 0.3)
    monkeypatch.setattr(ending, "KILL_WAIT", 0.3)
    monkeypatch.setattr(ending, "EOF_WAIT", 0.2)
    monkeypatch.setattr(container_runs, "FLUSH", 0.01)


def console(c, typed: str, user: str = "") -> dict[str, Any]:
    body = {"user": user} if user else {}
    made = ok(c.post("/api/containers/containers/web/console", json=body))
    with c.websocket_connect(f"/api/terminals/{made['id']}") as ws:
        ws.receive_json()
        ws.send_json({"type": "input", "data": f"{typed}\r"})
        read_until(ws, typed)
    return made


def closed_note(tmp_path, c, made: dict[str, Any]) -> str:
    ok(c.delete(f"/api/terminals/{made['id']}"))
    return next(
        m["message"]
        for m in reversed(activity(tmp_path))
        if m.get("message", "").startswith("Closed")
    )


def test_closing_a_console_at_its_prompt_signals_nothing(tmp_path, docker):
    with client(tmp_path) as c:
        made = console(c, "echo hi")
        assert closed_note(tmp_path, c, made) == "Closed web (container)"
    (e,) = docker.execs.values()
    assert e.mark.startswith(f"{execs.MARK}=") and not docker.signals and e.exit_code == 0


def test_what_runs_on_when_a_console_closes_is_ended(tmp_path, docker):
    with client(tmp_path) as c:
        made = console(c, "tail -f /var/log/app.log")
        said = closed_note(tmp_path, c, made)
        assert said == "Closed web (container), ending what still ran in it"
        e = next(e for e in docker.execs.values() if e.tty)
        assert docker.signals == [(e.pid, "TERM")] and e.exit_code == 143
        # The script ran as the console's own user (the image's), with the token as its
        # argument, never in its environment; finding it, root wasn't asked.
        script = [x for x in docker.execs.values() if not x.tty]
        assert script and all("User" not in x.body and not x.mark for x in script)
        assert set(docker.scripts) == {""}

        made = console(c, "stubborn")
        said = closed_note(tmp_path, c, made)
        assert said.endswith(", killing what still ran in it, which didn't end when asked")
        assert [s for _, s in docker.signals[1:]][-1] == "KILL"

        made = console(c, "unkillable")
        said = closed_note(tmp_path, c, made)
        assert "couldn't be ended, and may still be running" in said


def test_the_script_runs_as_the_processes_user_and_as_root_only_failing_that(tmp_path, docker):
    # Root without CAP_SYS_PTRACE can't read another user's environments.
    docker.root_blind = True
    with client(tmp_path) as c:
        made = console(c, "tail -f /var/log/app.log", user="app")
        said = closed_note(tmp_path, c, made)
        assert said == "Closed web (container), ending what still ran in it"
        assert docker.scripts == ["app"] and docker.signals[-1][1] == "TERM"

        # It changed user (as su does): the user finds nothing, so root is asked.
        docker.scripts.clear()
        made = console(c, "tail -f /var/log/app.log", user="app")
        e = next(e for e in docker.execs.values() if e.tty and e.running)
        e.runs_as = "0"
        said = closed_note(tmp_path, c, made)
        assert said == "Closed web (container), ending what still ran in it"
        assert docker.scripts[:2] == ["app", "0"] and e.exit_code == 143

        # The user's script can't start: root is asked.
        docker.scripts.clear()
        made = console(c, "tail -f /var/log/app.log", user="app")
        e = next(e for e in docker.execs.values() if e.tty and e.running)
        e.runs_as = "0"
        docker.no_user.add("app")
        said = closed_note(tmp_path, c, made)
        assert said == "Closed web (container), ending what still ran in it"
        assert docker.scripts == ["0"] and e.exit_code == 143
        docker.no_user.clear()

        # Neither can see it: said to be left, never claimed ended.
        made = console(c, "tail -f /var/log/app.log", user="app")
        e = next(e for e in docker.execs.values() if e.tty and e.running)
        e.runs_as = "other"
        said = closed_note(tmp_path, c, made)
        assert "couldn't be ended, and may still be running" in said and e.running


def test_run_in_container_past_its_timeout_is_ended(tmp_path, docker):
    with client(tmp_path) as c:
        said = inside(c, {"container": "web", "command": "sleep 100", "timeout": 0.2})["error"]
        assert said.endswith("the command took longer than 0.2 s, so JIG ended it")
        sleeper = next(e for e in docker.execs.values() if e.body["Cmd"][0] == "sleep")
        assert sleeper.exit_code == 143 and docker.signals == [(sleeper.pid, "TERM")]
        said = inside(c, {"container": "web", "command": "unkillable", "timeout": 0.2})["error"]
        assert "couldn't end it, so it may still be running in web" in said


def test_a_container_with_no_shell_says_so(tmp_path, docker):
    docker.no_shell.add(WEB)
    with client(tmp_path) as c:
        rows = {r["name"]: r for r in ok(c.get("/api/containers/containers"))["items"]}
        assert rows["web"]["shell"] is False and rows["jig"]["shell"] is True
        assert rows["db"]["shell"] is None  # not running: not asked
        assert ok(c.get("/api/containers/containers/web"))["shell"] is False
        # Asked once while it runs.
        assert sum("archive" in s for s in docker.seen) == 2

        r = c.post("/api/containers/containers/web/console", json={})
        assert r.status_code == 400 and "web has no shell" in r.json()["detail"]
        assert "use Run" in r.json()["detail"] and not docker.execs
        # A program of its own runs, as Run does.
        assert ok(c.post("/api/containers/containers/web/console", json={"command": "app"}))

        line = inside(c, {"container": "web", "command": "ls | wc -l", "shell": True})["error"]
        assert "web has no shell" in line and "turn Shell off" in line
        assert inside(c, {"container": "web", "command": "echo direct"})["out"] == "direct\n"
        said = inside(c, {"container": "web", "command": "sleep 9", "timeout": 0.2})["error"]
        assert "web has no shell to end it with, so it may still be running there" in said
        assert not docker.signals


def test_a_removed_container_is_forgotten_by_the_shells_asked(tmp_path, docker):
    with client(tmp_path) as c:
        ok(c.get("/api/containers/containers"))
        shells = state(c).ops._container_shells
        assert WEB in shells.known
        del docker.containers[WEB]
        ok(c.get("/api/containers/containers"))
        assert WEB not in shells.known and shells.known


def test_a_start_refused_for_want_of_a_shell_is_said_plainly(tmp_path, docker):
    # Asked before the image lost its shell: the start fails as runc says, said plainly.
    with client(tmp_path) as c:
        ok(c.get("/api/containers/containers"))
        docker.no_shell.add(WEB)
        made = ok(c.post("/api/containers/containers/web/console", json={}))
        with c.websocket_connect(f"/api/terminals/{made['id']}") as ws:
            ws.receive_json()
            text = read_until(ws, "use Run")
            assert "OCI runtime" not in text and "web has no shell (/bin/sh" in text
        assert listed(c)[made["id"]]["running"] is False

        line = inside(c, {"container": "web", "command": "ls", "shell": True})
        assert "web has no shell" in line["error"] and "OCI" not in line["error"]


def runs(seen: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [e["container_run"] for e in seen if "container_run" in e]


def test_the_run_tab_streams_a_run_and_stops_one(tmp_path, docker):
    ops = make_ops(tmp_path)
    seen: list[dict[str, Any]] = []
    ops.listeners.add(seen.append)

    async def go():
        ops.start_container_run("web", "fail", "run-one")
        await soon(lambda: any(r.get("step") for r in runs(seen)))
        out = [p for r in runs(seen) for p in r.get("out", [])]
        assert out == [["stdout", "partly\n"], ["stderr", "it broke\n"]]
        end = runs(seen)[-1]
        assert end["id"] == "run-one" and end["step"] == "done" and end["exit_code"] == 3
        assert end["duration_ms"] >= 0 and end["cut"] == [] and end["ending"] == ""

        ops.start_container_run("web", "sleep 100", "run-two")
        await soon(
            lambda: any(e.body["Cmd"][0] == "sleep" and e.running for e in docker.execs.values())
        )
        with pytest.raises(Exception, match="going already"):
            ops.start_container_run("web", "echo", "run-two")
        ops.stop_container_run("run-two")
        await soon(lambda: runs(seen)[-1].get("step") == "stopped")
        assert runs(seen)[-1]["ending"] == ending.ENDED and ops._container_runs == {}

        ops.start_container_run("web", "sleep 1", "run-three", timeout=0.2)
        await soon(lambda: runs(seen)[-1].get("step") == "timeout")
        assert "so JIG ended it" in runs(seen)[-1]["error"]

        ops.start_container_run("db", "echo", "run-four")
        await soon(lambda: runs(seen)[-1].get("step") == "failed")
        assert "isn't running" in runs(seen)[-1]["error"]
        with pytest.raises(Exception, match="isn't a run's id"):
            ops.start_container_run("web", "echo", "a b")

    asyncio.run(go())


def bad(timeout: float, run: str = "abcdef3") -> dict:
    return {"id": run, "command": "ls", "timeout": timeout}


def test_the_run_tabs_timeout_is_capped_by_its_preference(tmp_path, docker):
    """At most Longest Run Timeout (`JIG_CONTAINER_RUN_MOST`), a day unset; 0 for no cap."""
    runs = "/api/containers/containers/web/runs"
    for most, over, under in (("", 86401, 86400), ("100", 101, 100), ("0", None, 10**9)):
        with client(tmp_path, {"JIG_CONTAINER_RUN_MOST": most} if most else {}) as c:
            if over is not None:
                r = c.post(runs, json=bad(over))
                assert r.status_code == 400
                assert "JIG_CONTAINER_RUN_MOST" in r.text
                assert f"at most {over - 1} seconds" in r.text
            assert ok(c.post(runs, json=bad(under, "abcdef4")))["id"] == "abcdef4"


def test_the_run_tabs_endpoints(tmp_path, docker):
    with client(tmp_path) as c:
        body = {"id": "abcdef1", "command": "sleep 100"}
        assert ok(c.post("/api/containers/containers/web/runs", json=body))["id"] == "abcdef1"
        assert ok(c.post("/api/containers/runs/abcdef1/stop", json={})) == {"id": "abcdef1"}
        assert c.post("/api/containers/runs/nothing/stop", json={}).status_code == 400
        assert c.post("/api/containers/containers/web/runs", json=bad(-1)).status_code == 422
    with client(tmp_path, {"JIG_HOST": "0.0.0.0"}) as c:
        r = c.post("/api/containers/containers/web/runs", json={"id": "abcdef2", "command": "ls"})
        assert r.status_code == 503
