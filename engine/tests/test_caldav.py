"""Accounts' calendars over CalDAV (docs/communication/calendar.md#syncing): found on the server,
synced both ways with sync tokens and ETags, changes sent, conflicts keeping the server's copy,
and Not Synced while a change can't go. A `MockTransport` is the server; the engine's loop is
held still and each pass run by hand."""

from __future__ import annotations

import asyncio
import re
from typing import Any
from xml.sax.saxutils import escape

import httpx2 as httpx
import pytest
from helpers import state
from test_agents import client
from test_calendar import calendar, event

from jig.accounts import http
from jig.operations.caldav import CalDavOps

GOOD = httpx.BasicAuth("me@example.com", "pw")._auth_header  # noqa: SLF001


def ics(uid: str, title: str, start: str = "20261109T090000") -> str:
    return (
        "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//Other//EN\r\nBEGIN:VEVENT\r\n"
        f"UID:{uid}\r\nDTSTAMP:20261101T000000Z\r\nDTSTART;TZID=America/Toronto:{start}\r\n"
        f"DURATION:PT1H\r\nSUMMARY:{title}\r\nX-OTHER-APP:kept\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n"
    )


class CalDav:
    """A CalDAV server at cal.test: a calendar of events, one only read, and one of tasks; each
    resource's ETag a change counter, and sync tokens `t<counter>`."""

    def __init__(self) -> None:
        self.n = 0
        self.cals: dict[str, dict[str, tuple[str, str]]] = {
            "/cal/work/": {},
            "/cal/team/": {},
            "/cal/tasks/": {},
        }
        self.history: list[tuple[int, str, str]] = []
        self.seen: list[httpx.Request] = []
        self.down = False
        self.tokens = True

    def put(self, href: str, text: str | None) -> str:
        self.n += 1
        coll = href.rsplit("/", 1)[0] + "/"
        if text is None:
            self.cals[coll].pop(href, None)
        else:
            self.cals[coll][href] = (f'"{self.n}"', text)
        self.history.append((self.n, coll, href))
        return f'"{self.n}"'

    def __call__(self, r: httpx.Request) -> httpx.Response:
        self.seen.append(r)
        if r.url.host == "example.com":
            return httpx.Response(301, headers={"location": "https://cal.test/dav/"})
        if self.down or r.url.host != "cal.test":
            raise httpx.ConnectError("down", request=r)
        if r.headers.get("authorization") != GOOD:
            return httpx.Response(401)
        path, body = r.url.path, r.content.decode()
        if r.method == "PROPFIND":
            return self.propfind(path, body)
        if r.method == "REPORT":
            return self.report(path, body)
        coll = path.rsplit("/", 1)[0] + "/"
        had = self.cals.get(coll, {}).get(path)
        match, none = r.headers.get("if-match"), r.headers.get("if-none-match")
        if (match and (had is None or had[0] != match)) or (none == "*" and had):
            return httpx.Response(412)
        if coll == "/cal/team/":
            return httpx.Response(403)
        if r.method == "PUT":
            return httpx.Response(201, headers={"etag": self.put(path, body)})
        if r.method == "DELETE":
            if had is None:
                return httpx.Response(404)
            self.put(path, None)
            return httpx.Response(204)
        return httpx.Response(405)

    def propfind(self, path: str, body: str) -> httpx.Response:
        if "current-user-principal" in body:
            return answer(
                f"<d:response><d:href>{path}</d:href><d:propstat><d:prop><d:current-user-principal>"
                "<d:href>/p/me/</d:href></d:current-user-principal></d:prop></d:propstat>"
                "</d:response>"
            )
        if "calendar-home-set" in body:
            return answer(
                "<d:response><d:href>/p/me/</d:href><d:propstat><d:prop><c:calendar-home-set>"
                "<d:href>/cal/</d:href></c:calendar-home-set></d:prop></d:propstat></d:response>"
            )
        if path == "/cal/":
            return answer(
                about("/cal/work/", "Work", "#33B679FF", True, "VEVENT")
                + about("/cal/team/", "Team", "", False, "VEVENT")
                + about("/cal/tasks/", "Tasks", "", True, "VTODO")
            )
        if path not in self.cals:
            return httpx.Response(404)  # no address books here
        return answer(
            "".join(
                f"<d:response><d:href>{h}</d:href><d:propstat><d:prop><d:getetag>{e}</d:getetag>"
                "</d:prop></d:propstat></d:response>"
                for h, (e, _) in self.cals[path].items()
            )
        )

    def report(self, path: str, body: str) -> httpx.Response:
        if "sync-collection" in body:
            if not self.tokens:
                return httpx.Response(501)
            given = re.search(r"<(?:\w+:)?sync-token>(.*?)</", body)
            token = given.group(1) if given else ""
            if token and not token.startswith("t"):
                return httpx.Response(403)
            since = int(token[1:]) if token else 0
            hrefs = dict.fromkeys(h for n, c, h in self.history if n > since and c == path)
            out = ""
            for h in hrefs:
                had = self.cals[path].get(h)
                out += (
                    f"<d:response><d:href>{h}</d:href><d:propstat><d:prop><d:getetag>{had[0]}"
                    "</d:getetag></d:prop></d:propstat></d:response>"
                    if had
                    else f"<d:response><d:href>{h}</d:href><d:status>HTTP/1.1 404 Not Found"
                    "</d:status></d:response>"
                )
            return answer(out + f"<d:sync-token>t{self.n}</d:sync-token>")
        hrefs = re.findall(r"<(?:\w+:)?href>(.*?)</", body)
        return answer(
            "".join(
                f"<d:response><d:href>{h}</d:href><d:propstat><d:prop><d:getetag>"
                f"{self.cals[path][h][0]}</d:getetag><c:calendar-data>"
                f"{escape(self.cals[path][h][1])}</c:calendar-data></d:prop></d:propstat>"
                "</d:response>"
                for h in hrefs
                if h in self.cals[path]
            )
        )


