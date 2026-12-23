"""API tokens (docs/architecture/sign-in/sessions.md#api-tokens): made signed in and shown once,
kept hashed, sent as a bearer token on requests and WebSockets, kept out of the account and
what only the user may do, and revoked."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient
from helpers import signed_file
from starlette.websockets import WebSocketDisconnect
from test_asset_libraries import greetings
from test_import_export import doc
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
from test_signed_imports import package

from jig.account import Account, Tokens, reset_password, sessions, totp
from jig.account import account as account_module
from jig.app import create_app

EDITOR = {"x-jig-client": "tab-1"}


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_a_token_reaches_what_a_session_does_but_the_account(engine, tmp_path, clock):  # noqa: F811
    paths = paths_in(tmp_path)
    with TestClient(engine()) as c:
        seed = set_up(c, paths)
        made = make_token(c, seed, clock, "Backups").json()
        secret = made.pop("token")
        assert secret.startswith("jig_") and made["name"] == "Backups" and made["used"] is None
        # Kept hashed: the file never has it.
        assert secret not in paths.account.read_text()

        script = TestClient(c.app)
        assert script.get("/api/workflows").status_code == 401
        assert script.get("/api/workflows", headers=bearer(secret)).status_code == 200
        assert script.get("/api/account", headers=bearer(secret)).json()["signed_in"]
        assert "paths" in script.get("/api/health", headers=bearer(secret)).json()
        # Not the account: it can't make, list or revoke tokens, unlock or sign out everywhere.
        for method, path in (
            ("GET", "/api/account/tokens"),
            ("POST", "/api/account/tokens"),
            ("DELETE", f"/api/account/tokens/{made['id']}"),
            ("POST", "/api/account/unlock"),
            ("POST", "/api/account/sign-out-everywhere"),
        ):
            r = script.request(method, path, headers=bearer(secret), json={"name": "x"})
            assert r.status_code == 403, path
        # One made up, or the session's cookie value sent as one, is refused.
        r = script.get("/api/workflows", headers=bearer("jig_" + "x" * 43))
        assert r.status_code == 401 and "revoked" in r.json()["detail"]

        listed = c.get("/api/account/tokens").json()
        assert [t["name"] for t in listed] == ["Backups"] and listed[0]["used"]
        assert "hash" not in listed[0]
        r = make_token(c, seed, clock, " backups ")
        assert r.status_code == 400 and "already" in r.json()["detail"]
        assert make_token(c, seed, clock, "  ").status_code == 400

        # Revoking one asks for the password and a code again: a session taken can't stop the
        # owner's scripts.
        revoking = f"/api/account/tokens/{made['id']}"
        r = c.delete(revoking)
        assert r.status_code == 403 and r.json()["detail"]["code"] == "wrong_password"
        assert script.get("/api/workflows", headers=bearer(secret)).status_code == 200
        assert c.request("DELETE", revoking, json=confirming(seed, clock)).json() == {"ok": True}
        assert script.get("/api/workflows", headers=bearer(secret)).status_code == 401
        assert c.request("DELETE", revoking, json=confirming(seed, clock)).status_code == 404


def test_a_token_isnt_told_a_secrets_value(engine, tmp_path, clock):  # noqa: F811
    """A script keeps its token where others may read it: it's told a secret is set, not what it
    is, while a session sees it in Preferences."""
    paths = paths_in(tmp_path)
    with TestClient(engine()) as c:
        seed = set_up(c, paths)
        secret = make_token(c, seed, clock, "Script").json()["token"]
        c.put("/api/environment/MY_API_KEY", json={"value": "sk-hidden"}).raise_for_status()
        c.put("/api/environment/GREETING", json={"value": "hello"}).raise_for_status()
        script = TestClient(c.app)

        def listed(client: TestClient, **headers: str) -> dict:
            variables = client.get("/api/environment", headers=headers).json()["variables"]
            return {v["name"]: v for v in variables}

        seen = listed(script, **bearer(secret))
        assert seen["MY_API_KEY"]["value"] is None and seen["MY_API_KEY"]["hidden"]
        assert seen["GREETING"]["value"] == "hello" and "hidden" not in seen["GREETING"]
        assert listed(c)["MY_API_KEY"]["value"] == "sk-hidden"
        # Nor Preferences' value beside a project's, which a session sees.
        p = c.post("/api/projects", json={"name": "Garden"}).json()
        at = f"/api/environment?project={p['key']}"
        mine = {v["name"]: v for v in c.get(at).json()["variables"]}
        assert mine["MY_API_KEY"]["preferences"] == "sk-hidden"
        r = script.get(at, headers=bearer(secret))
        assert r.status_code == 200 and "sk-hidden" not in r.text
        # Nor in what a change answers.
        r = script.put(
            "/api/environment/MY_API_KEY", json={"value": "sk-new"}, headers=bearer(secret)
        )
        assert r.json()["value"] is None and "sk-new" not in r.text
        r = script.post("/api/environment/MY_API_KEY/reset", headers=bearer(secret))
        assert r.status_code == 200 and r.json()["value"] is None


def test_a_tokens_websockets_close_when_its_revoked(engine, tmp_path, clock):  # noqa: F811
    paths = paths_in(tmp_path)
    with TestClient(engine()) as c:
        seed = set_up(c, paths)
        made = make_token(c, seed, clock, "Watcher").json()
        script = TestClient(c.app)
        with script.websocket_connect("/api/events", headers=bearer(made["token"])) as ws:
            assert ws.receive_json()["type"] == "hello"
            c.request("DELETE", f"/api/account/tokens/{made['id']}", json=confirming(seed, clock))
            with pytest.raises(WebSocketDisconnect) as ended:
                while True:
                    ws.receive_json()
            assert ended.value.code == 4401


def test_tokens_last_across_restarts_and_a_password_reset(engine, tmp_path, clock):  # noqa: F811
    paths = paths_in(tmp_path)
    with TestClient(engine()) as c:
        seed = set_up(c, paths)
        secret = make_token(c, seed, clock, "Tests").json()["token"]
    reset_password(paths.account, "a new password")
    with TestClient(engine()) as c:
        assert c.get("/api/workflows", headers=bearer(secret)).status_code == 200


def test_making_a_token_asks_for_the_password_and_a_code(engine, tmp_path, clock):  # noqa: F811
    """A browser left signed in, or a session taken, doesn't make lasting access."""
    paths = paths_in(tmp_path)
    with TestClient(engine()) as c:
        seed = set_up(c, paths)
        assert c.post("/api/account/tokens", json={"name": "Kept"}).status_code == 422
        r = make_token(c, seed, clock, "Kept", code="000000")
        assert r.status_code == 403 and r.json()["detail"]["code"] == "wrong_password"
        r = make_token(c, seed, clock, "Kept", password="not it")
        assert r.status_code == 403
        assert c.get("/api/account/tokens").json() == []
        # A wrong name is said before the code is used up.
        assert make_token(c, seed, clock, "  ").status_code == 400
        assert make_token(c, seed, clock, "Kept").status_code == 200
        log = (paths.logs / "jig.log").read_text()
        assert "Making an API token failed" in log


