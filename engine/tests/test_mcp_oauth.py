"""Signing in to MCP servers (docs/ai/mcp/signing-in.md), with `mcp_server.py --oauth`: a server
that asks says so, Sign In registers JIG and gives its sign-in page, the callback keeps the tokens
(sealed once there's an account), a session carries them and renews them as they run out, and
Sign Out forgets them."""

from __future__ import annotations

import json
import time
from urllib.parse import urlsplit

import httpx2 as httpx
import pytest
from helpers import state
from test_mcp import serving
from test_operations import client, one

from jig import mcp
from jig.mcp import Grant
from jig.sealed import Locked, Sealed
from jig.storage import read_json

ADDRESS = "http://testserver"


def agree(c, sign_in: dict) -> httpx.Response:
    """What the user's browser does: opens the sign-in page, which sends it straight back."""
    page = httpx.get(sign_in["url"], follow_redirects=False)
    assert page.status_code in (302, 303, 307), page.text
    back = urlsplit(page.headers["location"])
    assert f"{back.scheme}://{back.netloc}" == ADDRESS
    return c.get(f"{back.path}?{back.query}")


def added(c, url: str) -> str:
    return c.post(
        "/api/mcp/servers", json={"name": "Hosted", "transport": "http", "url": url}
    ).json()["id"]


def described(c, id: str) -> dict:
    return next(s for s in c.get("/api/mcp/servers").json()["servers"] if s["id"] == id)


def stored(c) -> dict:
    return read_json(state(c).ops.paths.settings).get("mcp_tokens", {})


def test_a_server_that_asks_is_signed_in_to_and_out_of(tmp_path):
    with serving("--oauth", env={"MCP_TEST_TOKEN_SECONDS": "2"}) as url, client(tmp_path) as c:
        s = added(c, url)
        got = c.post(f"/api/mcp/servers/{s}/test").json()
        assert not got["ok"]
        assert "asks JIG to sign in" in got["message"]
        assert described(c, s)["status"] == "needs_sign_in"
        assert not described(c, s)["signed_in"]

        sign_in = c.post(f"/api/mcp/servers/{s}/sign-in", json={"address": ADDRESS}).json()
        assert sign_in["url"].startswith(url.removesuffix("/mcp") + "/authorize?")
        assert "code_challenge=" in sign_in["url"]
        back = agree(c, sign_in)
        assert back.status_code == 200, back.text
        assert "Signed in to Hosted" in back.text
        now = described(c, s)
        assert now["signed_in"] and now["status"] is None
        # Kept plain, as there's no account to seal with in these tests; the client JIG
        # registered, and where the server's metadata says to renew the token.
        grant = Grant.model_validate_json(stored(c)[s])
        assert grant.tokens and grant.tokens.refresh_token
        assert grant.client and grant.client.client_id
        assert grant.metadata and str(grant.metadata.token_endpoint).endswith("/token")
        assert grant.url == url  # where its token goes, and nowhere else

        got = c.post(f"/api/mcp/servers/{s}/test").json()
        assert got["ok"], got["message"]
        assert len(got["tools"]) == 7
        # The token runs out, and is renewed as the next request goes.
        first = grant.tokens.access_token
        time.sleep(2.5)
        assert one(
            c,
            "agents.call_mcp_tool",
            {"server": s, "tool": "add", "arguments": {"a": 1, "b": 2}},
            "result",
            "json",
        )["outputs"]["r"] == {"result": 3}
        renewed = Grant.model_validate_json(stored(c)[s])
        assert renewed.tokens and renewed.tokens.access_token != first

        # A sign-in page used twice, or one JIG never gave, isn't let in.
        assert c.get("/api/mcp/oauth/callback?state=nope&code=x").status_code == 400

        out = c.post(f"/api/mcp/servers/{s}/sign-out").json()
        assert not out["signed_in"]
        assert s not in stored(c)
        got = c.post(f"/api/mcp/servers/{s}/test").json()
        assert not got["ok"] and "asks JIG to sign in" in got["message"]


