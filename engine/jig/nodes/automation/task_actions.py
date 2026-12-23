"""Task nodes that act on one task (docs/automation/tasks.md#operations-and-nodes): completing,
deleting and running it (and deleting many), through the same operations as the Tasks editor."""

from typing import Any

from ...messages import Message
from ...node import Input, Node, Output, node
from ...operations.errors import Failed
from .task_updates import TASKS, task_ids
from .tasks import TASK


@node("tasks.complete", label="Complete Task", category="Tasks", side_effects="Completes a task")
class CompleteTask(Node):
    """Mark a task done. The note goes in its history, beside who completed it. Outputs the
    task and its id."""

    task_id = Input(str, id="id", name="ID", suggest="tasks", description=TASK)
    note = Input(
        str,
        default="",
        multiline=True,
        description="How or why it was done, for its history; empty for none",
    )
    task = Output("json")
    task_id_out = Output(str, id="id", name="ID")

    def run(self, id: str, note: str) -> dict:
        id = id.strip()
        return {"task": self.ctx.ops.complete_task(id, note, self.ctx.cause), "id": id}


@node("tasks.delete", label="Delete Task", category="Tasks", side_effects="Deletes a task")
class DeleteTask(Node):
    """Delete a task and its subtasks. Outputs its id."""

    task_id = Input(str, id="id", name="ID", suggest="tasks", description=TASK)
    deleted = Output(str, id="id", name="ID")

    def run(self, id: str) -> dict:
        self.ctx.ops.delete_task(id.strip(), self.ctx.cause)
        return {"id": id.strip()}


@node("tasks.delete_many", label="Delete Tasks", category="Tasks", side_effects="Deletes tasks")
class DeleteTasks(Node):
    """Delete many tasks and their subtasks. Outputs the ids of every task deleted, subtasks
    too."""

    tasks_in = Input("json", id="tasks", name="Tasks", default=[], description=TASKS)
    ids = Output("json", id="ids", name="IDs")

    def run(self, tasks: Any) -> dict:
        return {"ids": self.ctx.ops.delete_tasks(task_ids(tasks), self.ctx.cause)}


@node("tasks.run", label="Run Task", category="Tasks", side_effects="Starts a run")
class RunTask(Node):
    """Run the workflow that does a task, as its Run button does: a separate run, with the
    inputs the task gives it. Outputs the new run's id; fails if it can't start."""

    task_id = Input(str, id="id", name="ID", suggest="tasks", description=TASK)
    run_id = Output(str, id="run", name="Run")

    def run(self, id: str) -> dict:
        started = self.ctx.ops.run_task(id.strip(), self.ctx.cause)
        if not started.get("run"):
            if started.get("error"):
                raise Failed(Message.taken(started["error"], started.get("error_said")))
            raise Failed("it didn't run")
        return {"run": started["run"]}
