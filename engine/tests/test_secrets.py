"""Secrets sealed (docs/architecture/sign-in/secrets.md#secrets): the secret variables Preferences
saves sealed in `settings.json` under the account's data key, plain ones from before sealed at
setup, locked until the password is given after a start, a new password wrapping the key again, a
new recovery key making a new one, the reset with and without the recovery key, and the key file
unlocking at start."""

from __future__ import annotations

import base64
import json

import pytest
from fastapi.testclient import TestClient
from test_sessions import (  # noqa: F401  (fixtures)
    PASSWORD,
    clock,
    engine,
    keep_key,
    make_token,
    paths_in,
    set_up,
    sign_in,
)
from test_tokens import bearer

from jig.account import keys, reset_password, totp
from jig.environment import SECRET_NAME, Environment, InvalidVariable
from jig.operations import Invalid

KEY = "OPENAI_API_KEY"


def stored(paths) -> dict:
    return json.loads(paths.settings.read_text())["environment"]


def saved_before(paths) -> None:
    """Settings from before sign-in: a secret and a setting saved plain."""
    paths.config.mkdir(parents=True)
    plain = {"environment": {KEY: "sk-before", "OLLAMA_HOST": "h:1"}}
    paths.settings.write_text(json.dumps(plain))


def test_secrets_are_sealed_at_setup_and_locked_until_unlocked(engine, tmp_path, clock):  # noqa: F811
    paths = paths_in(tmp_path)
    saved_before(paths)
    environ: dict[str, str] = {}
    with TestClient(engine(environ)) as c:
        seed = set_up(c, paths)
        # Setup sealed the secret saved before; the setting stays plain, and both are in use.
        assert "sealed" in stored(paths)[KEY] and stored(paths)["OLLAMA_HOST"] == "h:1"
        assert "sk-before" not in paths.settings.read_text()
        assert environ[KEY] == "sk-before"
        token = make_token(c, seed, clock, "Tests").json()["token"]

    # Restarted: the session lasts, the secret is locked.
    environ = {}
    app = engine(environ)
    with TestClient(app, cookies=c.cookies, headers=dict(c.headers)) as again:
        assert KEY not in environ and environ["OLLAMA_HOST"] == "h:1"
        assert again.get("/api/account").json()["locked"]
        found = {v["name"]: v for v in again.get("/api/environment").json()["variables"]}
        assert found[KEY]["value"] is None and found[KEY]["source"] == "added"
        assert found[KEY]["locked"] and found[KEY]["secret"]
        with pytest.raises(Invalid, match="locked"):
            app.state.ops.get_variable(KEY)
        # Nor saved while locked: it couldn't be sealed.
        r = again.put(f"/api/environment/{KEY}", json={"value": "sk-new"})
        assert r.status_code == 400 and "locked" in r.json()["detail"]
        # A token doesn't unlock them; the password does.
        script = TestClient(again.app)
        r = script.post("/api/account/unlock", headers=bearer(token), json={"password": PASSWORD})
        assert r.status_code == 403
        r = again.post("/api/account/unlock", json={"password": PASSWORD})
        assert r.json() == {"locked": False}
        assert environ[KEY] == "sk-before"
        assert app.state.ops.get_variable(KEY) == "sk-before"


