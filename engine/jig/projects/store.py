"""`ProjectStore`: projects and collections, a file each in `data/projects/`, written by hand
so kept as files (docs/library/projects.md#what-a-project-is). Read from disk each time: there
are few, and a file changed by hand is seen at once."""

from __future__ import annotations

from pathlib import Path

from pydantic import ValidationError

from ..names import unique_name
from ..storage import ID_PATTERN, read_json, write_json
from .records import Project, record_id


class ProjectStore:
    def __init__(self, folder: Path):
        self.folder = folder

    def _path(self, pid: str) -> Path:
        if not ID_PATTERN.fullmatch(pid):
            raise ValueError(f"invalid project id {pid!r}")
        return self.folder / f"{pid}.json"

    def all(self) -> dict[str, Project]:
        """Every readable record, by id."""
        out: dict[str, Project] = {}
        if not self.folder.is_dir():
            return out
        for path in sorted(self.folder.glob("*.json")):
            try:
                p = Project.model_validate(read_json(path))
            except (ValidationError, ValueError):
                continue
            if p.id == path.stem:
                out[p.id] = p
        return out

    def free_name(self, name: str, kind: str) -> str:
        """`name`, numbered as Blender numbers them if another of `kind` has it: a second
        "Project" is "Project.001" (docs/library/projects.md#being-in-a-project)."""
        return unique_name(name, {q.name for q in self.all().values() if q.type == kind})

    def get(self, ref: str) -> Project | None:
        """A record by its key (`project:<id>`, `collection:<id>`) or id."""
        try:
            path = self._path(record_id(ref))
        except ValueError:
            return None
        try:
            return Project.model_validate(read_json(path)) if path.is_file() else None
        except (ValidationError, ValueError):
            return None

    def updated(self, pid: str) -> float | None:
        try:
            return self._path(pid).stat().st_mtime
        except (OSError, ValueError):
            return None

    def put(self, p: Project) -> None:
        write_json(self._path(p.id), p.model_dump(mode="json"))

    def delete(self, pid: str) -> bool:
        path = self._path(pid)
        if not path.is_file():
            return False
        path.unlink()
        return True
