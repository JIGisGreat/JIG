"""The account (docs/architecture/sign-in/account.md#the-account): its password, authenticator and
recovery codes, setup with the log's code, and `jig reset-password`."""

from __future__ import annotations

import base64
import os
import stat
import types

import pytest
from fastapi.testclient import TestClient

from jig.account import (
    Account,
    AccountError,
    Sessions,
    keys,
    reset_password,
    setup,
    throttle,
    totp,
)
from jig.app import create_app
from jig.paths import Paths


def paths_in(tmp_path) -> Paths:
    return Paths(
        config=tmp_path / "config",
        data=tmp_path / "data",
        cache=tmp_path / "cache",
        files=tmp_path / "files",
        logs=tmp_path / "logs",
    )


def code_now(seed: bytes, offset: int = 0) -> str:
    return totp.code_at(seed, totp.step() + offset)


def seed_of(link: str) -> bytes:
    secret = link.split("secret=")[1].split("&")[0]
    return base64.b32decode(secret + "=" * (-len(secret) % 8))


def set_up(account: Account, username: str = "Tim", password: str = "a good password"):
    """An account made as setup makes it: its seed, and what setup showed once."""
    begun = account.begin_setup(username, password)
    seed = seed_of(begun["link"])
    return seed, account.finish_setup(code_now(seed))


def test_the_password_and_codes(tmp_path):
    account = Account(tmp_path / "account.json")
    assert account.needs_setup() and account.locked
    seed, shown = set_up(account)
    assert not account.needs_setup() and not account.locked
    assert len(shown["recovery_codes"]) == 10 and len(shown["recovery_key"]) == 39

    # Kept for the user running JIG alone, with no password or code in it.
    file = tmp_path / "account.json"
    assert stat.S_IMODE(file.stat().st_mode) == 0o600
    text = file.read_text()
    assert "a good password" not in text and shown["recovery_codes"][0] not in text

    # A new engine reads it locked; the username in any case, the password and a code unlock it.
    again = Account(file)
    assert again.locked and again.username == "Tim"
    # The code setup confirmed with was used: the next step's works.
    assert again.check("tim", "a good password", code_now(seed)) is None
    assert again.check(" TIM ", "a good password", code_now(seed, 1)) is not None
    assert not again.locked and again.data_key == account.data_key
    # Each code works once.
    assert again.check("Tim", "a good password", code_now(seed, 1)) is None

    # A wrong one of any of the three: None, whichever.
    fresh = Account(file)
    assert fresh.check("Tom", "a good password", code_now(seed, -1)) is None
    assert fresh.check("Tim", "a bad password", code_now(seed, -1)) is None
    assert fresh.check("Tim", "a good password", "000000") is None
    assert fresh.locked


def test_a_recovery_code_stands_in_for_the_authenticator(tmp_path):
    account = Account(tmp_path / "account.json")
    _, shown = set_up(account)
    first = shown["recovery_codes"][0]
    # Shown in capitals, as the setup code and the recovery key are.
    assert all(c == c.upper() for c in shown["recovery_codes"])
    # As shown, or typed in lower case without the dash.
    checked = account.check("Tim", "a good password", first.lower().replace("-", ""))
    assert checked is not None and checked.recovery_codes_left == 9
    assert account.check("Tim", "a good password", first) is None  # once only
    assert account.check("Tim", "a good password", "zzzzz-zzzzz") is None


def test_a_wrong_password_takes_as_long_as_a_right_one(tmp_path, monkeypatch):
    """Nothing told apart by the time taken: a recovery code is hashed whether the password was
    right or not, and a password longer than any can be isn't hashed at all."""
    set_up(Account(tmp_path / "account.json"))
    account = Account(tmp_path / "account.json")
    derived: list[str] = []
    derive = keys.derive

    def counted(secret: str, *args, **kwargs):
        derived.append(secret)
        return derive(secret, *args, **kwargs)

    monkeypatch.setattr(keys, "derive", counted)
    for password in ("a good password", "a bad password"):
        derived.clear()
        assert account.check("Tim", password, "zzzzz-zzzzz") is None
        assert len(derived) == 2
    derived.clear()
    assert account.check("Tim", "x" * (keys.MAX_PASSWORD + 1), "000000") is None
    assert not account.verify_password("x" * 100_000) and derived == []


