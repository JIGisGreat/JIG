"""Accounts on other services (docs/communication/accounts.md): saved beside the connections,
servers found from an email address, tested over CalDAV and CardDAV, and OAuth for Google and
Microsoft. A `MockTransport` stands in for every server."""

from __future__ import annotations

import asyncio
import json
from urllib.parse import parse_qs, urlsplit

import httpx2 as httpx
import pytest
from helpers import state
from test_operations import client, one

from jig import accounts
from jig.account import gate, keys
from jig.accounts import http
from jig.storage import read_json


def multistatus(*responses: str) -> httpx.Response:
    body = (
        '<?xml version="1.0"?><d:multistatus xmlns:d="DAV:" '
        'xmlns:c="urn:ietf:params:xml:ns:caldav" xmlns:a="urn:ietf:params:xml:ns:carddav">'
        + "".join(f"<d:response>{r}</d:response>" for r in responses)
        + "</d:multistatus>"
    )
    return httpx.Response(207, content=body.encode(), headers={"content-type": "application/xml"})


def prop(href: str, inner: str) -> str:
    return f"<d:href>{href}</d:href><d:propstat><d:prop>{inner}</d:prop></d:propstat>"


class Dav:
    """A CalDAV and CardDAV server at dav.test with two calendars and an address book, and an
    OAuth token endpoint; every request kept."""

    def __init__(self, password: str = "pw", token: str = "access-1"):
        self.seen: list[httpx.Request] = []
        self.password, self.token = password, token
        self.refused = False

    def signed_in(self, r: httpx.Request) -> bool:
        said = r.headers.get("authorization", "")
        good = httpx.BasicAuth("me@example.com", self.password)._auth_header  # noqa: SLF001
        return said in (good, f"Bearer {self.token}")

    def __call__(self, r: httpx.Request) -> httpx.Response:
        self.seen.append(r)
        if r.url.host in ("oauth2.googleapis.com", "login.microsoftonline.com"):
            return self.tokens(r)
        if r.url.host == "example.com" and r.url.path == "/.well-known/caldav":
            return httpx.Response(301, headers={"location": "https://dav.test/dav/"})
        if r.url.host != "dav.test":
            raise httpx.ConnectError("no such host", request=r)
        if not self.signed_in(r):
            return httpx.Response(401)
        body = r.content.decode()
        if "current-user-principal" in body:
            return multistatus(
                prop(
                    r.url.path,
                    "<d:current-user-principal><d:href>/p/me/</d:href></d:current-user-principal>",
                )
            )
        if "calendar-home-set" in body:
            return multistatus(
                prop("/p/me/", "<c:calendar-home-set><d:href>/cal/</d:href></c:calendar-home-set>")
            )
        if "addressbook-home-set" in body:
            return multistatus(
                prop(
                    "/p/me/",
                    "<a:addressbook-home-set><d:href>/card/</d:href></a:addressbook-home-set>",
                )
            )
        if r.url.path == "/cal/":
            return multistatus(
                prop("/cal/", "<d:resourcetype><d:collection/></d:resourcetype>"),
                prop(
                    "/cal/work/",
                    "<d:resourcetype><d:collection/><c:calendar/></d:resourcetype>"
                    "<d:displayname>Work</d:displayname>",
                ),
                prop("/cal/home/", "<d:resourcetype><d:collection/><c:calendar/></d:resourcetype>"),
            )
        if r.url.path == "/card/":
            return multistatus(
                prop(
                    "/card/main/",
                    "<d:resourcetype><d:collection/><a:addressbook/></d:resourcetype>",
                )
            )
        return httpx.Response(404)

    def tokens(self, r: httpx.Request) -> httpx.Response:
        form = parse_qs(r.content.decode())
        if self.refused and form["grant_type"] == ["refresh_token"]:
            return httpx.Response(400, json={"error": "invalid_grant", "error_description": "Gone"})
        return httpx.Response(
            200,
            json={"access_token": self.token, "expires_in": 3600, "refresh_token": "refresh-1"},
        )


@pytest.fixture(name="dav")
def dav_server(monkeypatch):
    server = Dav()
    monkeypatch.setattr(http, "TRANSPORT", httpx.MockTransport(server))
    return server


