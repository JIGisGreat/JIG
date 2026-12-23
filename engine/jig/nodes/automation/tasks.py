"""Task nodes (docs/automation/tasks.md#operations-and-nodes): what the Tasks editor does, through
the same operations (docs/architecture/operations/README.md), so workflows and agents can keep to-do
lists, file tasks and mark them done.

A task is named by its id (List Tasks has them), a list by its id or name. Every change is
recorded in the task's history with the run and node that made it."""

from typing import Any

from ...messages import Message, contextual
from ...node import Input, Node, Output, node
from ...operations.errors import Invalid
from ...suggest import suggestions
from ...task_statuses import CATEGORY_WORDS, Category
from ..common import icon_colour_field, icon_field, made_by


@suggestions("tasks")
async def task_ids(settings: Any, ops: Any) -> list[dict[str, Any]]:
    return [
        {"value": t["id"], "label": t["title"], "detail": t["status_name"]}
        for t in ops.find_tasks({"status": "open"})
    ]


def category_word(category: Category) -> Message:
    """A category as one task's status: Open of a task, not the filter's Open."""
    if category == "open":
        return contextual("Open", "task")
    return Message(CATEGORY_WORDS[category])


def status_suggestions(ops: Any) -> list[dict[str, Any]]:
    """Every list's statuses, each id once, and the categories that aren't one's id."""
    seen: dict[str, dict[str, Any]] = {}
    for lst in ops.list_task_lists():
        for s in lst["statuses"]:
            words = category_word(s["category"])
            seen.setdefault(s["id"], {"value": s["id"], "label": s["name"], "detail": words})
    categories = [
        {
            "value": c,
            "label": category_word(c),
            "detail": Message("Category: its list's first"),
            "group": Message("Categories"),
        }
        for c in CATEGORY_WORDS
        if c not in seen
    ]
    return [*({**x, "group": Message("Statuses")} for x in seen.values()), *categories]


@suggestions("task_statuses")
async def task_statuses(settings: Any, ops: Any) -> list[dict[str, Any]]:
    return status_suggestions(ops)


@suggestions("task_status_filters")
async def task_status_filters(settings: Any, ops: Any) -> list[dict[str, Any]]:
    """List Tasks' status: open and any, then as a status is named."""
    return [
        {"value": "open", "label": Message("Open"), "detail": Message("Not done or cancelled")},
        {"value": "any", "label": Message("Any")},
        *status_suggestions(ops),
    ]


@suggestions("assignees")
async def assignees(settings: Any, ops: Any) -> list[dict[str, Any]]:
    """Who a task can be for: you, the agent running the node, and each agent."""
    return [
        {"value": "user", "label": Message("You")},
        {
            "value": "me",
            "label": Message("This Agent"),
            "detail": Message("The agent running it, or you"),
        },
        *(
            {"value": a["key"], "label": a["name"], "detail": Message("Agent")}
            for a in ops.list_agents()
        ),
    ]


TASK = "The task's id, from List Tasks"
LIST = "A task list's id or name, from List Task Lists; leave it empty for the Inbox"
THIS = "or “this” for the list of the chat this turn is in"
STATUS = (
    "A status of its list by id or name, or a category (planned, open, active, done or "
    "cancelled), meaning the list's first status in it"
)
PRIORITY = [("", "None"), "low", "medium", "high", "critical"]
ASSIGNEE = "“user”, “me” (the agent running it), an agent (“agent:<id>”), or empty for nobody"
DUE = (
    "A date (YYYY-MM-DD) or a date and time (YYYY-MM-DDTHH:MM); leave it empty for none. Current "
    "Time gives today's date"
)


def assignee_for(ctx: Any, who: str) -> str:
    """“me” as the agent the node runs for, or the user outside an agent's run."""
    return (ctx.agent or "user") if who == "me" else who


def chat_of(ctx: Any) -> str:
    """The chat whose list “this” is (docs/automation/tasks.md#chats-lists)."""
    if ctx.chat is None:
        raise Invalid("“this” is the list of the chat a turn is in, and this run isn't one")
    return ctx.chat


