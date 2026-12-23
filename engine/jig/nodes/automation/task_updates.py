"""Task nodes that change tasks (docs/automation/tasks.md#operations-and-nodes): Update Task, and
Update Tasks, which changes many alike as the Tasks editor does a selection, each list written
once however many change."""

from typing import Any

from ...node import Input, Items, Node, Output, node
from ...operations.errors import Invalid
from ..common import FIELDS, changes_with, icon_colour_field, icon_field
from .tasks import ASSIGNEE, DUE, PRIORITY, STATUS, TASK, assignee_for

TASKS = (
    "The tasks: a list of their ids or of the tasks themselves (List Tasks' output), or ids "
    "separated by commas"
)


def task_ids(value: Any) -> list[str]:
    """Tasks as a node is given them: a list of ids or of tasks, or text of ids separated by
    commas or new lines. Each once, in order."""
    if isinstance(value, str):
        value = value.replace(",", "\n").splitlines()
    if isinstance(value, dict):
        value = [value]
    if not isinstance(value, list | tuple):
        raise Invalid("tasks are a list of ids or of tasks, or ids separated by commas")
    ids = (str(v.get("id", "") if isinstance(v, dict) else v).strip() for v in value)
    return list(dict.fromkeys(i for i in ids if i))


def update_fields() -> Items:
    """Update Task's Fields, which Update Tasks shares."""
    return Items(
        fields=[
            Input(str, id="title", default="", description="What's to be done"),
            Input(str, id="notes", default="", multiline=True, description="Markdown"),
            Input(str, id="status", default="open", suggest="task_statuses", description=STATUS),
            Input(str, id="assignee", default="", suggest="assignees", description=ASSIGNEE),
            Input(str, id="due", default="", subtype="date", description=DUE),
            Input(
                "enum", id="priority", options=PRIORITY, default="", description="Empty for none"
            ),
            Input(str, id="tags", default="", description="Separated by commas; empty for none"),
            icon_field(),
            icon_colour_field(),
            Input(
                str,
                id="run",
                name="Workflow",
                default="",
                suggest="assets",
                description="The workflow asset that does it (lib:<workflow>:<group>), from List "
                "Assets; empty for none",
            ),
            Input(
                str,
                id="list",
                default="",
                suggest="task_lists",
                description="A task list's id or name to move it to, from List Task Lists, at the "
                "end; empty leaves it where it is",
            ),
            Input(
                str,
                id="parent",
                default="",
                suggest="tasks",
                description="The id of a task to move it under, from List Tasks; empty for none",
            ),
            Input(
                str,
                id="before",
                default="",
                suggest="tasks",
                description="The id of a task to move it before, from List Tasks; empty leaves its "
                "place",
            ),
        ],
        description=FIELDS,
    )


def task_changes(ctx: Any, changes: Any, fields: dict[str, Any]) -> dict[str, Any]:
    """Update Task's Changes with its Fields' sockets over them, as the operation takes them."""
    changes = changes_with(
        changes, fields, ("run", "list", "parent", "before", "icon", "icon_colour")
    )
    if "run" in fields:
        changes["run"] = {"workflow": changes["run"].strip()} if changes["run"] else None
    if isinstance(changes.get("assignee"), str):
        changes = {**changes, "assignee": assignee_for(ctx, changes["assignee"].strip())}
    return changes


@node("tasks.update", label="Update Task", category="Tasks", side_effects="Changes a task")
class UpdateTask(Node):
    """Change a task: the fields picked as sockets, and Changes, an object of the fields to
    replace: title, notes, status (a status of its list by id or name, or a category: planned,
    open, active, done or cancelled, the list's first in it), assignee (as Create Task's, null
    for nobody), due (a date or a date and time, null for none), priority (low, medium, high,
    critical or null), tags, links, run (a workflow, as {"workflow": key}), inputs, icon (an
    Iconify name) and icon_colour (primary, accent or #rrggbb), the last two null for none.
    `list`, `parent` and `before` (a task id) move it with its subtasks; moved to another list,
    it keeps its status by id, else by name, else takes its category's first there. Outputs the
    task and its id."""

    task_id = Input(str, id="id", name="ID", suggest="tasks", description=TASK)
    changes = Input(
        "json",
        default={},
        description="An object of the fields to set, as the node's description lists them",
    )
    fields = update_fields()
    task = Output("json")
    task_id_out = Output(str, id="id", name="ID")

    def run(self, id: str, changes: Any, fields: dict[str, Any]) -> dict:
        changes = task_changes(self.ctx, changes, fields)
        return {
            "task": self.ctx.ops.update_task(id.strip(), changes, self.ctx.cause),
            "id": id.strip(),
        }


@node("tasks.update_many", label="Update Tasks", category="Tasks", side_effects="Changes tasks")
class UpdateTasks(Node):
    """Change many tasks alike, as Update Task changes one: the fields picked as sockets, and
    Changes, an object of the fields to replace: title, notes, status (a status of each one's
    list by id or name, or a category, the list's first in it), assignee (as Create Task's, null
    for nobody), due (a date or a date and time, null for none), priority (low, medium, high,
    critical or null), tags, links, run (a workflow, as {"workflow": key}), inputs, icon and
    icon_colour. `list`, `parent` and `before` (a task id) move them, each with its subtasks, in
    the order they're given. Outputs the tasks as they're left and their ids."""

    tasks_in = Input("json", id="tasks", name="Tasks", default=[], description=TASKS)
    changes = Input(
        "json",
        default={},
        description="An object of the fields to set, as the node's description lists them",
    )
    fields = update_fields()
    tasks_out = Output("json", id="tasks", name="Tasks")
    ids = Output("json", id="ids", name="IDs")

    def run(self, tasks: Any, changes: Any, fields: dict[str, Any]) -> dict:
        ids = task_ids(tasks)
        each = task_changes(self.ctx, changes, fields)
        done = self.ctx.ops.update_tasks([{**each, "id": i} for i in ids], self.ctx.cause)
        return {"tasks": done, "ids": [t["id"] for t in done]}
