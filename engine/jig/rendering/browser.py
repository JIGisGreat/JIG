"""Chromium running headless beside the engine
(docs/editors/layout-editor/running-and-rendering.md#rendering), and a page drawn in it to a PDF or
pictures.

The browser is a helper (`process.helpers`), stopped with the engine, its profile a folder of its
own that's removed when it stops, and its DevTools port on this machine only, read from the
`DevToolsActivePort` file it writes there. It's kept open between renders, so a workflow that
renders many doesn't start one for each, and stopped once it's been idle a minute
(`Renderer`). Each render has a browser context of its own, Chromium's private window, with the
print page's one-time pass as its only cookie, which is gone with it. Nothing it draws reaches the
web: every request the page makes is held (`Fetch`) and only those to its own origin, the engine's
or the dev server's, go on (`_own_only`)."""

from __future__ import annotations

import asyncio
import contextlib
import json
import shutil
import tempfile
import time
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from ..process import helpers
from .cdp import CDPError, Connection
from .print_page import POLL, Format, Page, RenderError, charts, drawn, left, printed

# How long Chromium has to start and say its port.
START_TIMEOUT = 30.0
# How long the browser is kept open after a render, for the next.
IDLE = 60.0
# How many pages it draws at once, each in a context of its own: a site's pages drawn again
# (docs/library/sites/posts.md#what-spans-pages) take a quarter of the time.
DRAWS = 4
ARGS = (
    "--headless",
    "--remote-debugging-port=0",
    "--remote-debugging-address=127.0.0.1",
    "--no-first-run",
    "--no-default-browser-check",
    # Its sandbox needs user namespaces, which a container rarely has; Playwright runs Chromium
    # without it too. The pages it opens are JIG's own.
    "--no-sandbox",
    # A full Chrome's crash reporter, which won't start beside a profile made this way.
    "--disable-breakpad",
    "--disable-crash-reporter",
    "--disable-extensions",
    "--disable-background-networking",
    "--disable-component-update",
    "--disable-sync",
    "--hide-scrollbars",
    "--mute-audio",
    # Text laid out the same on every machine, as print expects.
    "--font-render-hinting=none",
)


class Browser:
    def __init__(self, process: asyncio.subprocess.Process, conn: Connection, profile: Path):
        self.process = process
        self.conn = conn
        self.profile = profile
        # Contexts a draw finished with, kept for the next so what they loaded is in their
        # cache: a draw takes one of its own, never one another draw has.
        self._spare: list[str] = []

    @classmethod
    async def launch(cls, program: Path, profile_in: Path | None = None) -> Browser:
        """Start Chromium from `program`, its profile a new folder in `profile_in` (the
        system's temporary folder by default)."""
        profile = Path(tempfile.mkdtemp(prefix="jig-chromium-", dir=profile_in))
        log = (profile / "chromium.log").open("wb")
        try:
            process = await helpers.start(
                str(program),
                *ARGS,
                f"--user-data-dir={profile}",
                "about:blank",
                stdin=asyncio.subprocess.DEVNULL,
                stdout=log,
                stderr=log,
            )
        except OSError as e:
            log.close()
            shutil.rmtree(profile, ignore_errors=True)
            raise RenderError("Couldn't start Chromium: {error}", error=e.strerror or e) from e
        log.close()
        try:
            url = await _port(process, profile)
            conn = await Connection.open(url)
        except (RenderError, OSError) as e:
            await helpers.end(process)
            tail = _tail(profile / "chromium.log")
            shutil.rmtree(profile, ignore_errors=True)
            if isinstance(e, RenderError):
                raise RenderError("{error}{tail}", error=e, tail=tail) from e
            raise RenderError("Couldn't reach Chromium: {error}", error=e) from e
        return cls(process, conn, profile)

    @property
    def alive(self) -> bool:
        return self.process.returncode is None and self.conn.alive

    async def close(self) -> None:
        with contextlib.suppress(CDPError):
            await self.conn.send("Browser.close", timeout=5.0)
        await self.conn.close()
        await helpers.end(self.process)
        shutil.rmtree(self.profile, ignore_errors=True)

    async def draw(self, page: Page, format: Format) -> list[bytes]:
        """The print page drawn: one PDF, a PNG of each page, or the SVG of each chart; or the
        publish page's page, its HTML, CSS and files, as JSON."""
        conn = self.conn
        send = conn.send
        session = ""
        held: set[asyncio.Task[Any]] = set()
        if self._spare:
            context = self._spare.pop()
        else:
            made = await send("Target.createBrowserContext", {"disposeOnDetach": True})
            context = made["browserContextId"]
        target = ""
        kept = False
        try:
            target = (
                await send(
                    "Target.createTarget", {"url": "about:blank", "browserContextId": context}
                )
            )["targetId"]
            session = (await send("Target.attachToTarget", {"targetId": target, "flatten": True}))[
                "sessionId"
            ]

            async def on(
                method: str, params: dict[str, Any] | None = None, timeout: float = 60.0
            ) -> dict[str, Any]:
                return await send(method, params, session, timeout)

            # Every request held, and only the page's own origin's let go on.
            conn.listen(session, _own_only(send, session, page.url, held))
            await on("Fetch.enable", {"patterns": [{"urlPattern": "*"}]})
            name, value = page.cookie
            await on("Network.enable")
            await on(
                "Network.setCookie",
                {"name": name, "value": value, "url": page.url, "httpOnly": True},
            )
            await on(
                "Emulation.setDeviceMetricsOverride",
                {
                    "width": round(page.width),
                    "height": round(page.height),
                    "deviceScaleFactor": page.scale if format == "png" else 1,
                    "mobile": False,
                },
            )
            gone = await on("Page.navigate", {"url": page.url})
            if gone.get("errorText"):
                raise RenderError("Couldn't open the print page: {error}", error=gone["errorText"])
            pages = await drawn(on)
            if format == "svg":
                got = await charts(on)
            elif format == "html":
                got = [await left(on, "jigPublished")]
            else:
                got = await printed(on, page, format, pages)
                out = json.loads(await left(on, "jigSkipped"))
                page.skipped = [str(a) for a in out] if isinstance(out, list) else []
            kept = True
            return got
        except CDPError as e:
            raise RenderError("Chromium failed: {error}", error=e) from e
        finally:
            if session:
                conn.listen(session, None)
            for task in held:
                task.cancel()
            with contextlib.suppress(CDPError):
                if kept:
                    await send("Target.closeTarget", {"targetId": target})
                    self._spare.append(context)
                else:
                    await send("Target.disposeBrowserContext", {"browserContextId": context})


