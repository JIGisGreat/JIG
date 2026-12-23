"""Sessions (docs/architecture/sign-in/sessions.md#sessions): signing in and out, the cookie,
every request and WebSocket checked, the wait after wrong tries, `JIG_AUTHENTICATION=0`, and JIG's
own variables refused to nodes."""

from __future__ import annotations

import asyncio
import base64
import types

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from jig import app as jig_app
from jig.account import Sessions, reset_password, sessions, throttle, totp
from jig.app import create_app
from jig.operations import Invalid
from jig.paths import Paths

PASSWORD = "a good password"
COOKIE = "jig_session_80"  # the test client's port
KEY = "x-jig-session"


def paths_in(tmp_path) -> Paths:
    return Paths(
        config=tmp_path / "config",
        data=tmp_path / "data",
        cache=tmp_path / "cache",
        files=tmp_path / "files",
        logs=tmp_path / "logs",
    )


@pytest.fixture
def clock(monkeypatch):
    """The time, for the authenticator and the waits after wrong tries, moved on a step at each
    sign-in so each has a code unused."""
    now = [1_800_000_000.0]
    monkeypatch.setattr(totp, "time", types.SimpleNamespace(time=lambda: now[0]))
    monkeypatch.setattr(throttle, "time", types.SimpleNamespace(monotonic=lambda: now[0]))
    return now


@pytest.fixture
def engine(tmp_path, monkeypatch, clock):
    """An engine with sign-in on, as JIG starts: no account yet."""
    monkeypatch.setattr(jig_app, "AUTHENTICATION", None)
    paths = paths_in(tmp_path)
    return lambda environ=None: create_app(
        paths=paths, environ={} if environ is None else environ, log_stderr=False
    )


def set_up(c: TestClient, paths: Paths) -> bytes:
    """Setup through the API, with the log's code: its seed. It signs the browser in."""
    text = (paths.logs / "jig.log").read_text()
    code = text.split("setup code is ")[-1][:11]
    begun = c.post(
        "/api/account/setup/authenticator",
        json={"setup_code": code, "username": "Tim", "password": PASSWORD},
    ).json()
    secret = begun["link"].split("secret=")[1].split("&")[0]
    seed = base64.b32decode(secret + "=" * (-len(secret) % 8))
    now = totp.code_at(seed, totp.step())
    done = c.post("/api/account/setup", json={"setup_code": code, "code": now})
    assert done.status_code == 200
    keep_key(c, done)
    return seed


def keep_key(c: TestClient, answer) -> None:
    """Send the page's key setup or sign-in gave from now on, beside the cookie, as the editor
    does (`session-key.ts`)."""
    if answer.status_code == 200 and (key := answer.json().get("session_key")):
        c.headers[KEY] = key


def sign_in(c: TestClient, seed: bytes, clock: list[float], **body):
    clock[0] += totp.STEP
    fields = {"username": "Tim", "password": PASSWORD, "code": totp.code_at(seed, totp.step())}
    answer = c.post("/api/account/sign-in", json={**fields, **body})
    keep_key(c, answer)
    return answer


def confirming(seed: bytes, clock: list[float]) -> dict:
    """The password and a code unused, as the account's changes ask for them again."""
    clock[0] += totp.STEP
    return {"password": PASSWORD, "code": totp.code_at(seed, totp.step())}


def make_token(c: TestClient, seed: bytes, clock: list[float], name: str, **body):
    """`POST /api/account/tokens`, with the password and a code again, as making one asks."""
    clock[0] += totp.STEP
    fields = {"name": name, "password": PASSWORD, "code": totp.code_at(seed, totp.step())}
    return c.post("/api/account/tokens", json={**fields, **body})


