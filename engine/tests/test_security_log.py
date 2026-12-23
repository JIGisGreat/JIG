"""The safeguards against automated attacks (docs/architecture/safeguards/automated-attacks.md):
the security log and what writes it, a browser not seen before told of, wrong API tokens refused
by address, and the warning about plain HTTP from another machine."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from helpers import state
from test_sessions import (  # noqa: F401  (fixtures)
    PASSWORD,
    clock,
    engine,
    make_token,
    paths_in,
    set_up,
    sign_in,
)

from jig import access
from jig.account import gate, throttle
from jig.account.browsers import Browsers
from jig.account.totp import code_at, step
from jig.security import SecurityLog

EDITOR = {"x-jig-client": "tab-1"}
AGENT = "Mozilla/5.0 (X11; Linux x86_64; rv:140.0) Gecko/20100101 Firefox/140.0"
# A browser's: the page's requests come with their tab's header (`clientHeaders`).
FIREFOX = {"user-agent": AGENT, "x-jig-client": "tab-1"}


def kinds(c: TestClient, plain: bool = False) -> list[str]:
    """What the security log holds, by kind; a test client from another machine's address is
    over plain HTTP too, told of once, which is left out unless asked for."""
    entries = c.get("/api/account/security-log").json()["entries"]
    return [e["security"] for e in entries if plain or e["security"] != "plain_http"]


def test_the_security_log_keeps_sign_ins_tokens_signers_and_unlocking(engine, tmp_path, clock):  # noqa: F811
    paths = paths_in(tmp_path)
    with TestClient(engine(), headers=FIREFOX) as c:
        seed = set_up(c, paths)
        # Setup's browser is known from then on: signing in again from it isn't a new one.
        c.post("/api/account/sign-out")
        assert sign_in(c, seed, clock).status_code == 200
        secret = make_token(c, seed, clock, "Script").json()["token"]
        key = c.post("/api/ssh/keys", json={"name": "Signing", "type": "ed25519"}).json()
        body = {"public_key": key["public_key"], "fingerprint": key["fingerprint"]}
        body |= {"name": "Ada", "confirm": True}
        assert c.post("/api/ssh/signers", json=body, headers=EDITOR).status_code == 200
        # Unlocking is noted when the secrets were locked, and not when they weren't.
        assert c.post("/api/account/unlock", json={"password": PASSWORD}).status_code == 200
        assert "secrets_unlocked" not in kinds(c)
        state(c).account.data_key = None
        assert c.post("/api/account/unlock", json={"password": PASSWORD}).status_code == 200
        assert kinds(c) == ["signed_in", "token_made", "signer_trusted", "secrets_unlocked"]
        [signed] = c.get("/api/account/security-log").json()["entries"][:1]
        assert signed["browser"] == "Firefox on Linux" and signed["message"].startswith("Signed in")
        # Trusting a signer is a change to the user's data, so it has its operation record too.
        done = [e for e in state(c).log.entries if e["message"].startswith("Trusted “Ada”")]
        assert len(done) == 1 and done[0]["by"]["kind"] == "user"
        assert any(
            r.get("kind") == "operation" and r["message"].startswith("Trusted “Ada”")
            for r in state(c).ops.activity(kind="operation")
        )
        # Kept out of JIG's log and the activity records, which tokens and agents read.
        script = TestClient(c.app, headers={"Authorization": f"Bearer {secret}"})
        for log in (c, script):
            assert not [e for e in log.get("/api/log").json()["entries"] if "security" in e]
        assert not [r for r in state(c).ops.activity(limit=1000) if "security" in r]
        assert not any("Unlocked the secrets" in r["message"] for r in state(c).ops.activity())
        # Clear Log empties Info's view, not the security log; a token can't read it.
        c.delete("/api/log")
        assert len(kinds(c)) == 4
        assert script.get("/api/account/security-log").status_code == 403
    # It's read back after a restart.
    with TestClient(engine()) as c:
        assert sign_in(c, seed, clock).status_code == 200
        assert kinds(c)[:4] == ["signed_in", "token_made", "signer_trusted", "secrets_unlocked"]


def test_unlocking_is_noted_by_whichever_way_unlocks_and_only_when_locked(
    engine,  # noqa: F811
    tmp_path,
    clock,  # noqa: F811
):
    paths = paths_in(tmp_path)
    with TestClient(engine(), headers=FIREFOX) as c:
        seed = set_up(c, paths)
        assert "secrets_unlocked" not in kinds(c)  # setup isn't an unlock
        assert sign_in(c, seed, clock).status_code == 200
        assert "secrets_unlocked" not in kinds(c)  # already unlocked
        state(c).account.data_key = None
        assert sign_in(c, seed, clock).status_code == 200  # signing in unlocks
        assert kinds(c).count("secrets_unlocked") == 1
        state(c).account.data_key = None
        clock[0] += 30
        clock[0] += 30
        change = {
            "password": PASSWORD,
            "code": code_at(seed, step()),
            "new_password": "A new one 9",
        }
        changed = c.post("/api/account/password", json=change)  # a confirmed change
        assert changed.status_code == 200
        assert kinds(c).count("secrets_unlocked") == 2


def test_a_browser_not_seen_before_is_told_of(engine, tmp_path, clock):  # noqa: F811
    paths = paths_in(tmp_path)
    app = engine()
    with TestClient(app, headers=FIREFOX) as c:
        seed = set_up(c, paths)
        other = TestClient(app, client=("203.0.113.7", 1), headers=FIREFOX)
        assert sign_in(other, seed, clock).status_code == 200
        assert "jig_browser_80" in other.cookies
        # Signing out and in again, the browser is known.
        other.post("/api/account/sign-out")
        assert sign_in(other, seed, clock).status_code == 200
        entries = c.get("/api/account/security-log").json()["entries"]
        entries = [e for e in entries if e["security"] != "plain_http"]
        assert [e["security"] for e in entries] == ["signed_in", "new_browser", "signed_in"]
        assert entries[1]["level"] == "warning" and entries[1]["address"] == "203.0.113.7"
        [notice] = c.get("/api/notifications").json()
        assert notice["title"] == "Signed in from a new browser"
        assert "203.0.113.7" in notice["text"]


def test_wrong_tries_are_noted_as_bursts(engine, tmp_path, clock):  # noqa: F811
    paths = paths_in(tmp_path)
    app = engine()
    with TestClient(app) as c:
        set_up(c, paths)
        guesser = TestClient(app, client=("198.51.100.4", 1))
        body = {"username": "Tim", "password": "guess", "code": "123456"}
        for _ in range(throttle.BLOCK_AFTER):
            clock[0] += throttle.MAX_WAIT
            assert guesser.post("/api/account/sign-in", json=body).status_code == 403
        assert guesser.post("/api/account/sign-in", json=body).json()["detail"]["code"] == "blocked"
        assert kinds(c) == ["wrong_tries", "blocked"]


def test_wrong_tokens_refuse_an_address_but_not_a_browser(engine, tmp_path, clock):  # noqa: F811
    """A script guessing tokens from one address has its wrong tokens refused there, a right one
    let in, and a browser's session from the same address goes on."""
    paths = paths_in(tmp_path)
    app = engine()
    with TestClient(app, client=("198.51.100.5", 1)) as c:
        seed = set_up(c, paths)
        secret = make_token(c, seed, clock, "Script").json()["token"]
        guesser = TestClient(app, client=("198.51.100.5", 2))
        most, _ = throttle.MOST_WRONG_TOKENS
        for n in range(most):
            wrong = {"Authorization": f"Bearer jig_guess{n}"}
            assert guesser.get("/api/workflows", headers=wrong).status_code == 401
        right = {"Authorization": f"Bearer {secret}"}
        refused = guesser.get("/api/workflows", headers={"Authorization": "Bearer jig_another"})
        assert refused.status_code == 429 and int(refused.headers["retry-after"]) > 0
        # A right token is let in from the address, as the session is.
        assert guesser.get("/api/workflows", headers=right).status_code == 200
        assert c.get("/api/workflows").status_code == 200
        elsewhere = TestClient(app, client=("192.0.2.9", 1), headers=right)
        assert elsewhere.get("/api/workflows").status_code == 200
        assert "wrong_tokens" in kinds(c)
        clock[0] += throttle.TOKENS_REFUSED_FOR
        wrong = {"Authorization": "Bearer jig_another"}
        assert guesser.get("/api/workflows", headers=wrong).status_code == 401