def test_signing_out_everywhere_and_a_new_password_can_revoke_tokens(engine, tmp_path, clock):  # noqa: F811
    paths = paths_in(tmp_path)
    with TestClient(engine()) as c:
        seed = set_up(c, paths)
        kept = make_token(c, seed, clock, "Kept").json()["token"]
        script = TestClient(c.app)
        # Offered, not done: without asking, tokens last.
        c.post("/api/account/sign-out-everywhere", json={})
        assert script.get("/api/workflows", headers=bearer(kept)).status_code == 200
        clock[0] += 30
        sign_in(c, seed, clock).raise_for_status()
        first = make_token(c, seed, clock, "First").json()["token"]
        with script.websocket_connect("/api/events", headers=bearer(first)) as ws:
            assert ws.receive_json()["type"] == "hello"
            # Revoking them asks for the password and a code again.
            r = c.post("/api/account/sign-out-everywhere", json={"revoke_tokens": True})
            assert r.status_code == 403 and r.json()["detail"]["code"] == "wrong_password"
            body = {"revoke_tokens": True, **confirming(seed, clock)}
            r = c.post("/api/account/sign-out-everywhere", json=body)
            assert r.status_code == 200
            with pytest.raises(WebSocketDisconnect) as ended:
                while True:
                    ws.receive_json()
            assert ended.value.code == 4401
        for token in (kept, first):
            assert script.get("/api/workflows", headers=bearer(token)).status_code == 401
        assert "Revoked every API token (2)" in (paths.logs / "jig.log").read_text()

        # A new password, likewise.
        clock[0] += 30
        sign_in(c, seed, clock).raise_for_status()
        second = make_token(c, seed, clock, "Second").json()["token"]
        clock[0] += 30
        changed = {"password": PASSWORD, "code": totp.code_at(seed, totp.step())}
        changed |= {"new_password": "another good one", "revoke_tokens": True}
        assert c.post("/api/account/password", json=changed).status_code == 200
        assert script.get("/api/workflows", headers=bearer(second)).status_code == 401
        assert c.get("/api/account/tokens").json() == []


