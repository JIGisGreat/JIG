"""The public server (docs/library/sites/public-server.md): a site's files by its address's
name or else by its id, redirects as 301s, what it sends with them, nothing of the app's, and the
helper the engine starts on JIG_PUBLIC_PORT."""

from __future__ import annotations

import asyncio
import re
import socket
from typing import Any, cast
from urllib.parse import urlencode

import httpx2 as httpx
import pytest
from helpers import state
from starlette.testclient import TestClient
from starlette.websockets import WebSocketDisconnect
from test_agents import client
from test_sites import Publishing, a_page, publishing, shot

from jig.app import create_app
from jig.messages import Wrong
from jig.paths import Paths
from jig.runtimes.workers import free_port
from jig.sites import public, serving


def published(tmp_path, **site):
    """A site with a page at /about/ and its home, moved from /team/ to /about/."""
    ops, key, _ = publishing(tmp_path, **site)
    page = a_page(ops)
    asyncio.run(ops.publish_page(key, page, "/team/"))
    asyncio.run(ops.publish_page(key, page, "/"))
    asyncio.run(ops.move_page(key, "/team/", "/about/"))
    return ops, ops.get_site(key)


def reader(ops, host: str) -> TestClient:
    app = public.Public(ops.sites.folder, ops.sites.public)
    return TestClient(app, base_url=f"http://{host}", follow_redirects=False)


def test_a_site_is_read_at_its_address_name(tmp_path):
    ops, site = published(tmp_path, address="https://mywebsite.com")
    c = reader(ops, "MyWebsite.com:8740")
    home = c.get("/")
    assert home.status_code == 200 and "Hello" in home.text
    assert home.headers["cache-control"] == "no-cache"
    assert home.headers["x-content-type-options"] == "nosniff"
    policy = home.headers["content-security-policy"]
    assert "script-src 'self';" in policy and "unsafe" not in policy
    assert c.get("/about/").status_code == 200
    # A folder's address without its slash, and an address a page moved from.
    assert (c.get("/about").status_code, c.get("/about").headers["location"]) == (301, "/about/")
    assert c.get("/team/").headers["location"] == "/about/"
    assert c.get("/team").headers["location"] == "/about/"
    [asset] = re.findall(r'href="(assets/[0-9a-f]{16}\.css)"', home.text)[:1]
    got = c.get(f"/{asset}")
    assert got.status_code == 200 and got.headers["cache-control"].endswith("immutable")
    assert c.get(f"/{asset}", headers={"if-none-match": got.headers["etag"]}).status_code == 304
    assert c.get("/nothing/").status_code == 404
    # Its id isn't another way in at its own name, and `//about` isn't another host's.
    assert c.get(f"/{site['id']}/").status_code == 404
    assert c.get("http://mywebsite.com//about").headers["location"] == "/about/"


def test_a_site_at_a_path_is_read_under_it(tmp_path):
    ops, _ = published(tmp_path, address="https://example.com/blog")
    c = reader(ops, "example.com")
    assert c.get("/blog").headers["location"] == "/blog/"
    assert c.get("/blog/about/").status_code == 200
    assert c.get("/blog/team/").headers["location"] == "/blog/about/"
    assert c.get("/about/").status_code == 404


def test_any_other_name_reads_a_site_by_its_id(tmp_path):
    ops, site = published(tmp_path)
    c = reader(ops, "localhost")
    sid = site["id"]
    assert c.get(f"/{sid}").headers["location"] == f"/{sid}/"
    page = c.get(f"/{sid}/about/")
    assert page.status_code == 200 and 'href="../assets/' in page.text
    assert c.get(f"/{sid}/team/").headers["location"] == f"/{sid}/about/"
    assert c.get("/about/").status_code == 404
    assert c.head(f"/{sid}/").status_code == 200


