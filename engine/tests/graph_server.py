"""A small Microsoft Graph for the accounts' tests (docs/communication/accounts.md#microsoft-graph),
answering through `http.TRANSPORT` at `https://graph.microsoft.com/v1.0`, with Microsoft's token
endpoint beside it. A refresh gives an access token for the resource its scopes name,
`graph-token` for Graph and `outlook-token` for IMAP and SMTP (`default-token` with none, and
for a code), and a new refresh token each time, as Microsoft's do. Graph has `/me`, calendars,
contact folders and To Do lists, gives `page` items at a time with `@odata.nextLink`, and
answers the next `throttle` requests 429 with `Retry-After` (`throttle_batched` those in a
`$batch`). Every request is kept in `seen`, every token request's form in `forms`.

Each calendar's events are in `events`, by calendar and id, kept as Graph keeps them: times in
UTC with the zone they were made in, a changeKey that moves with every change, and a series'
changed occurrences and cancelled ones on it, as Exchange keeps them, so changing one moves the
series' changeKey. A PATCH or DELETE with an `If-Match` that isn't the event's etag is 412, and
`$batch` answers its requests one by one. Contacts are `graph_contacts_server.py`'s, To Do's
tasks `graph_todo_server.py`'s."""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from typing import Any
from urllib.parse import parse_qs, unquote
from zoneinfo import ZoneInfo

import httpx2 as httpx
import recurring_ical_events
from graph_contacts_server import ContactsServer
from graph_todo_server import TodoServer

from jig.accounts import graph_events
from jig.calendar import ical
from jig.calendar.windows_zones import to_iana

BASE = "https://graph.microsoft.com/v1.0"


def _error(status: int, code: str, message: str) -> httpx.Response:
    return httpx.Response(status, json={"error": {"code": code, "message": message}})


def in_utc(when: dict[str, str], all_day: bool) -> dict[str, str]:
    """A dateTimeTimeZone as Graph gives it back: in UTC, an all-day one's day as it is."""
    at = datetime.fromisoformat(when["dateTime"][:19])
    if not all_day:
        at = at.replace(tzinfo=ZoneInfo(to_iana(when["timeZone"]) or "UTC")).astimezone(UTC)
    return {"dateTime": at.strftime("%Y-%m-%dT%H:%M:%S.0000000"), "timeZone": "UTC"}


def _stamped(when: Any) -> dict[str, str]:
    """A time as Graph gives an occurrence's: in UTC, or an all-day one's day."""
    if isinstance(when, datetime):
        return {
            "dateTime": when.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.0000000"),
            "timeZone": "UTC",
        }
    return {"dateTime": f"{when}T00:00:00.0000000", "timeZone": "UTC"}