def test_setup_first_then_sign_in(engine, tmp_path, clock):
    paths = paths_in(tmp_path)
    with TestClient(engine()) as c:
        # No account: only setup, the state and health answer, and health says nothing more.
        r = c.get("/api/workflows")
        assert r.status_code == 401 and r.json()["setup"] is True
        assert c.get("/api/health").json() == {"ok": True}
        state = c.get("/api/account").json()
        assert state["setup"] and not state["signed_in"] and state["authentication"]
        # This start's id, the same until the engine starts again.
        assert state["start"] and c.get("/api/account").json()["start"] == state["start"]

        # Finishing setup signs this browser in, with the cookie as the design has it.
        seed = set_up(c, paths)
        assert c.get("/api/workflows").status_code == 200
        assert "paths" in c.get("/api/health").json()
        assert c.get("/api/account").json()["username"] == "Tim"
        token = c.cookies[COOKIE]
        assert token and token not in paths.sessions.read_text()

        # Signed out, the cookie is gone and the API is closed again.
        assert c.post("/api/account/sign-out").json() == {"signed_in": False}
        r = c.get("/api/workflows")
        assert r.status_code == 401 and r.json() == {
            "detail": "Sign in to JIG",
            "signed_in": False,
            "setup": False,
        }
        # The old token no longer works either.
        c.cookies.set(COOKIE, token)
        assert c.get("/api/workflows").status_code == 401
        c.cookies.clear()

        r = sign_in(c, seed, clock)
        assert r.status_code == 200 and r.json()["username"] == "Tim"
        set_cookie = r.headers["set-cookie"].lower()
        assert "httponly" in set_cookie and "samesite=strict" in set_cookie
        assert "secure" not in set_cookie  # plain HTTP
        assert c.get("/api/workflows").status_code == 200


def test_a_wrong_sign_in_says_the_same_whichever_was_wrong(engine, tmp_path, clock):
    paths = paths_in(tmp_path)
    with TestClient(engine()) as c:
        seed = set_up(c, paths)
        c.post("/api/account/sign-out")
        answers = []
        for body in [{"username": "Tom"}, {"password": "a bad password"}, {"code": "000000"}]:
            r = sign_in(c, seed, clock, **body)
            assert r.status_code == 403
            answers.append(r.json()["detail"])
        assert answers[0] == answers[1] == answers[2]
        # Logged with where it came from, never what was typed.
        logged = (paths.logs / "jig.log").read_text()
        assert logged.count("A sign-in failed, from testclient") == 3
        assert "a bad password" not in logged

        # After three, the next must wait five seconds after the last, refused unchecked
        # even when right; then fifteen.
        right = {"username": "Tim", "password": PASSWORD, "code": "000000"}
        r = c.post("/api/account/sign-in", json=right)
        assert r.status_code == 429 and r.headers["retry-after"] == "5"
        assert r.json()["detail"]["code"] == "too_many_tries"
        clock[0] += 5
        assert c.post("/api/account/sign-in", json=right).status_code == 403
        clock[0] += 14
        assert c.post("/api/account/sign-in", json=right).status_code == 429

        # A right one (a step on, past the wait) clears them.
        assert sign_in(c, seed, clock).status_code == 200
        failed = [e for e in c.get("/api/log").json()["entries"] if e.get("event")]
        assert len(failed) == 4 and failed[0]["address"] == "testclient"
        assert sign_in(c, seed, clock, code="000000").status_code == 403
        assert sign_in(c, seed, clock, code="000000").status_code == 403


def test_ten_wrong_tries_block_an_address(engine, tmp_path, clock):
    paths = paths_in(tmp_path)
    with TestClient(engine()) as c:
        seed = set_up(c, paths)
        c.post("/api/account/sign-out")
        for _ in range(throttle.BLOCK_AFTER):
            clock[0] += throttle.MAX_WAIT
            assert sign_in(c, seed, clock, code="000000").status_code == 403
        # Refused, right or not, for six hours.
        r = sign_in(c, seed, clock)
        assert r.status_code == 429 and r.json()["detail"]["code"] == "blocked"
        assert int(r.headers["retry-after"]) > 5 * 3600
        assert "Too many wrong tries from testclient" in (paths.logs / "jig.log").read_text()
        clock[0] += throttle.BLOCKED_FOR
        assert sign_in(c, seed, clock).status_code == 200


