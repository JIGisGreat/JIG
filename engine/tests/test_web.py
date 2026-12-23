"""The web (docs/nodes/web.md): HTTP Request and Download File over `web.py`, with the
network replaced by a mock transport, and the engine refusing its own nodes' requests."""

import json

import httpx2 as httpx
import pytest
from fastapi.testclient import TestClient
from helpers import link, make_ops, node, sock
from test_files import SETTINGS, run_root

from jig import default_registry, web
from jig.access import FROM_NODE
from jig.app import create_app
from jig.executor import NodeError
from jig.paths import Paths


@pytest.fixture(name="server")
def web_server(monkeypatch):
    """A web server of handlers by path; `server.seen` holds the requests it got."""

    class Server:
        def __init__(self):
            self.routes = {}
            self.seen: list[httpx.Request] = []

        def handle(self, request: httpx.Request) -> httpx.Response:
            self.seen.append(request)
            route = self.routes.get(request.url.path)
            if route is None:
                return httpx.Response(404, text="no such page")
            return route(request)

    s = Server()
    monkeypatch.setattr(web, "TRANSPORT", httpx.MockTransport(s.handle))
    return s


OUTPUTS = ("status", "ok", "text", "json", "headers", "url")


def request(tmp_path, values, items=(), ops=None):
    """Run one HTTP Request; its outputs, and the run's events."""
    n = node("r", "web.request", values=dict(values))
    if items:
        n["items"] = {
            "secret_headers": [{"id": i, "name": name, "type": "string"} for i, name, _ in items]
        }
        n["values"].update({i: v for i, _, v in items})
    types = ("int", "bool", "string", "json", "json", "string")
    return run_root(
        [n],
        [link("r", o, "out", o) for o in OUTPUTS],
        [sock(o, t) for o, t in zip(OUTPUTS, types, strict=True)],
        tmp_path,
        ops=ops,
    )


def test_a_request_sends_its_query_headers_and_body_and_reads_the_answer(tmp_path, server):
    server.routes["/items"] = lambda r: httpx.Response(
        201, json={"made": json.loads(r.content)}, headers={"X-Id": "7"}
    )
    ops = make_ops(tmp_path, SETTINGS)
    out, events = request(
        tmp_path,
        {
            "method": "POST",
            "url": "api.example.com/items",
            "query": {"tag": ["a", "b"], "page": 2},
            "headers": {"accept": "application/json", "user-agent": "Mine/1"},
            "body_type": "json",
            "body": {"name": "cat"},
        },
        items=[("it1", "Authorization", "Bearer s3cret-key")],
        ops=ops,
    )
    sent = server.seen[0]
    assert sent.method == "POST"
    assert str(sent.url) == "https://api.example.com/items?tag=a&tag=b&page=2"
    assert sent.headers["authorization"] == "Bearer s3cret-key"
    assert sent.headers["user-agent"] == "Mine/1" and sent.headers[FROM_NODE] == "1"
    assert json.loads(sent.content) == {"name": "cat"}
    assert out["status"] == 201 and out["ok"] is True
    assert out["json"] == {"made": {"name": "cat"}}
    assert json.loads(out["text"]) == out["json"]
    assert out["headers"]["x-id"] == "7"
    assert out["url"] == "https://api.example.com/items?tag=a&tag=b&page=2"
    assert "s3cret-key" not in repr(events) and "s3cret-key" not in repr(ops.log.entries)


def test_forms_and_text_bodies_and_a_mark_nothing_can_drop(tmp_path, server):
    server.routes["/f"] = lambda r: httpx.Response(200, text=r.content.decode())
    out, _ = request(
        tmp_path,
        {"method": "PUT", "url": "http://x/f", "body_type": "form", "body": {"a": 1, "b": "two"}},
    )
    assert out["text"] == "a=1&b=two" and out["json"] is None
    assert server.seen[-1].headers["content-type"] == "application/x-www-form-urlencoded"
    out, _ = request(
        tmp_path,
        {
            "method": "POST",
            "url": "http://x/f",
            "body_type": "text",
            "text_body": "<p>hi</p>",
            "content_type": "text/html",
            "headers": {FROM_NODE.upper(): "0"},
        },
    )
    assert out["text"] == "<p>hi</p>"
    assert server.seen[-1].headers["content-type"] == "text/html"
    assert server.seen[-1].headers.get_list(FROM_NODE) == ["1"]
    with pytest.raises(NodeError, match="Form body is an object"):
        request(tmp_path, {"method": "POST", "url": "http://x/f", "body_type": "form", "body": 3})