def test_a_new_password_wraps_the_key_again(engine, tmp_path, clock):  # noqa: F811
    paths = paths_in(tmp_path)
    saved_before(paths)
    with TestClient(engine()) as c:
        seed = set_up(c, paths)
        other = TestClient(c.app)
        assert sign_in(other, seed, clock).status_code == 200
        assert other.get("/api/workflows").status_code == 200

        clock[0] += totp.STEP
        code = totp.code_at(seed, totp.step())
        change = {"password": PASSWORD, "code": code, "new_password": "a better password"}
        r = c.post("/api/account/password", json={**change, "password": "not it at all"})
        assert r.status_code == 403 and r.json()["detail"]["code"] == "wrong_password"
        r = c.post("/api/account/password", json={**change, "new_password": "short"})
        assert r.status_code == 400
        assert c.post("/api/account/password", json=change).json()["ok"]
        # Every other session ends, this one stays.
        assert other.get("/api/workflows").status_code == 401
        assert c.get("/api/workflows").status_code == 200

    environ: dict[str, str] = {}
    with TestClient(engine(environ), cookies=c.cookies, headers=dict(c.headers)) as again:
        assert again.post("/api/account/unlock", json={"password": PASSWORD}).status_code == 403
        clock[0] += 60
        assert again.post("/api/account/unlock", json={"password": "a better password"}).json()
        assert environ[KEY] == "sk-before"

    # QA-120: changed while the secrets are locked, the new password unlocks them, and says so.
    environ = {}
    with TestClient(engine(environ), cookies=c.cookies, headers=dict(c.headers)) as locked:
        assert locked.get("/api/account").json()["locked"]
        clock[0] += totp.STEP
        code = totp.code_at(seed, totp.step())
        change = {"password": "a better password", "code": code, "new_password": "the best one"}
        assert locked.post("/api/account/password", json=change).json() == {
            "ok": True,
            "locked": False,
        }
        assert not locked.get("/api/account").json()["locked"]
        assert environ[KEY] == "sk-before"


def test_a_new_recovery_key_seals_the_secrets_again(engine, tmp_path, clock):  # noqa: F811
    """An old recovery key, a key file's or one with a copy of `account.json` from before, opens
    nothing: the data key is new, and the secrets are sealed again with it."""
    paths = paths_in(tmp_path)
    saved_before(paths)
    with TestClient(engine()) as c:
        seed = set_up(c, paths)
    before = json.loads(paths.account.read_text())
    old_key = keys.unwrap(
        keys.verify_password(before["password"], PASSWORD) or b"", before["data_key"]["password"]
    )
    sealed_before = stored(paths)[KEY]["sealed"]

    # Restarted, so the secrets are locked: the password and a code open them to seal again.
    environ: dict[str, str] = {}
    with TestClient(engine(environ), cookies=c.cookies, headers=dict(c.headers)) as again:
        clock[0] += totp.STEP
        confirm = {"password": PASSWORD, "code": totp.code_at(seed, totp.step())}
        recovery_key = again.post("/api/account/recovery-key", json=confirm).json()["recovery_key"]
        assert environ[KEY] == "sk-before"
    sealed = stored(paths)[KEY]["sealed"]
    assert sealed != sealed_before and "sk-before" not in paths.settings.read_text()
    with pytest.raises(keys.WrongKey):
        keys.unseal(old_key, KEY, sealed)
    after = json.loads(paths.account.read_text())["data_key"]
    data_key = keys.unwrap(keys.recovery_key_wrap(recovery_key), after["recovery"])
    assert data_key != old_key and keys.unseal(data_key, KEY, sealed) == "sk-before"

    # And the password still opens them after a restart.
    environ = {}
    with TestClient(engine(environ), cookies=c.cookies, headers=dict(c.headers)) as again:
        clock[0] += 60
        assert again.post("/api/account/unlock", json={"password": PASSWORD}).json()
        assert environ[KEY] == "sk-before"