@node("tasks.list", label="List Tasks", category="Tasks", cache=False)
class ListTasks(Node):
    """Tasks that pass a filter, each followed by its subtasks (`depth` says how deep), each with
    its status's id, `status_name` and `category`. Status is Open (not done or cancelled), Any, a
    category (planned, active, done or cancelled), or a status by id or name, which matches each
    list's status of that name. Due Today includes overdue tasks, and Week the next seven days."""

    task_list = Input(
        str,
        id="list",
        name="List",
        default="",
        suggest="task_lists",
        description=f"A task list's id or name, from List Task Lists, {THIS}; empty for every list",
    )
    status = Input(
        str,
        default="open",
        suggest="task_status_filters",
        description="Only tasks with this status: open (not done or cancelled), any, a category, "
        "or a status by id or name",
    )
    assignee = Input(
        "enum",
        options=[
            ("anyone", "Anyone"),
            ("user", "You"),
            ("me", "This Agent"),
            ("agents", "Agents"),
            ("nobody", "Nobody"),
        ],
        default="anyone",
        description="Whose tasks. This Agent: the agent running it (me), or you outside an agent",
    )
    due = Input(
        "enum",
        options=[
            ("any", "Any"),
            ("overdue", "Overdue"),
            ("today", "Today"),
            ("week", "Next 7 Days"),
            ("none", "No Date"),
        ],
        default="any",
        description="Only tasks due then",
    )
    tag = Input(str, default="", description="Only tasks with this tag; empty for any")
    query = Input(str, default="", description="Text in the title, notes or tags")
    tasks = Output("json")
    count = Output(int)

    @classmethod
    def outside(cls, values: dict[str, Any], outputs: dict[str, Any] | None) -> list[dict]:
        """A task's words are its writer's: what the chat or run that last wrote each had read."""
        return made_by((outputs or {}).get("tasks") or [], "task")

    async def run(
        self, list: str, status: str, assignee: str, due: str, tag: str, query: str
    ) -> dict:
        ops, where = self.ctx.ops, list.strip()
        if where == "this":
            where = await ops.chat_task_list(chat_of(self.ctx), make=False)
            if not where:  # the chat has no list until a task is put in it
                return {"tasks": [], "count": 0}
        found = ops.find_tasks(
            {
                "list": where,
                "status": status,
                "assignee": assignee_for(self.ctx, assignee),
                "due": due,
                "tag": tag,
                "query": query,
            }
        )
        return {"tasks": found, "count": len(found)}


@node("tasks.get", label="Get Task", category="Tasks", cache=False)
class GetTask(Node):
    """One task: the whole of it, and its title, notes and status."""

    task_id = Input(str, id="id", name="ID", suggest="tasks", description=TASK)
    task = Output("json")
    title = Output(str)
    notes = Output(str)
    status = Output(str)

    @classmethod
    def outside(cls, values: dict[str, Any], outputs: dict[str, Any] | None) -> list[dict]:
        """As List Tasks'."""
        return made_by([(outputs or {}).get("task")], "task")

    def run(self, id: str) -> dict:
        t = self.ctx.ops.get_task(id.strip())
        return {"task": t, "title": t["title"], "notes": t["notes"], "status": t["status"]}


@node("tasks.create", label="Create Task", category="Tasks", side_effects="Creates a task")
class CreateTask(Node):
    """Add a task to a list (the Inbox by default, or in a chat's turn the chat's own list), at
    the end, or under a Parent task as a subtask, with a Status of that list's. Due is a date
    (YYYY-MM-DD) or a date and time (YYYY-MM-DDTHH:MM); Tags are separated by commas. Outputs the
    task and its id."""

    title = Input(str, default="Task", description="What's to be done")
    notes = Input(str, default="", multiline=True, description="Markdown")
    task_list = Input(
        str,
        id="list",
        name="List",
        default="",
        suggest="task_lists",
        description=f"A task list's id or name, from List Task Lists, {THIS}. Empty is the "
        "Inbox, or in a chat's turn the chat's own list: name a list, such as Inbox, to put it "
        "in the user's",
    )
    parent = Input(
        str,
        default="",
        suggest="tasks",
        description="The id of a task to put it under, from List Tasks; leave it empty for none",
    )
    status = Input(
        str,
        default="open",
        suggest="task_statuses",
        description=f"{STATUS}; open, the default, is its first ready to start",
    )
    assignee = Input(str, default="user", suggest="assignees", description=ASSIGNEE)
    due = Input(str, default="", subtype="date", description=DUE)
    priority = Input("enum", options=PRIORITY, default="", description="Empty for none")
    tags = Input(str, default="", description="Separated by commas")
    icon = icon_field()
    icon_colour = icon_colour_field()
    task = Output("json")
    task_id = Output(str, id="id", name="ID")

    async def run(
        self,
        title: str,
        notes: str,
        list: str,
        parent: str,
        status: str,
        assignee: str,
        due: str,
        priority: str,
        tags: str,
        icon: str,
        icon_colour: str,
    ) -> dict:
        ops = self.ctx.ops
        parent = parent.strip()
        where = list.strip() or (ops.get_task(parent)["list"] if parent else "")
        if where == "this" or (not where and self.ctx.chat is not None):
            where = await ops.chat_task_list(chat_of(self.ctx), self.ctx.cause)
        t = ops.create_task(
            {
                "title": title,
                "notes": notes,
                "list": where or None,
                "parent": parent or None,
                "status": status.strip() or "open",
                "assignee": assignee_for(self.ctx, assignee.strip()) or None,
                "due": due.strip() or None,
                "priority": priority or None,
                "tags": tags,
                "icon": icon,
                "icon_colour": icon_colour,
            },
            self.ctx.cause,
        )
        return {"task": t, "id": t["id"]}