def test_plain_http_from_another_machine_is_warned_of(engine, tmp_path, clock):  # noqa: F811
    paths = paths_in(tmp_path)
    app = engine({"JIG_TRUSTED_PROXIES": "10.0.0.2"})
    with TestClient(app, client=("192.168.1.20", 1)) as c:
        assert c.get("/api/account").json()["plain_http"] is True
        set_up(c, paths)
        [entry] = c.get("/api/account/security-log").json()["entries"]
        assert entry["security"] == "plain_http" and entry["address"] == "192.168.1.20"
        c.get("/api/account")
        assert kinds(c, True) == ["plain_http"]  # once
        https = {"x-forwarded-for": "192.168.1.20", "x-forwarded-proto": "https"}
        proxy = TestClient(app, client=("10.0.0.2", 1), headers=https)
        assert proxy.get("/api/account").json()["plain_http"] is False
        here = TestClient(app, client=("127.0.0.1", 1))
        assert here.get("/api/account").json()["plain_http"] is False


def test_what_counts_as_plain_http_from_another_machine():
    def scope(scheme="http", client="192.168.1.20", host="jig.lan"):
        return {"scheme": scheme, "client": (client, 1), "headers": [(b"host", host.encode())]}

    assert access.unencrypted(scope())
    assert access.unencrypted(scope("ws"))
    assert not access.unencrypted(scope("https"))
    assert not access.unencrypted(scope(client="127.0.0.1"))
    assert not access.unencrypted(scope(host="localhost:8730"))  # a tunnel's, or Docker's port
    assert not access.unencrypted(scope(client="testclient"))
    assert access.https_warning("127.0.0.1") is None and access.https_warning("localhost") is None
    warning = access.https_warning("0.0.0.0")
    assert warning and "HTTPS" in warning and "0.0.0.0" in warning


