"""Which requests the engine answers (docs/architecture/deployment/access.md#access): names it knows
as Host, and changes only from pages on those names."""

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from jig.access import Access, hostname, origin_of, proxied, proxies_warning, too_wide
from jig.app import create_app
from jig.paths import Paths


def client(tmp_path, **environ: str) -> TestClient:
    return TestClient(
        create_app(
            static_dir=tmp_path, paths=Paths.under(tmp_path), environ=environ, log_stderr=False
        )
    )


def test_host_names():
    assert hostname("localhost:5199") == "localhost"
    assert hostname("[::1]:8730") == "::1"
    assert hostname("https://JIG.Example.com") == "jig.example.com"
    assert hostname("jig.local.") == "jig.local"
    # A user's name is never part of a Host or an origin: refused, not read past.
    assert hostname("evil.com@localhost") == "" and origin_of("http://evil.com@localhost") is None
    access = Access({})
    for name in ("localhost", "127.0.0.1:8730", "127.5.0.1", "[::1]:8730"):
        assert access.host_allowed(name), name
    for name in ("evil.example", "192.168.1.5:8730", "localhost.evil.example", "", "a@localhost"):
        assert not access.host_allowed(name), name


def test_listed_names_and_the_listening_address_are_allowed():
    access = Access({"JIG_ALLOWED_HOSTS": "jig.example.com, JIG.Local:443"})
    assert access.host_allowed("jig.example.com") and access.host_allowed("jig.local:8730")
    assert Access({"JIG_HOST": "192.168.1.5"}).host_allowed("192.168.1.5:8730")
    # Listening everywhere names no address of its own.
    assert not Access({"JIG_HOST": "0.0.0.0"}).host_allowed("0.0.0.0")
    assert Access({"JIG_ALLOWED_HOSTS": "*"}).host_allowed("anything.example")


def test_other_names_are_refused(tmp_path):
    c = client(tmp_path)
    r = c.get("/api/health", headers={"host": "evil.example:8730"})
    assert r.status_code == 403 and "JIG_ALLOWED_HOSTS" in r.json()["detail"]
    assert c.get("/api/health", headers={"host": "localhost:8730"}).status_code == 200
    c = client(tmp_path, JIG_ALLOWED_HOSTS="jig.example.com")
    assert c.get("/api/health", headers={"host": "jig.example.com"}).status_code == 200


def test_changes_from_other_sites_pages_are_refused(tmp_path):
    c = client(tmp_path, JIG_ALLOWED_HOSTS="jig.example.com")
    evil = {"origin": "https://evil.example"}
    # A form on another site posting here: no body needed to lock a workflow or reset a variable.
    r = c.post("/api/environment/HOME/reset", headers=evil)
    assert r.status_code == 403 and "evil.example" in r.json()["detail"]
    assert c.delete("/api/cache", headers=evil).status_code == 403
    # Reading is answered: browsers don't let the other site read it.
    assert c.get("/api/health", headers=evil).status_code == 200
    # JIG's own pages, and requests from no page at all.
    for headers in (
        {"origin": "http://localhost:5199", "host": "localhost:5199"},
        {"origin": "http://jig.example.com"},
        {},
    ):
        assert c.delete("/api/cache", headers=headers).status_code == 200, headers


