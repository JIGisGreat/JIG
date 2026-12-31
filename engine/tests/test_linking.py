"""JIG's own things linked in `system` (docs/architecture/database/records.md#jigs-things-linked):
projects, collections, task lists and tasks standing in as records that point at their files,
and edges worked out from the links JIG keeps, made again as each thing changes."""

from __future__ import annotations

import time
from typing import Any

from helpers import state
from test_calendar import invitation
from test_database import app_client

from jig.linking import EDGES, STAND_INS


def call(c: Any, fn: Any, *args: Any) -> Any:
    """`fn` awaited on the app's event loop, where its database connection is."""
    assert c.portal is not None
    return c.portal.call(fn, *args)


def key(rid: Any) -> str:
    """`table:key` as the tests write it, a key of digits unquoted: `format_id` writes
    `` task:`12` `` for the text "12", and ids are random hex, all digits now and then."""
    return f"{rid.table_name}:{rid.id}"


def graph(c: Any) -> set[tuple[str, str, str]]:
    """Every edge worked out, as (table, from, to)."""
    db = state(c).ops.database
    text = "".join(f"SELECT in, out FROM {e};" for e in EDGES)
    found = call(c, db.run, "root", text, {})
    return {
        (e, key(r["in"]), key(r["out"]))
        for e, rows in zip(EDGES, found, strict=True)
        for r in (rows["result"] if rows["status"] == "OK" else _missing(rows)) or []
    }


def _missing(rows: Any) -> list:
    """A table not made yet has no edges."""
    assert rows["kind"] == "NotFound", rows
    return []


def stand_ins(c: Any) -> dict[str, dict]:
    db = state(c).ops.database
    rows = call(c, db.one, "root", f"SELECT * FROM {', '.join(STAND_INS)}", {})
    return {key(r["id"]): r for r in rows}


def relink(c: Any, **todo: Any) -> None:
    ops = state(c).ops
    call(c, ops.link_now, {k: set(v) for k, v in todo.items()})
    assert not ops._link_failed, ops._link_failed


def test_things_kept_as_files_stand_in_and_their_links_are_edges(tmp_path):
    with app_client(tmp_path) as c:
        ops = state(c).ops
        chat = call(c, ops.chats.create, "agent:a", "Plan", False, None)["id"]
        chat_key = chat if chat.startswith("chat:") else f"chat:{chat}"
        bare = chat_key.removeprefix("chat:")
        work = ops.create_task_list({"name": "Work"})["id"]
        top = ops.create_task({"list": work, "title": "Report"})["id"]
        sub = ops.create_task(
            {
                "list": work,
                "title": "Numbers",
                "parent": top,
                "links": [{"kind": "chat", "target": bare}, {"kind": "url", "target": "x"}],
            }
        )["id"]
        p = ops.create_project({"name": "Q4"})
        ops.add_to_project(p["key"], keys=[chat_key, f"task:{top}", "agent:a"])
        call(c, ops.update_chat, bare, {"project": p["key"]})
        cal = call(c, ops.create_calendar, {"name": "Work"})["id"]
        event = call(
            c,
            ops.create_event,
            {
                "calendar": cal,
                "id": "review",
                "ics": invitation("review", "20261120T100000Z", "Ann@Example.org"),
                "links": [{"kind": "task", "target": top}],
            },
        )["id"]
        ann = call(
            c, ops.create_contact, {"name": "Ann", "emails": [{"value": "ann@example.org"}]}
        )["id"]
        relink(c, **{"*": [None]})

        t, s = f"task:{top}", f"task:{sub}"
        lst, pk, ev = f"task_list:{work}", p["key"], f"event:{event}"
        assert graph(c) == {
            ("holds", pk, chat_key),
            ("holds", pk, t),
            ("runs_in", chat_key, pk),
            ("in_list", t, lst),
            ("in_list", s, lst),
            ("subtask_of", s, t),
            ("links_to", s, chat_key),
            ("links_to", ev, t),
            ("attends", f"contact:{ann}", ev),
        }
        records = stand_ins(c)
        assert records[t]["title"] == "Report" and records[t]["list"] is not None
        assert records[t]["file"] == str(ops.paths.tasks / f"{work}.json")
        assert records[pk]["name"] == "Q4"
        assert records[pk]["file"] == str(ops.paths.projects / f"{p['id']}.json")

        # A change makes its owner's edges again, and a thing gone takes its record with it.
        ops.update_task(sub, {"parent": None, "links": []})
        done = ops.create_task_list({"name": "Done"})["id"]
        ops.update_task(top, {"list": done})
        relink(c, task_list=[work, done])
        edges = graph(c)
        assert ("subtask_of", s, t) not in edges and ("links_to", s, chat_key) not in edges
        assert ("in_list", t, f"task_list:{done}") in edges and ("holds", pk, t) in edges
        call(c, ops.delete_task_list, work)
        ops.delete_project(pk)
        relink(c, task_list=[work], project=[pk])
        records = stand_ins(c)
        assert lst not in records and s not in records and pk not in records and t in records
        assert all(e[0] not in ("holds", "runs_in") for e in graph(c))


def test_changes_are_heard_and_linked_a_moment_later(tmp_path):
    with app_client(tmp_path) as c:
        ops = state(c).ops
        work = ops.create_task_list({"name": "Work"})["id"]
        top = ops.create_task({"list": work, "title": "Report"})["id"]
        sub = ops.create_task({"list": work, "title": "Numbers", "parent": top})["id"]
        deadline = time.monotonic() + 10
        while ("subtask_of", f"task:{sub}", f"task:{top}") not in graph(c):
            assert time.monotonic() < deadline, graph(c)
            time.sleep(0.1)