def test_accounts_are_saved_beside_the_connections_with_variables_named_for_them(tmp_path, dav):
    c = client(tmp_path)
    made = c.post(
        "/api/accounts", json={"kind": "standard", "email": "me@example.com", "name": "Work"}
    ).json()
    assert made["id"] == "work" and made["password"] == "WORK_PASSWORD"
    assert made["uses"] == ["calendars", "contacts", "mail"]
    # Found from the domain's /.well-known/ address, where it was redirected.
    assert made["caldav"] == "https://dav.test/dav/" and made["carddav"] == ""
    assert made["status"] == "no_password"
    saved = read_json(state(c).ops.paths.settings)["accounts"]
    assert [a["id"] for a in saved] == ["work"]
    again = c.post("/api/accounts", json={"kind": "standard", "name": "Work"}).json()
    assert again["id"] == "work-2" and again["password"] == "WORK_2_PASSWORD"
    google = c.post("/api/accounts", json={"kind": "google", "email": "me@gmail.com"}).json()
    assert google["caldav"].startswith("https://apidata.googleusercontent.com/")
    assert google["client_secret"] == "ME_GMAIL_COM_CLIENT_SECRET"
    assert google["status"] == "needs_sign_in"
    assert c.patch("/api/accounts/work", json={"name": "Office"}).json()["id"] == "work"
    assert c.delete("/api/accounts/work-2").is_success
    assert [a["id"] for a in c.get("/api/accounts").json()["accounts"]] == ["work", "me-gmail-com"]


def test_known_services_are_found_without_asking(tmp_path, dav):
    c = client(tmp_path)
    made = c.post("/api/accounts", json={"kind": "standard", "email": "me@icloud.com"}).json()
    assert made["carddav"] == "https://contacts.icloud.com/"
    assert not dav.seen


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"uses": ["films"]}, "can't be used for films"),
        ({"password": "MY PASSWORD"}, "the name of an environment variable"),
        ({"caldav": "dav.test"}, "is a URL"),
        ({"email": "nope"}, "isn't an email address"),
        ({"kind": "google"}, "has no field 'kind'"),
        ({"name": ""}, "give the account a name"),
    ],
)
def test_bad_changes_are_refused(tmp_path, dav, change, message):
    c = client(tmp_path)
    c.post("/api/accounts", json={"kind": "standard", "name": "Work"})
    res = c.patch("/api/accounts/work", json=change)
    assert res.status_code == 400 and message in res.json()["detail"]


def test_a_standard_account_is_tested_over_caldav_and_carddav(tmp_path, dav):
    c = client(tmp_path, environ={"WORK_PASSWORD": "pw"})
    c.post("/api/accounts", json={"kind": "standard", "email": "me@example.com", "name": "Work"})
    c.patch(
        "/api/accounts/work",
        json={"carddav": "https://dav.test/dav/", "uses": ["calendars", "contacts"]},
    )
    got = c.post("/api/accounts/work/test").json()
    # What it found, as the editor translates it: each count a message, joined as a list.
    assert got.pop("said") == {
        "id": "Connected: {found}.",
        "values": {
            "found": {
                "list": [
                    {"id": "{n} calendar", "plural": "{n} calendars", "values": {"n": "2"}},
                    {"id": "{n} address book", "plural": "{n} address books", "values": {"n": "1"}},
                ],
                "or": False,
            }
        },
    }
    assert got == {
        "ok": True,
        "message": "Connected: 2 calendars and 1 address book.",
        "calendars": 2,
        "address_books": 1,
        "folders": None,
    }
    found = state(c).ops
    auth = asyncio.run(found.account_auth("work"))
    names = asyncio.run(accounts.collections("https://dav.test/dav/", "caldav", auth))
    assert [(x.url, x.name) for x in names] == [
        ("https://dav.test/cal/work/", "Work"),
        ("https://dav.test/cal/home/", ""),
    ]
    logged = json.dumps(list(state(c).log.entries), ensure_ascii=False)
    assert "Added the account “Work”" in logged and '"pw"' not in logged