def test_tokens_are_made_only_with_an_account(tmp_path, clock):  # noqa: F811
    with TestClient(create_app(paths=paths_in(tmp_path), environ={}, log_stderr=False)) as c:
        r = make_token(c, bytes(20), clock, "Tests")
        assert r.status_code == 409


def test_tokens_arent_made_with_sign_in_off(engine, tmp_path, clock):  # noqa: F811
    """Anyone reaching JIG then could make one to keep for after it's turned on. Those made
    before are still listed and revoked."""
    paths = paths_in(tmp_path)
    with TestClient(engine()) as c:
        seed = set_up(c, paths)
        made = make_token(c, seed, clock, "Tests").json()
    with TestClient(engine({"JIG_AUTHENTICATION": "0"})) as c:
        r = make_token(c, seed, clock, "Later")
        assert r.status_code == 409 and "turned off" in r.json()["detail"]
        assert [t["name"] for t in c.get("/api/account/tokens").json()] == ["Tests"]
        revoking = f"/api/account/tokens/{made['id']}"
        assert c.request("DELETE", revoking, json=confirming(seed, clock)).json() == {"ok": True}


def test_when_a_token_was_last_used_is_saved_now_and_then(tmp_path):
    file = tmp_path / "account.json"
    account_module.write(file, {"version": 1, "username": "Tim", "password": {"hash": "x"}})
    now = [1000.0]
    tokens = Tokens(Account(file), clock=lambda: now[0])
    secret, made = tokens.make("Tests")
    saved = lambda: json.loads(file.read_text())["tokens"][0]["used"]  # noqa: E731
    now[0] += 5
    assert tokens.find(secret) is not None
    assert saved() == 1005  # never saved before
    now[0] += 60
    tokens.find(secret)
    assert saved() == 1005 and tokens.list()[0]["used"] == 1065
    now[0] += sessions.SAVE_USE_EVERY
    tokens.find(secret)
    assert saved() == now[0]
    assert tokens.find("jig_wrong") is None and tokens.find(secret[4:]) is None


def refused(r) -> None:
    assert r.status_code == 403, r.text
    detail = r.json()["detail"]
    assert detail["code"] == "session_only" and "not a token" in detail["message"]