@pytest.mark.parametrize("with_key", [True, False])
def test_the_reset_keeps_the_secrets_only_with_the_recovery_key(
    engine,  # noqa: F811
    tmp_path,
    clock,  # noqa: F811
    with_key,
):
    paths = paths_in(tmp_path)
    paths.config.mkdir(parents=True)
    paths.settings.write_text(json.dumps({"environment": {KEY: "sk-before"}}))
    environ: dict[str, str] = {}
    with TestClient(engine(environ)) as c:
        text = (paths.logs / "jig.log").read_text()
        setup_code = text.split("setup code is ")[-1][:11]
        begun = c.post(
            "/api/account/setup/authenticator",
            json={"setup_code": setup_code, "username": "Tim", "password": PASSWORD},
        ).json()
        secret = begun["link"].split("secret=")[1].split("&")[0]
        seed = base64.b32decode(secret + "=" * (-len(secret) % 8))
        done = c.post(
            "/api/account/setup",
            json={"setup_code": setup_code, "code": totp.code_at(seed, totp.step())},
        ).json()
        assert environ[KEY] == "sk-before"

        recovery = done["recovery_key"] if with_key else ""
        reset = reset_password(paths.account, "a new password", recovery, settings=paths.settings)
        assert reset.kept is with_key
        assert reset.removed == ([] if with_key else [KEY])
        # The running engine sees it: everyone signs in again, and the secrets lock.
        assert c.get("/api/workflows").status_code == 401
        assert KEY not in environ
        assert sign_in(c, seed, clock, password="a new password").status_code == 200
        if with_key:
            assert environ[KEY] == "sk-before"
        else:
            assert KEY not in environ and KEY not in stored(paths)


def test_marked_secrets_and_what_cant_be_saved(tmp_path):
    file = tmp_path / "settings.json"
    environ: dict[str, str] = {}
    env = Environment(file, environ)
    # With no account there's nothing to seal with: plain.
    env.set(KEY, "sk-1")
    assert json.loads(file.read_text())["environment"][KEY] == "sk-1"

    env.sealing = lambda: True
    with pytest.raises(InvalidVariable, match="locked"):
        env.set("BACKUP_SPOT", "s3://b", secret=True)
    assert not env.is_secret("BACKUP_SPOT")
    env.set("PLAIN", "p")  # not a secret: saved while locked

    data_key = keys.new_data_key()
    assert env.use_key(data_key) == []
    # The plain secret from before is sealed now; a marked one is sealed whatever its name.
    assert "sealed" in json.loads(file.read_text())["environment"][KEY]
    env.set("BACKUP_SPOT", "s3://b", secret=True)
    saved = json.loads(file.read_text())
    assert "sealed" in saved["environment"]["BACKUP_SPOT"]
    assert saved["secret_variables"] == ["BACKUP_SPOT"] and saved["environment"]["PLAIN"] == "p"
    assert env.describe("BACKUP_SPOT")["secret"]
    with pytest.raises(InvalidVariable, match="start-up"):
        env.set("JIG_LOG_KEEP", "9", secret=True)
    # Reset forgets the mark.
    env.reset("BACKUP_SPOT")
    assert not env.is_secret("BACKUP_SPOT")
    assert "secret_variables" not in json.loads(file.read_text())

    # A sealed value moved to another name doesn't open, and is removed.
    saved = json.loads(file.read_text())
    saved["environment"]["OTHER_TOKEN"] = saved["environment"][KEY]
    file.write_text(json.dumps(saved))
    moved: dict[str, str] = {}
    later = Environment(file, moved)
    later.sealing = lambda: True
    assert later.use_key(data_key) == ["OTHER_TOKEN"]
    assert moved[KEY] == "sk-1" and "OTHER_TOKEN" not in moved
    assert "OTHER_TOKEN" not in json.loads(file.read_text())["environment"]
    # And no value is left in the clear.
    assert "sk-1" not in file.read_text()


