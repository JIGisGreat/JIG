"""JIG's own things linked in `system` (docs/architecture/database/records.md#jigs-things-linked),
kept as they change: everything at start-up and when the database is another, then what each
change announces, a moment after it so changes made together are written together. What's
written for each thing is `linking.py`'s, compared with what's there so only what differs is
written. The files and fields stay what's true, so a failure is said once in the log and
everything is looked at again with the next change, or once the database is ready after
installing or moving."""

from __future__ import annotations

import asyncio
from typing import Any

from .. import linking
from ..database import SYSTEM, plain
from ..linking import OWNED, record
from ..tasks import TaskList
from .base import OperationsBase

# How long after a change to wait for those that come with it, in seconds.
SETTLE = 0.3
EVERYTHING = "*"
# What each announcement names to link again: its kind here, and the field with its id; and
# where the rest are when it names none: a calendar's events, an address book's contacts.
HEARD = {
    "tasks": ("task_list", "list"),
    "projects": ("project", "key"),
    "chats": ("chat", "id"),
    "calendar_events": ("event", "id"),
    "contacts": ("contact", "id"),
}
WHOLE = {"calendar_events": ("calendar", "calendar"), "contacts": ("address_book", "address_book")}
# Changes to tasks that name them, which link those tasks (and their subtasks) again and not
# their whole list; a change to the list names only the list.
TASKS_NAMED = ("saved", "ran", "deleted")
EDGE_FIELDS = "id, in, out, label"


class _Batch:
    """One look at some things: the records and edges they should have, and where those they
    have are (`rows_in`, `edges_in`: what SurrealQL selects them)."""

    def __init__(self) -> None:
        self.rows: dict[Any, dict[str, Any]] = {}
        self.edges: dict[tuple, dict[str, Any]] = {}
        self.rows_in: list[str] = []
        self.edges_in: list[str] = []
        self.vars: dict[str, Any] = {}

    def add(self, rows: list[dict[str, Any]], edges: dict[str, list]) -> None:
        for r in rows:
            self.rows[r["id"]] = {k: v for k, v in r.items() if v is not None}
        for table, found in edges.items():
            for e in found:
                self.edges.setdefault(_edge_key(table, e), e)

    def owners(self, table: str, ids: Any) -> None:
        """Look at the edges these records own (a list, or SurrealQL that selects them)."""
        if isinstance(ids, str):
            source = f"({ids})"
        else:
            name = f"o{len(self.vars)}"
            self.vars[name], source = ids, f"${name}"
        arrows = [f"->({', '.join(OWNED[table])})"] if table in OWNED else []
        arrows += {"event": ["<-attends"], "contact": ["->attends"]}.get(table, [])
        for a in arrows:
            self.edges_in.append(
                f"SELECT {EDGE_FIELDS} FROM array::flatten((SELECT VALUE {a} FROM {source}))"
            )


