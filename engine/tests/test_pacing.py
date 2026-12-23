"""Pacing each site (docs/architecture/safeguards/what-goes-out.md#pacing): a burst then a steady
rate, the places among the requests open at once handed on in order, a site's Retry-After held
to, every spelling of an address one site, and robots.txt followed. A run that looks like an
attack is `test_what_goes_out.py`'s."""

from __future__ import annotations

import asyncio

import httpx2 as httpx
import pytest
from test_what_goes_out import get, paced_ops, running, serve  # noqa: F401  (fixture)

from jig import pacing, web
from jig.context import CALLING, RUNNING
from jig.limits import checked


def test_a_site_is_paced_after_a_burst_and_this_machine_isnt(ops, tmp_path, monkeypatch):
    serve(monkeypatch, lambda r: httpx.Response(200, text="ok"))
    ctx = running(ops, tmp_path)

    async def go() -> None:
        for _ in range(8):
            await get(ctx, "https://api.example.com/x")
        for _ in range(8):
            await get(ctx, "http://127.0.0.1:9000/x")

    asyncio.run(go())
    # Two a second: five at once, then one each half second.
    assert ops.clock.slept == [0.5, 0.5, 0.5]
    # This machine is held only to the connections open at once.
    assert set(ops.pacer.sites) == {"api.example.com", "127.0.0.1"}
    assert ops.pacer.sites["127.0.0.1"].open == 0


def test_requests_open_at_once_to_a_site_are_capped():
    pacer = pacing.Pacer()
    most = 0

    async def one() -> None:
        nonlocal most
        s = await pacer.turn("a.example", 1000.0, 2, False)
        most = max(most, s.open)
        await asyncio.sleep(0.01)
        pacer.done(s)

    async def go() -> None:
        await asyncio.gather(*(one() for _ in range(6)))

    asyncio.run(go())
    assert most == 2 and pacer.sites["a.example"].open == 0


def test_a_429s_retry_after_holds_the_site(ops, tmp_path, monkeypatch):
    answers = [httpx.Response(429, headers={"retry-after": "20"}), httpx.Response(200)]
    serve(monkeypatch, lambda r: answers.pop(0))
    ctx = running(ops, tmp_path)

    async def go() -> None:
        assert (await get(ctx, "https://api.example.com/")).status == 429
        assert (await get(ctx, "https://api.example.com/")).status == 200

    asyncio.run(go())
    assert ops.clock.slept == [20.0]
    # Asked for longer than a minute, a request fails at once, saying so.
    serve(monkeypatch, lambda r: httpx.Response(429, headers={"retry-after": "600"}))

    async def held() -> None:
        await get(ctx, "https://slow.example.com/")
        await get(ctx, "https://slow.example.com/")

    with pytest.raises(web.WebError, match="asked JIG to wait 600 s"):
        asyncio.run(held())


def test_the_local_network_is_told_from_the_web():
    for host in ("localhost", "127.0.0.1", "::1", "192.168.1.20", "10.0.0.5", "nas", "pi.lan"):
        assert pacing.local(host), host
    for host in ("example.com", "8.8.8.8", "api.openai.com", "2001:4860::1"):
        assert not pacing.local(host), host


def test_a_place_handed_to_a_request_stopped_meanwhile_goes_to_the_next():
    pacer = pacing.Pacer()

    async def go() -> None:
        a = await pacer.turn("a.example", 1000.0, 1)
        b = asyncio.create_task(pacer.turn("a.example", 1000.0, 1))
        c = asyncio.create_task(pacer.turn("a.example", 1000.0, 1))
        await asyncio.sleep(0)
        pacer.done(a)  # hands B the place…
        b.cancel()  # …and B is stopped before it takes it
        s = await asyncio.wait_for(c, 1.0)
        assert s.open == 1
        pacer.done(s)
        assert s.open == 0 and not s.waiting

    asyncio.run(go())


def test_requests_waiting_take_their_places_in_order():
    pacer = pacing.Pacer()
    order: list[int] = []

    async def one(n: int) -> None:
        s = await pacer.turn("a.example", 1000.0, 1)
        order.append(n)
        await asyncio.sleep(0)
        pacer.done(s)

    async def go() -> None:
        first = await pacer.turn("a.example", 1000.0, 1)
        waiting = [asyncio.create_task(one(n)) for n in range(4)]
        await asyncio.sleep(0)
        pacer.done(first)
        # One that comes now doesn't pass those waiting.
        await asyncio.gather(*waiting, one(9))

    asyncio.run(go())
    assert order == [0, 1, 2, 3, 9]


def test_every_spelling_of_an_address_is_one_site():
    # 93.184.216.34, as inet_aton reads it.
    for host in ("1572395042", "0x5db8d822", "0135.0270.0330.042", "93.12113954", "93.184.216.34."):
        assert pacing.site_of(host) == "93.184.216.34", host
        assert not pacing.local(host), host
    # Loopback and private addresses however they're written are local.
    for host in (
        "2130706433",
        "0x7f000001",
        "127.1",
        "0177.0.0.1",
        "::ffff:127.0.0.1",
        "0xa000005",
    ):
        assert pacing.local(host), host
    assert pacing.site_of("Example.COM.") == "example.com"
    # A name that isn't a number is a name.
    for host in ("0x1g", "1.2.3.4.5", "08.1.1.1", "1_0", "256.1.1.1"):
        assert pacing.site_of(host) == host