def test_the_key_file_unlocks_at_start(engine, tmp_path):  # noqa: F811
    paths = paths_in(tmp_path)
    saved_before(paths)
    key_file = tmp_path / "jig-key"
    environ: dict[str, str] = {"JIG_KEY_FILE": str(key_file)}
    with TestClient(engine(environ)) as c:
        # Named before there's an account: nothing to unlock, and the log says what to do.
        assert "there's no account yet" in (paths.logs / "jig.log").read_text()
        text = (paths.logs / "jig.log").read_text()
        setup_code = text.split("setup code is ")[-1][:11]
        begun = c.post(
            "/api/account/setup/authenticator",
            json={"setup_code": setup_code, "username": "Tim", "password": PASSWORD},
        ).json()
        secret = begun["link"].split("secret=")[1].split("&")[0]
        seed = base64.b32decode(secret + "=" * (-len(secret) % 8))
        answer = c.post(
            "/api/account/setup",
            json={"setup_code": setup_code, "code": totp.code_at(seed, totp.step())},
        )
        keep_key(c, answer)
        done = answer.json()
        assert c.get("/api/account").json()["key_file"] is True
        assert TestClient(c.app).get("/api/account").json()["key_file"] is False

    # Missing, or holding something else: locked, and JIG starts anyway.
    for held in (None, "0000-0000-0000-0000-0000-0000-0000-0000"):
        if held is not None:
            key_file.write_text(held)
        environ = {"JIG_KEY_FILE": str(key_file)}
        with TestClient(engine(environ), cookies=c.cookies, headers=dict(c.headers)) as again:
            assert again.get("/api/account").json()["locked"] and KEY not in environ
    assert "couldn't be read" in (paths.logs / "jig.log").read_text()
    assert "doesn't hold this account's recovery key" in (paths.logs / "jig.log").read_text()

    # The recovery key, as it was shown or typed by hand with a newline: unlocked, no sign-in.
    key_file.write_text(done["recovery_key"].lower().replace("-", " ") + "\n")
    environ = {"JIG_KEY_FILE": str(key_file)}
    app = engine(environ)
    with TestClient(app, cookies=c.cookies, headers=dict(c.headers)) as again:
        assert again.get("/api/account").json()["locked"] is False
        assert environ[KEY] == "sk-before"
        assert app.state.ops.get_variable(KEY) == "sk-before"
    assert "unlocked with the key file" in (paths.logs / "jig.log").read_text()
    assert done["recovery_key"] not in (paths.logs / "jig.log").read_text()


def test_an_authors_name_isnt_a_secret(tmp_path):
    """An author's name is published with what they made: AUTH in it isn't a secret, though
    AUTHORIZATION is. One sealed while AUTHOR counted is saved plain once the key opens it."""
    env = Environment(tmp_path / "settings.json", {})
    # The rule itself, which the editor's Secret tick also uses (JIG_AUTHENTICATION is startup-only,
    # so is_secret says no to it whatever the rule says).
    for name in ("JIG_ASSET_AUTHOR", "GIT_AUTHOR_NAME", "BOOK_AUTHORS", "JIG_AUTHENTICATION"):
        assert not SECRET_NAME.search(name), name
    assert SECRET_NAME.search("AUTHENTICATION_TOKEN") and SECRET_NAME.search("AUTHORIZATION")
    for name in ("JIG_ASSET_AUTHOR", "GIT_AUTHOR_NAME", "BOOK_AUTHORS", "JIG_AUTHENTICATION"):
        assert not env.is_secret(name), name
    for name in (
        "GITHUB_AUTHORIZATION",
        "OAUTH_CLIENT",
        "AUTH",
        "MY_AUTH_HEADER",
        "AUTHENTICATION_TOKEN",
    ):
        assert env.is_secret(name), name

    data_key = keys.new_data_key()
    file = tmp_path / "old.json"
    sealed = keys.seal(data_key, "JIG_ASSET_AUTHOR", "Ada")
    file.write_text(json.dumps({"environment": {"JIG_ASSET_AUTHOR": {"sealed": sealed}}}))
    environ: dict[str, str] = {}
    old = Environment(file, environ)
    assert old.describe("JIG_ASSET_AUTHOR")["locked"]
    assert old.use_key(data_key) == []
    assert environ["JIG_ASSET_AUTHOR"] == "Ada"
    assert json.loads(file.read_text())["environment"]["JIG_ASSET_AUTHOR"] == "Ada"
    assert not old.describe("JIG_ASSET_AUTHOR")["locked"]