def test_a_name_one_site_has_still_reads_the_others_by_id(tmp_path):
    """A reader's own name given to one site's address (its by-id name, say) leaves every other
    site at `/<id>/` there, and a site at a path leaves the rest of the name to them too."""
    ops, site = published(tmp_path, address="https://jig.example")
    other = asyncio.run(ops.create_site({"name": "Shop"}))
    ops.renderer.gives = shot("For sale")
    asyncio.run(ops.publish_page(other["key"], a_page(ops), "/"))
    c = reader(ops, "jig.example")
    assert "Hello" in c.get("/").text and c.get("/about/").status_code == 200
    got = c.get(f"/{other['id']}/")
    assert got.status_code == 200 and "For sale" in got.text
    assert c.get(f"/{other['id']}").headers["location"] == f"/{other['id']}/"
    assert c.get(f"/{site['id']}/").status_code == 404
    asyncio.run(ops.update_site(site["key"], {"address": "https://jig.example/blog"}))
    c = reader(ops, "jig.example")
    assert c.get("/blog/about/").status_code == 200
    assert c.get(f"/{other['id']}/").status_code == 200
    assert c.get("/about/").status_code == 404


def test_a_named_sites_own_page_wins_over_an_id(tmp_path):
    """What a named site has at an address is its own, even where another site's id is the
    path's first part."""
    ops, site = published(tmp_path, address="https://jig.example")
    other = asyncio.run(ops.create_site({"name": "Shop"}))
    asyncio.run(ops.publish_page(site["key"], a_page(ops), f"/{other['id']}/"))
    ops.renderer.gives = shot("For sale")
    asyncio.run(ops.publish_page(other["key"], a_page(ops), "/"))
    got = reader(ops, "jig.example").get(f"/{other['id']}/")
    assert got.status_code == 200 and "Hello" in got.text
    assert "For sale" in reader(ops, "localhost").get(f"/{other['id']}/").text


@pytest.mark.parametrize("path", ["/{id}/../x", "/{id}/.secret", "/{id}/assets/../../x.json"])
def test_nothing_outside_a_site_or_hidden_is_read(tmp_path, path):
    ops, site = published(tmp_path)
    (ops.sites.public / site["id"] / ".secret").write_text("no")
    assert reader(ops, "localhost").get(path.format(id=site["id"])).status_code == 404


def test_it_has_no_way_into_the_app(tmp_path):
    """Every path the engine answers, its own pages', its API's and its sockets', is a 404 here,
    at any name (the site's own home aside, at its own); what isn't reading is refused."""
    ops, site = published(tmp_path, address="https://mywebsite.com")
    app = create_app(static_dir=tmp_path / "none", paths=Paths.under(tmp_path / "app"), environ={})
    paths = {re.sub(r"\{[^}]*\}", "x", getattr(r, "path", "/")) for r in app.routes}
    paths |= {"/", "/print", "/publish", "/_app/version.json", "/setup", "/sign-in"}
    assert len(paths) > 250
    for host in ("localhost", "mywebsite.com", "127.0.0.1"):
        c = reader(ops, host)
        for path in sorted(paths - ({"/"} if host == "mywebsite.com" else set())):
            assert c.get(path).status_code == 404, (host, path)
    c = reader(ops, "mywebsite.com")
    refused = c.post("/", content=b"x")
    assert (refused.status_code, refused.headers["allow"]) == (405, "GET, HEAD")
    with pytest.raises(WebSocketDisconnect), c.websocket_connect("/api/events"):
        pass


def test_a_changed_site_is_read_again(tmp_path):
    ops, site = published(tmp_path)
    app = public.Public(ops.sites.folder, ops.sites.public)
    c = TestClient(app, base_url="http://site.test")
    assert c.get("/").status_code == 404
    asyncio.run(ops.update_site(site["key"], {"address": "http://site.test"}))
    app._looked = float("-inf")
    assert c.get("/").status_code == 200


