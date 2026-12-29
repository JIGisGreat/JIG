"""Projects and collections in a backup
(docs/library/sharing/importing.md#what-only-a-backup-carries): their records go with the rest of
the user's work, their pointers as they are; their settings' default models go, and their variables
stay behind, as Preferences' do."""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from .. import sharing
from ..projects import Project
from ..projects.records import new_id, record_id
from .base import Invalid, OperationsBase, _first_error


class ProjectBackupOps(OperationsBase):
    def _backup_projects(self) -> dict[str, Any] | None:
        """Every record for a backup, by id, without the variables its settings hold."""
        out: dict[str, Any] = {}
        for p in self.projects.all().values():
            s = p.settings.model_copy(update={"environment": {}, "secret_variables": []})
            out[p.id] = p.model_copy(update={"settings": s}).model_dump(mode="json")
        return out or None

    def _project_unchanged(self, pid: str, raw: Any) -> bool:
        """Whether a backup's record is here already as it is (its variables aside, which a
        backup leaves out): restoring one's own backup leaves it alone, as for other kinds."""
        here = self.projects.get(pid)
        if here is None or not isinstance(raw, dict):
            return False
        try:
            there = Project.model_validate(raw)
        except ValidationError:
            return False

        def bare(p: Project) -> dict[str, Any]:
            s = p.settings.model_copy(update={"environment": {}, "secret_variables": []})
            return p.model_copy(update={"settings": s}).model_dump(mode="json")

        return bare(here) == bare(there)

    def _projects_here(self, docs: dict[str, Any] | None) -> int:
        """How many of a backup's records are here already, by id, and not as they are: a clash,
        counted as one."""
        return sum(
            1
            for pid, raw in (docs or {}).items()
            if self.projects.get(pid) is not None and not self._project_unchanged(pid, raw)
        )

    def _project_known(self, key: str, docs: dict[str, Any] | None) -> bool:
        """Whether a project an imported automation names is here, or among the records the file
        brings (a backup's): one that's neither is the sender's, and it's left out."""
        pid = record_id(key)
        here = self.projects.get(pid)
        return (here is not None and here.type == "project") or pid in (docs or {})

    def _restore_projects(
        self, docs: dict[str, Any], conflict: str, renames: sharing.Renames
    ) -> list[dict[str, str]]:
        """Put a backup's records back. One whose id is here is replaced, skipped, or with Keep
        Both made again under a new id, the collections in it following; one here as it is is left
        alone. A replaced one keeps the variables set here, and any other has none. Its pointers
        follow Keep Both's renames.
        Returns what was written."""
        docs = {pid: d for pid, d in docs.items() if not self._project_unchanged(pid, d)}
        here = {pid for pid in docs if self.projects.get(pid) is not None}
        if conflict == "skip":
            docs = {pid: d for pid, d in docs.items() if pid not in here}
        new = {pid: new_id() for pid in here} if conflict == "keep_both" else {}

        def moved(key: str) -> str:
            kind, _, pid = key.partition(":")
            return f"{kind}:{new[pid]}" if pid in new else key

        ready: list[Project] = []
        for pid, raw in docs.items():
            doc = renames.document(raw) if isinstance(raw, dict) else raw
            try:
                p = Project.model_validate(doc)
            except ValidationError as e:
                raise Invalid(
                    "The project “{pid}” can't be read: {error}",
                    pid=pid,
                    error=_first_error(e),
                ) from e
            was = self.projects.get(pid) if conflict == "replace" else None
            # Its variables stay behind, as export leaves them (QA-10): a replaced one keeps
            # those set here, and a new one has none, whatever the backup holds.
            kept: dict[str, Any] = {"environment": {}, "secret_variables": []}
            if was is not None:
                kept["environment"] = was.settings.environment
                kept["secret_variables"] = was.settings.secret_variables
            settings = p.settings.model_copy(update=kept)
            ready.append(
                p.model_copy(
                    update={
                        "id": new.get(pid, pid),
                        "parents": [moved(k) for k in p.parents],
                        "settings": settings,
                    }
                )
            )
        for p in ready:
            self.projects.put(p)
        return [{"id": p.id, "name": p.name} for p in ready]