def test_a_wrong_password_or_none_says_so(tmp_path, dav):
    c = client(tmp_path, environ={"WORK_PASSWORD": "wrong"})
    c.post("/api/accounts", json={"kind": "standard", "email": "me@example.com", "name": "Work"})
    got = c.post("/api/accounts/work/test").json()
    assert not got["ok"] and "refused the sign-in (401)" in got["message"]
    c.patch("/api/accounts/work", json={"password": "UNSET"})
    got = c.post("/api/accounts/work/test").json()
    assert got["message"] == "Its password's variable, UNSET, isn't set"
    assert got["said"]["id"] == "Its password's variable, {password}, isn't set"


def signed_in_google(c, dav) -> dict:
    c.post("/api/accounts", json={"kind": "google", "email": "me@gmail.com", "name": "Gmail"})
    c.patch(
        "/api/accounts/gmail",
        json={
            "client_id": "cid",
            "uses": ["calendars", "contacts"],
            "caldav": "https://dav.test/dav/",
            "carddav": "https://dav.test/dav/",
        },
    )
    url = c.post("/api/accounts/gmail/sign-in", json={"address": "http://localhost:5173/x"})
    query = parse_qs(urlsplit(url.json()["url"]).query)
    assert query["redirect_uri"] == ["http://localhost:5173/api/accounts/oauth/callback"]
    assert query["code_challenge_method"] == ["S256"] and query["access_type"] == ["offline"]
    assert query["scope"][0].split() == [
        "openid",
        "email",
        "https://www.googleapis.com/auth/calendar",
        "https://www.googleapis.com/auth/carddav",
    ]
    return query


def test_google_signs_in_with_pkce_and_keeps_only_the_refresh_token(tmp_path, dav):
    c = client(tmp_path, environ={"GMAIL_CLIENT_SECRET": "shh"})
    query = signed_in_google(c, dav)
    back = c.get(
        "/api/accounts/oauth/callback", params={"state": query["state"][0], "code": "the-code"}
    )
    assert back.status_code == 200 and "Signed in to Gmail" in back.text
    form = parse_qs(dav.seen[-1].content.decode())
    assert form["code_verifier"][0] and form["client_secret"] == ["shh"]
    assert form["redirect_uri"] == ["http://localhost:5173/api/accounts/oauth/callback"]
    described = c.get("/api/accounts").json()["accounts"][0]
    assert described["signed_in"] and described["status"] is None
    # A state is used once.
    again = c.get("/api/accounts/oauth/callback", params={"state": query["state"][0], "code": "x"})
    assert again.status_code == 400 and "one JIG is waiting for" in again.text
    got = c.post("/api/accounts/gmail/test").json()
    assert got["ok"] and got["calendars"] == 2
    assert dav.seen[-1].headers["authorization"] == "Bearer access-1"
    assert "refresh-1" not in json.dumps(c.get("/api/accounts").json())


def test_a_refused_refresh_token_signs_the_account_out_with_a_toast(tmp_path, dav):
    c = client(tmp_path)
    query = signed_in_google(c, dav)
    c.get("/api/accounts/oauth/callback", params={"state": query["state"][0], "code": "x"})
    state(c).ops._access.clear()
    dav.refused = True
    got = c.post("/api/accounts/gmail/test").json()
    assert not got["ok"] and "needs signing in again" in got["message"]
    assert c.get("/api/accounts").json()["accounts"][0]["status"] == "needs_sign_in"
    warned = [e for e in state(c).log.entries if e.get("notify")]
    assert "needs signing in again" in warned[-1]["message"]


def test_a_new_client_use_or_address_signs_an_oauth_account_out(tmp_path, dav):
    c = client(tmp_path)
    query = signed_in_google(c, dav)

    def signed_in() -> bool:
        c.get("/api/accounts/oauth/callback", params={"state": query["state"][0], "code": "x"})
        return c.get("/api/accounts").json()["accounts"][0]["signed_in"]

    assert signed_in()
    c.patch("/api/accounts/gmail", json={"uses": ["calendars"]})
    assert c.get("/api/accounts").json()["accounts"][0]["signed_in"]
    c.patch("/api/accounts/gmail", json={"uses": ["calendars", "contacts"]})
    assert not c.get("/api/accounts").json()["accounts"][0]["signed_in"]
    # Its token goes only where the user agreed: a new address signs it out.
    url = c.post("/api/accounts/gmail/sign-in", json={"address": "http://localhost:5173/x"})
    query = parse_qs(urlsplit(url.json()["url"]).query)
    assert signed_in()
    c.patch("/api/accounts/gmail", json={"caldav": "https://elsewhere.test/dav/"})
    assert not c.get("/api/accounts").json()["accounts"][0]["signed_in"]