def test_the_security_log_file_is_cut_to_its_newest_as_it_grows(tmp_path, monkeypatch):
    from jig import security
    from jig.log import EngineLog

    monkeypatch.setattr(security, "KEPT", 5)
    monkeypatch.setattr(security, "MOST_BYTES", 1500)
    log = SecurityLog(EngineLog(), tmp_path)
    for n in range(40):
        log.note("signed_in", f"Signed in {n}")
    # Cut while running, not only at start, and never above what's allowed by much.
    assert (tmp_path / security.FILE).stat().st_size < 1500 + 300
    assert not (tmp_path / (security.FILE + ".tmp")).exists()
    again = SecurityLog(EngineLog(), tmp_path)
    assert [e["message"] for e in again.read()] == [f"Signed in {n}" for n in range(35, 40)]


def test_a_flood_of_bursts_leaves_what_matters_and_the_file_bounded(tmp_path, monkeypatch):
    from jig import security
    from jig.log import EngineLog

    monkeypatch.setattr(security, "BURST_KEPT", 20)
    monkeypatch.setattr(security, "MOST_BYTES", 20_000)
    now = [1000.0]
    log = SecurityLog(EngineLog(), tmp_path, clock=lambda: now[0])
    important = ["signed_in", "new_browser", "token_made", "token_revoked", "signer_trusted"]
    important += ["secrets_unlocked", "password_changed"]
    for kind in important:
        log.note(kind, kind)  # type: ignore[arg-type]
    for n in range(5000):  # many addresses, each refused for wrong tokens
        now[0] += 0.01
        log.wrong_tokens(f"10.{n // 250}.{n % 250}.1")
        log.note("blocked", f"blocked {n}", "warning")
    held = log.read()
    assert [e["security"] for e in held if e["security"] in important] == important
    assert len(held) == len(important) + 20
    assert (tmp_path / security.FILE).stat().st_size < 20_000 + 2000
    # And after a restart, the important ones are still there.
    again = SecurityLog(EngineLog(), tmp_path)
    assert [e["security"] for e in again.read() if e["security"] in important] == important


def test_an_addresss_wrong_tokens_are_noted_a_few_times_an_hour_then_counted(tmp_path):
    from jig import security
    from jig.log import EngineLog

    now = [0.0]
    log = SecurityLog(EngineLog(), tmp_path, clock=lambda: now[0])
    for _ in range(security.TOKENS_NOTED + 10):
        now[0] += 1
        log.wrong_tokens("203.0.113.9")
    assert len(log.read()) == security.TOKENS_NOTED
    now[0] += security.HOUR
    log.wrong_tokens("203.0.113.9")
    last = [e["message"] for e in log.read()][-2:]
    assert last[0].startswith("10 more times 203.0.113.9") and "Too many" in last[1]


