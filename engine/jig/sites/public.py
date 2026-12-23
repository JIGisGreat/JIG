"""The public server (docs/library/sites/public-server.md): a process of its own the engine
starts when `JIG_PUBLIC_PORT` is set, serving what sites have published and nothing else.

It's given two folders, `data/sites/`, read for each site's address and redirects, and
`data/public/`, the files, and reads nothing more: there's no route to `/api`, the editor or the
event socket, it runs no workflow, and it has none of the engine's environment. A request goes to
the site whose address has its host name, at the address's path; any other name reaches a site at
`/<id>/`, which works because a site's pages link to each other relatively.

The one thing it takes in is a page's form, at `<site>/_form` (`inbound.py`), which it leaves in
a third folder, `data/forms/`, for the engine to take; it never reads what's there.

    python -m jig.sites.public --host 127.0.0.1 --port 8740 --sites DIR --public DIR \
        [--forms DIR] [--trusted ADDRESSES]
"""

from __future__ import annotations

import argparse
import os
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from starlette.exceptions import HTTPException
from starlette.responses import HTMLResponse, PlainTextResponse, RedirectResponse, Response
from starlette.staticfiles import StaticFiles
from starlette.types import Receive, Scope, Send

from .forms import Form
from .inbound import Inbound
from .store import ASSETS, FORM_PATH, MISSING, SiteStore

# On everything it sends. A published page runs only the site's own scripts (its search, which
# reads the site's index, and its forms', which ask it for a challenge), sends a form only to
# its own site, and isn't framed by another site's (docs/library/sites/public-server.md).
HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Content-Security-Policy": "script-src 'self'; connect-src 'self'; object-src 'none'; "
    "base-uri 'none'; form-action 'self'; frame-ancestors 'self'",
}
# What's in `assets/` is named by its contents, so it never changes; a page is asked about again.
KEPT = "public, max-age=31536000, immutable"
ASKED = "no-cache"
# How often, at most, the sites' documents are looked at for a change, in seconds.
LOOK = 1.0


@dataclass(frozen=True)
class Served:
    """A site as the server sees it: its folder, the host name and path its address gives (none
    without one), its redirects, and its pages' forms by the page's address and the form's id."""

    id: str
    folder: Path
    host: str = ""
    base: str = ""
    redirects: dict[str, str] = field(default_factory=dict)
    forms: dict[tuple[str, str], Form] = field(default_factory=dict)


def served_at(address: str) -> tuple[str, str]:
    """Where the public server serves a site (docs/library/sites/public-server.md#which-site):
    its address's host name, lower case, and path without its last `/`; ("", "") for none."""
    try:
        where = urlsplit(str(address or "").strip())
    except ValueError:
        return "", ""
    host = (where.hostname or "").rstrip(".")
    return (host, where.path.rstrip("/")) if host else ("", "")


def host_of(header: str) -> str:
    """A `Host` header's name, lower case, without its port."""
    try:
        return (urlsplit(f"//{header.strip()}").hostname or "").rstrip(".")
    except ValueError:
        return ""