def test_sessions_last_across_restarts_and_end_everywhere(engine, tmp_path, clock):
    paths = paths_in(tmp_path)
    with TestClient(engine()) as c:
        seed = set_up(c, paths)
        token, key = c.cookies[COOKIE], c.headers[KEY]
    with TestClient(engine()) as c:
        other = TestClient(c.app)  # another browser
        c.cookies.set(COOKIE, token)
        c.headers[KEY] = key
        assert c.get("/api/workflows").status_code == 200
        assert sign_in(other, seed, clock).status_code == 200
        # Q-28a: every other browser, keeping this one.
        third = TestClient(c.app)
        clock[0] += 60
        assert sign_in(third, seed, clock).status_code == 200
        # It asks for the password and a code again, as the account's other changes do.
        r = other.post("/api/account/sign-out-everywhere", json={"keep_this": True})
        assert r.status_code == 403 and r.json()["detail"]["code"] == "wrong_password"
        assert c.get("/api/workflows").status_code == 200
        clock[0] += totp.STEP
        confirm = {"password": PASSWORD, "code": totp.code_at(seed, totp.step())}
        r = other.post("/api/account/sign-out-everywhere", json={"keep_this": True, **confirm})
        assert r.json() == {"signed_in": True}
        assert c.get("/api/workflows").status_code == 401
        assert third.get("/api/workflows").status_code == 401
        assert other.get("/api/workflows").status_code == 200
        assert other.post("/api/account/sign-out-everywhere").status_code == 200
        assert other.get("/api/workflows").status_code == 401


def test_websockets_need_a_session_and_close_when_it_ends(engine, tmp_path, clock):
    paths = paths_in(tmp_path)
    with TestClient(engine()) as c:
        set_up(c, paths)
        stranger = TestClient(c.app)
        with (
            pytest.raises(WebSocketDisconnect) as refused,
            stranger.websocket_connect("/api/events") as ws,
        ):
            ws.receive_json()
        assert refused.value.code == 4401
        with c.websocket_connect("/api/events") as ws:
            assert ws.receive_json()["type"] == "hello"
            c.post("/api/account/sign-out")
            with pytest.raises(WebSocketDisconnect) as ended:
                while True:
                    ws.receive_json()
            assert ended.value.code == 4401


def test_a_reset_on_disk_ends_every_session(engine, tmp_path):
    paths = paths_in(tmp_path)
    with TestClient(engine()) as c:
        set_up(c, paths)
        assert c.get("/api/workflows").status_code == 200
        assert c.get("/api/account").json()["authenticator_removed"] is False
        reset_password(paths.account, "a new password", authenticator=True)
        r = c.get("/api/workflows")
        assert r.status_code == 401 and r.json()["setup"] is True
        # The setup page asks for a new authenticator, not a new account.
        assert c.get("/api/account").json()["authenticator_removed"] is True


def test_a_reset_on_the_machine_closes_an_idle_windows_socket(engine, tmp_path, monkeypatch):
    """The engine looks at `account.json` every few seconds, so a window left open is signed out
    by `jig reset-password` without waiting for a request."""
    monkeypatch.setattr(jig_app, "ACCOUNT_LOOK_SECONDS", 0.05)
    paths = paths_in(tmp_path)
    with TestClient(engine()) as c:
        set_up(c, paths)
        with c.websocket_connect("/api/events") as ws:
            assert ws.receive_json()["type"] == "hello"
            reset_password(paths.account, "a new password")
            with pytest.raises(WebSocketDisconnect) as ended:
                while True:
                    ws.receive_json()
            assert ended.value.code == 4401


def test_a_reset_with_the_engine_stopped_ends_every_session(engine, tmp_path):
    paths = paths_in(tmp_path)
    with TestClient(engine()) as c:
        set_up(c, paths)
        token, key = c.cookies[COOKIE], c.headers[KEY]
    reset_password(paths.account, "a new password", sessions=paths.sessions)
    with TestClient(engine()) as c:
        c.cookies.set(COOKIE, token)
        c.headers[KEY] = key
        assert c.get("/api/workflows").status_code == 401


def test_unlocking_after_a_restart(engine, tmp_path, clock):
    paths = paths_in(tmp_path)
    with TestClient(engine()) as c:
        set_up(c, paths)
        token, key = c.cookies[COOKIE], c.headers[KEY]
    with TestClient(engine()) as c:
        c.cookies.set(COOKIE, token)
        c.headers[KEY] = key
        assert c.get("/api/account").json()["locked"]
        r = c.post("/api/account/unlock", json={"password": "a bad password"})
        assert r.status_code == 403 and r.json()["detail"]["code"] == "wrong_password"
        assert c.post("/api/account/unlock", json={"password": PASSWORD}).json() == {
            "locked": False
        }