def test_the_password_alone_unlocks_after_a_restart(tmp_path):
    set_up(Account(tmp_path / "account.json"))
    account = Account(tmp_path / "account.json")
    assert not account.verify_password("a bad password") and account.locked
    assert account.verify_password("a good password") and not account.locked


def test_setup_asks_for_a_fair_password_and_checks_the_app(tmp_path):
    account = Account(tmp_path / "account.json")
    with pytest.raises(AccountError, match="at least 8"):
        account.begin_setup("Tim", "short")
    with pytest.raises(AccountError, match="username"):
        account.begin_setup("  ", "a good password")
    with pytest.raises(AccountError, match="Start setup again"):
        account.finish_setup("123456")
    begun = account.begin_setup("Tim", "a good password")
    assert begun["link"].startswith("otpauth://totp/JIG%3ATim?") and "issuer=JIG" in begun["link"]
    assert seed_of(begun["link"]) == base64.b32decode(begun["key"].replace(" ", ""))
    seed = seed_of(begun["link"])
    wrong = next(c for c in ("000000", "111111") if c != code_now(seed))
    with pytest.raises(AccountError, match="isn't right"):
        account.finish_setup(wrong)
    assert account.needs_setup()  # nothing written yet
    account.finish_setup(code_now(seed))
    with pytest.raises(AccountError, match="set up already"):
        account.begin_setup("Tim", "a good password")


def test_totp_matches_rfc_6238():
    # RFC 6238's test seed and times, its six low digits.
    seed = b"12345678901234567890"
    for when, code in ((59, "287082"), (1111111109, "081804"), (2000000000, "279037")):
        assert totp.code_at(seed, totp.step(when)) == code
    assert totp.matching_step(seed, "287082", -1, now=59 + 30) == 1  # a step behind
    assert totp.matching_step(seed, "287082", 1, now=59) is None  # used


def test_reset_password_with_and_without_the_recovery_key(tmp_path):
    file = tmp_path / "account.json"
    account = Account(file)
    seed, shown = set_up(account)
    data_key = account.data_key
    told = []
    account.listeners.add(lambda: told.append(True))

    with pytest.raises(AccountError, match="doesn't open"):
        reset_password(file, "a new password", keys.new_recovery_key())
    done = reset_password(file, "a new password", shown["recovery_key"].lower())
    assert done.kept and done.recovery_key is None
    # The running engine sees the change and locks; the new password opens the same key.
    assert account.locked and told == [True]
    assert account.check("Tim", "a new password", code_now(seed, 1)) is not None
    assert account.data_key == data_key

    # Without the key: a new data key, and a new recovery key that opens it.
    done = reset_password(file, "a third password")
    assert not done.kept and done.recovery_key
    assert account.verify_password("a third password") and account.data_key != data_key
    reset_password(file, "a fourth password", done.recovery_key)

    # With --authenticator, setup again with the account's own password, keeping the data key.
    key = Account(file)
    key.verify_password("a fourth password")
    reset_password(file, "a fifth password", done.recovery_key, authenticator=True)
    assert account.needs_setup()
    with pytest.raises(AccountError, match="wrong"):
        account.begin_setup("Tim", "a fourth password")
    begun = account.begin_setup("tim", "a fifth password")
    again = account.finish_setup(code_now(seed_of(begun["link"])))
    assert again["recovery_key"] is None and len(again["recovery_codes"]) == 10
    assert account.data_key == key.data_key and account.username == "Tim"


def test_a_reset_between_reading_and_writing_isnt_written_over(tmp_path):
    """`jig reset-password` while the engine changes the account: the engine's change, made from
    what it read before, is refused rather than undoing the reset."""
    file = tmp_path / "account.json"
    account = Account(file)
    set_up(account)

    def change(data: dict) -> dict:
        reset_password(file, "a new password")
        return {**data, "tokens": ["made from before the reset"]}

    with pytest.raises(AccountError, match="changed on the machine"):
        account.change(change)
    # The reset stands, and the engine has read it.
    assert account.locked and account.verify_password("a new password")
    assert "made from before" not in file.read_text()


