"""Changes to the account once signed in (docs/architecture/sign-in/account.md#recovery), as
Preferences › Account makes them: a new authenticator, new recovery codes, a new recovery key, and
the sessions listed and ended one at a time; and Delete Everything confirmed by the authenticator's
code."""

from __future__ import annotations

import base64

from fastapi.testclient import TestClient
from test_secrets import KEY, saved_before
from test_sessions import (  # noqa: F401  (fixtures)
    PASSWORD,
    clock,
    confirming,
    engine,
    make_token,
    paths_in,
    set_up,
    sign_in,
)

from jig.account import keys, throttle, totp


def code(seed: bytes, clock: list[float]) -> str:  # noqa: F811
    clock[0] += totp.STEP
    return totp.code_at(seed, totp.step())


def seed_of(link: str) -> bytes:
    secret = link.split("secret=")[1].split("&")[0]
    return base64.b32decode(secret + "=" * (-len(secret) % 8))


def test_a_new_authenticator_replaces_the_old_once_confirmed(engine, tmp_path, clock):  # noqa: F811
    paths = paths_in(tmp_path)
    with TestClient(engine()) as c:
        old = set_up(c, paths)
        r = c.post("/api/account/authenticator", json={"password": "wrong!!!!", "code": "000000"})
        assert r.status_code == 403 and r.json()["detail"]["code"] == "wrong_password"
        clock[0] += 60  # past the wait the wrong try started
        body = {"password": PASSWORD, "code": code(old, clock)}
        begun = c.post("/api/account/authenticator", json=body).json()
        new = seed_of(begun["link"])
        assert begun["key"] and new != old

        # The old one still works until the new one is confirmed.
        other = TestClient(c.app)
        assert sign_in(other, old, clock).status_code == 200
        r = c.post("/api/account/authenticator/confirm", json={"code": "123456"})
        assert r.status_code == 403 and r.json()["detail"]["code"] == "wrong_code"
        done = c.post("/api/account/authenticator/confirm", json={"code": code(new, clock)})
        assert len(done.json()["recovery_codes"]) == 10

        clock[0] += 60
        assert sign_in(other, old, clock).status_code == 403
        clock[0] += 60
        assert sign_in(other, new, clock).status_code == 200
        # Confirmed once: there's nothing more to confirm.
        r = c.post("/api/account/authenticator/confirm", json={"code": code(new, clock)})
        assert r.status_code == 400


def test_confirming_an_authenticator_counts_wrong_tries(engine, tmp_path, clock):  # noqa: F811
    """Its six digits would otherwise be guessed freely by anyone with the session."""
    paths = paths_in(tmp_path)
    with TestClient(engine()) as c:
        old = set_up(c, paths)
        body = {"password": PASSWORD, "code": code(old, clock)}
        new = seed_of(c.post("/api/account/authenticator", json=body).json()["link"])
        for _ in range(throttle.FREE_TRIES):
            r = c.post("/api/account/authenticator/confirm", json={"code": "000000"})
            assert r.status_code == 403
        # Right, but too soon: refused unchecked.
        right = {"code": totp.code_at(new, totp.step())}
        r = c.post("/api/account/authenticator/confirm", json=right)
        assert r.status_code == 429 and r.json()["detail"]["code"] == "too_many_tries"
        logged = (paths.logs / "jig.log").read_text()
        assert "Confirming a new authenticator failed" in logged
        clock[0] += throttle.FIRST_WAIT
        assert c.post("/api/account/authenticator/confirm", json=right).status_code == 200


def test_new_recovery_codes_replace_those_left(engine, tmp_path, clock):  # noqa: F811
    paths = paths_in(tmp_path)
    with TestClient(engine()) as c:
        seed = set_up(c, paths)
        # A recovery code can confirm it, as after losing the authenticator.
        made = c.post(
            "/api/account/recovery-codes", json={"password": PASSWORD, "code": code(seed, clock)}
        ).json()["recovery_codes"]
        again = c.post(
            "/api/account/recovery-codes", json={"password": PASSWORD, "code": made[0]}
        ).json()["recovery_codes"]
        assert len(again) == 10 and not set(again) & set(made)

        other = TestClient(c.app)
        r = other.post(
            "/api/account/sign-in",
            json={"username": "Tim", "password": PASSWORD, "code": made[1]},
        )
        assert r.status_code == 403
        clock[0] += 60
        r = other.post(
            "/api/account/sign-in",
            json={"username": "Tim", "password": PASSWORD, "code": again[0]},
        )
        assert r.status_code == 200 and r.json()["recovery_codes_left"] == 9


