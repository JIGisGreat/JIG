"""Rendering layouts (docs/editors/layout-editor/running-and-rendering.md#rendering): Chromium
installed as a runtime, the print page's one-time passes at the gate, Render Layout's files with a
stand-in browser, and the DevTools protocol against a real headless Chromium where the browser suite
has one."""

from __future__ import annotations

import asyncio
import hashlib
import http.server
import io
import os
import threading
import zipfile
from pathlib import Path

import httpx2 as httpx
import pytest
from fastapi.testclient import TestClient
from helpers import make_ops
from PIL import Image
from test_operations import client
from test_sessions import COOKIE, clock, engine, paths_in, set_up  # noqa: F401  (fixtures)

from jig import pdfs, rendering, web
from jig.operations import Invalid, NotFound, Unavailable
from jig.rendering import browser, chromium, passes

LINUX = ("linux", "x64")


def page_layout(ops, **more) -> str:
    made = ops.create_layout(
        {
            "type": "layout",
            "name": "Poster",
            "page": {"w": 400, "h": 300},
            "parameters": [{"id": "title", "name": "Title", "type": "string"}],
            **more,
        }
    )
    return made["key"]


class Drawn:
    """A stand-in for the browser: what it was asked to draw, and pages of bytes."""

    def __init__(self, pages: int = 1):
        self.pages = pages
        self.asked: list[tuple[rendering.Page, str]] = []

    async def draw(self, page: rendering.Page, format: str) -> list[bytes]:
        self.asked.append((page, format))
        return [f"{format} {i}".encode() for i in range(self.pages)]

    async def stop(self) -> None:
        pass


# ── Render Layout ────────────────────────────────────────────────────────────


def test_a_layout_is_rendered_to_a_pdf_with_its_parameters(tmp_path):
    ops = make_ops(tmp_path)
    key = page_layout(ops)
    ops.renderer = Drawn()
    [written] = asyncio.run(ops.render_layout(key, "out/poster", {"title": "Hello"}, "pdf")).paths
    assert written == ops.path("out/poster.pdf") and written.read_bytes() == b"pdf 0"
    [(page, format)] = ops.renderer.asked
    assert format == "pdf" and (page.width, page.height) == (400, 300)
    assert page.url == f"{ops.print_base}/print"
    name, token = page.cookie
    assert name == f"jig_session_{ops.print_port}"
    # The pass ended with the render.
    assert ops.passes.find(token) is None


def test_the_print_page_is_given_the_job_while_it_renders(tmp_path):
    ops = make_ops(tmp_path)
    key = page_layout(ops)
    seen: list[dict] = []

    class Asking(Drawn):
        async def draw(self, page, format):
            seen.append(ops.print_job(page.cookie[1]))
            return [b"x"]

    ops.renderer = Asking()
    asyncio.run(ops.render_layout(key, "a.pdf", {"TITLE": "By name"}))
    copy = {
        "values": {"title": "By name"},
        "templates": {},
        "sources": {},
        "template_sources": {},
        "inner": {},
        "template_inner": {},
    }
    assert seen == [{"layout": key, "copies": [copy]}]
    with pytest.raises(NotFound):
        ops.print_job("not a pass")


def test_a_template_is_given_the_values_of_the_layouts_parameters_of_its_names(tmp_path):
    ops = make_ops(tmp_path)
    params = [
        {"id": "t1", "name": "title", "type": "string"},
        {"id": "x", "name": "Footer", "type": "string"},
    ]
    tpl = ops.create_layout(
        {"type": "page_template", "page": {"w": 400, "h": 300}, "parameters": params}
    )["key"]
    key = page_layout(ops, pages=[{"template": tpl}, {"template": tpl}, {}])
    seen: list[dict] = []

    class Asking(Drawn):
        async def draw(self, page, format):
            seen.append(ops.print_job(page.cookie[1]))
            return [b"x"]

    ops.renderer = Asking()
    asyncio.run(ops.render_layout(key, "a.pdf", {"Title": "Hi"}))
    assert seen[0]["copies"][0]["templates"] == {tpl: {"t1": "Hi"}}


def test_pages_as_pictures_are_numbered(tmp_path):
    ops = make_ops(tmp_path)
    key = page_layout(ops)
    ops.renderer = Drawn(pages=3)
    written = asyncio.run(ops.render_layout(key, "slides.png", scale=1.5)).paths
    assert [p.name for p in written] == ["slides 1.png", "slides 2.png", "slides 3.png"]
    assert ops.renderer.asked[0][0].scale == 1.5


def test_format_replaces_a_renderings_extension_and_adds_to_anything_else(tmp_path):
    ops = make_ops(tmp_path)
    key = page_layout(ops)
    ops.renderer = Drawn()
    [png] = asyncio.run(ops.render_layout(key, "layout.pdf", format="png")).paths
    [pdf] = asyncio.run(ops.render_layout(key, "slides.PNG", format="pdf")).paths
    [other] = asyncio.run(ops.render_layout(key, "report.v2", format="pdf")).paths
    assert [png.name, pdf.name, other.name] == ["layout.png", "slides.pdf", "report.v2.pdf"]