def test_an_error_status_stops_the_run_unless_fail_on_error_is_off(tmp_path, server):
    with pytest.raises(NodeError, match=r"GET https://x/gone answered 404 Not Found: no such"):
        request(tmp_path, {"url": "https://x/gone?key=abc"})
    out, _ = request(tmp_path, {"url": "https://x/gone", "fail_on_error": False})
    assert out["status"] == 404 and out["ok"] is False and out["text"] == "no such page"


def test_what_a_request_cant_do_is_said(tmp_path, server, monkeypatch):
    with pytest.raises(NodeError, match="isn't a web address"):
        request(tmp_path, {"url": "ftp://example.com/a"})
    with pytest.raises(NodeError, match="URL is empty"):
        request(tmp_path, {"url": " "})
    server.routes["/big"] = lambda r: httpx.Response(200, content=b"x" * 3000)
    monkeypatch.setattr(web, "MAX_BODY", 2048)
    with pytest.raises(NodeError, match="more than .* MB: save it with Download File"):
        request(tmp_path, {"url": "https://x/big"})

    def slow(r):
        raise httpx.ReadTimeout("timed out", request=r)

    server.routes["/slow"] = slow
    with pytest.raises(NodeError, match=r"https://x/slow didn't answer within 2 s"):
        request(tmp_path, {"url": "https://x/slow", "timeout": 2})

    def down(r):
        raise httpx.ConnectError("refused", request=r)

    server.routes["/down"] = down
    with pytest.raises(NodeError, match="Can't reach x"):
        request(tmp_path, {"url": "https://x/down"})


def download(tmp_path, values, ops=None):
    outputs = ("path", "folder", "file_name", "size", "content_type")
    types = ("string", "string", "string", "int", "string")
    return run_root(
        [node("d", "web.download", values=dict(values))],
        [link("d", o, "out", o) for o in outputs],
        [sock(o, t) for o, t in zip(outputs, types, strict=True)],
        tmp_path,
        ops=ops,
    )


def test_a_download_is_named_as_the_server_or_the_address_names_it(tmp_path, server):
    data = bytes(range(256)) * 4000
    server.routes["/get"] = lambda r: httpx.Response(
        200,
        content=data,
        headers={
            "Content-Disposition": "attachment; filename*=UTF-8''r%C3%A9sum%C3%A9.pdf",
            "Content-Type": "application/pdf",
        },
    )
    server.routes["/files/My Notes.txt"] = lambda r: httpx.Response(200, text="notes")
    server.routes["/"] = lambda r: httpx.Response(200, html="<p>home</p>")
    ops = make_ops(tmp_path, SETTINGS)
    files = tmp_path / "files"
    out, events = download(tmp_path, {"url": "https://x/get?token=abc", "folder": "in"}, ops)
    assert out == {
        "path": str(files / "in" / "résumé.pdf"),
        "folder": str(files / "in"),
        "file_name": "résumé.pdf",
        "size": len(data),
        "content_type": "application/pdf",
    }
    assert (files / "in" / "résumé.pdf").read_bytes() == data
    assert any(e["type"] == "node_progress" for e in events)
    logged = repr(ops.log.entries)
    assert "Downloaded https://x/get to" in logged and "token=abc" not in logged
    out, _ = download(tmp_path, {"url": "https://x/files/My%20Notes.txt"})
    assert out["file_name"] == "My Notes.txt"
    out, _ = download(tmp_path, {"url": "https://x/"})
    assert out["file_name"] == "download.html"
    assert not [p for p in files.rglob("*") if ".jig-tmp" in p.name]


