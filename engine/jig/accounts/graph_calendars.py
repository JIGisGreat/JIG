"""Outlook's calendars through Microsoft Graph (docs/communication/accounts.md#microsoft-graph):
found with their colours and whether they can be changed (`calendars`), and synced through
`GraphCalendars`, the adapter the calendars' loop asks as it asks CalDAV (`syncing.py`).

An event is named by its Graph id and versioned by its changeKey. Graph's delta for events is
calendarView's, which needs a window of time and gives each occurrence rather than the series,
so what changed is found as CalDAV's ETags are without a sync token: every event's changeKey
listed and compared. A changed occurrence changes its series' changeKey (Exchange keeps it in
the series), so the series is fetched again with its `exceptionOccurrences` and
`cancelledOccurrences`. A change is sent as a PATCH of the fields that differ from the server's
copy, read first: one whose changeKey moved since JIG read it is a `Conflict`, and the PATCH
carries the server's etag in `If-Match` besides. Occurrences changed or cancelled in JIG are
found among the series' instances by their day and changed or deleted there."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, timedelta, tzinfo
from typing import Any
from urllib.parse import quote

import httpx2 as httpx

from . import graph, graph_events
from .caldav import Changes, Conflict
from .dav import Auth, Collection
from .graph_recurrence import Unheld

# Events listed to a page while their changeKeys are compared.
PAGE = 500
# The calendars an account has, as JIG reads them.
CALENDARS = graph.CALENDARS
SERIES = "id,cancelledOccurrences"
WHERE = "Outlook"
READ_ONLY = "Outlook allows this calendar only to be read"


def calendar_url(id: str) -> str:
    return f"{graph.BASE}/me/calendars/{quote(id, safe='')}"


def _calendar(url: str) -> str:
    """A calendar's path on Graph, from its address in JIG."""
    if not url.startswith(f"{graph.BASE}/me/calendars/"):
        raise graph.GraphError("{url} isn't an Outlook calendar's address", url=url)
    return url.removeprefix(graph.BASE)


def _event(id: str) -> str:
    return f"/me/events/{quote(id, safe='')}"


def _expanded(id: str) -> str:
    select = graph_events.SELECT
    return f"{_event(id)}?$select={SERIES}&$expand=exceptionOccurrences($select={select})"


def _colour(given: Any) -> str:
    """Graph's colour as `#rrggbb`, or empty for anything else."""
    given = str(given or "").strip().lower()
    return given if re.fullmatch(r"#[0-9a-f]{6}", given) else ""


async def calendars(auth: Auth) -> list[Collection]:
    """The account's calendars, each with its colour and whether `canEdit` lets it change."""
    async with graph.client(auth) as c:
        found = await graph.pages(c, CALENDARS)
    return [
        Collection(
            url=calendar_url(str(x["id"])),
            name=str(x.get("name") or ""),
            colour=_colour(x.get("hexColor")),
            writable=bool(x.get("canEdit", True)),
            components=("VEVENT",),
        )
        for x in found
        if x.get("id")
    ]


@dataclass
class Read:
    """An event as it is on the server: Graph's event, its changed occurrences and the ids of
    those cancelled."""

    event: dict[str, Any]
    changed: list[dict[str, Any]]
    cancelled: list[str]

    def ical(self) -> str:
        return graph_events.to_ical(self.event, self.changed, self.cancelled)


def _read(event: dict[str, Any], series: Any) -> Read:
    series = series if isinstance(series, dict) else {}
    changed = [x for x in series.get("exceptionOccurrences") or [] if isinstance(x, dict)]
    return Read(event, changed, [str(x) for x in series.get("cancelledOccurrences") or []])