def about(href: str, name: str, colour: str, writable: bool, comp: str) -> str:
    privilege = "<d:privilege><d:write/></d:privilege>" if writable else ""
    return (
        f"<d:response><d:href>{href}</d:href><d:propstat><d:prop><d:resourcetype><d:collection/>"
        f"<c:calendar/></d:resourcetype><d:displayname>{name}</d:displayname>"
        f"<i:calendar-color>{colour}</i:calendar-color><d:current-user-privilege-set>"
        f"<d:privilege><d:read/></d:privilege>{privilege}</d:current-user-privilege-set>"
        f'<c:supported-calendar-component-set><c:comp name="{comp}"/>'
        "</c:supported-calendar-component-set></d:prop></d:propstat></d:response>"
    )


def answer(inner: str) -> httpx.Response:
    body = (
        '<?xml version="1.0"?><d:multistatus xmlns:d="DAV:" '
        'xmlns:c="urn:ietf:params:xml:ns:caldav" xmlns:i="http://apple.com/ns/ical/">'
        f"{inner}</d:multistatus>"
    )
    return httpx.Response(207, content=body.encode())


@pytest.fixture(autouse=True)
def toronto(monkeypatch):
    monkeypatch.setenv("TZ", "America/Toronto")


@pytest.fixture(name="server")
def caldav_server(monkeypatch):
    found = CalDav()
    monkeypatch.setattr(http, "TRANSPORT", httpx.MockTransport(found))

    async def held(self) -> None:
        await asyncio.Event().wait()

    monkeypatch.setattr(CalDavOps, "sync_account_calendars", held)
    return found


def connected(tmp_path):
    c = client(tmp_path, environ={"WORK_PASSWORD": "pw"})
    return c


def setup(c) -> dict:
    """The account added, and the loop's pass run: its calendars found and synced."""
    made = c.post("/api/accounts", json={"kind": "standard", "email": "me@example.com"})
    assert made.status_code == 200, made.text
    c.patch(
        f"/api/accounts/{made.json()['id']}", json={"name": "Work", "password": "WORK_PASSWORD"}
    )
    passes(c)
    return {x["name"]: x for x in c.get("/api/calendars").json()["calendars"]}


def passes(c) -> None:
    c.portal.call(state(c).ops._sync_due)  # noqa: SLF001


def cal(c, cid: str) -> dict:
    return next(x for x in c.get("/api/calendars").json()["calendars"] if x["id"] == cid)


def sync(c, cid: str) -> dict:
    res = c.post(f"/api/calendars/{cid}/sync")
    assert res.status_code == 200, res.text
    return res.json()