def test_reset_password_needs_an_account(tmp_path):
    with pytest.raises(AccountError, match="no account"):
        reset_password(tmp_path / "account.json", "a new password")


def logged_codes(paths: Paths) -> list[str]:
    text = (paths.logs / "jig.log").read_text()
    return [line.split("setup code is ")[1][:11] for line in text.splitlines() if "code is" in line]


def test_setup_through_the_api_with_the_logs_code(tmp_path, monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(throttle, "time", types.SimpleNamespace(monotonic=lambda: now[0]))
    paths = paths_in(tmp_path)
    with TestClient(create_app(paths=paths, environ={}, log_stderr=False)) as c:
        assert c.get("/api/account").json()["setup"]
        # The code is in the machine's log, never in Info's.
        [code] = logged_codes(paths)
        assert not any("setup code" in e["message"] for e in c.get("/api/log").json()["entries"])

        # Wrong codes: three, then each next must wait, refused unchecked until then.
        for _ in range(3):
            r = c.post("/api/account/setup/code", json={"setup_code": "x"})
            assert r.status_code == 403 and r.json()["detail"]["code"] == "wrong_setup_code"
        r = c.post("/api/account/setup/code", json={"setup_code": code})
        assert r.status_code == 429 and r.headers["retry-after"] == "5"
        assert r.json()["detail"]["code"] == "too_many_tries"
        now[0] += 5
        assert c.post("/api/account/setup/code", json={"setup_code": code}).json() == {"ok": True}

        begun = c.post(
            "/api/account/setup/authenticator",
            json={"setup_code": code, "username": "Tim", "password": "short"},
        )
        assert begun.status_code == 400
        begun = c.post(
            "/api/account/setup/authenticator",
            json={"setup_code": code, "username": "Tim", "password": "a good password"},
        ).json()
        done = c.post(
            "/api/account/setup",
            json={"setup_code": code, "code": code_now(seed_of(begun["link"]))},
        ).json()
        assert len(done["recovery_codes"]) == 10 and done["recovery_key"]
        assert not c.get("/api/account").json()["setup"]
        # Once set up, setup is closed, whatever the code.
        r = c.post("/api/account/setup/code", json={"setup_code": code})
        assert r.status_code == 409


def test_setups_wrong_codes_are_wrong_tries_a_right_setup_code_with_them(tmp_path, monkeypatch):
    """The setup code is checked with each step, as one try: a right one doesn't clear the
    authenticator's wrong codes."""
    now = [1000.0]
    monkeypatch.setattr(throttle, "time", types.SimpleNamespace(monotonic=lambda: now[0]))
    paths = paths_in(tmp_path)
    with TestClient(create_app(paths=paths, environ={}, log_stderr=False)) as c:
        [code] = logged_codes(paths)
        body = {"setup_code": code, "username": "Tim", "password": "a good password"}
        seed = seed_of(c.post("/api/account/setup/authenticator", json=body).json()["link"])
        wrong = next(n for n in ("000000", "111111") if n != code_now(seed))
        for _ in range(throttle.FREE_TRIES):
            r = c.post("/api/account/setup", json={"setup_code": code, "code": wrong})
            assert r.status_code == 403 and r.json()["detail"]["code"] == "wrong_setup"
        r = c.post("/api/account/setup", json={"setup_code": code, "code": code_now(seed)})
        assert r.status_code == 429
        assert "A setup step failed" in (paths.logs / "jig.log").read_text()
        now[0] += throttle.FIRST_WAIT
        r = c.post("/api/account/setup", json={"setup_code": code, "code": code_now(seed)})
        assert r.status_code == 200


def test_a_setup_code_is_replaced_after_twenty_wrong_tries():
    told: list[str] = []
    code = setup.SetupCode(told.append)
    code.renew()
    for _ in range(setup.RENEW_AFTER):
        assert not code.check("nope")
    assert len(told) == 2 and told[-1] == code.shown and code.failures == {}
    # Ten of Crockford's base32, typed in any case, with or without the dash.
    assert len(code.code) == setup.LENGTH and all(c in keys.ALPHABET for c in code.code)
    assert code.check(f" {code.shown.lower()} ") and code.check(code.code)


def test_wrong_setup_codes_from_many_addresses_leave_the_code_in_the_log_right():
    """Outsiders can't make the logged code stale: wrong codes are counted per address, and the
    code a renewal replaces stays right for a while."""
    now = [0.0]
    told: list[str] = []
    code = setup.SetupCode(told.append, clock=lambda: now[0])
    code.renew()
    logged = code.shown
    for n in range(setup.RENEW_AFTER * 3):
        assert not code.check("nope", f"203.0.113.{n % 7}")
    assert told == [logged] and code.check(logged, "198.51.100.1")
    # From one address, it's replaced; the one before is still right for a while.
    for _ in range(setup.RENEW_AFTER):
        code.check("nope", "203.0.113.9")
    assert len(told) == 2 and code.check(logged) and code.check(told[-1])
    now[0] += setup.STILL_RIGHT + 1
    assert not code.check(logged) and code.check(told[-1])


def test_system_only_variables_are_refused_by_preferences(tmp_path):
    from jig.environment import Environment, InvalidVariable

    environ = {"JIG_DATABASE_PASSWORD": "from compose"}
    env = Environment(tmp_path / "settings.json", environ)
    for name in ("JIG_AUTHENTICATION", "JIG_KEY_FILE", "JIG_DATABASE_PASSWORD"):
        with pytest.raises(InvalidVariable, match="system's environment"):
            env.set(name, "0")
    with pytest.raises(InvalidVariable):
        env.remove("JIG_DATABASE_PASSWORD")
    assert env.describe("JIG_DATABASE_PASSWORD")["system_only"]
    # One written to the file by something else isn't applied, and is dropped from it.
    file = tmp_path / "written.json"
    file.write_text('{"environment": {"JIG_KEY_FILE": "/k", "JIG_AUTHENTICATION": "0", "A": "1"}}')
    written = Environment(file, {"JIG_AUTHENTICATION": "1"})
    assert "JIG_KEY_FILE" not in written.environ and written.environ["A"] == "1"
    assert written.environ["JIG_AUTHENTICATION"] == "1"
    assert written.describe("JIG_AUTHENTICATION")["source"] == "system"
    assert "JIG_KEY_FILE" not in file.read_text()


def test_the_reset_password_command(tmp_path, monkeypatch, capsys):
    from jig import __main__, paths

    monkeypatch.setattr(paths, "resolve_paths", lambda: paths_in(tmp_path))
    file = paths_in(tmp_path).account
    set_up(Account(file))
    answers = iter(["", "a new password", "a new password"])
    monkeypatch.setattr(__main__.getpass, "getpass", lambda _prompt: next(answers))
    signed_in = Sessions(paths_in(tmp_path).sessions)
    token, _key, _ = signed_in.start("a browser", "127.0.0.1")
    assert __main__.reset_password(authenticator=False) == 0
    said = capsys.readouterr().out
    assert "new recovery key" in said and Account(file).verify_password("a new password")
    # Every browser signs in again, though no engine was running to end them.
    assert Sessions(paths_in(tmp_path).sessions).find(token) is None

    # Typed differently the second time: nothing changes.
    answers = iter(["", "another password", "another passwort"])
    assert __main__.reset_password(authenticator=False) == 1
    assert Account(file).verify_password("a new password")


def test_serve_logs_requests_only_while_developing(monkeypatch):
    """uvicorn's line per request would bury the setup code in a user's console."""
    from jig import __main__

    given: list[dict] = []
    monkeypatch.setattr(__main__.uvicorn, "run", lambda *_a, **kw: given.append(kw))
    # main() writes the environment; a copy swapped in puts the real one back afterwards (delenv
    # of a name that's absent records nothing, so what main() set would leak into later tests).
    monkeypatch.setattr(os, "environ", os.environ.copy())
    for name in ("JIG_HOST", "JIG_PORT", "JIG_DEV_EDITOR", "JIG_PROTECT_HOME"):
        os.environ.pop(name, None)
    monkeypatch.setattr("sys.argv", ["jig", "serve", "--host", "127.0.0.1", "--port", "8799"])
    __main__.main()
    monkeypatch.setattr("sys.argv", ["jig", "serve", "--port", "8799", "--reload"])
    __main__.main()
    assert [kw["access_log"] for kw in given] == [False, True]
