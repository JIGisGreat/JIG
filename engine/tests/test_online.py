"""Whether JIG appears to be offline: the background syncs' network failures folded into one
notice, a server's own refusal not counted, and the notice gone once a sync gets through
(docs/editors/window/status-bar.md#offline)."""

from __future__ import annotations

import errno
import socket
import ssl
from typing import Any

import httpx2 as httpx
import pytest
from helpers import state
from test_caldav import cal, caldav_server, connected, passes, setup  # noqa: F401
from test_calendar_sources import FEED

from jig import online, web
from jig.accounts import DavError, MailError
from jig.log import EngineLog
from jig.online import Online, unreachable


def _chained(outer: Exception, inner: BaseException) -> Exception:
    try:
        try:
            raise inner
        except BaseException as e:
            raise outer from e
    except Exception as e:  # noqa: BLE001
        return e


def test_what_counts_as_the_network_failing():
    req = httpx.Request("GET", "https://cal.test/")
    for e in (
        httpx.ConnectError("refused", request=req),
        httpx.ConnectTimeout("slow", request=req),
        httpx.ReadTimeout("slow", request=req),
        ConnectionRefusedError(),
        ConnectionResetError(),
        TimeoutError(),
        socket.gaierror(-2, "Name or service not known"),
        OSError(errno.ENETUNREACH, "Network is unreachable"),
        # As the syncs raise them: a message of their own, the network's failure its cause.
        _chained(DavError("Can't reach {url}", url="x"), httpx.ConnectError("no", request=req)),
        _chained(MailError("Can't reach it"), OSError(errno.EHOSTUNREACH, "No route")),
    ):
        assert unreachable(e), e
    for e in (
        DavError("The server refused it"),
        MailError("imap.test refused the sign-in: no"),
        httpx.RemoteProtocolError("cut", request=req),
        ssl.SSLCertVerificationError("certificate verify failed"),
        OSError(errno.EACCES, "Permission denied"),
        _chained(web.WebError("x answered 503"), ValueError("not the network")),
    ):
        assert not unreachable(e), e


def test_a_certificate_refused_is_the_server_answering_however_its_wrapped():
    # As the client raises it: httpcore's ConnectError holds the ssl error, under httpx's.
    req = httpx.Request("GET", "https://cal.test/")
    refused = ssl.SSLCertVerificationError("certificate verify failed")
    wrapped = _chained(httpx.ConnectError(str(refused), request=req), refused)
    assert not unreachable(wrapped)
    assert not unreachable(_chained(DavError("Can't reach it"), wrapped))


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def tracker() -> tuple[Online, EngineLog, list[dict[str, Any]], Clock]:
    log, said, clock = EngineLog(), [], Clock()
    return Online(log, said.append, clock), log, said, clock


def warnings(log: EngineLog) -> list[str]:
    return [e["message"] for e in log.entries if e["level"] == "warning"]


DOWN = ConnectionRefusedError()


def test_every_server_unreachable_is_one_notice_and_recovery_clears_it():
    o, log, said, clock = tracker()
    o.reached("https://mail.test", "mail:a")
    clock.now += 60
    o.failed("imaps://mail.test:993", "mail:a", DOWN, "Couldn't sync the mail of “A”: down")
    # One server, which it can't reach: said as that server.
    assert o.down == ["mail.test"] and said[-1] == {"type": "offline", "hosts": ["mail.test"]}
    o.failed("https://cal.test/cal/", "calendar:w", DOWN, "Couldn't sync the calendar “W”")
    o.failed("https://cal.test/cal/t/", "calendar:t", DOWN, "Couldn't sync the calendar “T”")
    assert o.down == ["cal.test", "mail.test"]
    assert said[-1] == {"type": "offline", "hosts": ["cal.test", "mail.test"]}
    # Each sync's own warning is folded under the notice, however long it lasts.
    clock.now += online.HOLD * 3
    o.failed("https://cal.test/cal/", "calendar:w", DOWN, None)
    assert warnings(log) == [
        "Can't reach mail.test: its syncs try again on their own",
        "You appear to be offline: 2 servers can't be reached (cal.test, mail.test). "
        "Syncs try again on their own",
    ]

    # The next sync that gets through ends it, and the others carry on.
    o.reached("https://cal.test/cal/", "calendar:w")
    assert o.down == [] and said[-1] == {"type": "offline", "hosts": []}
    assert log.entries[-1]["message"] == "Back online: syncs carry on"
    # The others' warnings wait afresh for their syncs, which go through.
    assert sorted(o.held) == ["calendar:t", "mail:a"]
    o.reached("https://cal.test/cal/t/", "calendar:t")
    clock.now += online.HOLD
    o.reached("https://mail.test", "mail:a")
    assert o.held == {} and log.entries[-1]["message"] == "Back online: syncs carry on"


def test_a_servers_own_refusal_isnt_offline_and_is_said_at_once():
    o, log, _, clock = tracker()
    o.reached("imaps://mail.test", "mail:a")
    o.failed("https://cal.test/", "calendar:w", DOWN, "Couldn't sync “W”: can't reach")
    refused = DavError("cal.test refused the sign-in")
    o.failed("imaps://mail.test", "mail:a", refused, "Couldn't sync the mail of “A”: refused")
    # Mail's server answered: the network works, so it isn't offline.
    assert o.down == []
    assert warnings(log) == ["Couldn't sync the mail of “A”: refused"]
    # One server down while the rest answer: its warning is said once the hold is over.
    clock.now += online.HOLD
    o.reached("imaps://mail.test", "mail:a")
    assert warnings(log)[-1] == "Couldn't sync “W”: can't reach"