def test_a_huge_file_is_read_from_its_end_only(tmp_path, monkeypatch):
    import json

    from jig import security
    from jig.log import EngineLog

    monkeypatch.setattr(security, "MOST_BYTES", 5000)
    lines = [
        json.dumps({"time": n, "level": "info", "message": f"m{n}", "security": "signed_in"})
        for n in range(3000)
    ]
    (tmp_path / security.FILE).write_text("\n".join(lines) + "\n")
    log = SecurityLog(EngineLog(), tmp_path)
    kept = log.read()
    assert kept[-1]["message"] == "m2999" and len(kept) <= security.KEPT
    assert (tmp_path / security.FILE).stat().st_size <= 5000 + len(lines[-1]) * 400


def test_the_event_socket_tells_a_session_of_the_security_log_but_not_a_token(
    engine,  # noqa: F811
    tmp_path,
    clock,  # noqa: F811
):
    paths = paths_in(tmp_path)
    app = engine()
    with TestClient(app, headers=FIREFOX) as c:
        seed = set_up(c, paths)
        secret = make_token(c, seed, clock, "Script").json()["token"]
        ops = state(c).ops
        token_ws = {"Authorization": f"Bearer {secret}"}
        with c.websocket_connect("/api/events") as session:
            assert session.receive_json()["type"] == "hello"
            assert len(ops.security.listeners) == 1
            with TestClient(app).websocket_connect("/api/events", headers=token_ws) as script:
                assert script.receive_json()["type"] == "hello"
                assert len(ops.security.listeners) == 1  # the token's socket isn't one
                ops.security.note("token_made", "Made the API token “X”")
                heard = session.receive_json()
                assert heard["type"] == "security" and heard["entry"]["security"] == "token_made"
        assert not ops.security.listeners


def test_a_refused_token_on_a_socket_is_told_to_try_later(engine, tmp_path, clock):  # noqa: F811
    from starlette.websockets import WebSocketDisconnect

    paths = paths_in(tmp_path)
    app = engine()
    with TestClient(app, client=("198.51.100.8", 1)) as c:
        set_up(c, paths)
        most, _ = throttle.MOST_WRONG_TOKENS
        guesser = TestClient(app, client=("198.51.100.8", 2))
        for n in range(most):
            wrong = {"Authorization": f"Bearer jig_guess{n}"}
            guesser.get("/api/workflows", headers=wrong)
        with (
            pytest.raises(WebSocketDisconnect) as closed,
            guesser.websocket_connect(
                "/api/events", headers={"Authorization": "Bearer jig_guess"}
            ) as ws,
        ):
            ws.receive_json()
        assert closed.value.code == gate.TRY_LATER != gate.SIGNED_OUT


def test_a_script_s_sign_in_is_no_browser_and_a_page_s_is(engine, tmp_path, clock):  # noqa: F811
    """A script's sign-in is kept as no browser, but told of every time, as its session is as
    good as a browser's."""
    paths = paths_in(tmp_path)
    app = engine()
    with TestClient(app, headers=FIREFOX) as c:
        seed = set_up(c, paths)
        script = TestClient(app, client=("203.0.113.20", 1), headers={"user-agent": "curl/8"})
        for _ in range(3):
            assert sign_in(script, seed, clock).status_code == 200
        assert "jig_browser_80" not in script.cookies
        assert kinds(c).count("new_browser") == 3
        assert kinds(c).count("signed_in") == 3
        told = [e for e in c.get("/api/account/security-log").json()["entries"]]
        told = [e for e in told if e["security"] == "new_browser"]
        assert told[0]["message"].startswith("Signed in from a script, without a browser")
        assert len(c.get("/api/notifications").json()) == 3
        assert len(Browsers(paths.browsers)._read()) == 1  # setup's browser alone
        assert c.get("/api/account/sessions").json()[0]["name"] == "Firefox on Linux"


def test_the_listening_warning_is_one_and_says_https_in_a_container_s_words():
    from jig.__main__ import listening_warning

    said = listening_warning("0.0.0.0", False, False, False)
    assert said.count("Listening on") == 1 and "HTTPS" in said
    assert "publish the port on 127.0.0.1" in said
    assert "In a container" in listening_warning("0.0.0.0", True, False, False)