class GraphServer(ContactsServer, TodoServer):
    def __init__(self, page: int = 2):
        self.page = page
        self.throttle = 0
        # Requests inside a `$batch` answered 429, the next so many.
        self.throttle_batched = 0
        self.retry_after = "3"
        self.seen: list[httpx.Request] = []
        self.forms: list[dict[str, list[str]]] = []
        self.refreshes = 0
        self.changes = 0
        self.collections: dict[str, list[dict[str, Any]]] = {
            "/me/calendars": [
                {"id": f"cal{i}", "name": n, "hexColor": c, "canEdit": i != 2}
                for i, (n, c) in enumerate(
                    (("Calendar", "#E0F3FF"), ("Work", ""), ("Family", "#FFE0E0"))
                )
            ],
            "/me/contactFolders": [{"id": "f1", "displayName": "Friends"}],
            "/me/todo/lists": [{"id": "l1", "displayName": "Tasks"}],
        }
        self.events: dict[str, dict[str, dict[str, Any]]] = {f"cal{i}": {} for i in range(3)}
        # Where `/me/calendars`' next page points, when a test wants it elsewhere.
        self.next_link: str | None = None
        # Requests answered 500, while a test has them refused.
        self.refuse: Callable[[httpx.Request], bool] = lambda r: False
        self._contacts_init()
        self._todo_init()

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handle)

    # ── Events as Graph keeps them ───────────────────────────────────────────

    def _moved(self, ev: dict[str, Any]) -> None:
        self.changes += 1
        ev["changeKey"] = f"ck{self.changes}"
        ev["@odata.etag"] = f'W/"ck{self.changes}"'
        ev["lastModifiedDateTime"] = "2026-11-08T12:00:00Z"

    def add(self, calendar: str, fields: dict[str, Any], id: str | None = None) -> dict:
        """An event made in Outlook, its times as they'd be sent."""
        id = id or f"ev{self.changes + 1}"
        ev: dict[str, Any] = {
            "id": id,
            "iCalUId": f"uid-{id}",
            "type": "seriesMaster" if fields.get("recurrence") else "singleInstance",
            "createdDateTime": "2026-11-01T12:00:00Z",
            "exceptionOccurrences": [],
            "cancelledOccurrences": [],
        }
        self._set(ev, fields)
        self.events[calendar][id] = ev
        return ev

    def _set(self, ev: dict[str, Any], fields: dict[str, Any]) -> None:
        fields = dict(fields)
        all_day = bool(fields.get("isAllDay", ev.get("isAllDay")))
        for name in ("start", "end"):
            if name in fields:
                zone = fields[name]["timeZone"]
                ev[f"original{name.title()}TimeZone"] = zone
                fields[name] = in_utc(fields[name], all_day)
        if "recurrence" in fields and ev.get("type") in ("seriesMaster", "singleInstance"):
            ev["type"] = "seriesMaster" if fields["recurrence"] else "singleInstance"
            ev["exceptionOccurrences"], ev["cancelledOccurrences"] = [], []
        ev.update(fields)
        self._moved(ev)

    def find(self, id: str) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        """An event by id, or an occurrence's (`<series>.<day>`) with its series."""
        for events in self.events.values():
            if id in events:
                return events[id], None
            series, _, day = id.rpartition(".")
            if series in events:
                return {"id": id, "day": day}, events[series]
        return None, None

    def instances(self, series: dict[str, Any], lo: str, hi: str) -> list[dict[str, Any]]:
        cal = ical.parse(graph_events.to_ical(series, [], []))
        start = datetime.fromisoformat(lo.rstrip("Z")).replace(tzinfo=UTC)
        end = datetime.fromisoformat(hi.rstrip("Z")).replace(tzinfo=UTC)
        out = []
        for occ in recurring_ical_events.of(cal).between(start, end):
            at = occ.decoded("dtstart")
            was = at if isinstance(at, datetime) else datetime.combine(at, datetime.min.time(), UTC)
            day = (at.date() if isinstance(at, datetime) else at).isoformat()
            stamp = was.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
            times = {k: _stamped(occ.decoded(f"dt{k}")) for k in ("start", "end")}
            out.append({"id": f"{series['id']}.{day}", "originalStart": stamp, **times})
        return out

    def _occurrence(self, method: str, x: dict, series: dict, body: Any) -> httpx.Response:
        day = x["day"]
        if method == "DELETE":
            series["cancelledOccurrences"].append(f"OID.{series['id']}.{day}")
        else:
            got = self.instances(
                series,
                f"{day}T00:00:00Z",
                f"{date.fromisoformat(day) + timedelta(days=1)}T00:00:00Z",
            )
            was = got[0]["originalStart"] if got else f"{day}T00:00:00Z"
            changed = next((e for e in series["exceptionOccurrences"] if e["id"] == x["id"]), None)
            if changed is None:
                changed = {
                    k: v
                    for k, v in series.items()
                    if k not in ("recurrence", "exceptionOccurrences", "cancelledOccurrences")
                }
                changed |= {"id": x["id"], "type": "exception", "originalStart": was}
                changed |= {k: got[0][k] for k in ("start", "end") if got}
                series["exceptionOccurrences"].append(changed)
            self._set(changed, body or {})
        self._moved(series)
        return httpx.Response(204)

    def _shown(self, ev: dict[str, Any], query: dict[str, str]) -> dict[str, Any]:
        """An event as a GET gives it: a series' occurrences only when they're asked for."""
        out = {
            k: v for k, v in ev.items() if k not in ("exceptionOccurrences", "cancelledOccurrences")
        }
        if "exceptionOccurrences" in query.get("$expand", ""):
            out["exceptionOccurrences"] = ev.get("exceptionOccurrences", [])
        if "cancelledOccurrences" in query.get("$select", ""):
            out["cancelledOccurrences"] = ev.get("cancelledOccurrences", [])
        return out

    def _event(self, r: httpx.Request, path: str, query: dict[str, str]) -> httpx.Response | None:
        parts = path.split("/")
        body = json.loads(r.content) if r.content else None
        if parts[:3] == ["", "me", "calendars"] and len(parts) == 5 and parts[4] == "events":
            events = self.events.get(unquote(parts[3]))
            if events is None:
                return _error(404, "ErrorItemNotFound", "The calendar wasn't found.")
            if r.method == "POST":
                return httpx.Response(201, json=self.add(unquote(parts[3]), body or {}))
            return self._page(path, [self._shown(e, query) for e in events.values()], query)
        if parts[:3] != ["", "me", "events"] or len(parts) < 4:
            return None
        ev, series = self.find(unquote(parts[3]))
        if ev is None:
            return _error(404, "ErrorItemNotFound", "The specified object was not found.")
        if len(parts) == 5 and parts[4] == "instances":
            return self._page(
                path, self.instances(ev, query["startDateTime"], query["endDateTime"]), query
            )
        if series is not None:
            return self._occurrence(r.method, ev, series, body)
        if r.method in ("PATCH", "DELETE"):
            match = r.headers.get("if-match")
            if match and match != ev["@odata.etag"]:
                return _error(412, "ErrorIrresolvableConflict", "The change key doesn't match.")
        if r.method == "DELETE":
            for events in self.events.values():
                events.pop(ev["id"], None)
            return httpx.Response(204)
        if r.method == "PATCH":
            self._set(ev, body or {})
        return httpx.Response(200, json=self._shown(ev, query))

    # ── Requests ─────────────────────────────────────────────────────────────

    def handle(self, r: httpx.Request) -> httpx.Response:
        self.seen.append(r)
        if r.url.host == "login.microsoftonline.com":
            return self.tokens(r)
        if r.url.host != "graph.microsoft.com":
            raise httpx.ConnectError("no such host", request=r)
        if r.headers.get("authorization") != "Bearer graph-token":
            return _error(401, "InvalidAuthenticationToken", "Access token is empty.")
        if self.throttle:
            self.throttle -= 1
            said = {"error": {"code": "TooManyRequests", "message": "Retry again later."}}
            return httpx.Response(429, json=said, headers=self._wait())
        if self.refuse(r):
            return _error(500, "ErrorInternalServerError", "Something went wrong.")
        path = r.url.path.removeprefix("/v1.0")
        query = dict(r.url.params)
        if path == "/$batch":
            return self.batch(r)
        if path == "/me":
            return httpx.Response(200, json={"id": "u1", "mail": "me@outlook.com"})
        if path == "/me/todo/lists" and "$select" in query:
            return _error(400, "invalidRequest", "Invalid request")  # as a personal account's
        if (answer := self._contact(r, path, query)) is not None:
            return answer
        if (answer := self._task(r, path, query)) is not None:
            return answer
        if (answer := self._event(r, path, query)) is not None:
            return answer
        items = self.collections.get(path)
        if items is None:
            return _error(404, "ResourceNotFound", "Resource not found.")
        return self._page(path, items, query, self.next_link)

    def _page(
        self, path: str, items: list, query: dict[str, str], link: str | None = None
    ) -> httpx.Response:
        skip = int(query.get("$skip", "0"))
        body: dict[str, Any] = {"value": items[skip : skip + self.page]}
        if skip + self.page < len(items):
            rest = {k: v for k, v in query.items() if k != "$skip"}
            more = "".join(f"&{k}={v}" for k, v in rest.items())
            body["@odata.nextLink"] = link or f"{BASE}{path}?$skip={skip + self.page}{more}"
        return httpx.Response(200, json=body)

    def batch(self, r: httpx.Request) -> httpx.Response:
        out = []
        requests = json.loads(r.content)["requests"]
        for one in requests:
            if [x["id"].lower() for x in requests].count(one["id"].lower()) > 1:
                said = f"Request Id {one['id']} has to be unique in a batch."
                return _error(400, "BadRequest", said)
        for asked in requests:
            inner = httpx.Request(asked["method"], f"{BASE}{asked['url']}", headers=r.headers)
            if self.throttle_batched:
                self.throttle_batched -= 1
                out.append({"id": asked["id"], "status": 429, "headers": {"Retry-After": "7"}})
                continue
            res = self.handle(inner)
            body = res.json() if res.content else None
            out.append(
                {
                    "id": asked["id"],
                    "status": res.status_code,
                    "headers": dict(res.headers),
                    "body": body,
                }
            )
        return httpx.Response(200, json={"responses": out})

    def _wait(self) -> dict[str, str]:
        return {"retry-after": self.retry_after} if self.retry_after else {}

    def tokens(self, r: httpx.Request) -> httpx.Response:
        form = parse_qs(r.content.decode())
        self.forms.append(form)
        scope = form.get("scope", [""])[0]
        if form["grant_type"] != ["refresh_token"]:
            access = "default-token"  # a code's, for whichever resource Microsoft chooses
        elif "graph.microsoft.com" in scope:
            access = "graph-token"
        elif "outlook.office.com" in scope:
            access = "outlook-token"
        else:
            access = "default-token"
        self.refreshes += 1
        return httpx.Response(
            200,
            json={
                "access_token": access,
                "expires_in": 3600,
                "refresh_token": f"refresh-{self.refreshes}",
            },
        )
