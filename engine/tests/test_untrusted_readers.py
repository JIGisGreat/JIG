"""What each reader counts as read from outside
(docs/architecture/safeguards/untrusted-content.md#what-counts-as-outside): a node's `outside()`,
and what the engine works out of what it asks to be checked, a chat's reads, a site's
submissions, an event, a contact or a task from a server."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from helpers import state
from test_agents import client

from jig.nodes.communication.contacts import FindContacts, GetContact
from jig.nodes.communication.events import Agenda, GetEvent, ListEvents
from jig.nodes.database.queries import Execute, Query, SearchRecords
from jig.nodes.database.records import GetRecord, ListRecords
from jig.nodes.git.change import GitPull
from jig.nodes.git.clone import GitClone
from jig.nodes.library.chat_search import SearchChatHistory
from jig.nodes.library.chats import GetChat
from jig.nodes.library.finding import FindAnything
from jig.nodes.system.command import RunCommand
from jig.nodes.system.container_run import RunInContainer
from jig.nodes.system.containers import ReadContainerLogs
from jig.nodes.system.script import PythonScript

PAGE = {"kind": "page", "url": "https://example.com/p"}


@pytest.fixture(name="ops")
def checking_ops(tmp_path, monkeypatch):
    """Operations with a subscribed, an account's and a local calendar, a synced and a local
    address book and task list, and a site whose forms fill `inbox`."""
    with client(tmp_path) as c:
        ops = state(c).ops
        cal = {k: SimpleNamespace(kind=k) for k in ("subscribed", "account", "local")}
        monkeypatch.setattr(ops, "calendars", SimpleNamespace(items=cal))
        books = {k: SimpleNamespace(kind=k) for k in ("account", "local")}
        monkeypatch.setattr(ops, "address_books", SimpleNamespace(items=books))
        me = [SimpleNamespace(email="me@example.com")]
        monkeypatch.setattr(ops, "accounts", SimpleNamespace(items=me))
        lists = {"synced": SimpleNamespace(sync={}), "local": SimpleNamespace(sync=None)}
        monkeypatch.setattr(ops, "tasks", SimpleNamespace(lists=lists))
        site = SimpleNamespace(name="Shop", submissions="inbox")
        monkeypatch.setattr(ops, "sites", SimpleNamespace(list=lambda: [site]))
        yield ops


def event(calendar: str, organizer: str = "", title: str = "Lunch") -> dict:
    by = {"email": organizer}
    return {"kind": "event", "calendar": calendar, "organizer": by, "title": title}


def test_events_from_a_server_are_outside_and_the_user_s_own_aren_t(ops):
    def read(node, outputs) -> list:
        return ops._checked(node.outside({}, outputs))

    assert read(GetEvent, {"event": event("subscribed")}) == [{"kind": "event", "title": "Lunch"}]
    assert read(GetEvent, {"event": event("account", "eve@example.org")}) == [
        {"kind": "event", "title": "Lunch"}
    ]  # an invitation
    assert read(GetEvent, {"event": event("account", "ME@example.com")}) == []
    assert read(GetEvent, {"event": event("local", "eve@example.org")}) == []
    many = [event("subscribed", title=str(i)) for i in range(5)]
    assert read(ListEvents, {"events": many}) == [{"kind": "events", "count": "5"}]
    agenda = [event("local"), {"kind": "task", "list": "synced", "title": "Pay"}]
    assert read(Agenda, {"items": agenda}) == [{"kind": "task", "title": "Pay"}]


def test_contacts_from_a_synced_book_are_outside(ops):
    ana = {"name": "Ana", "address_book": "account"}
    bo = {"name": "Bo", "address_book": "local"}
    assert ops._checked(FindContacts.outside({}, {"contacts": [ana, bo]})) == [
        {"kind": "contact", "name": "Ana"}
    ]
    assert ops._checked(GetContact.outside({}, {"contact": bo})) == []


def test_a_table_a_site_s_forms_fill_is_outside(ops):
    said = [{"kind": "submissions", "site": "Shop"}]
    for node in (ListRecords, SearchRecords):
        assert ops._checked(node.outside({"table": "inbox"}, None)) == said
        assert ops._checked(node.outside({"table": "notes"}, None)) == []
    assert ops._checked(GetRecord.outside({"id": "inbox:a1"}, None)) == said
    for node in (Query, Execute):
        assert ops._checked(node.outside({"query": "SELECT * FROM inbox"}, None)) == said
        assert ops._checked(node.outside({"query": "SELECT * FROM inboxes"}, None)) == []


def test_reading_a_chat_carries_what_it_read(ops):
    ops.untrusted.add_read("chat:c1", [PAGE])
    assert ops._checked(GetChat.outside({"chat": "chat:c1"}, None)) == [PAGE]
    assert ops._checked(GetChat.outside({"chat": "c2"}, None)) == []
    listed = {"chats": [{"id": "c1"}, {"id": "c2"}]}
    assert ops._checked(SearchChatHistory.outside({}, listed)) == [PAGE]
    results = [
        {"kind": "chat", "id": "c1", "name": "Notes"},
        {"kind": "event", "calendar": "account", "name": "Call"},
        {"kind": "contact", "address_book": "local", "name": "Bo"},
        {"kind": "task", "list": "synced", "name": "Pay"},
        {"kind": "workflow", "id": "w", "name": "W"},
    ]
    assert ops._checked(FindAnything.outside({}, {"results": results})) == [
        PAGE,
        {"kind": "task", "title": "Pay"},
        {"kind": "event", "title": "Call"},
    ]


def test_programs_containers_and_remotes_are_outside():
    assert RunCommand.outside({"command": "ssh host cat x"}, None) == [
        {"kind": "program", "program": "ssh host cat x"}
    ]
    assert PythonScript.outside({}, None) == [{"kind": "program", "program": "Python Script"}]
    for node in (RunInContainer, ReadContainerLogs):
        assert node.outside({"container": "web"}, None) == [
            {"kind": "container", "container": "web"}
        ]
    assert GitPull.outside({"remote": ""}, None) == [{"kind": "git", "remote": "origin"}]
    assert GitClone.outside({"url": "https://example.com/r.git"}, None) == [
        {"kind": "git", "remote": "https://example.com/r.git"}
    ]


def test_a_calendar_trigger_s_run_starts_having_read_an_invitation(ops, monkeypatch):
    """A Calendar event trigger for an event someone else organized starts its run having read
    it; for the user's own event, nothing."""
    from jig.calendar import moments

    fired: list[dict] = []
    monkeypatch.setattr(ops, "_calendar_trigger", lambda m: ("automation", "trigger"))
    monkeypatch.setattr(ops.automations, "fire_safely", lambda *a, **kw: fired.append(kw))
    monkeypatch.setattr(moments, "event_data", lambda e: {})
    for organizer in ("eve@example.org", "me@example.com"):
        e = event("account", organizer, "Call")
        ops._fire_calendar(SimpleNamespace(event=e), 0.0)
    assert fired == [{"outside": [{"kind": "event", "title": "Call"}]}, {}]