def origin(url: str) -> str:
    """A URL's origin, `scheme://host:port`, lower case; empty for one with none."""
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}".lower() if parts.scheme and parts.netloc else ""


def _own_only(
    send: Callable[..., Awaitable[dict[str, Any]]], session: str, url: str, held: set[asyncio.Task]
) -> Callable[[str, dict[str, Any]], None]:
    """A listener for a page's held requests (`Fetch.requestPaused`): one to `url`'s own origin
    goes on, any other is failed, so nothing from the web is fetched (an icon set from Iconify, a
    picture a component didn't skip). Each answer is a task kept in `held` until it's sent."""
    own = origin(url)

    def heard(method: str, params: dict[str, Any]) -> None:
        if method != "Fetch.requestPaused":
            return
        request = str(params.get("requestId") or "")
        wanted = str((params.get("request") or {}).get("url") or "")
        if own and origin(wanted) == own:
            answer = send("Fetch.continueRequest", {"requestId": request}, session)
        else:
            answer = send(
                "Fetch.failRequest",
                {"requestId": request, "errorReason": "BlockedByClient"},
                session,
            )
        task = asyncio.ensure_future(_quietly(answer))
        held.add(task)
        task.add_done_callback(held.discard)

    return heard


async def _quietly(answer: Awaitable[dict[str, Any]]) -> None:
    """An answer to a held request, whose page may have gone meanwhile."""
    with contextlib.suppress(CDPError):
        await answer


async def _port(process: asyncio.subprocess.Process, profile: Path) -> str:
    """The browser's DevTools address, once it's written it to its profile."""
    file = profile / "DevToolsActivePort"
    until = time.monotonic() + START_TIMEOUT
    while time.monotonic() < until:
        if process.returncode is not None:
            raise RenderError("Chromium stopped as it started")
        with contextlib.suppress(OSError, ValueError):
            port, path = file.read_text().split("\n")[:2]
            return f"ws://127.0.0.1:{int(port)}{path.strip()}"
        await asyncio.sleep(POLL)
    raise RenderError("Chromium didn't start in {n} s", n=f"{START_TIMEOUT:g}")


def _tail(log: Path, lines: int = 5) -> str:
    """The last of what Chromium wrote, to say why it stopped."""
    try:
        said = log.read_text(errors="replace").strip().splitlines()[-lines:]
    except OSError:
        return ""
    return (": " + " ".join(s.strip() for s in said))[:600] if said else ""


class Renderer:
    """The browser kept between renders, up to `DRAWS` at once, started with the program
    `program()` gives (None: not installed) and stopped once it's been idle `IDLE` seconds."""

    def __init__(self, program: Callable[[], Path | None]):
        self.program = program
        self.browser: Browser | None = None
        self._lock = asyncio.Lock()  # starting and stopping it
        self._slots = asyncio.Semaphore(DRAWS)
        self._drawing = 0
        self._idle: asyncio.TimerHandle | None = None
        self._closing: set[asyncio.Task] = set()

    async def draw(self, page: Page, format: Format) -> list[bytes]:
        async with self._slots:
            async with self._lock:
                if self._idle:
                    self._idle.cancel()
                    self._idle = None
                browser = await self._browser()
                self._drawing += 1
            try:
                return await browser.draw(page, format)
            finally:
                self._drawing -= 1
                if not self._drawing:
                    self._idle = asyncio.get_running_loop().call_later(IDLE, self._idled)

    async def _browser(self) -> Browser:
        if self.browser is not None and self.browser.alive:
            return self.browser
        if self.browser is not None:
            await self.browser.close()
            self.browser = None
        program = self.program()
        if program is None:
            raise RenderError(
                "Chromium isn't installed: install it in Preferences › System › Runtimes, or with "
                "Install Runtime"
            )
        self.browser = await Browser.launch(program)
        return self.browser

    def _idled(self) -> None:
        task = asyncio.ensure_future(self.stop())
        self._closing.add(task)
        task.add_done_callback(self._closing.discard)

    async def stop(self) -> None:
        """Stop the browser, after the renders under way."""
        held = 0
        try:
            while held < DRAWS:
                await self._slots.acquire()
                held += 1
            async with self._lock:
                if self._idle:
                    self._idle.cancel()
                    self._idle = None
                if self.browser is not None:
                    browser, self.browser = self.browser, None
                    await browser.close()
        finally:
            for _ in range(held):
                self._slots.release()