def test_a_new_recovery_key_opens_the_secrets(engine, tmp_path, clock):  # noqa: F811
    paths = paths_in(tmp_path)
    saved_before(paths)
    environ: dict[str, str] = {}
    with TestClient(engine(environ)) as c:
        seed = set_up(c, paths)
        r = c.post(
            "/api/account/recovery-key", json={"password": PASSWORD, "code": code(seed, clock)}
        )
        recovery_key = r.json()["recovery_key"]
        assert len(keys.plain(recovery_key)) == 32
        assert environ[KEY] == "sk-before"

    # Restarted with it in a key file: it opens the secrets.
    (tmp_path / "key").write_text(recovery_key + "\n")
    environ = {"JIG_KEY_FILE": str(tmp_path / "key")}
    with TestClient(engine(environ)):
        assert environ[KEY] == "sk-before"


def test_sessions_are_listed_and_ended_one_at_a_time(engine, tmp_path, clock):  # noqa: F811
    paths = paths_in(tmp_path)
    with TestClient(engine()) as c:
        seed = set_up(c, paths)
        other = TestClient(c.app, headers={"user-agent": "Another browser"})
        assert sign_in(other, seed, clock).status_code == 200

        listed = c.get("/api/account/sessions").json()
        assert len(listed) == 2 and sum(s["current"] for s in listed) == 1
        theirs = next(s for s in listed if not s["current"])
        assert theirs["browser"] == "Another browser" and "hash" not in theirs

        # Another's asks for the password and a code again, so a session taken can't sign the
        # owner out, and it's noted, naming who did it.
        theirs_url = f"/api/account/sessions/{theirs['id']}"
        r = c.delete(theirs_url)
        assert r.status_code == 403 and r.json()["detail"]["code"] == "wrong_password"
        assert other.get("/api/workflows").status_code == 200
        r = c.request("DELETE", theirs_url, json=confirming(seed, clock))
        assert r.json() == {"ok": True}
        assert other.get("/api/workflows").status_code == 401
        assert c.request("DELETE", theirs_url, json=confirming(seed, clock)).status_code == 404
        [ended] = [
            e
            for e in c.get("/api/account/security-log").json()["entries"]
            if e["security"] == "session_ended"
        ]
        assert "Another browser" in ended["message"] and ended["level"] == "warning"

        # Ending this one signs out here.
        mine = c.get("/api/account/sessions").json()[0]
        assert c.delete(f"/api/account/sessions/{mine['id']}").status_code == 200
        assert c.get("/api/workflows").status_code == 401


def test_delete_everything_asks_for_the_authenticators_code(engine, tmp_path, clock):  # noqa: F811
    """docs/library/sharing/defaults.md#delete-everything: with sign-in on, the code, not the words,
    through the throttle; never from a token."""
    paths = paths_in(tmp_path)
    with TestClient(engine()) as c:
        seed = set_up(c, paths)
        assert c.get("/api/account").json()["confirm_with_code"]
        # The words alone don't do.
        r = c.post("/api/delete-everything", json={"confirm": "delete everything"})
        assert r.status_code == 403 and r.json()["detail"]["code"] == "code_needed"
        now = code(seed, clock)
        assert c.post("/api/delete-everything", json={"code": now}).status_code == 200
        # Not used up, as a sign-in's is: the session is already the user's.
        assert c.post("/api/delete-everything", json={"code": now}).status_code == 200

        # A token is refused, with the right code too.
        token = make_token(c, seed, clock, "Script").json()["token"]
        script = TestClient(c.app)
        r = script.post(
            "/api/delete-everything",
            json={"code": code(seed, clock)},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r.status_code == 403 and r.json()["detail"]["code"] == "session_only"

        # Wrong codes count with sign-in's: a right one too soon after is refused unchecked.
        for _ in range(throttle.FREE_TRIES):
            r = c.post("/api/delete-everything", json={"code": "000000"})
            assert r.status_code == 403 and r.json()["detail"]["code"] == "wrong_code"
        right = {"code": totp.code_at(seed, totp.step())}
        r = c.post("/api/delete-everything", json=right)
        assert r.status_code == 429 and r.json()["detail"]["code"] == "too_many_tries"
        assert "Confirming Delete Everything failed" in (paths.logs / "jig.log").read_text()
        clock[0] += throttle.FIRST_WAIT
        assert c.post("/api/delete-everything", json=right).status_code == 200
        # A recovery code isn't the authenticator's.
        clock[0] += throttle.MAX_WAIT
        r = c.post("/api/delete-everything", json={"code": "AAAAA-AAAAA"})
        assert r.status_code == 403


def test_delete_everything_takes_the_words_with_sign_in_off(engine, tmp_path, clock):  # noqa: F811
    paths = paths_in(tmp_path)
    with TestClient(engine()) as c:
        set_up(c, paths)
    # The account is kept, but with sign-in off there's no code to ask for.
    with TestClient(engine({"JIG_AUTHENTICATION": "0"})) as c:
        assert not c.get("/api/account").json()["confirm_with_code"]
        r = c.post("/api/delete-everything", json={"confirm": "yes"})
        assert r.status_code == 400
        r = c.post("/api/delete-everything", json={"confirm": "Delete Everything"})
        assert r.status_code == 200