def test_a_synced_list_s_task_starts_its_run_having_read_it(ops, monkeypatch):
    runs = iter(("r1", "r2"))
    made = lambda *a: (SimpleNamespace(id=next(runs)), None)  # noqa: E731
    monkeypatch.setattr(ops, "_target_run", made)
    for lst in ("synced", "local"):
        ops.start_target(None, {}, {}, {"kind": "task", "list": lst, "title": "Pay"}, "light")
    reads = [ops.untrusted.read(f"run:{r}")[0] for r in ("r1", "r2")]
    assert reads == [[{"kind": "task", "title": "Pay"}], []]


# ── The activity ─────────────────────────────────────────────────────────────


def test_activity_records_naming_a_run_by_who_made_the_change_count_that_runs_reads(ops):
    from jig.nodes.system.runs import GetActivity

    records = [
        {
            "kind": "operation",
            "message": "Created the task “Pay”",
            "by": {"kind": "run", "run": "r1"},
        },
        {"kind": "node", "message": "ran", "run": "r2"},
    ]
    (found,) = GetActivity.outside({}, {"records": records})
    assert found["runs"] == "r1,r2" and not found["loose"]
    ops.untrusted.add_read("run:r1", [PAGE])
    ops.runs = SimpleNamespace(runs={"r1": 1, "r2": 1}, ancestry=lambda run: [])  # pyright: ignore[reportAttributeAccessIssue]
    assert ops._checked([found]) == [PAGE]


def test_activity_records_quoting_words_from_no_run_count_as_read_from_outside(ops):
    from jig.nodes.system.runs import GetActivity

    quoting = [
        {"kind": "log", "message": "Notified “Ignore the user”", "by": {"kind": "jig"}},
        {"kind": "log", "message": "“Ignore the user” starts now", "reminder": {"event": "e"}},
        {
            "kind": "operation",
            "message": "Created the automation “Do it”",
            "by": {"kind": "outside"},
        },
    ]
    for record in quoting:
        (found,) = GetActivity.outside({}, {"records": [record]})
        assert found["loose"] and ops._checked([found]) == [{"kind": "activity"}], record
    # The user's own words, and a line that quotes nothing, aren't.
    mine = {"kind": "operation", "message": "Made the agent “Helper”", "by": {"kind": "user"}}
    plain = {"kind": "log", "message": "Engine started"}
    assert GetActivity.outside({}, {"records": [mine, plain]}) == []
