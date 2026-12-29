"""JIG's own things as a graph in `system`
(docs/architecture/database/records.md#jigs-things-linked): what's kept as files (projects,
collections, task lists and their tasks) stands in as a record pointing at its file, and edges are
worked out from links JIG already keeps, never kept on their own: a project's pointers, a chat's
project, a task's list, parent and links, a chat's own list, an event's links, and an event's people
matched to contacts by email address. Here, what to write for each thing; `operations/linking.py`
writes it as things change."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Any

from .projects import Project
from .tasks import Task, TaskList

# The records standing in for files, and every edge worked out, with the side each is worked
# out from (its owner): an edge is made again when its owner changes.
STAND_INS = ("project", "collection", "task_list", "task")
EDGES = {
    "holds": "in",  # a project or collection → a chat, task or task list it points to, and
    # a collection in it
    "runs_in": "in",  # a chat → the project its turns run in
    "in_list": "in",  # a task → its list
    "subtask_of": "in",  # a task → its parent
    "links_to": "in",  # a task or event → a chat or task among its links
    "list_of": "in",  # a chat's own list → the chat
    "attends": "out",  # a contact → an event with one of its addresses as organizer or attendee
}
# What each owner's edges are, by the table it's in.
OWNED = {
    "project": ("holds",),
    "collection": ("holds",),
    "task_list": ("list_of",),
    "task": ("in_list", "subtask_of", "links_to"),
    "chat": ("runs_in",),
    "event": ("links_to",),
}
# What holds things; the kinds of key it points to that have records here (a collection is in
# its parents by its own `parents`, not their pointers); and links' kinds that do.
HOLDERS = ("project", "collection")
HELD = ("chat", "task", "task_list")
LINKED = ("chat", "task")

DEFINE = "".join(
    [
        *(f"DEFINE TABLE IF NOT EXISTS {t} SCHEMALESS;" for t in (*STAND_INS, "chat", "event")),
        "DEFINE TABLE IF NOT EXISTS contact SCHEMALESS;",
        "DEFINE INDEX IF NOT EXISTS task_in ON task FIELDS list;",
        *(f"DEFINE TABLE IF NOT EXISTS {e} TYPE RELATION SCHEMALESS;" for e in EDGES),
    ]
)


def record(table: str, key: str) -> Any:
    """A record's id, its key always text (`task:12` is the task whose id is "12")."""
    from surrealdb import RecordID

    return RecordID(table, key)


def keyed(text: str, kinds: Iterable[str]) -> Any | None:
    """The record a key names (`chat:<id>`), if it's one of `kinds`."""
    kind, sep, key = str(text or "").strip().partition(":")
    return record(kind, key) if sep and key and kind in kinds else None


def edge(frm: Any, to: Any, **fields: Any) -> dict[str, Any]:
    return {"in": frm, "out": to, **{k: v for k, v in fields.items() if v not in (None, "")}}


def link_edges(frm: Any, links: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """`links_to` from a task's or an event's links to chats and tasks, each once."""
    out: dict[Any, dict[str, Any]] = {}
    for x in links:
        kind, target = x.get("kind"), str(x.get("target") or "").strip()
        if kind in LINKED and target:
            to = record(kind, target.removeprefix(f"{kind}:"))
            out.setdefault(to, edge(frm, to, label=x.get("label")))
    return list(out.values())


def project_rows(p: Project, file: Path) -> tuple[dict[str, Any], dict[str, list]]:
    """A project's or collection's record, and its `holds` edges: one to each thing it points
    at that has a record here, and to a collection from each project or collection it's in."""
    me = record(p.type, p.id)
    held = [keyed(k, HELD) for k in p.keys]
    edges = [edge(me, to) for to in dict.fromkeys(h for h in held if h is not None)]
    parents = [keyed(k, HOLDERS) for k in p.parents] if p.type == "collection" else []
    edges += [edge(up, me) for up in dict.fromkeys(u for u in parents if u is not None)]
    return {"id": me, "name": p.name, "file": str(file)}, {"holds": edges}


def list_rows(lst: TaskList, file: Path) -> tuple[list[dict[str, Any]], dict[str, list]]:
    """A task list's record and its tasks', and their edges: each task to its list, to its
    parent and to the chats and tasks it links to; a chat's list to the chat."""
    me = record("task_list", lst.id)
    rows: list[dict[str, Any]] = [{"id": me, "name": lst.name, "file": str(file)}]
    edges: dict[str, list] = {"in_list": [], "subtask_of": [], "links_to": [], "list_of": []}
    if lst.chat:
        edges["list_of"].append(edge(me, record("chat", lst.chat.removeprefix("chat:"))))
    rows += task_rows(lst, lst.tasks, file, edges)
    return rows, edges


def task_rows(
    lst: TaskList, tasks: Iterable[Task], file: Path, edges: dict[str, list]
) -> list[dict[str, Any]]:
    """Some of a list's tasks' records, their edges added to `edges`: each to its list, to its
    parent and to the chats and tasks it links to."""
    me = record("task_list", lst.id)
    statuses = lst.set
    rows: list[dict[str, Any]] = []
    for t in tasks:
        task = record("task", t.id)
        rows.append(
            {
                "id": task,
                "title": t.title,
                "list": me,
                "status": statuses.name(t.status),
                "finished": statuses.category(t.status) in ("done", "cancelled"),
                "due": t.due,
                "file": str(file),
            }
        )
        edges.setdefault("in_list", []).append(edge(task, me))
        if t.parent:
            edges.setdefault("subtask_of", []).append(edge(task, record("task", t.parent)))
        edges.setdefault("links_to", []).extend(link_edges(task, (x.model_dump() for x in t.links)))
    return rows


def attends(contacts: dict[Any, list[str]], events: dict[Any, list[str]]) -> list[dict]:
    """`attends` from each contact to each event with one of its addresses among the event's
    people (lowercase), each pair once."""
    by_address: dict[str, list[Any]] = {}
    for c, addresses in contacts.items():
        for a in addresses:
            by_address.setdefault(str(a or "").strip().lower(), []).append(c)
    out: dict[tuple, dict[str, Any]] = {}
    for e, people in events.items():
        for p in people:
            for c in by_address.get(p, []):
                out.setdefault((c, e), edge(c, e))
    return list(out.values())