def test_a_download_page_gives_the_file_it_links_to(tmp_path, server):
    # As blender.org's: the address names the file, but gives a page that links to a mirror.
    name = "blender-5.2.2-linux-x64.tar.xz"
    server.routes[f"/download/{name}/"] = lambda r: httpx.Response(
        200,
        html=f'<a href="/download/{name}/">again</a> <a href="https://mirror.x/r/{name}'
        f'?mirrorlist">mirrors</a> <a href="https://mirror.x/r/{name}">{name}</a>',
    )
    server.routes[f"/r/{name}"] = lambda r: httpx.Response(
        200, content=b"\xfd7zXZ", headers={"Content-Type": "application/x-xz"}
    )
    out, _ = download(
        tmp_path, {"url": f"https://www.x/download/{name}/", "headers": {"Authorization": "k"}}
    )
    assert out["file_name"] == name and out["size"] == 5
    mirror = server.seen[-1]
    assert str(mirror.url) == f"https://mirror.x/r/{name}"
    assert "authorization" not in mirror.headers and mirror.headers[FROM_NODE] == "1"
    # A page linking to no such file is said, rather than saved as the file.
    server.routes["/get/tool.msi"] = lambda r: httpx.Response(200, html="<p>Sign in</p>")
    with pytest.raises(NodeError, match="gave a web page, not tool.msi: open it in a browser"):
        download(tmp_path, {"url": "https://x/get/tool.msi"})
    # An address ending in / is named by its last part, and one that names a page is saved.
    server.routes["/files/report.pdf/"] = lambda r: httpx.Response(200, content=b"%PDF")
    out, _ = download(tmp_path, {"url": "https://x/files/report.pdf/"})
    assert out["file_name"] == "report.pdf"
    server.routes["/release/5.2"] = lambda r: httpx.Response(200, html="<p>notes</p>")
    out, _ = download(tmp_path, {"url": "https://x/release/5.2"})
    assert out["file_name"] == "5.2"


def test_a_download_page_is_followed_as_a_browser_would(tmp_path, server):
    def file(r):
        return httpx.Response(200, content=b"data", headers={"Content-Type": "application/zip"})

    # As SourceForge's: …/foo.zip/download refreshes to a mirror, with a query.
    server.routes["/projects/p/files/foo.zip/download"] = lambda r: httpx.Response(
        200,
        html='<meta content="5; url=https://dl.x/project/p/foo.zip?ts=1&amp;m=y" '
        'http-equiv="refresh">',
    )
    server.routes["/project/p/foo.zip"] = file
    out, _ = download(
        tmp_path, {"url": "https://x/projects/p/files/foo.zip/download", "headers": {"A": "k"}}
    )
    assert out["file_name"] == "foo.zip" and out["size"] == 4
    assert str(server.seen[-1].url) == "https://dl.x/project/p/foo.zip?ts=1&m=y"
    assert "a" not in server.seen[-1].headers
    # A script that starts the download, its address relative or written as JSON.
    server.routes["/get/tool.msi"] = lambda r: httpx.Response(
        200, html='<script>setTimeout(() => location.href = "../files/tool.msi", 3000)</script>'
    )
    server.routes["/files/tool.msi"] = file
    assert download(tmp_path, {"url": "https://x/get/tool.msi"})[0]["size"] == 4
    server.routes["/get/app.exe"] = lambda r: httpx.Response(
        200, html='<script>start({"url":"https:\\/\\/cdn.x\\/v2\\/app.exe"})</script>'
    )
    server.routes["/v2/app.exe"] = file
    assert download(tmp_path, {"url": "https://x/get/app.exe"})[0]["file_name"] == "app.exe"
    # An address naming no file is followed by a Refresh header, relative too.
    server.routes["/latest"] = lambda r: httpx.Response(
        200, html="<p>Starting…</p>", headers={"Refresh": "0; url=v3/app.AppImage"}
    )
    server.routes["/v3/app.AppImage"] = file
    assert download(tmp_path, {"url": "https://x/latest"})[0]["file_name"] == "app.AppImage"
    # A page sent as an attachment is the file; one refreshing to itself leads nowhere.
    server.routes["/export.html"] = lambda r: httpx.Response(
        200,
        html='<meta http-equiv="refresh" content="0; url=/elsewhere">',
        headers={"Content-Disposition": "attachment; filename=page.html"},
    )
    assert download(tmp_path, {"url": "https://x/export.html"})[0]["file_name"] == "page.html"
    server.routes["/wait/b.zip"] = lambda r: httpx.Response(
        200, html="<meta http-equiv='Refresh' content='2'>"
    )
    with pytest.raises(NodeError, match="gave a web page, not b.zip"):
        download(tmp_path, {"url": "https://x/wait/b.zip"})
    server.routes["/loop/b.zip"] = lambda r: httpx.Response(
        200, html="<meta http-equiv='Refresh' content='0; url=/loop/b.zip'>"
    )
    with pytest.raises(NodeError, match="gave a web page, not b.zip"):
        download(tmp_path, {"url": "https://x/loop/b.zip"})