# ── The helper ───────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("environ", "got"),
    [
        ({}, None),
        ({"JIG_PUBLIC_PORT": " "}, None),
        ({"JIG_PUBLIC_PORT": "8740"}, ("127.0.0.1", 8740, "http://localhost:8740")),
        (
            {"JIG_PUBLIC_PORT": "8740", "JIG_HOST": "0.0.0.0"},
            ("0.0.0.0", 8740, "http://localhost:8740"),
        ),
        (
            {"JIG_PUBLIC_PORT": "80", "JIG_PUBLIC_HOST": "192.168.1.5"},
            ("192.168.1.5", 80, "http://192.168.1.5:80"),
        ),
    ],
)
def test_where_it_listens(environ, got):
    at = serving.where(environ)
    assert (at and (at.host, at.port, at.url)) == got


@pytest.mark.parametrize("port", ["web", "0", "70000", "8730"])
def test_a_port_it_cant_have_is_refused(port):
    with pytest.raises(Wrong):
        serving.where({"JIG_PUBLIC_PORT": port})


def test_the_engine_starts_it_and_its_links_lead_there(tmp_path):
    port = free_port()
    with client(tmp_path, {"JIG_PUBLIC_PORT": str(port)}) as c:
        ops = state(c).ops
        assert ops.public is not None
        ops.renderer = Publishing(ops)
        sid = c.post("/api/sites", json={"name": "Blog"}).json()["id"]
        done = c.post(
            f"/api/sites/{sid}/pages", json={"layout": a_page(ops), "address": "/hi/"}
        ).json()
        assert done["url"] == f"http://localhost:{port}/{sid}/hi/"
        assert c.get(f"/api/sites/{sid}").json()["url"] == f"http://localhost:{port}/{sid}"
        got = httpx.get(f"http://127.0.0.1:{port}/{sid}/hi/")
        assert got.status_code == 200 and "Hello" in got.text and "server" not in got.headers
        assert httpx.get(f"http://127.0.0.1:{port}/api/health").status_code == 404
        process = ops.public.process
    assert process.returncode is not None


def test_a_port_in_use_is_said_and_jig_starts_without_it(tmp_path):
    port = free_port()
    with listening(port), client(tmp_path, {"JIG_PUBLIC_PORT": str(port)}) as c:
        ops = state(c).ops
        assert ops.public is None
        said = c.get("/api/log").json()
        assert f"127.0.0.1:{port}" in str(said)


def test_a_name_for_the_host_is_said_where_the_sites_editor_shows_it(tmp_path):
    """H91: JIG_PUBLIC_HOST set to the site's name starts JIG without the server, and says why
    in the log and in what the Sites editor reads."""
    env = {"JIG_PUBLIC_PORT": str(free_port()), "JIG_PUBLIC_HOST": "jig-public.invalid"}
    with client(tmp_path, env) as c:
        assert state(c).ops.public is None
        got = c.get("/api/sites").json()["public"]
        assert got["running"] is False and got["url"] == ""
        assert got["error"].startswith("The public server couldn't listen on jig-public.invalid:")
        assert (
            "JIG_PUBLIC_HOST is the address it listens on, such as 0.0.0.0, not the site's"
            in (got["error"])
        )
        assert got["error"] in str(c.get("/api/log").json())


def test_a_port_in_use_says_so_and_names_the_port_variable(tmp_path):
    port = free_port()
    with listening(port), client(tmp_path, {"JIG_PUBLIC_PORT": str(port)}) as c:
        error = c.get("/api/sites").json()["public"]["error"]
        assert f"127.0.0.1:{port}" in error and "JIG_PUBLIC_PORT" in error
        assert "not the site's name" not in error


def test_a_running_server_has_no_error(tmp_path):
    with client(tmp_path, {"JIG_PUBLIC_PORT": str(free_port())}) as c:
        got = c.get("/api/sites").json()["public"]
        assert got["running"] is True and got["error"] == ""


