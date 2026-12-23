"""What the public server takes in (docs/library/sites/forms.md#forms): a challenge for a page's
form to prove work on, `GET <site>/_form`, and a visitor's submission, `POST <site>/_form`, checked
against the form as it was published, limited in size and rate, its challenge used once, and
left in the site's inbox for the engine to take. The visitor is sent back to the page, to the
form's message, or on to the page the form names; one that isn't taken is sent back to say so,
with no reason a bot could learn from."""

from __future__ import annotations

import secrets
import time
from collections import deque
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import parse_qs

from starlette.responses import JSONResponse, PlainTextResponse, RedirectResponse, Response
from starlette.types import Receive, Scope

from ..visitors import WIDE, visitor
from . import forms
from .forms import Form, Refused

# How many submissions one visitor may send a site in a while, and how many visitors a site takes
# them from: a few visitors can't use up a site's for everyone else.
PER_ADDRESS = (5, 600.0)
PER_SITE = (100, 3600.0)
# How many one form takes in an hour, and a site in a day, from however many visitors
# (docs/architecture/safeguards/automated-attacks.md#forms).
PER_FORM = (100, 3600.0)
PER_SITE_DAY = (1000, 86400.0)
# What a visitor reads when the site's submissions are full: plain, and not why.
FULL_TEXT = "This site isn't taking forms just now. Please try again later."
# How many challenges one address may ask for in a minute: a page asks once for each form.
ASKS = (60, 60.0)


class Window:
    """At most `most` events in each `span` seconds, by key."""

    def __init__(self, most: int, span: float):
        self.most, self.span = most, span
        self.seen: dict[str, deque[float]] = {}

    def full(self, key: str, now: float) -> bool:
        times = self.seen.get(key)
        if times is None:
            return False
        while times and now - times[0] > self.span:
            times.popleft()
        if not times:
            del self.seen[key]
            return False
        return len(times) >= self.most

    def add(self, key: str, now: float) -> None:
        self.seen.setdefault(key, deque()).append(now)
        if len(self.seen) > 10_000:  # the oldest forgotten, so memory stays bounded
            for k in list(self.seen)[:1000]:
                del self.seen[k]


class Visitors:
    """At most `most` visitors to each key in each `span` seconds, from the first time each is
    counted; one counted already is always let in."""

    def __init__(self, most: int, span: float):
        self.most, self.span = most, span
        self.seen: dict[str, dict[str, float]] = {}

    def full(self, key: str, who: str, now: float) -> bool:
        seen = self.seen.get(key)
        if seen is None:
            return False
        for gone in [w for w, first in seen.items() if now - first > self.span]:
            del seen[gone]
        if not seen:
            del self.seen[key]
            return False
        return who not in seen and len(seen) >= self.most

    def add(self, key: str, who: str, now: float) -> None:
        self.seen.setdefault(key, {}).setdefault(who, now)


