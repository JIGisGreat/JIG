"""Task lists kept as files, one each (docs/automation/tasks.md#model)."""

from __future__ import annotations

import json

from jig.task_statuses import DEFAULT
from jig.task_store import TaskStore
from jig.tasks import Task, TaskList


def test_the_inbox_is_always_there_and_unreadable_lists_are_left_alone(tmp_path):
    (tmp_path / "bad.json").write_text("{nope")
    store = TaskStore(tmp_path)
    assert [x.id for x in store.ordered()] == ["inbox"] and "bad" in store.broken


def test_a_lists_file_is_its_json_with_each_tasks_text_kept_until_it_changes(tmp_path):
    """The file is `json.dumps(lst.dump(), indent=2)` to the byte, the text of a task that's the
    same object as when it was last written used again (QA-155)."""
    store = TaskStore(tmp_path)
    path = tmp_path / "work.json"

    def written(lst: TaskList) -> str:
        store.save(lst)
        assert path.read_text() == json.dumps(lst.dump(), indent=2, ensure_ascii=False)
        return path.read_text()

    empty = TaskList(id="work", name="Work", icon="lucide:star", statuses=list(DEFAULT))
    written(empty)
    a = Task(title="Café “déjà”", tags=["x"], notes="two\nlines", links=[])
    b = Task(title="B", parent=a.id, due="2026-10-06T17:00", priority="high")
    lst = empty.model_copy(update={"tasks": [a, b]})
    written(lst)
    assert store._texts["work"][a.id][0] is a
    kept = store._texts["work"][b.id][1]
    changed = a.model_copy(update={"title": "A"})
    written(lst.model_copy(update={"tasks": [changed, b]}))
    assert store._texts["work"][b.id][1] is kept and store._texts["work"][a.id][0] is changed
    assert json.loads(path.read_text())["tasks"][0]["title"] == "A"
    written(lst.model_copy(update={"tasks": [b]}))
    assert list(store._texts["work"]) == [b.id]
    assert TaskStore(tmp_path).lists["work"].dump() == lst.model_copy(update={"tasks": [b]}).dump()