def test_sign_in_turned_off(engine, tmp_path):
    with TestClient(engine({"JIG_AUTHENTICATION": "0"})) as c:
        assert c.get("/api/workflows").status_code == 200
        state = c.get("/api/account").json()
        assert state["signed_in"] and not state["authentication"]
        assert "paths" in c.get("/api/health").json()
        r = c.post("/api/account/sign-in", json={"username": "", "password": "", "code": ""})
        assert r.status_code == 409
        with c.websocket_connect("/api/events") as ws:
            assert ws.receive_json()["type"] == "hello"
        logged = (paths_in(tmp_path).logs / "jig.log").read_text()
        assert "Sign-in is off" in logged


def test_a_session_ends_after_thirty_days_unused(tmp_path):
    now = [1000.0]
    store = Sessions(tmp_path / "sessions.json", clock=lambda: now[0])
    token, _key, session = store.start("a browser", "127.0.0.1")
    now[0] += sessions.UNUSED_FOR - 1
    assert store.find(token) == session
    now[0] += sessions.UNUSED_FOR + 1
    assert store.find(token) is None
    # Read again, it's gone from the file too.
    assert Sessions(tmp_path / "sessions.json").find(token) is None


def test_sign_in_turned_off_only_by_the_systems_environment(engine, tmp_path):
    """A `settings.json` written by a workflow, an agent or a restored backup doesn't turn sign-in
    off or name a key file at the next start."""
    settings = paths_in(tmp_path).config / "settings.json"
    settings.parent.mkdir(parents=True)
    settings.write_text('{"environment": {"JIG_AUTHENTICATION": "0", "JIG_KEY_FILE": "/k"}}')
    with TestClient(engine()) as c:
        assert c.get("/api/workflows").status_code == 401
        assert c.get("/api/account").json()["authentication"]
    assert "JIG_AUTHENTICATION" not in settings.read_text()


def test_jigs_own_variables_are_the_users(tmp_path):
    app = create_app(paths=paths_in(tmp_path), environ={}, log_stderr=False)
    with TestClient(app) as c:
        ops = app.state.ops
        run = {"kind": "run", "run": "r1"}
        agent = {"kind": "agent", "agent": "a1"}
        names = ("JIG_TERMINAL", "JIG_HOST", "JIG_ALLOWED_HOSTS", "JIG_TRUSTED_PROXIES")
        for name in (*names, "JIG_STATIC_DIR", "JIG_DEV_EDITOR", "JIG_HOME", "jig_home"):
            for cause in (run, agent):
                with pytest.raises(Invalid, match="only the user"):
                    ops.set_variable(name, "1", cause)
                with pytest.raises(Invalid):
                    ops.remove_variable(name, cause)
                with pytest.raises(Invalid):
                    ops.reset_variable(name, cause)
        ops.set_variable("SOMETHING_ELSE", "1", run)
        # Preferences still edits them.
        r = c.put("/api/environment/JIG_TERMINAL", json={"value": "1"})
        assert r.status_code == 200


def test_a_session_from_behind_a_proxy_has_the_clients_address(engine, tmp_path):
    proxy = {"x-forwarded-for": "203.0.113.7"}
    with TestClient(engine(), client=("127.0.0.1", 50000), headers=proxy) as c:
        set_up(c, paths_in(tmp_path))
        [session] = c.get("/api/account/sessions").json()
        assert session["address"] == "203.0.113.7"


def test_a_socket_stopped_listening_leaves_no_waits_behind():
    """A handler that stops waiting for a message (its sending side ended) cancels the gate's
    two waits, rather than leaving them to be destroyed pending."""
    from jig.account.gate import Gate

    async def scenario() -> set[asyncio.Task]:
        before = asyncio.all_tasks()

        async def receive() -> dict:
            await asyncio.Event().wait()  # no message comes
            return {}

        async def send(message: dict) -> None:
            pass

        async def inner(scope, receiving, sending) -> None:
            listening = asyncio.create_task(receiving())
            await asyncio.sleep(0)
            listening.cancel()
            with pytest.raises(asyncio.CancelledError):
                await listening

        await Gate.__new__(Gate)._socket(lambda end: lambda: None, inner, {}, receive, send)
        await asyncio.sleep(0)
        return asyncio.all_tasks() - before - {asyncio.current_task()}

    assert asyncio.run(scenario()) == set()