def test_a_page_is_jigs_by_its_scheme_name_and_port(tmp_path):
    """Every server on this machine is on `localhost`: only the origin JIG was reached at, the
    dev server's, and the names listed (on the port given with one) are its own pages."""
    c = client(tmp_path, JIG_ALLOWED_HOSTS="jig.example.com, jig.local:8443")
    here = {"host": "localhost:8730"}
    for origin in (
        "http://localhost:3000",  # another program's page on this machine
        "http://localhost:5173",  # the dev server's port, while not developing
        "https://localhost:8730",  # the same name and port, another scheme
        "http://127.0.0.1:8730",  # the same address, another name
        "https://jig.local",  # a listed name, on another port than the one given
        "http://jig.example.com:9999",  # a name listed without a port, on another program's
        "https://jig.example.com",  # ...or over HTTPS's default, with no proxy saying HTTPS
        "null",
    ):
        r = c.delete("/api/cache", headers={**here, "origin": origin})
        assert r.status_code == 403, origin
        with (
            pytest.raises(WebSocketDisconnect) as e,
            c.websocket_connect("/api/events", headers={**here, "origin": origin}),
        ):
            pass
        assert e.value.code == 4403, origin
    for headers in (
        {**here, "origin": "http://localhost:8730"},
        {"host": "localhost", "origin": "http://localhost:80"},  # the default port, said or not
        {"host": "[::1]:8730", "origin": "http://[::1]:8730"},
        {**here, "origin": "http://jig.example.com:8730"},  # listed with no port: JIG's own
        {"host": "jig.example.com", "origin": "http://jig.example.com:80"},
        {"origin": "https://jig.local:8443"},
    ):
        assert c.delete("/api/cache", headers=headers).status_code == 200, headers
    # Behind a proxy on this machine at https: its scheme, from X-Forwarded-Proto, and a name
    # listed without a port on HTTPS's default.
    proxy = TestClient(c.app, client=("127.0.0.1", 50000))
    behind = {"host": "localhost", "origin": "https://localhost", "x-forwarded-proto": "https"}
    assert proxy.delete("/api/cache", headers=behind).status_code == 200
    behind = {**behind, "origin": "https://jig.example.com"}
    assert proxy.delete("/api/cache", headers=behind).status_code == 200
    behind = {**behind, "origin": "https://jig.example.com:8443"}
    assert proxy.delete("/api/cache", headers=behind).status_code == 403
    # While developing, the dev server's pages, wherever it sends the requests.
    dev = client(tmp_path, JIG_DEV_EDITOR="http://localhost:5173/")
    assert (
        dev.delete("/api/cache", headers={**here, "origin": "http://localhost:5173"}).status_code
        == 200
    )


def through(environ: dict[str, str], peer: str, headers: dict[str, str]) -> tuple[str, str]:
    """The client's address and the scheme the app sees, for a request from `peer`."""
    seen = {}

    async def app(scope, receive, send):
        seen.update(address=scope["client"][0], scheme=scope["scheme"])
        await send({"type": "http.response.start", "status": 204, "headers": []})
        await send({"type": "http.response.body", "body": b""})

    TestClient(proxied(app, environ), client=(peer, 50000)).get("/", headers=headers)
    return seen["address"], seen["scheme"]


def test_the_address_behind_a_trusted_proxy():
    forwarded = {"x-forwarded-for": "198.51.100.1, 203.0.113.7", "x-forwarded-proto": "https"}
    # Unset, a proxy on this machine is believed, and the address is the one it added.
    assert through({}, "127.0.0.1", forwarded) == ("203.0.113.7", "https")
    # Anyone else's headers are made up: the connection's address and scheme stand.
    assert through({}, "172.18.0.5", forwarded) == ("172.18.0.5", "http")
    # A proxy named, by its network; one in front of it named too is skipped.
    environ = {"JIG_TRUSTED_PROXIES": "172.18.0.0/16, 203.0.113.7"}
    assert through(environ, "172.18.0.5", forwarded) == ("198.51.100.1", "https")
    # Naming one stops trusting this machine's.
    assert through(environ, "127.0.0.1", forwarded) == ("127.0.0.1", "http")
    # `*` is never believed: uvicorn's "any" takes the leftmost address, the client's own.
    environ = {"JIG_TRUSTED_PROXIES": "*"}
    assert through(environ, "172.18.0.5", forwarded) == ("172.18.0.5", "http")
    assert through(environ, "127.0.0.1", forwarded) == ("203.0.113.7", "https")
    assert proxies_warning(environ) and proxies_warning({}) is None


@pytest.mark.parametrize(
    ("named", "peer"),
    [
        ("0.0.0.0/0", "93.184.216.7"),
        ("::/0", "2a00:1450::7"),
        ("0.0.0.0/1", "93.184.216.7"),
        ("8.0.0.0/7", "8.8.8.8"),
        ("93.184.0.0/16", "93.184.216.7"),
        ("2a00:1450::/40", "2a00:1450::7"),
        ("::ffff:0:0/96", "93.184.216.7"),
        ("::ffff:93.184.0.0/112", "93.184.216.7"),
        ("64:ff9b::/96", "93.184.216.7"),
    ],
)
def test_a_network_too_wide_to_be_a_proxy_isnt_believed(named, peer):
    """A network that takes in most of the internet would let anyone name any address."""
    forwarded = {"x-forwarded-for": "198.51.100.1", "x-forwarded-proto": "https"}
    environ = {"JIG_TRUSTED_PROXIES": named}
    assert through(environ, peer, forwarded) == (peer, "http")
    assert named in (proxies_warning(environ) or "")


def test_a_mapped_range_is_the_ipv4_range_it_covers():
    assert not too_wide("::ffff:10.0.0.0/104")  # 10.0.0.0/8
    assert not too_wide("::ffff:172.18.0.0/112")  # 172.18.0.0/16
    assert too_wide("::ffff:0:0/96") and too_wide("64:ff9b::/96")
    assert too_wide("::ffff:0:0/80") and too_wide("64:ff9b::/64")  # hold every IPv4 address


