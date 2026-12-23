"""The print page as a render reads it
(docs/editors/layout-editor/running-and-rendering.md#rendering): waiting for it to say it's drawn,
what it left on its `window`, and its pages printed to a PDF or pictures, over a page's DevTools
session (`on`, `browser.Browser.draw`'s)."""

from __future__ import annotations

import asyncio
import base64
import json
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any, Literal

from ..messages import Said

# How long a page has to draw before the render fails.
DRAW_TIMEOUT = 120.0
# How often a page is asked whether it's drawn.
POLL = 0.05

# `svg`: the charts the print page drew (Make PDF's), each an SVG, empty for one it couldn't;
# `html`: what the publish page drew, as JSON (docs/library/sites/publishing.md#publishing-a-page).
Format = Literal["pdf", "png", "svg", "html"]


class RenderError(Said, Exception):
    pass


@dataclass
class Page:
    """What a render opens and how: the print page's address, the cookie that lets it in
    (`name`, `value`), the page's size in CSS pixels, and pictures' scale. Once a PDF or
    pictures are drawn, `skipped` holds the addresses of what the print page left out: pictures,
    videos, sound and maps from the web, drawn as empty frames."""

    url: str
    cookie: tuple[str, str]
    width: float
    height: float
    scale: float = 1.0
    skipped: list[str] = field(default_factory=list)


async def printed(
    on: Callable[..., Awaitable[dict[str, Any]]], page: Page, format: Format, pages: int
) -> list[bytes]:
    """The print page as one PDF, or a PNG of each of its pages."""
    if format == "pdf":
        pdf = await on(
            "Page.printToPDF",
            {
                "printBackground": True,
                "preferCSSPageSize": True,
                "paperWidth": page.width / 96,
                "paperHeight": page.height / 96,
                "marginTop": 0,
                "marginBottom": 0,
                "marginLeft": 0,
                "marginRight": 0,
            },
            timeout=DRAW_TIMEOUT,
        )
        return [base64.b64decode(pdf["data"])]
    shots = []
    for i in range(pages):
        shot = await on(
            "Page.captureScreenshot",
            {
                "format": "png",
                "clip": {
                    "x": 0,
                    "y": i * page.height,
                    "width": page.width,
                    "height": page.height,
                    "scale": 1,
                },
                "captureBeyondViewport": True,
            },
            timeout=DRAW_TIMEOUT,
        )
        shots.append(base64.b64decode(shot["data"]))
    return shots


async def drawn(on: Callable[..., Awaitable[dict[str, Any]]]) -> int:
    """Wait for the print page to say it's drawn (`data-print` on its root: `ready`, or
    `error` with why in `data-print-error`); how many pages it drew."""
    ask = (
        "JSON.stringify([document.documentElement.dataset.print || '', "
        "document.documentElement.dataset.printError || '', "
        "Number(document.documentElement.dataset.pages || 0)])"
    )
    until = time.monotonic() + DRAW_TIMEOUT
    while True:
        got = await on("Runtime.evaluate", {"expression": ask, "returnByValue": True})
        state, why, pages = parsed(got)
        if state == "ready":
            return pages
        if state == "error":
            raise RenderError("The print page couldn't draw it: {error}", error=why)
        if time.monotonic() > until:
            raise RenderError(
                "The print page didn't finish drawing in {n} s", n=f"{DRAW_TIMEOUT:g}"
            )
        await asyncio.sleep(POLL)


async def charts(on: Callable[..., Awaitable[dict[str, Any]]]) -> list[bytes]:
    """The charts the print page drew, as it left them in `window.jigCharts`."""
    got = await on(
        "Runtime.evaluate",
        {"expression": "JSON.stringify(window.jigCharts || [])", "returnByValue": True},
        timeout=DRAW_TIMEOUT,
    )
    try:
        drawn = json.loads(got.get("result", {}).get("value") or "[]")
    except ValueError:
        return []
    return [d.encode("utf-8") if isinstance(d, str) else b"" for d in drawn]


async def left(on: Callable[..., Awaitable[dict[str, Any]]], name: str) -> bytes:
    """What the page left in `window[name]`, as JSON."""
    got = await on(
        "Runtime.evaluate",
        {"expression": f"JSON.stringify(window.{name} ?? null)", "returnByValue": True},
        timeout=DRAW_TIMEOUT,
    )
    return str(got.get("result", {}).get("value") or "null").encode("utf-8")


def parsed(got: dict[str, Any]) -> tuple[str, str, int]:
    try:
        state, why, pages = json.loads(got.get("result", {}).get("value") or "[]")
        return str(state), str(why), int(pages)
    except (ValueError, TypeError):
        return "", "", 0