@dataclass(frozen=True)
class GraphCalendars:
    """An Outlook account's calendars of events, answering the sync loop as CalDAV does."""

    auth: Auth

    def new_href(self, url: str, uid: str) -> str:
        return ""  # Graph names an event once it's made

    async def changes(self, url: str, token: str | None) -> Changes:
        path = f"{_calendar(url)}/events?$select=id,changeKey&$top={PAGE}"
        async with graph.client(self.auth) as c:
            found = await graph.pages(c, path)
        return Changes(etags={str(x["id"]): str(x.get("changeKey") or "") for x in found})

    async def fetch(self, url: str, hrefs: list[str]) -> dict[str, tuple[str | None, str]]:
        select = graph_events.SELECT
        async with graph.client(self.auth) as c:
            got = await graph.batch(c, {h: f"{_event(h)}?$select={select}" for h in hrefs})
            events = {h: b for h, (s, b) in got.items() if s == 200 and isinstance(b, dict)}
            series = [h for h, b in events.items() if b.get("type") == "seriesMaster"]
            more = await graph.batch(c, {h: _expanded(h) for h in series}) if series else {}
        out: dict[str, tuple[str | None, str]] = {}
        for h, ev in events.items():
            if h in series and more.get(h, (0, None))[0] != 200:
                continue  # a series read without its occurrences waits for the next sync
            try:
                text = _read(ev, more[h][1] if h in series else None).ical()
            except (ValueError, KeyError, TypeError):
                continue  # one JIG can't read stays out, as a CalDAV server's would be
            out[h] = (str(ev.get("changeKey") or ""), text)
        return out

    async def _now(self, c: httpx.AsyncClient, href: str) -> Read | None:
        res = await graph.request(c, "GET", f"{_event(href)}?$select={graph_events.SELECT}")
        if res.status_code == 404:
            return None
        if not res.is_success:
            raise graph.failed(res)
        ev = graph.body_of(res)
        series = await graph.get(c, _expanded(href)) if ev.get("type") == "seriesMaster" else None
        return _read(ev, series)

    async def put(self, url: str, href: str, text: str, etag: str | None) -> tuple[str, str | None]:
        try:
            out = graph_events.to_graph(text)
        except Unheld as e:
            raise graph.GraphError(
                "Outlook can't hold this event's repeat: {error}", error=e
            ) from e
        except ValueError as e:
            raise graph.GraphError("This event can't be sent to Outlook: {error}", error=e) from e
        async with graph.client(self.auth) as c:
            if not href:
                return await self._make(c, url, out)
            now = await self._now(c, href)
            if now is None or (etag and str(now.event.get("changeKey") or "") != etag):
                raise Conflict("The event {href} changed in Outlook", href=href)
            was = graph_events.to_graph(now.ical())
            diff = {k: v for k, v in out.fields.items() if was.fields.get(k) != v}
            if diff:
                match = str(now.event.get("@odata.etag") or "")
                await _write(c, "PATCH", _event(href), diff, match)
            tz = graph_events.zone_of(now.event.get("originalStartTimeZone"))
            return href, await self._finish(c, href, out, was, tz)

    async def _make(
        self, c: httpx.AsyncClient, url: str, out: graph_events.Outgoing
    ) -> tuple[str, str | None]:
        """A new event posted, then its occurrences changed or cancelled in JIG."""
        made = await _write(c, "POST", f"{_calendar(url)}/events", out.fields, "")
        href = str(made.get("id") or "")
        if not href:
            raise graph.GraphError("Microsoft Graph made the event without an id")
        tz = graph_events.zone_of(out.fields["start"]["timeZone"])
        with graph.finishing(href, str(made.get("changeKey") or "") or None):
            return href, await self._finish(c, href, out, graph_events.Outgoing({}), tz)

    async def _finish(
        self,
        c: httpx.AsyncClient,
        href: str,
        out: graph_events.Outgoing,
        was: graph_events.Outgoing,
        tz: tzinfo,
    ) -> str | None:
        """The occurrences sent; the event's changeKey after."""
        await self._occurrences(c, href, out, was, tz)
        after = await graph.get(c, f"{_event(href)}?$select=changeKey")
        return str(after.get("changeKey") or "") or None

    async def _occurrences(
        self,
        c: httpx.AsyncClient,
        href: str,
        out: graph_events.Outgoing,
        was: graph_events.Outgoing,
        tz: tzinfo,
    ) -> None:
        """Occurrences cancelled or changed in JIG, found by their day and deleted or changed."""
        for day in sorted(out.cancelled - was.cancelled):
            if (x := await self._instance(c, href, day, tz)) is not None:
                res = await graph.request(c, "DELETE", _event(str(x["id"])))
                if not res.is_success and res.status_code != 404:
                    raise graph.failed(res, "cancelling an occurrence")
        for day, fields in sorted(out.changed.items()):
            before = was.changed.get(day) or {}
            diff = {k: v for k, v in fields.items() if before.get(k) != v}
            if diff and (x := await self._instance(c, href, day, tz)) is not None:
                await _write(c, "PATCH", _event(str(x["id"])), diff, "")

    async def _instance(
        self, c: httpx.AsyncClient, href: str, day: str, tz: tzinfo
    ) -> dict[str, Any] | None:
        d = date.fromisoformat(day)
        lo, hi = (d - timedelta(days=1)).isoformat(), (d + timedelta(days=2)).isoformat()
        path = (
            f"{_event(href)}/instances?startDateTime={lo}T00:00:00Z"
            f"&endDateTime={hi}T00:00:00Z&$select=id,originalStart"
        )
        for x in await graph.pages(c, path):
            was = graph_events.utc(x.get("originalStart"))
            if was is not None and graph_events.day_of(was, tz) == day:
                return x
        return None

    async def delete(self, url: str, href: str, etag: str | None) -> None:
        async with graph.client(self.auth) as c:
            await graph.delete(c, _event(href), _change_key, etag, WHERE, "changeKey")


async def _write(
    c: httpx.AsyncClient, method: str, path: str, body: dict[str, Any], match: str
) -> dict[str, Any]:
    return await graph.write(c, method, path, body, match, WHERE, READ_ONLY)


def _change_key(x: dict[str, Any]) -> str:
    return str(x.get("changeKey") or "")