class Inbound:
    """The forms of every site the server serves: its key for signing challenges, made as it
    starts (a restart only makes open pages ask again), the challenges used, and the limits."""

    def __init__(self, folder: Path | None, clock: Callable[[], float] = time.time):
        self.folder = folder
        self.clock = clock
        self.key = secrets.token_bytes(32)
        self.used: dict[str, float] = {}
        self.by_address = Window(*PER_ADDRESS)
        self.by_site = Visitors(*PER_SITE)
        self.by_form = Window(*PER_FORM)
        self.by_day = Window(*PER_SITE_DAY)
        self.asks = Window(*ASKS)

    async def answer(
        self,
        scope: Scope,
        receive: Receive,
        sid: str,
        prefix: str,
        found: dict[tuple[str, str], Form],
    ) -> Response:
        if self.folder is None or not found:
            return PlainTextResponse("Not found", 404)
        where = (scope.get("client") or ("", 0))[0] or ""
        address = visitor(where)
        # The visitors a site takes are counted at /56, the network a home is given, so one
        # connection with many /64s of its own is one visitor there (docs/library/sites/forms.md).
        wide = visitor(where, WIDE)
        now = self.clock()
        if scope["method"] in ("GET", "HEAD"):
            if self.asks.full(address, now):
                return PlainTextResponse("Too many requests", 429, headers={"Retry-After": "60"})
            self.asks.add(address, now)
            token = forms.challenge(self.key, sid, now)
            return JSONResponse(
                {"token": token, "bits": forms.BITS}, headers={"Cache-Control": "no-store"}
            )
        if scope["method"] != "POST":
            return PlainTextResponse("Method not allowed", 405, headers={"Allow": "GET, POST"})
        headers = dict(scope["headers"])
        kind = headers.get(b"content-type", b"").decode("latin-1").split(";")[0].strip()
        if kind != "application/x-www-form-urlencoded":
            return PlainTextResponse("Unsupported media type", 415)
        body = await _body(receive, forms.MOST_BODY)
        if body is None:
            return PlainTextResponse("Payload too large", 413)
        try:
            sent = parse_qs(body.decode("utf-8"), keep_blank_values=True, max_num_fields=500)
        except (UnicodeDecodeError, ValueError):
            return PlainTextResponse("Bad request", 400)
        one = lambda name: (sent.get(name) or [""])[0]  # noqa: E731
        page, fid = one(forms.PAGE), one(forms.FORM)
        form = found.get((page, fid))
        if form is None:
            return PlainTextResponse("Not found", 404)
        back = f"{prefix}{page}"
        assert self.folder is not None
        if forms.is_full(self.folder, sid):
            return PlainTextResponse(FULL_TEXT, 503, headers={"Retry-After": "3600"})
        try:
            values = self._taken(sent, form, sid, address, now, wide)
        except Refused:
            return RedirectResponse(f"{back}#jig-failed-{form.id}", 303)
        try:
            forms.put(
                self.folder,
                sid,
                {
                    "at_ns": time.time_ns(),
                    "received": datetime.now(UTC).isoformat(),
                    "form": form.name,
                    "component": form.id,
                    "page": page,
                    "fields": values,
                },
            )
        except (Refused, OSError):
            return RedirectResponse(f"{back}#jig-failed-{form.id}", 303)
        self.by_address.add(f"{sid} {address}", now)
        self.by_site.add(sid, wide, now)
        self.by_form.add(f"{sid} {form.id}", now)
        self.by_day.add(sid, now)
        if form.then:
            to = form.then if forms.WEB.fullmatch(form.then) else f"{prefix}{form.then}"
            return RedirectResponse(to, 303)
        return RedirectResponse(f"{back}#jig-sent-{form.id}", 303)

    def _taken(
        self, sent: dict[str, list[str]], form: Form, sid: str, address: str, now: float, wide: str
    ) -> dict:
        """A submission's fields if it's taken: within the limits, its trap empty, its challenge
        proved and not used before, and its fields right for its form."""
        if self.by_address.full(f"{sid} {address}", now) or self.by_site.full(sid, wide, now):
            raise Refused("too many")
        if self.by_form.full(f"{sid} {form.id}", now) or self.by_day.full(sid, now):
            raise Refused("too many")
        if any(v.strip() for v in sent.get(forms.TRAP, [])):
            raise Refused("its trap was filled in")
        token = (sent.get(forms.TOKEN) or [""])[0]
        nonce = (sent.get(forms.NONCE) or [""])[0]
        for t in [t for t, until in self.used.items() if until < now]:
            del self.used[t]
        if token in self.used:
            raise Refused("a challenge used already")
        forms.proved(self.key, token, nonce, sid, now)
        values = forms.checked(form, sent)
        self.used[token] = now + forms.LATEST
        return values


async def _body(receive: Receive, most: int) -> bytes | None:
    """A request's body, or None once it's past `most` bytes."""
    chunks: list[bytes] = []
    size = 0
    while True:
        message = await receive()
        if message["type"] != "http.request":
            return b"".join(chunks)
        chunk = message.get("body", b"")
        size += len(chunk)
        if size > most:
            return None
        chunks.append(chunk)
        if not message.get("more_body", False):
            return b"".join(chunks)
