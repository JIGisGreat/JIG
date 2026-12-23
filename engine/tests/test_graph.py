"""Microsoft accounts through Microsoft Graph (docs/communication/accounts.md#microsoft-graph):
calendars and contacts as their uses, with Graph's scopes; an access token per resource from one
refresh token; Test Account over Graph, paged and throttled; and the adapter calendars, task
lists and address books are synced through, Graph's for Outlook's calendars. `GraphServer`
stands in for Microsoft."""

from __future__ import annotations

import asyncio
import json
import time
from urllib.parse import parse_qs, urlsplit

import pytest
from graph_server import GraphServer
from helpers import state
from test_accounts import Sealer
from test_operations import client

from jig import accounts
from jig.accounts import graph, graph_calendars, graph_contacts, graph_tasks, http

GRAPH_SCOPES = [
    "https://graph.microsoft.com/User.Read",
    "https://graph.microsoft.com/Calendars.ReadWrite",
    "https://graph.microsoft.com/Tasks.ReadWrite",
    "https://graph.microsoft.com/Contacts.ReadWrite",
]
MAIL_SCOPES = [
    "https://outlook.office.com/IMAP.AccessAsUser.All",
    "https://outlook.office.com/SMTP.Send",
]


@pytest.fixture(name="server")
def graph_server(monkeypatch) -> GraphServer:
    s = GraphServer()
    monkeypatch.setattr(http, "TRANSPORT", s.transport())
    waited: list[float] = []

    async def sleep(seconds: float) -> None:
        waited.append(seconds)

    monkeypatch.setattr(graph, "sleep", sleep)
    s.waited = waited  # type: ignore[attr-defined]
    return s


def signed_in(c, uses: list[str] | None = None) -> list[str]:
    """An Outlook account signed in, for `uses`; returns the scopes it asked for."""
    c.post("/api/accounts", json={"kind": "microsoft", "email": "me@outlook.com"})
    c.patch("/api/accounts/me-outlook-com", json={"client_id": "cid", "name": "Outlook"})
    if uses is not None:
        c.patch("/api/accounts/me-outlook-com", json={"uses": uses})
    url = c.post("/api/accounts/me-outlook-com/sign-in", json={"address": "http://localhost:1"})
    query = parse_qs(urlsplit(url.json()["url"]).query)
    back = c.get("/api/accounts/oauth/callback", params={"state": query["state"][0], "code": "x"})
    assert back.status_code == 200
    return query["scope"][0].split()


def test_a_microsoft_account_has_calendars_and_contacts_through_graph(tmp_path, server):
    c = client(tmp_path)
    kind = next(k for k in c.get("/api/accounts").json()["kinds"] if k["kind"] == "microsoft")
    assert kind["graph"] and kind["uses"] == ["calendars", "contacts", "mail"]
    assert signed_in(c) == ["openid", "email", "offline_access", *GRAPH_SCOPES, *MAIL_SCOPES]
    made = c.get("/api/accounts").json()["accounts"][0]
    assert made["uses"] == ["calendars", "contacts", "mail"] and made["caldav"] == ""
    # Its token is Graph's, and goes to no CalDAV address.
    res = c.patch("/api/accounts/me-outlook-com", json={"caldav": "https://dav.test/"})
    assert res.status_code == 400 and "through Microsoft Graph" in res.json()["detail"]


def test_one_typed_before_graph_keeps_no_caldav_address(tmp_path):
    saved = {"id": "ms", "name": "MS", "kind": "microsoft", "caldav": "https://dav.test/"}
    (tmp_path / "settings.json").write_text(json.dumps({"accounts": [saved]}))
    store = accounts.Accounts(tmp_path / "settings.json", Sealer(None))
    assert store.get("ms").caldav == ""


