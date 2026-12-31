"""The limits on what an account's calendar takes in over CalDAV
(docs/communication/calendar/syncing.md#limits): every answer read only so far, a multiget past it
asked again in halves, an event too big left out and remembered by its ETag, and a change over one
that's grown too big on the server kept in JIG."""

from __future__ import annotations

import httpx2 as httpx
import pytest
from helpers import state
from test_caldav import caldav_server as caldav_server  # noqa: F401  (the `server` fixture)
from test_caldav import connected, events, ics, setup, sync

from jig.accounts import caldav
from jig.calendar import limits


@pytest.fixture(autouse=True)
def toronto(monkeypatch):
    monkeypatch.setenv("TZ", "America/Toronto")


def big(uid: str, title: str, n: int) -> str:
    return ics(uid, title).replace("X-OTHER-APP", f"DESCRIPTION:{'x' * n}\r\nX-OTHER-APP")


def multigets(server) -> list[httpx.Request]:
    return [r for r in server.seen if r.method == "REPORT" and b"calendar-multiget" in r.content]


def said(c, text: str) -> list[str]:
    return [x["message"] for x in state(c).log.entries if text in x["message"]]


def test_events_too_big_are_left_out_and_the_rest_synced(tmp_path, server, monkeypatch):
    """An answer is read only so far, a batch past it asked again in halves; an event past it
    alone, or past an event's own limit, is left out and said in Info, the sync going on."""
    monkeypatch.setattr(limits, "MOST_EVENT", 2000)
    monkeypatch.setattr(caldav, "MOST_ANSWER", 6000)
    server.put("/cal/work/ana.ics", ics("ana", "Ana"))
    server.put("/cal/work/mid.ics", big("mid", "Mid", 3000))
    server.put("/cal/work/huge.ics", big("huge", "Huge", 7000))
    with connected(tmp_path) as c:
        work = setup(c)["Work"]
        assert [e["title"] for e in events(c, work["id"])] == ["Ana"]
        assert [r.content.count(b"href>") // 2 for r in multigets(server)] == [3, 1, 2, 1, 1]
        told = said(c, "an event can be")
        assert sorted(x.split("”")[0] for x in told) == ["“huge.ics", "“mid.ics"]
        assert all(x.endswith("so it wasn't taken in") for x in told)
        assert "too_big" not in work
        # Made small enough on the server, it comes in with the next sync.
        server.put("/cal/work/mid.ics", ics("mid", "Mid"))
        assert sync(c, work["id"])["added"] == 1


def test_an_event_too_big_is_fetched_again_only_once_changed(tmp_path, server, monkeypatch):
    """Without sync tokens every event is compared each sync: one left out for its size is
    remembered with its ETag, and not fetched or said again until it changes."""
    monkeypatch.setattr(limits, "MOST_EVENT", 2000)
    server.tokens = False
    server.put("/cal/work/huge.ics", big("huge", "Huge", 3000))
    with connected(tmp_path) as c:
        work = setup(c)["Work"]
        fetches = len(multigets(server))
        assert len(said(c, "an event can be")) == 1
        sync(c, work["id"])
        sync(c, work["id"])
        assert len(multigets(server)) == fetches and len(said(c, "an event can be")) == 1
        # Changed and still too big: tried again, and said again.
        server.put("/cal/work/huge.ics", big("huge", "Huge", 3100))
        sync(c, work["id"])
        assert len(multigets(server)) == fetches + 1 and len(said(c, "an event can be")) == 2
        # Made small enough, it comes in, and is forgotten.
        server.put("/cal/work/huge.ics", ics("huge", "Huge"))
        assert sync(c, work["id"])["added"] == 1
        assert state(c).ops.calendars.items[work["id"]].too_big == {}


@pytest.mark.parametrize("tokens", [True, False])
def test_a_list_of_events_too_long_to_read_fails_the_sync(tmp_path, server, monkeypatch, tokens):
    """What's in a calendar (sync-collection, or every ETag) is read only so far too: part of a
    list can't be synced, so the sync fails and says so."""
    server.tokens = tokens
    with connected(tmp_path) as c:
        work = setup(c)["Work"]
        for i in range(40):
            server.put(f"/cal/work/{i}.ics", ics(f"e{i}", f"E{i}"))
        ops = state(c).ops
        ops.calendars.save(ops.calendars.items[work["id"]].model_copy(update={"sync_token": None}))
        with monkeypatch.context() as m:
            m.setattr(caldav, "MOST_ANSWER", 2000)
            refused = c.post(f"/api/calendars/{work['id']}/sync")
        assert refused.status_code >= 400
        assert "list of events and tasks is over" in refused.json()["detail"]
        assert events(c, work["id"]) == []
        assert sync(c, work["id"])["added"] == 40


def test_a_change_to_an_event_too_big_on_the_server_waits_and_says_so(
    tmp_path, server, monkeypatch
):
    monkeypatch.setattr(limits, "MOST_EVENT", 2000)
    server.put("/cal/work/ana.ics", ics("ana", "Ana"))
    with connected(tmp_path) as c:
        work = setup(c)["Work"]
        server.put("/cal/work/ana.ics", big("ana", "Ana", 3000))
        # Changed before any sync has seen it grow, and after one has.
        for title in ("Lunch", "Brunch"):
            assert c.patch("/api/calendar-events/ana", json={"title": title}).status_code == 200
            sync(c, work["id"])
            sync(c, work["id"])
        assert len(said(c, "kept in JIG, not synced")) == 2
        assert not said(c, "copy was kept")
        got = c.get("/api/calendar-events/ana").json()
        assert got["title"] == "Brunch" and got["not_synced"]

        assert c.delete("/api/calendar-events/ana").status_code == 200
        sync(c, work["id"])
        assert said(c, "wasn't deleted there, only in JIG")
        assert not said(c, "copy was kept")
