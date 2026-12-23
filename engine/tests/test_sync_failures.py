"""What an account's sync survives (docs/communication/calendar.md#syncing): an event its server
gives that can't be read, an address that can't be sent to, a step that fails unexpectedly, and
changes made in JIG while a sync is under way. The server is test_caldav's."""

from __future__ import annotations

import httpx2 as httpx
from helpers import state
from test_caldav import cal, caldav_server, connected, events, ics, passes, setup, sync, toronto
from test_calendar import calendar, event

from jig.accounts import http
from jig.operations.caldav import CalDavOps

__all__ = ["caldav_server", "toronto"]


def meddle(monkeypatch, server, method: str, then, marked: bytes = b"") -> None:
    """`then()` awaited once, before the server answers the first `method` request (with
    `marked` in its body): a change made in JIG while a sync waits on its server."""
    left = [then]

    async def handler(r: httpx.Request) -> httpx.Response:
        if left and r.method == method and marked in r.content:
            await left.pop()()
        return server(r)

    monkeypatch.setattr(http, "TRANSPORT", httpx.MockTransport(handler))


BROKEN = ics("broken", "Broken").replace("DURATION:PT1H", "DURATION:PT1H\r\nRRULE:FREQ=FOO")


def test_an_event_that_cant_be_read_is_skipped_and_the_rest_sync(tmp_path, server):
    server.put("/cal/work/broken.ics", BROKEN)
    server.put("/cal/work/standup.ics", ics("standup", "Standup"))
    with connected(tmp_path) as c:
        work = setup(c)["Work"]
        assert [e["title"] for e in events(c, work["id"])] == ["Standup"]
        said = [x["message"] for x in state(c).log.entries]
        assert any("“broken”" in m or "'broken'" in m for m in said)
        # Synced by hand too, and imported: a 400, not the engine's error.
        assert sync(c, work["id"])["added"] == 0
        home = calendar(c, name="Home")
        got = c.post(f"/api/calendars/{home['id']}/import", json={"text": BROKEN})
        assert got.status_code == 400 and "can't be read" in got.text


def test_an_address_that_cant_be_sent_to_is_refused(tmp_path, server):
    with connected(tmp_path) as c:
        made = c.post("/api/accounts", json={"kind": "standard", "email": "me@example.com"})
        aid = made.json()["id"]
        for url in ("https://cal.test:99999/", "https:///dav/", "https://cal test/"):
            got = c.patch(f"/api/accounts/{aid}", json={"caldav": url})
            assert got.status_code == 400, url


def test_a_step_that_fails_unexpectedly_is_logged_and_the_loop_goes_on(
    tmp_path, server, monkeypatch
):
    server.put("/cal/work/standup.ics", ics("standup", "Standup"))
    with connected(tmp_path) as c:
        found = setup(c)
        real = CalDavOps._sync_account_calendar  # noqa: SLF001

        async def flaky(self, calendar, cause):
            if calendar == found["Team"]["id"]:
                raise RuntimeError("surprise")
            return await real(self, calendar, cause)

        monkeypatch.setattr(CalDavOps, "_sync_account_calendar", flaky)
        server.put("/cal/work/review.ics", ics("review", "Review", "20261110T140000"))
        ops = state(c).ops
        ops.syncing.soon.update({found["Team"]["id"], found["Work"]["id"]})
        passes(c)
        said = [x for x in state(c).log.entries if "surprise" in x["message"]]
        assert said and said[-1]["level"] == "error"
        assert sorted(e["title"] for e in events(c, found["Work"]["id"])) == ["Review", "Standup"]


def test_a_deletion_or_rename_made_while_deletions_go_is_kept(tmp_path, server, monkeypatch):
    server.put("/cal/work/a.ics", ics("a", "A"))
    server.put("/cal/work/b.ics", ics("b", "B"))
    with connected(tmp_path) as c:
        work = setup(c)["Work"]
        ops = state(c).ops
        c.delete("/api/calendar-events/a")

        async def more() -> None:
            await ops.delete_event("b")
            await ops.update_calendar(work["id"], {"name": "Renamed"})

        meddle(monkeypatch, server, "DELETE", more)
        assert sync(c, work["id"])["sent"] == 1
        assert cal(c, work["id"])["name"] == "Renamed"
        assert sync(c, work["id"])["sent"] == 1
        assert server.cals["/cal/work/"] == {}


def test_an_edit_made_while_the_servers_changes_come_is_kept(tmp_path, server, monkeypatch):
    server.put("/cal/work/standup.ics", ics("standup", "Standup"))
    with connected(tmp_path) as c:
        work = setup(c)["Work"]
        ops = state(c).ops
        server.put("/cal/work/standup.ics", ics("standup", "Theirs"))

        async def edit() -> None:
            await ops.update_event("standup", {"title": "Mine"})

        meddle(monkeypatch, server, "REPORT", edit, b"calendar-multiget")
        assert sync(c, work["id"])["changed"] == 0
        [e] = events(c, work["id"])
        assert e["title"] == "Mine" and e["not_synced"]
        # Both changed: the next sync keeps the server's copy, and says what wasn't sent.
        assert sync(c, work["id"])["conflicts"] == 1
        [e] = events(c, work["id"])
        assert e["title"] == "Theirs" and not e["not_synced"]
        assert any(h["text"].startswith("Not sent") for h in e["history"])


def test_an_event_deleted_while_it_first_goes_is_deleted_there_too(tmp_path, server, monkeypatch):
    with connected(tmp_path) as c:
        work = setup(c)["Work"]
        ops = state(c).ops
        made = event(c, calendar=work["id"], title="Lunch", start="2026-11-11T12:00")

        async def gone() -> None:
            await ops.delete_event(made["id"])

        meddle(monkeypatch, server, "PUT", gone)
        assert sync(c, work["id"])["sent"] == 1
        assert len(server.cals["/cal/work/"]) == 1
        assert sync(c, work["id"])["sent"] == 1
        assert server.cals["/cal/work/"] == {}