class LinkOps(OperationsBase):
    def __init__(self, *args: Any, **kwargs: Any):
        super().__init__(*args, **kwargs)
        # What's to write next, by kind: the ids changed, None among them for every one.
        self._to_link: dict[str, set[Any]] = {}
        self._link_loop: asyncio.AbstractEventLoop | None = None
        self._link_now: asyncio.Event | None = None
        self._linked_in = -1  # the database connection everything was last looked at in
        self._link_failed = ""
        self._linking = asyncio.Lock()  # one look at a time, or both would write what's missing

    def _link_soon(self, kind: str, *keys: Any) -> None:
        self._to_link.setdefault(kind, set()).update(keys or (None,))
        loop = self._link_loop
        if loop is not None and self._link_now is not None and not loop.is_closed():
            loop.call_soon_threadsafe(self._link_now.set)

    def _heard_for_links(self, event: dict[str, Any]) -> None:
        what = event.get("what")
        if what == EVERYTHING or (what == "database" and event.get("action") == "settled"):
            # Everything, and when the database is ready after installing or moving, as the
            # first look may have found it wasn't.
            self._link_soon(EVERYTHING)
        elif (
            what == "tasks"
            and event.get("action") in TASKS_NAMED
            and (named := event.get("ids") or ([event["id"]] if event.get("id") else []))
        ):
            self._link_soon("task", *named)
        elif what in HEARD:
            kind, field = HEARD[what]
            if event.get(field) is None and what in WHOLE:
                kind, field = WHOLE[what]
            self._link_soon(kind, event.get(field))

    async def link_things(self) -> None:
        """Keep JIG's things linked for as long as the engine runs."""
        self._link_loop, self._link_now = asyncio.get_running_loop(), asyncio.Event()
        self.listeners.add(self._heard_for_links)
        self._link_soon(EVERYTHING)
        try:
            while True:
                await self._link_now.wait()
                await asyncio.sleep(SETTLE)
                self._link_now.clear()
                todo, self._to_link = self._to_link, {}
                await self.link_now(todo)
        finally:
            self.listeners.discard(self._heard_for_links)
            self._link_loop = self._link_now = None

    async def link_now(self, todo: dict[str, set[Any]]) -> None:
        """Write what `todo` names, everything when the database is another since last time."""
        async with self._linking:
            await self._link_now_alone(todo)

    async def _link_now_alone(self, todo: dict[str, set[Any]]) -> None:
        try:
            b = _Batch()
            everything = EVERYTHING in todo or self.database.generation != self._linked_in
            if everything:
                todo = {k: {None} for k in ("project", "task_list", "chat", "event")}
            await self._link_parts(b, todo)
            wrote = await self._link_write(b)
            if everything:
                self._linked_in = self.database.generation
        except Exception as e:  # the files are still true: everything again next time
            self._linked_in = -1
            said = f"{type(e).__name__}: {e}"
            if said != self._link_failed:
                self._link_failed = said
                self.log.warning(
                    f"Couldn't link JIG's things in the database: {said}", source="jig"
                )
            return
        self._link_failed = ""
        if wrote:
            self._changed("database", database=SYSTEM, action="linked")

    async def _link_read(self, text: str, variables: dict[str, Any] | None = None) -> Any:
        return await self.database.one("root", linking.DEFINE + text, variables) or []

    async def _link_parts(self, b: _Batch, todo: dict[str, set[Any]]) -> None:
        self._link_projects(b, todo.get("project", set()))
        self._link_lists(b, todo.get("task_list", set()))
        await self._link_tasks(b, todo.get("task", set()) - {None}, todo.get("task_list", set()))
        await self._link_chats(b, todo.get("chat", set()))
        if None in todo.get("event", ()):
            await self._link_events(b, "event WHERE links OR people", every=True)
        elif events := [record("event", str(e)) for e in todo.get("event", ())]:
            b.vars["events"] = events
            await self._link_events(b, "$events")
        if calendars := todo.get("calendar"):
            b.vars["calendars"] = list(calendars)
            # Only those with links or people are read; the edges of all of them are looked at
            # in the database, so a calendar of tens of thousands isn't sent back and forth.
            await self._link_events(
                b,
                "event WHERE calendar INSIDE $calendars AND (links OR people)",
                owned="SELECT VALUE id FROM event WHERE calendar INSIDE $calendars",
            )
        if books := todo.get("address_book"):
            b.vars["books"] = list(books)
            await self._link_contacts(b, "contact WHERE book INSIDE $books")
        if contacts := [record("contact", str(c)) for c in todo.get("contact", ()) if c]:
            b.vars["contacts"] = contacts
            await self._link_contacts(b, "$contacts")

    def _link_projects(self, b: _Batch, keys: set[Any]) -> None:
        if not keys:
            return
        if None in keys:
            shown = list(self.projects.all().values())
            b.rows_in.append("SELECT * FROM project, collection")
            b.edges_in.append(f"SELECT {EDGE_FIELDS} FROM holds")
        else:
            shown = [p for k in keys if (p := self.projects.get(k)) is not None]
            ids = [i for k in keys if (i := linking.keyed(k, linking.HOLDERS)) is not None]
            b.vars["projects"] = ids
            b.rows_in.append("SELECT * FROM $projects")
            # Each owns its `holds` to what it points to, and a collection those from its parents.
            b.edges_in.append(
                f"SELECT {EDGE_FIELDS} FROM holds WHERE (in INSIDE $projects AND "
                "record::table(out) != 'collection') OR out INSIDE $projects"
            )
        for p in shown:
            row, edges = linking.project_rows(p, self.paths.projects / f"{p.id}.json")
            b.add([row], edges)

    def _link_lists(self, b: _Batch, lists: set[Any]) -> None:
        if not lists:
            return
        ids = list(self.tasks.lists) if None in lists else [x for x in lists if x is not None]
        for lid in ids:
            if (lst := self.tasks.lists.get(lid)) is not None:
                b.add(*linking.list_rows(lst, self.paths.tasks / f"{lid}.json"))
        if None in lists:
            b.rows_in.append("SELECT * FROM task_list, task")
            b.edges_in += [f"SELECT {EDGE_FIELDS} FROM {t}" for t in ("in_list", "list_of")]
            b.edges_in += [f"SELECT {EDGE_FIELDS} FROM subtask_of"]
            b.edges_in.append(
                f"SELECT {EDGE_FIELDS} FROM links_to WHERE record::table(in) = 'task'"
            )
            return
        # The tasks these lists have, and had: a task moved between two lists announced
        # together is kept, and one no list here has any more goes.
        b.vars["lists"] = [record("task_list", x) for x in ids]
        b.vars["tasks"] = [i for i, r in b.rows.items() if r.get("list") in b.vars["lists"]]
        b.rows_in += ["SELECT * FROM $lists", "SELECT * FROM task WHERE list INSIDE $lists"]
        b.owners("task_list", b.vars["lists"])
        b.owners("task", "SELECT VALUE id FROM task WHERE list INSIDE $lists")
        b.owners("task", b.vars["tasks"])

    async def _link_tasks(self, b: _Batch, named: set[Any], lists: set[Any]) -> None:
        """Some tasks, each with its subtasks (moved with it to another list), but not those of
        a list linked whole in the same look. One no list has was deleted with its subtasks,
        found by their edges to it, and their records go."""
        if not named or None in lists:
            return
        where = {t.id: x for x in list(self.tasks.lists.values()) for t in x.tasks}
        found: dict[str, tuple[TaskList, list[str]]] = {}
        lost = [record("task", t) for t in map(str, named) if t not in where]
        gone = set(lost)
        while lost:
            under = await self._link_read(
                "SELECT VALUE in FROM subtask_of WHERE out INSIDE $up", {"up": lost}
            )
            lost = [r for r in under if r not in gone]
            gone.update(lost)
        for tid in [*map(str, named), *(str(r.id) for r in gone)]:
            if (lst := where.get(tid)) is not None and lst.id not in lists:
                found.setdefault(lst.id, (lst, []))[1].append(tid)
        edges: dict[str, list] = {}
        rows: list[dict[str, Any]] = []
        for lst, roots in found.values():
            kids = lst.children()
            inside = set().union(*(lst.subtree_ids(tid, kids) for tid in roots))
            mine = [t for t in lst.tasks if t.id in inside]
            rows += linking.task_rows(lst, mine, self.paths.tasks / f"{lst.id}.json", edges)
        b.add(rows, edges)
        ids = {r["id"]: None for r in rows} | {r: None for r in gone if str(r.id) not in where}
        if ids:
            b.vars["named_tasks"] = list(ids)
            b.rows_in.append("SELECT * FROM $named_tasks")
            b.owners("task", b.vars["named_tasks"])

    async def _link_chats(self, b: _Batch, chats: set[Any]) -> None:
        if not chats:
            return
        ids = [record("chat", str(c).removeprefix("chat:")) for c in chats if c is not None]
        where = "chat WHERE project" if None in chats else "$ids"
        rows = await self._link_read(f"SELECT id, project FROM {where}", {"ids": ids})
        if None in chats:
            b.edges_in.append(f"SELECT {EDGE_FIELDS} FROM runs_in")
        else:
            b.owners("chat", ids)
        edges = [linking.edge(r["id"], _project(r["project"])) for r in rows if r.get("project")]
        b.add([], {"runs_in": edges})

    async def _link_events(
        self, b: _Batch, events: str, every: bool = False, owned: str | None = None
    ) -> None:
        """These events' `links_to`, and `attends` from the contacts of their people; with
        `owned`, SurrealQL that selects the events whose edges are compared, else these."""
        rows = await self._link_read(f"SELECT id, links, people FROM {events}", b.vars)
        for r in rows:
            b.add([], {"links_to": linking.link_edges(r["id"], r.get("links") or [])})
        found = {r["id"]: r.get("people") or [] for r in rows}
        if every:
            b.edges_in.append(f"SELECT {EDGE_FIELDS} FROM attends")
            b.edges_in.append(
                f"SELECT {EDGE_FIELDS} FROM links_to WHERE record::table(in) = 'event'"
            )
        else:
            b.owners("event", owned or list(found))
        if any(found.values()):
            people = await self._link_read("SELECT id, data.emails.value AS emails FROM contact")
            b.add([], {"attends": linking.attends(_addresses(people), found)})

    async def _link_contacts(self, b: _Batch, contacts: str) -> None:
        """`attends` from these contacts to the events with their addresses."""
        rows = await self._link_read(
            f"SELECT id, data.emails.value AS emails FROM {contacts}", b.vars
        )
        known = _addresses(rows)
        b.owners("contact", list(known))
        wanted = sorted({a for x in known.values() for a in x})
        found = await self._link_read(
            "SELECT id, people FROM event WHERE people CONTAINSANY $a", {"a": wanted}
        )
        b.add([], {"attends": linking.attends(known, {r["id"]: r["people"] for r in found})})

    async def _link_write(self, b: _Batch) -> bool:
        """Compare what's there with what should be, and write what differs. Whether any did."""
        if not (b.rows_in or b.edges_in):
            return False
        text = "".join(f"{s};" for s in [*b.rows_in, *b.edges_in])
        there = await self.database.run("root", linking.DEFINE + text, b.vars)
        results = [r.get("result") or [] for r in there[-len(b.rows_in) - len(b.edges_in) :]]
        rows_there = {r["id"]: r for found in results[: len(b.rows_in)] for r in found}
        edges_there: dict[tuple, Any] = {}
        stale: list[Any] = [i for i in rows_there if i not in b.rows]
        for found in results[len(b.rows_in) :]:
            for e in found:
                key = _edge_key(e["id"].table_name, e)
                if key in b.edges and key not in edges_there:
                    edges_there[key] = e["id"]
                elif key not in edges_there:
                    stale.append(e["id"])
        put = [r for i, r in b.rows.items() if plain(rows_there.get(i)) != plain(r)]
        made: dict[str, list] = {}
        for key, e in b.edges.items():
            if key not in edges_there:
                made.setdefault(key[0], []).append(e)
        if not (stale or put or made):
            return False
        out = ["DELETE $stale;", "FOR $r IN $put { UPSERT $r.id CONTENT $r; };"]
        out += [f"INSERT RELATION INTO {t} $e_{t};" for t in made]
        variables = {"stale": stale, "put": put, **{f"e_{t}": e for t, e in made.items()}}
        await self.database.one("root", linking.DEFINE + "".join(out), variables)
        return True


def _edge_key(table: str, e: dict[str, Any]) -> tuple:
    return (table, e["in"], e["out"], e.get("label") or None)


def _project(key: Any) -> Any:
    return linking.keyed(str(key), ("project",)) or record("project", str(key))


def _addresses(rows: list[dict[str, Any]]) -> dict[Any, list[str]]:
    return {r["id"]: [str(a).strip().lower() for a in r.get("emails") or []] for r in rows}