def test_private_networks_and_narrow_ones_are_believed():
    forwarded = {"x-forwarded-for": "198.51.100.1", "x-forwarded-proto": "https"}
    for named, peer in (
        ("172.16.0.0/12", "172.18.0.1"),  # Docker's own networks
        ("10.0.0.0/8", "10.1.2.3"),
        ("93.184.216.0/24", "93.184.216.7"),
        ("fd12:3456::/32", "fd12:3456::1"),
        ("2a00:1450::/48", "2a00:1450::7"),
    ):
        environ = {"JIG_TRUSTED_PROXIES": named}
        assert through(environ, peer, forwarded) == ("198.51.100.1", "https"), named
        assert proxies_warning(environ) is None, named


def test_a_file_that_could_run_a_script_is_saved_not_shown(tmp_path):
    """An HTML or SVG file opened at its address would run its script on JIG's own name, with
    the session: it's sent as a download, sandboxed, and never sniffed as another type."""
    c = client(tmp_path)
    folder = tmp_path / "files"
    folder.mkdir(exist_ok=True)
    for name, body in [
        ("page.html", b"<script>fetch('/api/environment')</script>"),
        ("pic.svg", b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'),
        ("pic.png", b"\x89PNG\r\n\x1a\n"),
        ("été 1.txt", b"<script>alert(1)</script>"),
    ]:
        (folder / name).write_bytes(body)
        r = c.get("/api/files/raw", params={"path": name})
        assert r.status_code == 200 and r.content == body
        assert r.headers["x-content-type-options"] == "nosniff"
        assert r.headers.get_list("content-security-policy")[0] == "sandbox"
        # A picture that can't hold a script is shown, as the File Browser's previews are.
        shown = "content-disposition" not in r.headers
        assert shown == (name == "pic.png"), name
    assert r.headers["content-disposition"] == "attachment; filename*=UTF-8''%C3%A9t%C3%A9%201.txt"


def test_headers_from_a_peer_not_trusted_are_said_once():
    told: list[str] = []

    async def app(scope, receive, send):
        await send({"type": "http.response.start", "status": 204, "headers": []})
        await send({"type": "http.response.body", "body": b""})

    forwarded = {"x-forwarded-for": "203.0.113.7"}
    through = proxied(app, {}, told.append)
    for peer, headers in [
        ("127.0.0.1", forwarded),  # trusted
        ("172.18.0.5", {}),  # sends none
        ("172.18.0.5", forwarded),
        ("172.18.0.6", forwarded),  # said once only
    ]:
        TestClient(through, client=(peer, 50000)).get("/", headers=headers)
    assert told == ["172.18.0.5"]


def test_everything_sent_is_kept_from_other_sites_frames(tmp_path):
    """Not framed by another site's page (clickjacking an approval with sign-in off), nor read as
    another type: the editor's pages, the API, a 404 and a refusal alike."""
    (tmp_path / "index.html").write_text("<!doctype html>")
    c = client(tmp_path)
    for r in (
        c.get("/"),
        c.get("/some/page"),
        c.get("/api/health"),
        c.get("/api/nothing-here"),
        c.get("/", headers={"host": "evil.example"}),
    ):
        assert r.headers["x-content-type-options"] == "nosniff"
        assert r.headers["content-security-policy"] == "frame-ancestors 'self'"
    # A response's own policy is kept, beside it: a browser holds to both.
    (tmp_path / "files").mkdir(exist_ok=True)
    (tmp_path / "files" / "a.html").write_text("<p>hi</p>")
    r = c.get("/api/files/raw", params={"path": "a.html"})
    assert r.headers.get_list("content-security-policy") == ["sandbox", "frame-ancestors 'self'"]
    assert r.headers.get_list("x-content-type-options") == ["nosniff"]


def test_the_apis_pages_load_nothing_from_elsewhere(tmp_path, monkeypatch):
    """Redoc isn't served, nor Swagger UI but while developing, as both load a CDN's script."""
    c = client(tmp_path)
    for path in ("/redoc", "/api/docs", "/docs/oauth2-redirect", "/api/redoc"):
        assert "cdn.jsdelivr" not in c.get(path).text, path
    assert c.get("/api/openapi.json").status_code == 200
    monkeypatch.setenv("JIG_DEV_EDITOR", "http://localhost:5173")
    assert "swagger" in client(tmp_path).get("/api/docs").text.lower()