def test_a_busy_site_isnt_forgotten_nor_does_it_keep_others(monkeypatch):
    monkeypatch.setattr(pacing, "SITES_KEPT", 3)
    pacer = pacing.Pacer()

    async def go() -> None:
        busy = await pacer.turn("busy.example", 1000.0, 4)
        for n in range(6):
            pacer.done(await pacer.turn(f"s{n}.example", 1000.0, 4))
        assert "busy.example" in pacer.sites and len(pacer.sites) == 3
        pacer.done(busy)

    asyncio.run(go())


# ── robots.txt ───────────────────────────────────────────────────────────────


def robots(request: httpx.Request) -> httpx.Response:
    if request.url.path == "/robots.txt":
        return httpx.Response(200, text="User-agent: *\nDisallow: /private/\n")
    return httpx.Response(200, text="page")


@pytest.mark.parametrize(
    "to", ["http://192.168.1.1/robots.txt", "http://169.254.169.254/robots.txt"]
)
def test_a_robots_txt_redirect_to_another_address_isnt_followed(ops, tmp_path, monkeypatch, to):
    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.host != "site.example":
            raise AssertionError(f"requested {request.url}")
        if request.url.path == "/robots.txt":
            return httpx.Response(302, headers={"location": to})
        return httpx.Response(200, text="page")

    seen = serve(monkeypatch, answer)
    ctx = running(ops, tmp_path)
    assert asyncio.run(get(ctx, "https://site.example/private/a", robots=True)).text == "page"
    assert [str(r.url) for r in seen if r.url.path == "/robots.txt"] == [
        "https://site.example/robots.txt"
    ]


def test_a_robots_txt_redirect_within_the_site_is_followed_and_guarded(ops, tmp_path, monkeypatch):
    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(301, headers={"location": "/rules.txt"})
        if request.url.path == "/rules.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /private/\n")
        return httpx.Response(200, text="page")

    serve(monkeypatch, answer)
    kinds: list[bool] = []
    real = web.request

    async def spy(*args, **kwargs):
        if args[1].endswith("/robots.txt") or args[1].endswith("/rules.txt"):
            kinds.append(kwargs.get("guarded", False))
        return await real(*args, **kwargs)

    monkeypatch.setattr(web, "request", spy)
    ctx = running(ops, tmp_path)
    with pytest.raises(web.WebError, match="asks robots not to read"):
        asyncio.run(get(ctx, "https://site.example/private/a", robots=True))
    assert kinds and all(kinds)


def test_robots_txt_is_followed_when_asked_and_read_once(ops, tmp_path, monkeypatch):
    seen = serve(monkeypatch, robots)
    ctx = running(ops, tmp_path)

    async def go() -> None:
        assert (await get(ctx, "https://site.example/open", robots=True)).text == "page"
        with pytest.raises(web.WebError, match="asks robots not to read"):
            await get(ctx, "https://site.example/private/a", robots=True)
        # An API call a workflow makes isn't a robot's.
        assert (await get(ctx, "https://site.example/private/a")).text == "page"

    asyncio.run(go())
    assert [r.url.path for r in seen].count("/robots.txt") == 1
    # Turned off in Preferences, it isn't read.
    ops.limit_store.set(checked({"robots": False}))
    asyncio.run(get(running(ops, tmp_path, "r2"), "https://other.example/private/", robots=True))
    assert "other.example" not in {r.url.host for r in seen if r.url.path == "/robots.txt"}


def test_robots_txt_is_read_once_at_a_time_and_a_failed_read_kept(ops, tmp_path, monkeypatch):
    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            raise httpx.ConnectError("refused", request=request)
        return httpx.Response(200, text="page")

    seen = serve(monkeypatch, handle)
    ctx = running(ops, tmp_path)

    async def go() -> None:
        pages = [get(ctx, f"https://site.example/{n}", robots=True) for n in range(3)]
        assert [a.text for a in await asyncio.gather(*pages)] == ["page"] * 3
        await get(ctx, "https://site.example/again", robots=True)

    def read() -> int:
        return [r.url.path for r in seen].count("/robots.txt")

    asyncio.run(go())
    assert read() == 1
    ops.clock.now += pacing.ROBOTS_FAILED_FOR
    asyncio.run(get(ctx, "https://site.example/later", robots=True))
    assert read() == 2


def test_download_file_follows_robots_txt_only_inside_a_models_call(ops, tmp_path, monkeypatch):
    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /\n")
        return httpx.Response(200, content=b"zip", headers={"content-type": "application/zip"})

    seen = serve(monkeypatch, handle)
    ctx = running(ops, tmp_path)

    async def download() -> None:
        token = RUNNING.set(ctx)
        try:
            async with web.stream("https://files.example/a.zip", file=True) as res:
                await res.aread()
        finally:
            RUNNING.reset(token)

    asyncio.run(download())
    assert "/robots.txt" not in [r.url.path for r in seen]

    async def called() -> None:
        token = CALLING.set(object())
        try:
            await download()
        finally:
            CALLING.reset(token)

    with pytest.raises(web.WebError, match="asks robots not to read"):
        asyncio.run(called())


def test_a_crawl_delay_paces_a_robots_reads(ops, tmp_path, monkeypatch):
    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nCrawl-delay: 4\n")
        return httpx.Response(200)

    serve(monkeypatch, handle)
    ctx = running(ops, tmp_path)

    async def go() -> None:
        for _ in range(3):
            await get(ctx, "https://slow.example/", robots=True)

    asyncio.run(go())
    # The first waits its turn after robots.txt's read, the rest the delay.
    assert ops.clock.slept == [0.5, 4.0, 4.0]
    # The site's pace forgotten, its robots.txt's delay isn't.
    ops.pacer.sites.clear()
    asyncio.run(go())
    assert ops.clock.slept[3:] == [4.0, 4.0]
