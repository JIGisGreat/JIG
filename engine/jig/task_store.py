"""The task lists in memory, each written to its own file, `data/tasks/<list id>.json`, whenever
it changes (docs/automation/tasks.md#model). Each task's text is kept from its list's last write
and used again while the task is the same object, so a change to one task of thousands writes the
file without making the others' text again."""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path

from pydantic import ValidationError

from .messages import Value, reason
from .storage import ID_PATTERN, write_atomic
from .tasks import INBOX, Task, TaskList, message

# A task's text in its list's file: a JSON object two levels in, under the list's "tasks".
_INSIDE = "\n    "


def _task_text(t: Task) -> str:
    return "    " + json.dumps(t.dump(), indent=2, ensure_ascii=False).replace("\n", _INSIDE)


class TaskStore:
    """The task lists, in memory, each written to its own file when it changes. Tasks are never
    changed in place but replaced (`model_copy`), so a task that's the same object as when its
    list was last written has the same text."""

    def __init__(self, folder: Path):
        self.folder = folder
        self.lists: dict[str, TaskList] = {}
        self.broken: dict[str, Value] = {}  # files that can't be read: id -> why
        # Each list's tasks as last written, by id: the task and its text in the file.
        self._texts: dict[str, dict[str, tuple[Task, str]]] = {}
        self.load()

    def _path(self, list_id: str) -> Path:
        if not ID_PATTERN.fullmatch(list_id):
            raise ValueError(f"invalid list id {list_id!r}")
        return self.folder / f"{list_id}.json"

    def load(self) -> None:
        self.lists.clear()
        self.broken.clear()
        self._texts.clear()
        if self.folder.is_dir():
            for path in sorted(self.folder.glob("*.json")):
                try:
                    lst = TaskList.model_validate({**json.loads(path.read_text()), "id": path.stem})
                except (OSError, ValueError) as e:
                    why = message(e) if isinstance(e, ValidationError) else reason(e)
                    self.broken[path.stem] = why
                    continue
                self.lists[lst.id] = lst
        if INBOX not in self.lists and INBOX not in self.broken:
            self.lists[INBOX] = TaskList(id=INBOX, name="Inbox")

    def save(self, lst: TaskList) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        path = self._path(lst.id)
        write_atomic(path, self._text(lst))
        self.lists[lst.id] = lst
        self.broken.pop(lst.id, None)

    def _text(self, lst: TaskList) -> str:
        """The list's file, as `json.dumps(lst.dump(), indent=2)` writes it, the text of each task
        unchanged since the last write used again."""
        was = self._texts.get(lst.id, {})
        texts: dict[str, tuple[Task, str]] = {}
        body: list[str] = []
        for t in lst.tasks:
            kept = was.get(t.id)
            if kept is None or kept[0] is not t:
                kept = (t, _task_text(t))
            texts[t.id] = kept
            body.append(kept[1])
        self._texts[lst.id] = texts
        head = json.dumps({**lst.dump(tasks=False), "tasks": []}, indent=2, ensure_ascii=False)
        if not body:
            return head
        # Its tasks come last, so the head ends `"tasks": []` and the brace that closes it.
        return head[: -len("[]\n}")] + "[\n" + ",\n".join(body) + "\n  ]\n}"

    def delete(self, list_id: str) -> None:
        self._path(list_id).unlink(missing_ok=True)
        self.lists.pop(list_id, None)
        self.broken.pop(list_id, None)
        self._texts.pop(list_id, None)

    def ordered(self) -> list[TaskList]:
        """The Inbox, then the user's lists by name, then chats' lists by name."""
        rest = [x for x in self.lists.values() if x.id != INBOX]
        rest.sort(key=lambda x: (bool(x.chat), x.name.lower()))
        inbox = self.lists.get(INBOX)
        return [inbox, *rest] if inbox else rest

    def of_chat(self, chat_id: str) -> TaskList | None:
        """A chat's list, if it has one."""
        return next((x for x in self.lists.values() if x.chat == chat_id), None)

    def find(self, task_id: str) -> tuple[TaskList, Task] | None:
        found = ((lst, t) for lst in self.lists.values() for t in lst.tasks if t.id == task_id)
        return next(found, None)

    def all(self) -> Iterable[tuple[TaskList, Task]]:
        for lst in self.ordered():
            for t, _ in lst.tree():
                yield lst, t
