"""The browser kept between renders (docs/editors/layout-editor/running-and-rendering.md#rendering):
closed once idle, and several pages drawn at once, as a site's are when drawn again
(docs/library/sites/README.md); and a page drawn over a stand-in for Chromium's connection: what
it fetches, and a page that says it failed."""

from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from jig import rendering
from jig.rendering import browser, print_page


def test_a_render_waits_on_the_lock_and_closes_when_idle(monkeypatch):
    monkeypatch.setattr(browser, "IDLE", 0.01)

    class Fake:
        alive = True
        closed = False

        async def draw(self, page, format):
            return [b"x"]

        async def close(self):
            self.closed = True

    fake = Fake()

    async def launch(_program):
        return fake

    monkeypatch.setattr(browser.Browser, "launch", staticmethod(launch))

    async def scenario():
        r = browser.Renderer(lambda: Path("/bin/true"))
        await r.draw(rendering.Page("http://x/print", ("a", "b"), 1, 1), "pdf")
        await asyncio.sleep(0.1)
        return r

    r = asyncio.run(scenario())
    assert fake.closed and r.browser is None


def test_a_renderer_draws_several_at_once_and_stops_after_them(monkeypatch):
    """Up to DRAWS pages at once, each in a context of its own (F34h); stopping waits for them."""
    at_once = [0, 0]
    go = asyncio.Event()

    class Fake:
        alive = True
        closed_while = -1

        async def draw(self, page, format):
            at_once[0] += 1
            at_once[1] = max(at_once)
            await go.wait()
            at_once[0] -= 1
            return [b"x"]

        async def close(self):
            self.closed_while = at_once[0]

    fake = Fake()

    async def launch(_program):
        return fake

    monkeypatch.setattr(browser.Browser, "launch", staticmethod(launch))

    async def scenario():
        r = browser.Renderer(lambda: Path("/bin/true"))
        page = rendering.Page("http://x/print", ("a", "b"), 1, 1)
        draws = [asyncio.ensure_future(r.draw(page, "pdf")) for _ in range(browser.DRAWS + 2)]
        await asyncio.sleep(0.05)
        stopping = asyncio.ensure_future(r.stop())
        await asyncio.sleep(0.05)
        assert at_once == [browser.DRAWS, browser.DRAWS] and not stopping.done()
        go.set()
        await asyncio.gather(*draws)
        await stopping

    asyncio.run(scenario())
    assert fake.closed_while == 0


def test_a_page_that_says_it_failed_fails_the_render():
    async def answer(*_args, **_kw):
        return {"result": {"value": '["error", "it broke", 0]'}}

    with pytest.raises(browser.RenderError, match="it broke"):
        asyncio.run(print_page.drawn(answer))


class _Chromium:
    """A stand-in for Chromium's connection: answers each command, and as the page is opened it
    makes two requests, one to the print page's own origin and one to the web."""

    def __init__(self):
        self.sent: list[tuple[str, dict]] = []
        self.listeners: dict = {}

    def listen(self, session, listener):
        if listener is None:
            self.listeners.pop(session, None)
        else:
            self.listeners[session] = listener

    async def send(self, method, params=None, session=None, timeout=60.0):
        await asyncio.sleep(0)
        self.sent.append((method, params or {}))
        if method == "Target.createBrowserContext":
            return {"browserContextId": "c"}
        if method == "Target.createTarget":
            return {"targetId": "t"}
        if method == "Target.attachToTarget":
            return {"sessionId": "s"}
        if method == "Page.navigate":
            heard = self.listeners["s"]
            for i, url in enumerate(
                ["http://127.0.0.1:8730/_app/x.js", "https://api.iconify.design/mdi.json"]
            ):
                heard("Fetch.requestPaused", {"requestId": str(i), "request": {"url": url}})
            return {}
        if method == "Runtime.evaluate":
            return {"result": {"value": '["ready", "", 1]'}}
        return {}


def test_a_render_fetches_nothing_but_its_own_origins():
    conn = _Chromium()
    drawn = browser.Browser(None, conn, Path("."))  # type: ignore[arg-type]
    page = rendering.Page("http://127.0.0.1:8730/print", ("pass", "secret"), 200, 100)
    asyncio.run(drawn.draw(page, "html"))
    methods = [m for m, _ in conn.sent]
    assert methods.index("Fetch.enable") < methods.index("Page.navigate")
    assert dict(conn.sent)["Fetch.enable"] == {"patterns": [{"urlPattern": "*"}]}
    answers = {
        p["requestId"]: (m, p) for m, p in conn.sent if m.startswith("Fetch.") and "requestId" in p
    }
    assert answers["0"][0] == "Fetch.continueRequest"
    assert answers["1"] == (
        "Fetch.failRequest",
        {"requestId": "1", "errorReason": "BlockedByClient"},
    )
    # The listener's gone with the page.
    assert conn.listeners == {}