def events(c, cid: str) -> list[dict[str, Any]]:
    got = c.get(
        "/api/calendar-events",
        params={"calendars": cid, "start": "2026-11-01", "end": "2026-11-30"},
    )
    return got.json()["events"]


def test_an_accounts_calendars_are_found_and_synced_from_the_server(tmp_path, server):
    server.put("/cal/work/standup.ics", ics("standup", "Standup"))
    with connected(tmp_path) as c:
        found = setup(c)
        # Calendars of events only, the server's colour kept; one only read can't be changed.
        assert sorted(found) == ["Team", "Work"]
        work, team = found["Work"], found["Team"]
        assert work["kind"] == "account" and work["account_name"] == "Work"
        assert work["colour"] == "#33b679" and work["refresh"] == 5
        assert team["read_only"] is True and work["read_only"] is False
        [e] = events(c, work["id"])
        assert e["title"] == "Standup" and e["id"] == "standup" and not e["not_synced"]

        # Changed and removed on the server: only what changed since the token is asked for.
        server.put("/cal/work/standup.ics", ics("standup", "Daily standup"))
        server.put("/cal/work/review.ics", ics("review", "Review", "20261110T140000"))
        server.seen.clear()
        assert sync(c, work["id"]) == {
            "calendar": work["id"],
            "added": 1,
            "changed": 1,
            "removed": 0,
            "conflicts": 0,
            "sent": 0,
        }
        multiget = [r for r in server.seen if b"calendar-multiget" in r.content]
        assert len(multiget) == 1 and multiget[0].content.count(b"href>") == 4
        [standup] = [x for x in events(c, work["id"]) if x["id"] == "standup"]
        assert standup["title"] == "Daily standup"
        assert standup["history"][0]["text"] == "Changed on the server"
        server.put("/cal/work/review.ics", None)
        assert sync(c, work["id"])["removed"] == 1
        # One that ends past the years kept is left out; the sync goes on.
        huge = ics("huge", "Forever", "80000101T000000").replace("PT1H", "P999999D")
        server.put("/cal/work/huge.ics", huge)
        assert sync(c, work["id"])["added"] == 0
        server.put("/cal/work/huge.ics", None)
        sync(c, work["id"])
        assert [x["title"] for x in events(c, work["id"])] == ["Daily standup"]

        # A token the server forgot, and a server without tokens: every ETag compared.
        state(c).ops.calendars.save(
            state(c).ops.calendars.items[work["id"]].model_copy(update={"sync_token": "old"})
        )
        assert sync(c, work["id"])["changed"] == 0
        server.tokens = False
        server.put("/cal/work/standup.ics", ics("standup", "Standup again"))
        assert sync(c, work["id"])["changed"] == 1


def test_changes_in_jig_are_sent_with_their_etags(tmp_path, server):
    with connected(tmp_path) as c:
        found = setup(c)
        work = found["Work"]
        made = event(c, calendar=work["id"], title="Lunch", start="2026-11-11T12:00")
        assert made["not_synced"] is True
        assert sync(c, work["id"])["sent"] == 1
        put = next(r for r in server.seen if r.method == "PUT")
        assert put.headers["if-none-match"] == "*"
        assert put.url.path == f"/cal/work/{made['id']}.ics"
        assert "SUMMARY:Lunch" in server.cals["/cal/work/"][put.url.path][1]
        [e] = events(c, work["id"])
        assert e["not_synced"] is False

        server.seen.clear()
        read_at = server.cals["/cal/work/"][put.url.path][0]
        c.patch(f"/api/calendar-events/{made['id']}", json={"title": "Long lunch"})
        sync(c, work["id"])
        put = next(r for r in server.seen if r.method == "PUT")
        assert put.headers["if-match"] == read_at
        # What JIG doesn't use of an event from elsewhere goes back as it came.
        server.put("/cal/work/other.ics", ics("other", "Theirs"))
        sync(c, work["id"])
        c.patch("/api/calendar-events/other", json={"location": "Room 2"})
        sync(c, work["id"])
        assert "X-OTHER-APP:kept" in server.cals["/cal/work/"]["/cal/work/other.ics"][1]

        # Deleted, and moved to a local calendar: deleted on the server.
        home = calendar(c, name="Home")
        c.patch("/api/calendar-events/other", json={"calendar": home["id"]})
        c.delete(f"/api/calendar-events/{made['id']}")
        assert cal(c, work["id"])["unsent"] == 2
        assert sync(c, work["id"])["sent"] == 2
        assert server.cals["/cal/work/"] == {}
        # A read-only calendar's events can't change.
        refused = c.post(
            "/api/calendar-events", json={"calendar": found["Team"]["id"], "start": "2026-11-12"}
        )
        assert refused.status_code == 400 and "only be read" in refused.text