def test_signing_in_needs_an_oauth_account_with_a_client(tmp_path, dav):
    c = client(tmp_path)
    c.post("/api/accounts", json={"kind": "standard", "name": "Work"})
    c.post("/api/accounts", json={"kind": "microsoft", "name": "Outlook"})
    said = c.post("/api/accounts/work/sign-in", json={"address": "http://localhost:1"})
    assert "signs in with a password" in said.json()["detail"]
    said = c.post("/api/accounts/outlook/sign-in", json={"address": "http://localhost:1"})
    assert "client id first" in said.json()["detail"]


def test_the_callback_is_open_without_a_session_and_refuses_an_unknown_state(tmp_path):
    assert ("GET", "/api/accounts/oauth/callback") in gate.OPEN
    c = client(tmp_path)
    res = c.get("/api/accounts/oauth/callback", params={"state": "<b>x</b>", "code": "x"})
    assert res.status_code == 400 and "<b>" not in res.text


class Sealer:
    def __init__(self, key: bytes | None):
        self.key = key

    def sealing(self) -> bool:
        return True


def test_refresh_tokens_are_sealed_with_the_data_key_and_resealed(tmp_path):
    key = keys.new_data_key()
    sealer = Sealer(key)
    store = accounts.Accounts(tmp_path / "settings.json", sealer)
    store.add(accounts.Account("", "Gmail", "google"))
    store.set_token("gmail", "refresh-1")
    raw = (tmp_path / "settings.json").read_text()
    assert "refresh-1" not in raw and "sealed" in raw
    assert store.token("gmail") == "refresh-1"
    new = keys.new_data_key()
    store.reseal(key, new)
    sealer.key = new
    assert store.token("gmail") == "refresh-1"
    locked = accounts.Accounts(tmp_path / "settings.json", Sealer(None))
    assert locked.token_locked("gmail") and locked.token("gmail") is None
    with pytest.raises(accounts.InvalidAccount, match="locked"):
        locked.set_token("gmail", "x")


def test_the_nodes_do_what_preferences_does(tmp_path, dav):
    with client(tmp_path, environ={"LAB_PASSWORD": "pw"}) as c:
        made = one(
            c,
            "communication.add_account",
            {"kind": "standard", "email": "me@example.com", "name": "Lab"},
            "account",
        )
        assert made["outputs"]["r"] == "lab"
        one(
            c,
            "communication.change_account",
            {"account": "lab", "changes": {"uses": ["calendars"]}},
            "account",
        )
        listed = one(c, "communication.list_accounts", {}, "accounts", "json")["outputs"]["r"]
        assert [(a["id"], a["uses"]) for a in listed] == [("lab", ["calendars"])]
        tested = one(c, "communication.test_account", {"account": "lab"}, "message")
        assert tested["outputs"]["r"] == "Connected: 2 calendars."
        one(
            c,
            "communication.change_account",
            {"account": "lab", "changes": {"client_id": "x"}},
            "account",
        )
        failed = one(c, "communication.sign_in_account", {"account": "lab"}, "url")["outputs"]
        assert "signs in with a password" in failed["error"]
        one(c, "communication.remove_account", {"account": "lab"}, "account")
        assert c.get("/api/accounts").json()["accounts"] == []


def test_delete_everything_removes_the_accounts(tmp_path, dav):
    c = client(tmp_path)
    c.post("/api/accounts", json={"kind": "standard", "name": "Work"})
    assert c.post("/api/delete-everything", json={"confirm": "Delete Everything"}).is_success
    assert c.get("/api/accounts").json()["accounts"] == []
    assert "accounts" not in read_json(state(c).ops.paths.settings)