def test_what_cant_be_rendered_is_refused(tmp_path):
    ops = make_ops(tmp_path)
    key = page_layout(ops)
    widget = ops.create_layout({"name": "W"})["key"]
    ops.renderer = Drawn()
    with pytest.raises(Invalid, match="no page size"):
        asyncio.run(ops.render_layout(widget, "w.pdf"))
    empty = page_layout(ops, name="Empty", pages=[])
    ops.update_layout(empty, {"pages": []})
    with pytest.raises(Invalid, match="no pages"):
        asyncio.run(ops.render_layout(empty, "e.pdf"))
    with pytest.raises(Invalid, match="pdf or png"):
        asyncio.run(ops.render_layout(key, "w.svg"))
    with pytest.raises(Invalid, match="no parameter 'Colour'"):
        asyncio.run(ops.render_layout(key, "w.pdf", {"Colour": "red"}))
    with pytest.raises(Invalid, match="Scale"):
        asyncio.run(ops.render_layout(key, "w.png", scale=10))
    asyncio.run(ops.render_layout(key, "w.pdf"))
    with pytest.raises(Invalid, match="exists"):
        asyncio.run(ops.render_layout(key, "w.pdf"))
    assert not ops.renderer.asked[1:]


def test_without_chromium_a_render_says_to_install_it(tmp_path):
    ops = make_ops(tmp_path)
    key = page_layout(ops)
    with pytest.raises(Unavailable, match="Chromium isn't installed"):
        asyncio.run(ops.render_layout(key, "a.pdf"))


# ── The print page's passes at the gate ──────────────────────────────────────


def test_passes_end_when_asked_or_when_their_time_is_up():
    now = [0.0]
    kept = passes.Passes(clock=lambda: now[0])
    token = kept.make({"layout": "layout:a"}, lasts=10)
    found = kept.find(token)
    assert found is not None and found.job == {"layout": "layout:a"}
    assert token not in repr(kept._by_hash)
    now[0] = 11
    assert kept.find(token) is None
    other = kept.make({})
    kept.end(other)
    assert kept.find(other) is None


def test_a_pass_reads_but_changes_nothing(engine, tmp_path):  # noqa: F811
    with TestClient(engine()) as c:
        set_up(c, paths_in(tmp_path))
        ops = c.app.state.ops  # type: ignore[attr-defined]
        key = page_layout(ops)
        token = ops.passes.make({"layout": key, "values": {}})
        c.cookies.clear()
        assert c.get("/api/layouts").status_code == 401
        c.cookies.set(COOKIE, token)
        assert c.get("/api/print").json() == {"layout": key, "values": {}}
        assert c.get(f"/api/layouts/{key.split(':')[1]}").status_code == 200
        assert c.post("/api/layouts", json={}).status_code == 403
        assert c.get("/api/account/sessions").status_code == 403
        # Only what a page draws (QA-11): not the variables, approvals or terminals, nor the
        # health's paths, nor JIG's own files by path.
        for path in ("/api/environment", "/api/approvals", "/api/terminals", "/api/workflows"):
            assert c.get(path).status_code == 403, path
        assert "paths" not in c.get("/api/health").json()
        paths = paths_in(tmp_path)
        r = c.get("/api/files/raw", params={"path": str(paths.account)})
        assert r.status_code == 400 and "only the user" in r.text
        paths.files.mkdir(parents=True, exist_ok=True)
        (paths.files / "pic.png").write_bytes(b"png")
        assert c.get("/api/files/raw", params={"path": "pic.png"}).content == b"png"
        assert c.get("/api/themes").status_code == 200 and c.get("/api/fonts").status_code == 200
        ops.passes.end(token)
        assert c.get("/api/print").status_code == 401


def test_rendering_through_the_api(tmp_path):
    with client(tmp_path) as c:
        ops = c.app.state.ops  # type: ignore[attr-defined]
        key = page_layout(ops)
        ops.renderer = Drawn(pages=2)
        id = key.split(":")[1]
        got = c.post(f"/api/layouts/{id}/render", json={"path": "deck.png"})
        assert [Path(p).name for p in got.json()["paths"]] == ["deck 1.png", "deck 2.png"]
        again = c.post(f"/api/layouts/{id}/render", json={"path": "deck.png"})
        assert again.status_code == 400
        assert c.get("/api/print").status_code == 404


# ── Chromium as a runtime ────────────────────────────────────────────────────


def shell_zip() -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        info = zipfile.ZipInfo("chrome-headless-shell-linux64/chrome-headless-shell")
        info.create_system = 3
        info.external_attr = 0o100755 << 16
        z.writestr(info, b"#!/bin/sh\n")
        z.writestr("chrome-headless-shell-linux64/icudtl.dat", b"data")
    return out.getvalue()