def test_a_conflict_keeps_the_servers_copy_and_says_what_wasnt_sent(tmp_path, server):
    server.put("/cal/work/standup.ics", ics("standup", "Standup"))
    with connected(tmp_path) as c:
        work = setup(c)["Work"]
        c.patch("/api/calendar-events/standup", json={"title": "Mine"})
        server.put("/cal/work/standup.ics", ics("standup", "Theirs"))
        assert sync(c, work["id"])["conflicts"] == 1
        [e] = events(c, work["id"])
        assert e["title"] == "Theirs" and not e["not_synced"]
        texts = [h["text"] for h in e["history"]]
        assert texts[:2] == [
            "Changed on the server",
            "Not sent (Changed the title): it changed on the server too, whose copy was kept",
        ]
        warned = [x for x in state(c).log.entries if "server's copy" in x["message"]]
        assert warned and warned[-1]["notify"] is True


def test_a_change_that_cant_go_is_not_synced_until_it_does(tmp_path, server):
    with connected(tmp_path) as c:
        work = setup(c)["Work"]
        server.down = True
        made = event(c, calendar=work["id"], title="Offline", start="2026-11-11T12:00")
        assert c.post(f"/api/calendars/{work['id']}/sync").status_code == 400
        assert c.get(f"/api/calendar-events/{made['id']}").json()["not_synced"] is True
        assert "Can't reach" in cal(c, work["id"])["error"]
        server.down = False
        passes(c)  # the change asked to go at once, so it's due
        assert c.get(f"/api/calendar-events/{made['id']}").json()["not_synced"] is False
        assert "error" not in cal(c, work["id"])


def test_a_calendar_left_out_stays_out_and_goes_with_its_account(tmp_path, server):
    with connected(tmp_path) as c:
        team = setup(c)["Team"]
        c.delete(f"/api/calendars/{team['id']}")
        account = c.get("/api/accounts").json()["accounts"][0]
        assert account["left_out"] == [{"url": "https://cal.test/cal/team/", "name": "Team"}]
        state(c).ops.syncing.found.clear()
        passes(c)
        assert [x["name"] for x in c.get("/api/calendars").json()["calendars"]] == ["Work"]
        back = c.post(
            "/api/calendars",
            json={"kind": "account", "account": account["id"], "url": team["url"], "name": "Team"},
        )
        assert back.status_code == 200, back.text
        assert c.get("/api/accounts").json()["accounts"][0]["left_out"] == []
        c.delete(f"/api/accounts/{account['id']}")
        passes(c)
        assert c.get("/api/calendars").json()["calendars"] == []


def test_a_calendar_is_removed_only_once_its_changes_are_sent_or_discarded(tmp_path, server):
    with connected(tmp_path) as c:
        work = setup(c)["Work"]
        server.down = True
        event(c, calendar=work["id"], title="Lost", start="2026-11-11T12:00")
        refused = c.delete(f"/api/calendars/{work['id']}")
        assert refused.status_code == 409
        detail = refused.json()["detail"]
        assert detail["code"] == "unsent" and detail["unsent"] == 1
        assert "would be lost" in detail["message"] and refused.json()["message"]["id"]
        assert c.delete(f"/api/calendars/{work['id']}", params={"discard": True}).is_success
        server.down = False
        back = {"kind": "account", "account": work["account"], "url": work["url"], "name": "W"}
        again = c.post("/api/calendars", json=back).json()
        made = event(c, calendar=again["id"], title="Kept", start="2026-11-12T12:00")
        assert c.get(f"/api/calendar-events/{made['id']}").json()["not_synced"] is True
        # Sent first, then removed: the server has it.
        assert c.delete(f"/api/calendars/{again['id']}").status_code == 200
        sent = [t for _, t in server.cals["/cal/work/"].values()]
        assert any("SUMMARY:Kept" in t for t in sent) and not any("Lost" in t for t in sent)