def test_a_blip_says_nothing_and_old_outcomes_stop_counting():
    o, log, _, clock = tracker()
    o.reached("https://cal.test/", "calendar:w")
    o.failed("imaps://mail.test", "mail:a", DOWN, "Couldn't sync the mail of “A”")
    # The calendar's server answered a moment ago: not offline yet, its warning held.
    assert o.down == [] and warnings(log) == []
    o.reached("imaps://mail.test", "mail:a")
    clock.now += online.HOLD * 2
    o.settle()
    assert warnings(log) == []
    # What a server did long ago says nothing about now.
    o.failed("imaps://mail.test", "mail:a", DOWN, "Couldn't sync the mail of “A”")
    assert o.down == ["mail.test"]
    o.forget()  # an account changed: heard afresh, without "Back online"
    assert o.down == [] and log.entries[-1]["message"].startswith("Can't reach mail.test")


@pytest.fixture(name="feed_down")
def feed_that_fails(monkeypatch):
    served: dict[str, Any] = {"how": "up"}

    def handle(req: httpx.Request) -> httpx.Response:
        if served["how"] == "down":
            raise httpx.ConnectError("down", request=req)
        if served["how"] == "refusing":
            return httpx.Response(503)
        return httpx.Response(200, text=FEED.format(more=""))

    monkeypatch.setattr(web, "TRANSPORT", httpx.MockTransport(handle))
    return served


def test_the_syncs_failing_together_are_one_offline_notice(tmp_path, server, feed_down):
    with connected(tmp_path) as c:
        ops = state(c).ops
        heard: list[dict[str, Any]] = []
        ops.listeners.add(lambda m: heard.append(m) if m.get("type") == "offline" else None)
        work = setup(c)["Work"]
        sub = c.post(
            "/api/calendars", json={"kind": "subscribed", "url": "https://feed.test/h.ics"}
        ).json()

        server.down, feed_down["how"] = True, "down"
        assert c.post(f"/api/calendars/{work['id']}/sync").status_code == 400
        assert c.post(f"/api/calendars/{sub['id']}/sync").status_code == 400
        passes(c)
        assert ops.online.down == ["cal.test", "feed.test"]
        assert heard[-1] == {"type": "offline", "hosts": ["cal.test", "feed.test"]}
        # One line in Info, not one per calendar; each calendar still keeps what went wrong.
        said = [e["message"] for e in ops.log.entries if e["level"] == "warning"]
        assert [m for m in said if "offline" in m or "Couldn't" in m] == [
            "You appear to be offline: 2 servers can't be reached (cal.test, feed.test). "
            "Syncs try again on their own"
        ]
        assert "Can't reach" in cal(c, work["id"])["error"]
        # A window that opens now is told.
        with c.websocket_connect("/api/events") as ws:
            assert ws.receive_json()["offline"] == ["cal.test", "feed.test"]

        # The feed's server answering with a refusal of its own: the network's back.
        feed_down["how"] = "refusing"
        assert c.post(f"/api/calendars/{sub['id']}/sync").status_code == 400
        assert ops.online.down == [] and heard[-1]["hosts"] == []
        assert any("answered 503" in m["message"] for m in ops.log.entries)

        server.down, feed_down["how"] = False, "up"
        assert c.post(f"/api/calendars/{work['id']}/sync").status_code == 200
        assert c.post(f"/api/calendars/{sub['id']}/sync").status_code == 200
        assert ops.online.down == [] and "error" not in cal(c, work["id"])


def test_a_deleted_syncs_server_stops_counting_unless_another_asks_it():
    o, log, said, clock = tracker()
    o.failed("https://a.test/x.ics", "calendar:a", ValueError("answered 500"), None)
    o.failed("https://b.test/y.ics", "calendar:b", DOWN, "Couldn't fetch the calendar “B”")
    o.failed("https://b.test/z.ics", "calendar:c", DOWN, "Couldn't fetch the calendar “C”")
    assert o.down == []  # a.test answers
    o.gone("calendar:a")
    assert o.down == ["b.test"]
    o.gone("calendar:b")  # the other still asks it
    assert o.down == ["b.test"] and list(o.held) == ["calendar:c"]
    o.gone("calendar:c")
    assert o.down == [] and said[-1] == {"type": "offline", "hosts": []}
    assert not any("Back online" in e["message"] for e in log.entries)


def test_deleting_a_subscribed_calendar_forgets_its_server(tmp_path, server, feed_down):
    with connected(tmp_path) as c:
        ops = state(c).ops
        sub = c.post(
            "/api/calendars", json={"kind": "subscribed", "url": "https://feed.test/h.ics"}
        ).json()
        feed_down["how"] = "down"
        assert c.post(f"/api/calendars/{sub['id']}/sync").status_code == 400
        assert ops.online.down == ["feed.test"]
        assert c.delete(f"/api/calendars/{sub['id']}").status_code == 200
        assert ops.online.down == []