def listening(port: int) -> socket.socket:
    """Something else on the port."""
    s = socket.socket()
    s.bind(("127.0.0.1", port))
    s.listen()
    return s


# ── Behind a reverse proxy (F34h) ────────────────────────────────────────────


def test_behind_a_proxy_it_reads_the_name_and_limits_each_visitor(tmp_path):
    """The server as the engine runs it, asked as Caddy or nginx asks it: the site's name in
    `Host`, HTTPS and the visitor's address in `X-Forwarded-…`. Its redirects stay paths, so
    they keep the proxy's scheme, and a form's limits fall on each visitor, not the proxy."""
    from test_forms import FILLED, form_shot, solved

    from jig.sites import forms

    ops, key, _ = publishing(tmp_path, address="https://mywebsite.com")
    ops.renderer = Publishing(ops, form_shot())
    asyncio.run(ops.publish_page(key, a_page(ops), "/contact/"))

    async def visit() -> list[str]:
        at = serving.Where("127.0.0.1", free_port())
        run = await serving.start(at, ops.sites.folder, ops.sites.public, print, ops.paths.forms)
        try:
            async with httpx.AsyncClient(base_url=at.url) as c:

                def proxied(visitor: str) -> dict[str, str]:
                    return {
                        "host": "mywebsite.com",
                        "x-forwarded-for": visitor,
                        "x-forwarded-proto": "https",
                    }

                page = await c.get("/contact", headers=proxied("203.0.113.7"))
                home = await c.get("/contact/", headers=proxied("203.0.113.7"))
                assert (page.status_code, page.headers["location"]) == (301, "/contact/")
                assert home.status_code == 200
                # Seven sent by one visitor and one by another, after the challenges' wait.
                visitors = ["203.0.113.7"] * 7 + ["198.51.100.2"]
                tokens = [
                    (await c.get("/_form", headers=proxied(v))).json()["token"] for v in visitors
                ]
                await asyncio.sleep(forms.SOONEST + 0.2)
                where = []
                for v, token in zip(visitors, tokens, strict=True):
                    body = {
                        **FILLED,
                        forms.FORM: "c1",
                        forms.PAGE: "/contact/",
                        forms.TOKEN: token,
                        forms.NONCE: solved(token),
                    }
                    sent = await c.post(
                        "/_form",
                        content=urlencode(body),
                        headers={**proxied(v), "content-type": "application/x-www-form-urlencoded"},
                    )
                    where.append(sent.headers["location"])
                return where
        finally:
            await serving.stop(run)

    where = asyncio.run(visit())
    sent = ["sent" in w for w in where]
    assert sent == [True] * 5 + [False, False, True]
    assert all(w.startswith("/contact/#") for w in where)


def test_a_proxy_it_isnt_told_to_trust_is_one_visitor(tmp_path):
    """In Docker, a proxy on the host reaches the container from the bridge's gateway, which
    JIG_TRUSTED_PROXIES must name: otherwise everyone it passes on is the one address."""
    from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

    ops, site, _, clock = served_form(tmp_path)
    app = public.Public(ops.sites.folder, ops.sites.public, ops.paths.forms)
    app.inbound.clock = lambda: clock[0]
    seen = []
    for trusted in (["172.18.0.1"], ["10.9.9.9"]):
        wrapped: Any = ProxyHeadersMiddleware(cast(Any, app), trusted)
        c = TestClient(
            wrapped,
            base_url="http://localhost",
            follow_redirects=False,
            client=("172.18.0.1", 1),
        )
        c.get(f"/{site['id']}/_form", headers={"x-forwarded-for": "203.0.113.7"})
        seen.append(set(app.inbound.asks.seen))
        app.inbound.asks.seen.clear()
    assert seen == [{"203.0.113.7"}, {"172.18.0.1"}]


def served_form(tmp_path):
    from test_forms import form_shot, served

    return served(tmp_path, form_shot())