def test_if_exists_and_a_failed_download_leaves_what_was_there(tmp_path, server):
    server.routes["/a.txt"] = lambda r: httpx.Response(200, text="new")
    files = tmp_path / "files"
    files.mkdir()
    (files / "a.txt").write_text("old")
    out, _ = download(tmp_path, {"url": "https://x/a.txt", "if_exists": "number"})
    assert out["file_name"] == "a.001.txt" and (files / "a.txt").read_text() == "old"
    with pytest.raises(NodeError, match="exists and If Exists is Error"):
        download(tmp_path, {"url": "https://x/a.txt", "if_exists": "error"})
    with pytest.raises(NodeError, match="answered 404"):
        download(tmp_path, {"url": "https://x/missing", "file": "a.txt"})
    assert (files / "a.txt").read_text() == "old"
    out, _ = download(tmp_path, {"url": "https://x/a.txt", "file": "kept/b.txt"})
    assert (files / "kept" / "b.txt").read_text() == "new"
    download(tmp_path, {"url": "https://x/a.txt"})
    assert (files / "a.txt").read_text() == "new"
    assert not [p for p in files.rglob("*") if ".jig-tmp" in p.name]


def test_a_downloads_pieces_are_written_off_the_event_loop(tmp_path, server, monkeypatch):
    """Download File writes each piece in a thread (H123)."""
    from helpers import written_on_loop

    server.routes["/a.txt"] = lambda r: httpx.Response(200, text="new")
    on_loop = written_on_loop(monkeypatch)
    download(tmp_path, {"url": "https://x/a.txt"})
    assert (tmp_path / "files" / "a.txt").read_text() == "new"
    assert on_loop and not any(on_loop)


def test_an_address_is_logged_without_a_password_or_query():
    assert web.shown("https://bob:secret@host.example/x?key=1#top") == "https://host.example/x"
    assert web.shown("https://host.example:8080/x") == "https://host.example:8080/x"
    # Git's own form has no scheme and no password to hide.
    assert web.shown("git@github.com:me/repo.git") == "git@github.com:me/repo.git"
    with pytest.raises(web.WebError) as e:
        web.address("ftp://bob:secret@host.example/x")
    assert "secret" not in str(e.value)


def test_the_engine_refuses_its_own_nodes_requests(tmp_path, monkeypatch):
    app = create_app(static_dir=tmp_path, paths=Paths.under(tmp_path), environ={}, log_stderr=False)
    with TestClient(app) as c:
        assert c.get("/api/health", headers={"host": "localhost"}).status_code == 200
        r = c.get("/api/health", headers={"host": "localhost", FROM_NODE: "1"})
        assert r.status_code == 403 and "web nodes" in r.json()["detail"]
    # And end to end: a node's request reaching the engine.
    monkeypatch.setattr(web, "TRANSPORT", httpx.ASGITransport(app=app))
    out, _ = request(tmp_path, {"url": "http://localhost/api/health", "fail_on_error": False})
    assert out["status"] == 403


def test_web_nodes_are_found_by_other_words_and_only_requests_ask_first():
    reg = default_registry()
    nodes = {d["id"]: d for d in reg.descriptor()["nodes"]}
    assert "api" in nodes["web.request"]["search"] and "wget" in nodes["web.download"]["search"]
    assert nodes["web.request"]["side_effects"] and nodes["web.download"]["slow"]
    assert "scrape" in nodes["web.read_page"]["search"]
    assert not nodes["web.read_page"].get("side_effects") and not reg.nodes["web.read_page"].cache
    assert "google" in nodes["web.search"]["search"]
    assert not nodes["web.search"].get("side_effects") and not reg.nodes["web.search"].cache