def test_a_change_to_some_tasks_links_only_those_and_their_subtasks(tmp_path):
    """A change, a move and a delete name their tasks, which are linked again with their
    subtasks, not their whole lists (QA-155): another task's record, put out of date here, is
    left as it is."""
    with app_client(tmp_path) as c:
        ops = state(c).ops
        work = ops.create_task_list({"name": "Work"})["id"]
        top, other = (t["id"] for t in ops.create_tasks([{"title": "Top"}, {"title": "Other"}]))
        sub = ops.create_task({"title": "Sub", "parent": top})["id"]
        deep = ops.create_task({"title": "Deep", "parent": sub})["id"]
        relink(c, **{"*": [None]})
        db = ops.database
        call(c, db.one, "root", f"UPDATE task:`{other}` SET title = 'Stale'", {})
        soon: list[tuple] = []
        real = ops._link_soon
        ops._link_soon = lambda kind, *keys: (soon.append((kind, *keys)), real(kind, *keys))
        ops.update_task(top, {"title": "Moved", "list": work})
        assert soon == [("task", top), ("task", top)]  # announced for each list
        relink(c, task=[top])
        records, edges = stand_ins(c), graph(c)
        assert records[f"task:{top}"]["title"] == "Moved"
        assert records[f"task:{other}"]["title"] == "Stale"
        lst = f"task_list:{work}"
        assert {("in_list", f"task:{x}", lst) for x in (top, sub, deep)} <= edges
        mine = ("in_list", f"task:{other}", "task_list:inbox")
        assert {e for e in edges if e[2] == "task_list:inbox"} == {mine}
        ops.delete_task(top)
        relink(c, task=[top])
        records, edges = stand_ins(c), graph(c)
        assert not {f"task:{x}" for x in (top, sub, deep)} & set(records)
        assert {e for e in edges if e[0] in ("in_list", "subtask_of")} == {mine}
        assert soon[-1] == ("task", top)
        assert records[f"task:{other}"]["title"] == "Stale"


def test_collections_are_held_by_the_projects_and_collections_theyre_in(tmp_path):
    """A collection is in its parents by its own `parents`, so it owns the `holds` from them:
    a parent's change leaves them, and the collection's makes them again."""
    with app_client(tmp_path) as c:
        ops = state(c).ops
        p = ops.create_project({"name": "Q4"})["key"]
        a = ops.create_project({"name": "Drafts", "type": "collection", "parents": [p]})["key"]
        b = ops.create_project({"name": "Old", "type": "collection", "parents": [a]})["key"]
        relink(c, **{"*": [None]})
        assert {e for e in graph(c) if e[0] == "holds"} == {("holds", p, a), ("holds", a, b)}
        ops.update_project(b, {"parents": [p]})
        relink(c, project=[b])
        relink(c, project=[p])
        assert {e for e in graph(c) if e[0] == "holds"} == {("holds", p, a), ("holds", p, b)}
        ops.delete_project(a)
        relink(c, project=[a])
        assert {e for e in graph(c) if e[0] == "holds"} == {("holds", p, b)}
        assert a not in stand_ins(c)


def test_contacts_are_linked_one_at_a_time_and_by_book_and_calendar(tmp_path):
    with app_client(tmp_path) as c:
        ops = state(c).ops
        cal = call(c, ops.create_calendar, {"name": "Work"})["id"]
        ev = call(
            c,
            ops.create_event,
            {"calendar": cal, "id": "r", "ics": invitation("r", "20261120T100000Z", "a@x.org")},
        )["id"]
        ann = call(c, ops.create_contact, {"name": "Ann", "emails": [{"value": "A@x.org"}]})
        attends = ("attends", f"contact:{ann['id']}", f"event:{ev}")
        relink(c, contact=[ann["id"]])
        assert attends in graph(c)
        call(c, ops.update_contact, ann["id"], {"emails": [{"value": "ann@y.org"}]})
        relink(c, contact=[ann["id"]])
        assert attends not in graph(c)
        call(c, ops.update_contact, ann["id"], {"emails": [{"value": "a@x.org"}]})
        relink(c, address_book=[ann["address_book"]])
        assert attends in graph(c)
        db = state(c).ops.database
        call(c, db.one, "root", "DELETE attends", {})
        relink(c, calendar=[cal])
        assert attends in graph(c)
        # A calendar's events without people or links aren't read, but their edges still go.
        call(c, db.one, "root", "UPDATE event SET people = []", {})
        relink(c, calendar=[cal])
        assert attends not in graph(c)


def test_everything_is_linked_again_once_the_database_is_ready(tmp_path):
    """A first look while SurrealDB installs or a 2.x folder moves finds no database; the
    announcement that it's ready links everything."""
    with app_client(tmp_path) as c:
        ops = state(c).ops
        work = ops.create_task_list({"name": "Work"})["id"]
        top = ops.create_task({"list": work, "title": "Report"})["id"]
        edge = ("in_list", f"task:{top}", f"task_list:{work}")
        relink(c, **{"*": [None]})
        call(c, ops.database.one, "root", "DELETE in_list", {})
        assert edge not in graph(c)
        ops.database.settled()
        deadline = time.monotonic() + 10
        while edge not in graph(c):
            assert time.monotonic() < deadline, graph(c)
            time.sleep(0.1)