def test_a_new_address_signs_out_and_removing_forgets(tmp_path):
    with serving("--oauth") as url, client(tmp_path) as c:
        s = added(c, url)
        agree(c, c.post(f"/api/mcp/servers/{s}/sign-in", json={"address": ADDRESS}).json())
        assert described(c, s)["signed_in"]
        c.patch(f"/api/mcp/servers/{s}", json={"name": "Renamed"})
        assert described(c, s)["signed_in"]
        c.patch(f"/api/mcp/servers/{s}", json={"url": url + "/"})
        assert not described(c, s)["signed_in"]
        c.patch(f"/api/mcp/servers/{s}", json={"url": url})
        agree(c, c.post(f"/api/mcp/servers/{s}/sign-in", json={"address": ADDRESS}).json())
        assert described(c, s)["signed_in"]
        # A token signed in at another address (a variable now filling in another) isn't sent.
        ops = state(c).ops
        grant = ops.mcp_grants.get(s)
        assert grant is not None
        ops.mcp_grants.put(s, grant.model_copy(update={"url": "http://elsewhere.example/mcp"}))
        assert c.portal is not None
        c.portal.call(ops.mcp_sessions.close, s)
        got = c.post(f"/api/mcp/servers/{s}/test").json()
        assert not got["ok"] and "asks JIG to sign in" in got["message"]
        c.delete(f"/api/mcp/servers/{s}")
        assert stored(c) == {}


def test_a_sign_in_waiting_when_the_address_changes_is_dropped(tmp_path):
    with serving("--oauth") as url, client(tmp_path) as c:
        s = added(c, url)
        waiting = c.post(f"/api/mcp/servers/{s}/sign-in", json={"address": ADDRESS}).json()
        c.patch(f"/api/mcp/servers/{s}", json={"url": url + "/"})
        back = agree(c, waiting)
        assert back.status_code == 400
        assert not described(c, s)["signed_in"] and stored(c) == {}


def test_a_server_that_doesnt_ask_and_one_that_isnt_an_address(tmp_path):
    with serving() as url, client(tmp_path, environ={"KEY": "secret"}) as c:
        s = added(c, url)
        c.patch(f"/api/mcp/servers/{s}", json={"headers": {"X-Test-Key": "${KEY}"}})
        got = c.post(f"/api/mcp/servers/{s}/sign-in", json={"address": ADDRESS}).json()
        assert got["url"] is None and "without signing in" in got["message"]
        # A 401 without OAuth's challenge is a key that's wrong, not a sign-in.
        c.patch(f"/api/mcp/servers/{s}", json={"headers": {}})
        got = c.post(f"/api/mcp/servers/{s}/test").json()
        assert "401" in got["message"] and described(c, s)["status"] is None
        cmd = c.post("/api/mcp/servers", json={"name": "Cmd", "command": "uvx"}).json()["id"]
        res = c.post(f"/api/mcp/servers/{cmd}/sign-in", json={"address": ADDRESS})
        assert res.status_code == 400 and "only a server at an address" in res.text


def test_the_users_own_client_and_its_secret_as_a_variable(tmp_path):
    with client(tmp_path) as c:
        s = added(c, "https://mcp.example.com/mcp")
        res = c.patch(f"/api/mcp/servers/{s}", json={"client_secret": "hunter2"})
        assert res.status_code == 400 and "names a variable" in res.text
        now = c.patch(
            f"/api/mcp/servers/{s}",
            json={"client_id": "abc", "client_secret": "${MCP_SECRET}"},
        ).json()
        assert now["variables"] == [{"name": "MCP_SECRET", "set": False}]
        assert now["status"] == "no_variables"


def test_the_sign_in_nodes(tmp_path):
    with serving("--oauth") as url, client(tmp_path) as c:
        s = added(c, url)
        got = one(
            c, "agents.sign_in_mcp_server", {"server": s, "address": ADDRESS}, "url", "string"
        )
        assert got["outputs"]["r"].startswith(url.removesuffix("/mcp") + "/authorize?")
        agree(c, {"url": got["outputs"]["r"]})
        assert described(c, s)["signed_in"]
        one(c, "agents.sign_out_mcp_server", {"server": s}, "server", "string")
        assert not described(c, s)["signed_in"]


class Sealer:
    """The environment as `Sealed` asks it: a key once the password opens it, and whether
    there's an account."""

    def __init__(self) -> None:
        self.key: bytes | None = None
        self.on = False

    def sealing(self) -> bool:
        return self.on


def test_grants_are_sealed_once_theres_an_account(tmp_path):
    file = tmp_path / "settings.json"
    sealer = Sealer()
    grants = mcp.Grants(Sealed(file, "mcp_tokens", "mcp", sealer))
    grants.put("s", Grant(redirect="http://localhost:8730/api/mcp/oauth/callback"))
    assert isinstance(json.loads(file.read_text())["mcp_tokens"]["s"], str)
    sealer.key = bytes(32)
    assert grants.get("s") is not None  # read, and sealed as it was
    kept = json.loads(file.read_text())["mcp_tokens"]["s"]
    assert set(kept) == {"sealed"} and "localhost" not in kept["sealed"]
    sealer.key, sealer.on = None, True
    assert grants.locked("s") and grants.get("s") is None
    with pytest.raises(Locked):
        grants.put("s", Grant())