class Public:
    """The ASGI app: a site's file, a redirect's 301, or a 404, a site's missing page in it."""

    def __init__(self, sites: Path, public: Path, forms: Path | None = None):
        self.store = SiteStore(sites, public)
        self.inbound = Inbound(forms)
        self._sites: list[Served] = []
        self._looked = float("-inf")
        self._seen: tuple | None = None

    def sites(self) -> list[Served]:
        """The sites, read again when one of their documents has changed."""
        now = time.monotonic()
        if now - self._looked < LOOK:
            return self._sites
        self._looked = now
        try:
            seen = tuple(
                sorted((p.name, p.stat().st_mtime_ns) for p in self.store.folder.glob("*.json"))
            )
        except OSError:
            seen = ()
        if seen != self._seen:
            self._seen = seen
            self._sites = []
            for s in self.store.list():
                host, base = served_at(s.address)
                self._sites.append(
                    Served(
                        s.id,
                        self.store.files(s.id),
                        host,
                        base,
                        dict(s.redirects),
                        {(p.address, f.id): f for p in s.pages for f in p.forms},
                    )
                )
        return self._sites

    def find(self, host: str, path: str) -> tuple[Served, str, str] | None:
        """The site a request is for, the path it's served under and the rest of the address
        (docs/library/sites/public-server.md#which-site): the site whose address
        has the host name and the longest path the request's is under, else the site whose id
        is the path's first part. So a name one site's address has still reaches every other
        site at `/<id>/`, unless the named site has something of its own there."""
        sites = self.sites()
        under = [
            s
            for s in sites
            if s.host and s.host == host and (path == s.base or path.startswith(f"{s.base}/"))
        ]
        # Two sites at one address are refused now; one from before is served, the first by id.
        named = max(under, key=lambda s: len(s.base)) if under else None
        first, _, _ = path[1:].partition("/")
        by_id = next((s for s in sites if s.id == first and s is not named), None)
        if named is not None and (by_id is None or self._has(named, path[len(named.base) :])):
            return named, named.base, path[len(named.base) :]
        return (by_id, f"/{first}", path[len(first) + 1 :]) if by_id else None

    @staticmethod
    def _has(site: Served, rest: str) -> bool:
        """Whether a site has a file, a folder or a redirect at `rest`'s first part; its home,
        for none, so a named site's home is its own rather than a site whose id is its path."""
        part = rest.strip("/").partition("/")[0]
        if not part:
            return True
        if part.startswith(".") or "\0" in part:
            return False
        return f"/{part}/" in site.redirects or (site.folder / part).exists()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "websocket":
            await send({"type": "websocket.close", "code": 1008})
            return
        if scope["type"] != "http":
            return
        response = await self.respond(scope, receive)
        response.headers.update(HEADERS)
        await response(scope, receive, send)

    async def respond(self, scope: Scope, receive: Receive) -> Response:
        headers = dict(scope["headers"])
        path: str = scope["path"]
        found = self.find(host_of(headers.get(b"host", b"").decode("latin-1")), path)
        parts = path.split("/")
        if found is None or any(p.startswith(".") or "\0" in p for p in parts):
            if scope["method"] not in ("GET", "HEAD"):
                return PlainTextResponse("Method not allowed", 405, headers={"Allow": "GET, HEAD"})
            return missing()
        site, prefix, rest = found
        if rest == f"/{FORM_PATH}":
            return await self.inbound.answer(scope, receive, site.id, prefix, site.forms)
        if scope["method"] not in ("GET", "HEAD"):
            return PlainTextResponse("Method not allowed", 405, headers={"Allow": "GET, HEAD"})
        if not rest:
            return moved(f"{prefix}/")
        address = rest if rest.endswith("/") else f"{rest}/"
        if address in site.redirects:
            return moved(prefix + site.redirects[address])
        if not rest.endswith("/") and (site.folder / rest.lstrip("/")).is_dir():
            return moved(f"{prefix}{rest}/")
        files = StaticFiles(directory=site.folder, html=True, check_dir=False)
        try:
            response = await files.get_response(os.path.normpath(rest.lstrip("/")), scope)
        except HTTPException:
            return missing(site, prefix)
        if response.status_code == 404:
            return missing(site, prefix)
        if response.status_code < 400:
            kept = rest.startswith(f"/{ASSETS}/")
            response.headers["Cache-Control"] = KEPT if kept else ASKED
        return response


def missing(site: Served | None = None, prefix: str = "") -> Response:
    """A 404: a site's missing page, its `404.html`
    (docs/library/sites/publishing-basics.md#a-missing-page), its files named from the path its
    address gives, which is where it's served by name; read at `/<id>/`, they're named from
    there."""
    page = site.folder / MISSING if site is not None else None
    try:
        text = page.read_text(encoding="utf-8") if page is not None else ""
    except OSError:
        text = ""
    if site is None or not text:
        return PlainTextResponse("Not found", 404)
    written = f"{site.base}/"
    if prefix != site.base:
        text = text.replace(f'="{written}', f'="{prefix}/')
    return HTMLResponse(text, 404, headers={"Cache-Control": ASKED})


def moved(to: str) -> Response:
    """A 301 to an address on this host: `//tags/`, asked for as `//tags`, would be another's."""
    return RedirectResponse("/" + to.lstrip("/"), 301)


def main() -> None:
    import uvicorn
    from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

    parser = argparse.ArgumentParser(prog="jig.sites.public", description=__doc__)
    parser.add_argument("--host", required=True)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--sites", type=Path, required=True)
    parser.add_argument("--public", type=Path, required=True)
    parser.add_argument("--forms", type=Path, default=None)
    parser.add_argument("--trusted", default="127.0.0.1,::1")
    args = parser.parse_args()
    # A visitor's address from a trusted proxy's X-Forwarded-For, for the forms' limits.
    trusted = [t for t in args.trusted.split(",") if t.strip()]
    app: Any = Public(args.sites, args.public, args.forms)
    uvicorn.run(
        ProxyHeadersMiddleware(app, trusted),
        host=args.host,
        port=args.port,
        lifespan="off",
        server_header=False,
        access_log=False,
        log_level="warning",
        proxy_headers=False,
    )


if __name__ == "__main__":
    main()