def test_a_token_cant_trust_allow_untrusted_or_unlock_but_a_session_can(engine, tmp_path, clock):  # noqa: F811
    """What only the user may do, a token can't
    (docs/architecture/operations/how-it-works.md#the-exceptions): trusting a signer, importing or
    allowing an asset library no trusted signer signed, unlocking a workflow and signing a package
    are a signed-in browser's alone. A token may still import what a trusted signer signed, and
    export unsigned."""
    paths = paths_in(tmp_path)
    with TestClient(engine()) as c:
        seed = set_up(c, paths)
        secret = make_token(c, seed, clock, "Script").json()["token"]
        script = TestClient(c.app, headers={**bearer(secret), **EDITOR})

        # Trusting a signer: the key's own fields are right, the token alone is wrong.
        key = c.post("/api/ssh/keys", json={"name": "Signing", "type": "ed25519"}).json()
        body = {"public_key": key["public_key"], "fingerprint": key["fingerprint"]}
        body |= {"name": "Ada", "confirm": True}
        refused(script.post("/api/ssh/signers", json=body))
        assert c.get("/api/ssh/signers").json()["signers"] == []
        assert c.post("/api/ssh/signers", json=body, headers=EDITOR).status_code == 200

        # Importing what no trusted signer signed: refused with `allow_untrusted`, and without it
        # it's the usual refusal; a package a trusted signer signed is imported.
        plain = tmp_path / "plain.jig"
        plain.write_text(json.dumps(package()))
        bodies = {"path": str(plain), "conflict": "replace"}
        refused(script.post("/api/import", json={**bodies, "allow_untrusted": True}))
        assert script.post("/api/import", json=bodies).status_code == 400
        assert c.get("/api/workflows/calm").status_code == 404
        trusted = tmp_path / "trusted.jig"
        signed_file(c, package("Trusted"), trusted)
        r = script.post("/api/import", json={"path": str(trusted), "conflict": "replace"})
        assert r.status_code == 200 and c.get("/api/workflows/calm").json()["name"] == "Trusted"
        r = c.post("/api/import", json={**bodies, "allow_untrusted": True})
        assert r.status_code == 200 and c.get("/api/workflows/calm").json()["name"] == "Calm"

        # An asset library no trusted signer signed: neither added nor changed to by a token.
        unsigned = greetings(tmp_path / "unsigned.jig")
        library = {"path": str(unsigned), "allow_untrusted": True}
        refused(script.post("/api/asset-libraries", json=library))
        assert script.post("/api/asset-libraries", json={"path": str(unsigned)}).status_code == 409
        lid = c.post("/api/asset-libraries", json=library).json()["id"]
        refused(script.patch(f"/api/asset-libraries/{lid}", json=library))
        assert c.patch(f"/api/asset-libraries/{lid}", json=library).status_code == 200

        # Unlocking a workflow.
        c.put("/api/workflows/w", json=doc("w", "Mine")).raise_for_status()
        c.post("/api/workflows/w/lock").raise_for_status()
        refused(script.post("/api/workflows/w/unlock", json={"confirm": True}))
        assert c.get("/api/workflows/w").json()["locked"] is True
        r = c.post("/api/workflows/w/unlock", json={"confirm": True}, headers=EDITOR)
        assert r.json() == {"ok": True, "changed": True, "revision": r.json()["revision"]}

        # Signing a package: a token exports unsigned, never signed; the session signs.
        signed = {"workflows": ["w"], "path": "signed.jig", "sign_package_with": key["id"]}
        refused(script.post("/api/export", json=signed))
        refused(script.post("/api/backup", json={"path": "b.jig", "sign_package_with": key["id"]}))
        assert not list(paths.files.glob("*.jig"))
        plain = script.post("/api/export", json={**signed, "sign_package_with": ""})
        assert plain.status_code == 200, plain.text
        r = c.post("/api/export", json=signed, headers=EDITOR)
        assert r.status_code == 200 and r.json()["path"].endswith("signed.jig")


def test_a_token_doesnt_reach_jigs_own_files(engine, tmp_path, clock):  # noqa: F811
    """Not the account, the signers it may not trust, nor JIG's documents, through the files API
    or any other (QA-9); a session still does."""
    paths = paths_in(tmp_path)
    with TestClient(engine()) as c:
        seed = set_up(c, paths)
        secret = make_token(c, seed, clock, "Script").json()["token"]
        script = TestClient(c.app, headers=bearer(secret))
        account = str(paths.account)
        for path in (account, str(paths.config / "trusted_signers")):
            r = script.get("/api/files/text", params={"path": path})
            assert r.status_code == 400 and "only the user" in r.text
            assert script.get("/api/files/raw", params={"path": path}).status_code == 400
            assert script.get("/api/files/info", params={"path": path}).status_code == 400
            r = script.put("/api/files/text", json={"path": path, "text": "{}", "overwrite": True})
            assert r.status_code == 400
        assert script.get("/api/files", params={"path": str(paths.config)}).status_code == 400
        wf = str(paths.data / "workflows" / "w.json")
        r = script.put("/api/files/text", json={"path": wf, "text": "{}", "overwrite": True})
        assert r.status_code == 400 and "only the user" in r.text
        r = script.post("/api/files/copy", json={"path": account, "folder": str(paths.files)})
        assert r.status_code == 400
        # Its own files are as ever.
        r = script.put("/api/files/text", json={"path": "a.txt", "text": "hi"})
        assert r.status_code == 200
        assert script.get("/api/files/text?path=a.txt").json()["text"] == "hi"
        # A session still reaches them, from the File Browser.
        assert c.get("/api/files/text", params={"path": account}).status_code == 200