def test_test_account_counts_over_graph_with_a_token_for_graph(tmp_path, server):
    c = client(tmp_path)
    signed_in(c, ["calendars", "contacts"])
    got = c.post("/api/accounts/me-outlook-com/test").json()
    assert got.pop("said")["id"] == "Connected: {found}."
    assert got == {
        "ok": True,
        "message": "Connected: 3 calendars, 1 task list and 2 address books.",
        "calendars": 3,
        "address_books": 2,
        "folders": None,
    }
    # The refresh asked for Graph's scopes alone, and its new refresh token was kept.
    assert server.forms[-1]["scope"][0].split() == [*GRAPH_SCOPES, "offline_access"]
    assert state(c).ops.accounts.token("me-outlook-com") == f"refresh-{server.refreshes}"
    # Three calendars, two to a page: two requests, the second by its next link.
    pages = [r for r in server.seen if r.url.path == "/v1.0/me/calendars"]
    assert len(pages) == 2 and pages[1].url.params["$skip"] == "2"
    # The token lasts: a second test asks for no other.
    asked = len(server.forms)
    assert c.post("/api/accounts/me-outlook-com/test").json()["ok"]
    assert len(server.forms) == asked


def test_mail_and_graph_each_get_a_token_of_their_own(tmp_path, server):
    c = client(tmp_path)
    signed_in(c)
    ops = state(c).ops
    assert asyncio.run(ops.account_auth("me-outlook-com")).token == "outlook-token"
    assert server.forms[-1]["scope"][0].split() == [*MAIL_SCOPES, "offline_access"]
    for use in ("calendars", "contacts"):
        assert asyncio.run(ops.account_auth("me-outlook-com", use)).token == "graph-token"
    assert len(server.forms) == 3  # the code's, then one for each resource
    # Microsoft's token endpoint needs the code redeemed for scopes, all on one resource.
    code = server.forms[0]
    assert code["grant_type"] == ["authorization_code"]
    redeemed = code["scope"][0].split()
    assert redeemed[-1] == "offline_access"
    assert len({urlsplit(x).hostname for x in redeemed[:-1]}) == 1
    # Its calendars and contacts are synced through Graph's adapters.
    adapter = asyncio.run(ops.account_adapter("me-outlook-com", "calendars"))
    assert isinstance(adapter, graph_calendars.GraphCalendars)
    adapter = asyncio.run(ops.account_adapter("me-outlook-com", "contacts"))
    assert isinstance(adapter, graph_contacts.GraphContacts)
    adapter = asyncio.run(ops.account_adapter("me-outlook-com", "tasks"))
    assert isinstance(adapter, graph_tasks.GraphTasks)
    # Signed out, both go.
    c.patch("/api/accounts/me-outlook-com", json={"client_id": "other"})
    assert not [k for k in ops._access if k[0] == "me-outlook-com"]


def test_a_throttled_request_waits_out_retry_after(tmp_path, server):
    c = client(tmp_path)
    signed_in(c, ["contacts"])
    server.throttle = 2
    assert c.post("/api/accounts/me-outlook-com/test").json()["ok"]
    assert server.waited == [3.0, 3.0]
    # Without Retry-After, twice as long each time; still busy after a few, it says so.
    server.waited.clear()
    server.throttle, server.retry_after = 100, ""
    got = c.post("/api/accounts/me-outlook-com/test").json()
    assert not got["ok"] and "busy (429)" in got["message"]
    assert server.waited == [2.0, 4.0, 8.0, 16.0]


def test_graph_is_followed_only_on_graph_and_a_refused_token_says_so(tmp_path, server):
    c = client(tmp_path)
    signed_in(c, ["calendars"])
    server.next_link = "https://elsewhere.test/v1.0/me/calendars?$skip=2"
    got = c.post("/api/accounts/me-outlook-com/test").json()
    assert not got["ok"] and "another server" in got["message"]
    assert not [r for r in server.seen if r.url.host == "elsewhere.test"]
    server.next_link = None
    ops = state(c).ops
    ops._access[("me-outlook-com", "graph.microsoft.com")] = accounts.Tokens(
        "stale", time.time() + 3600, None
    )
    got = c.post("/api/accounts/me-outlook-com/test").json()
    assert got["message"] == (
        "Microsoft Graph refused the sign-in (InvalidAuthenticationToken: Access token is empty.)"
    )
