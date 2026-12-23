"""A package's documents and catalogues, checked for the shape a reader can walk, so one that's
malformed is refused as unreadable when it's opened rather than failing later
(docs/library/sharing/importing.md)."""

from __future__ import annotations

from typing import Any

from ..catalogues import clean_path
from ..storage import ID_PATTERN
from .kinds import PackageError


def check_catalogues(cats: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The catalogues, each with an id JIG gives (or none, for one made on arrival) and a path
    that names something."""
    for c in cats:
        cid, path = c.get("id"), c.get("path")
        if cid is not None and not (isinstance(cid, str) and ID_PATTERN.fullmatch(cid)):
            raise PackageError("a catalogue in it has an id JIG doesn't give")
        if not isinstance(path, str):
            raise PackageError("a catalogue in it has no name")
        try:
            clean_path(path)
        except ValueError as e:
            raise PackageError("a catalogue in it has no name") from e
    return cats


def check_workflow(doc: Any, pid: str) -> None:
    """A workflow's groups are a table of tables, and each group's nodes and links lists of
    tables, as migrating and reading it walk them."""
    if not isinstance(doc, dict):
        return  # reported where it's read ("expected a JSON object")
    groups = doc.get("groups")
    bad = groups is not None and (
        not isinstance(groups, dict) or not all(isinstance(g, dict) for g in groups.values())
    )
    if not bad and groups:
        for g in groups.values():
            for part in ("nodes", "links"):
                v = g.get(part)
                if v is not None and not (
                    isinstance(v, list) and all(isinstance(x, dict) for x in v)
                ):
                    bad = True
    if bad:
        raise PackageError("the workflow {id} isn't readable", id=repr(pid[:80]))
