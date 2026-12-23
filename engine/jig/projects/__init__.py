"""Projects and collections (docs/library/projects.md): `records.py` the record and its pointers
worked on as data, `store.py` the files. `Operations` holds the operations over them
(`operations/projects.py`)."""

from .records import (
    KINDS,
    Kind,
    Project,
    ancestors,
    children,
    descendants,
    inside,
    is_key,
    key_kind,
    project_key,
    projects_of,
    record_id,
    with_move,
)
from .settings import Overrides, ProjectSettings, engine_only
from .store import ProjectStore

__all__ = [
    "KINDS",
    "Kind",
    "Overrides",
    "Project",
    "ProjectSettings",
    "ProjectStore",
    "ancestors",
    "descendants",
    "engine_only",
    "inside",
    "is_key",
    "key_kind",
    "project_key",
    "children",
    "projects_of",
    "record_id",
    "with_move",
]
