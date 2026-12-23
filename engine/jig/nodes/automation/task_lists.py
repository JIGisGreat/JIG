"""Task list nodes (docs/automation/tasks.md#operations-and-nodes): listing, making, changing,
deleting and syncing the lists the Tasks editor files tasks in, through the same operations."""

from typing import Any

from ...node import Input, Items, Node, Output, node
from ...suggest import suggestions
from ..common import FIELDS, changes_with, icon_colour_field, icon_field, name_field
from .tasks import LIST


@suggestions("task_lists")
async def task_lists(settings: Any, ops: Any) -> list[dict[str, Any]]:
    return [{"value": x["id"], "label": x["name"]} for x in ops.list_task_lists()]


@node("tasks.list_lists", label="List Task Lists", category="Tasks", cache=False)
class ListTaskLists(Node):
    """Every task list, the Inbox first: its id, name, icon and its colour, its `statuses` in
    order (each an id, name, icon, colour and category: planned, open, active, done or
    cancelled), whether they're its own or the default set (`own_statuses`), and how many tasks
    it has (`count`) and how many are open (`open`, not done or cancelled). One synced with an
    account's calendar has its `account`, `account_name` and `url`, whether it's `read_only`, its
    last `error`, and how many changes are `unsent`; any other's `account` is null."""

    lists = Output("json")

    def run(self) -> dict:
        return {"lists": self.ctx.ops.list_task_lists()}


@node(
    "tasks.create_list",
    label="Create Task List",
    category="Tasks",
    side_effects="Creates a task list",
)
class CreateTaskList(Node):
    """Add a task list, with an icon if it's given one. Given an account and the address of one
    of its calendars of tasks (List Accounts' left_out, with what "tasks"), it's that calendar's,
    synced both ways, its tasks coming from the server in a moment. Outputs it, with its id."""

    name = Input(str, default="List", description="The list's name")
    icon = icon_field()
    icon_colour = icon_colour_field()
    account = Input(
        str,
        default="",
        suggest="accounts",
        description="The account whose calendar of tasks it is, from List Accounts; empty for a "
        "list kept only in JIG",
    )
    url = Input(
        str,
        name="URL",
        default="",
        description="With an account, its calendar's address on the server",
    )
    task_list = Output("json", id="list", name="List")
    list_id = Output(str, id="id", name="ID")

    def run(self, name: str, icon: str, icon_colour: str, account: str, url: str) -> dict:
        data = {"name": name, "icon": icon, "icon_colour": icon_colour}
        if account.strip():
            data |= {"account": account.strip(), "url": url.strip()}
        lst = self.ctx.ops.create_task_list(data, self.ctx.cause)
        lst.pop("tasks", None)
        return {"list": lst, "id": lst["id"]}


@node(
    "tasks.update_list",
    label="Update Task List",
    category="Tasks",
    side_effects="Changes a task list",
)
class UpdateTaskList(Node):
    """Change a task list: the fields picked as sockets, and Changes, what to set (name; icon, an
    Iconify name, and icon_colour, primary, accent or #rrggbb, either null for none; statuses,
    moves and task_moves). An empty name keeps its own. Statuses is its whole set in order, as
    List Task Lists gives it: each {id, name, icon, colour, category}, a new one without an id;
    every category (planned, open, active, done, cancelled) keeps one. Empty is the default set.
    The tasks of a status left out move to the one Moves names for its id, else to one of the same
    name, else to its category's first; Task Moves gives some tasks' own. Outputs it."""

    task_list = Input(str, id="list", name="List", suggest="task_lists", description=LIST)
    changes = Input(
        "json",
        default={},
        description="An object of the fields to set, as the node's description lists them",
    )
    fields = Items(
        fields=[
            name_field("list"),
            icon_field(),
            icon_colour_field(),
            Input(
                "json",
                id="statuses",
                default=[],
                description="Its statuses in order, each {id, name, icon, colour, category}, a "
                "new one without an id; empty for the default set",
            ),
            Input(
                "json",
                id="moves",
                default={},
                description="Where the tasks of a status left out go: an object of its id and a "
                "status of the new set, by id, name or category",
            ),
            Input(
                "json",
                id="task_moves",
                default={},
                description="Some tasks' statuses in the new set, over Moves: an object of a "
                "task's id and a status, by id, name or category",
            ),
        ],
        description=FIELDS,
    )
    changed = Output("json", id="list_out", name="List")

    def run(self, list: str, changes: Any, fields: dict[str, Any]) -> dict:
        changes = changes_with(changes, fields, ("icon", "icon_colour"))
        lst = self.ctx.ops.update_task_list(list.strip(), changes, self.ctx.cause)
        lst.pop("tasks", None)
        return {"list_out": lst}


@node(
    "tasks.delete_list",
    label="Delete Task List",
    category="Tasks",
    side_effects="Deletes a task list and its tasks",
)
class DeleteTaskList(Node):
    """Delete a task list and every task in it. The Inbox can't be deleted. One synced with an
    account's calendar is only removed from JIG, kept on the server, and not added again; its
    changes are sent first, and it fails if they can't be, unless Discard Unsent. Outputs its
    id."""

    task_list = Input(str, id="list", name="List", suggest="task_lists", description=LIST)
    discard = Input(
        bool,
        name="Discard Unsent",
        default=False,
        description="Delete an account's even if its changes not yet sent can't go now, "
        "losing them",
    )
    deleted = Output(str, id="id", name="ID")

    async def run(self, list: str, discard: bool) -> dict:
        return {"id": await self.ctx.ops.delete_task_list(list.strip(), self.ctx.cause, discard)}


@node(
    "tasks.sync_list",
    label="Sync Task List",
    category="Tasks",
    icon="lucide:refresh-cw",
    side_effects="Syncs a task list with its account's calendar",
    slow=True,
)
class SyncTaskList(Node):
    """Sync a task list with its account's calendar now rather than within five minutes: JIG's
    changes sent, then the server's taken. Outputs how many changes were sent, how many tasks
    were added, changed and removed here, and how many conflicts kept the server's copy."""

    task_list = Input(str, id="list", name="List", suggest="task_lists", description=LIST)
    sent = Output(int)
    added = Output(int)
    changed = Output(int)
    removed = Output(int)
    conflicts = Output(int)

    async def run(self, list: str) -> dict:
        got = await self.ctx.ops.sync_task_list(list.strip(), self.ctx.cause)
        return {k: got.get(k, 0) for k in ("sent", "added", "changed", "removed", "conflicts")}