def serve_shell(monkeypatch, data: bytes, sha: str | None = None) -> None:
    made = chromium.Build("linux64", len(data), sha or hashlib.sha256(data).hexdigest())
    monkeypatch.setattr(chromium, "where", lambda: LINUX)
    monkeypatch.setattr(chromium, "BUILDS", {LINUX: made})

    def handle(request: httpx.Request) -> httpx.Response:
        return (
            httpx.Response(200, content=data)
            if request.url.path == "/" + made.url.split("/", 3)[3]
            else httpx.Response(404)
        )

    monkeypatch.setattr(web, "TRANSPORT", httpx.MockTransport(handle))


def test_chromium_installs_runnable_and_is_listed_with_the_runtimes(tmp_path, monkeypatch):
    serve_shell(monkeypatch, shell_zip())
    ops = make_ops(tmp_path)
    listed = {r["id"]: r for r in ops.runtimes()}
    assert listed["chromium"]["installed"] is None
    assert listed["chromium"]["builds"][0]["build"] == "headless-shell"
    info = asyncio.run(ops.install_runtime("chromium"))
    folder = tmp_path / "data/runtimes/chromium"
    assert info["build"] == chromium.VERSION
    assert sorted(p.name for p in folder.iterdir()) == [
        "chrome-headless-shell",
        "icudtl.dat",
        "runtime.json",
    ]
    assert os.access(folder / "chrome-headless-shell", os.X_OK)
    assert not os.access(folder / "icudtl.dat", os.X_OK)
    assert ops.chromium.executable() == folder / "chrome-headless-shell"
    asyncio.run(ops.remove_runtime("chromium"))
    assert not folder.exists() and ops.chromium.executable() is None


def test_a_download_that_isnt_chrome_for_testings_isnt_installed(tmp_path, monkeypatch):
    serve_shell(monkeypatch, shell_zip(), sha="0" * 64)
    ops = make_ops(tmp_path)
    with pytest.raises(Unavailable, match="checksum"):
        asyncio.run(ops.install_runtime("chromium"))
    assert not (tmp_path / "data/runtimes/chromium").exists()


def test_jig_chromium_names_one_of_the_machines_own(tmp_path):
    own = tmp_path / "chrome"
    own.write_text("")
    ran = chromium.Chromium(tmp_path / "none", lambda: {"JIG_CHROMIUM": str(own)})
    assert ran.executable() == own
    assert str(own) in str(ran.choice().why)
    assert chromium.Chromium(tmp_path / "none", lambda: {}).executable() is None


# ── A real Chromium ──────────────────────────────────────────────────────────


def headless_shell() -> Path | None:
    """The browser suite's headless Chromium, where Playwright put it."""
    found = sorted(
        Path.home().glob(".cache/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell")
    )
    return found[-1] if found else None


PAGES = b"""<!doctype html><html><head><style>
@page { size: 200px 100px; margin: 0 } body { margin: 0 }
.p { width: 200px; height: 100px; break-after: page } .p:last-child { break-after: auto }
</style></head><body><div class="p" style="background:#f00"></div>
<div class="p" style="background:#00f"></div>
<script>
fetch('/job').then((r) => r.text()).then((t) => {
  document.documentElement.dataset.pages = '2';
  document.documentElement.dataset.print = t === 'secret' ? 'ready' : 'error';
  document.documentElement.dataset.printError = 'no cookie: ' + t;
});
</script></body></html>"""


class _Print(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        cookie = self.headers.get("cookie") or ""
        body = PAGES if self.path == "/print" else (b"secret" if "pass=secret" in cookie else b"")
        self.send_response(200)
        self.send_header("content-type", "text/html" if self.path == "/print" else "text/plain")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        pass


@pytest.mark.skipif(headless_shell() is None, reason="no headless Chromium from Playwright")
def test_a_real_chromium_draws_a_pdf_and_pictures(tmp_path):
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Print)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_address[1]}/print"

    async def scenario():
        renderer = browser.Renderer(headless_shell)
        try:
            page = rendering.Page(url, ("pass", "secret"), 200, 100, 2)
            [pdf] = await renderer.draw(page, "pdf")
            pngs = await renderer.draw(page, "png")
            first = renderer.browser
            again = await renderer.draw(page, "png")
            assert renderer.browser is first  # kept between renders
            return pdf, pngs, again
        finally:
            await renderer.stop()

    try:
        pdf, pngs, again = asyncio.run(scenario())
    finally:
        server.shutdown()
    assert pdfs.info(_written(tmp_path, pdf))["pages"] == 2
    assert len(pngs) == 2 and all(p.startswith(b"\x89PNG") for p in pngs)
    first = Image.open(io.BytesIO(pngs[0]))
    assert first.size == (400, 200)
    assert first.convert("RGB").getpixel((10, 10)) == (255, 0, 0)
    assert Image.open(io.BytesIO(pngs[1])).convert("RGB").getpixel((10, 10)) == (0, 0, 255)
    assert len(again) == 2


def _written(tmp_path: Path, data: bytes) -> Path:
    path = tmp_path / "drawn.pdf"
    path.write_bytes(data)
    return path
