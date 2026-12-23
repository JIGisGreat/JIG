"""A package's documents made ready to write (docs/library/sharing/packages.md): new ids for
Keep Both, the names here kept apart, and each read as its kind's model under its id here."""

from __future__ import annotations

import re
import uuid
from typing import Any

from .. import agents, dashboards, fonts, layouts, names, prompts, sharing, tasks, themes
from ..automations import Automation
from ..document import Workflow
from ..storage import ID_PATTERN
from ..tasks import TaskList
from .base import OperationsBase
from .themes import check_size


class ImportDocumentOps(OperationsBase):
    def _new_id(self, kind: str, taken: set[str]) -> str:
        while True:
            if kind == "workflows":
                new = sharing.free_id(taken)
            elif kind == "tasks":
                new = tasks.new_id()
            else:
                new = uuid.uuid4().hex
            if new not in taken:
                return new

    @staticmethod
    def _numbered_copy_name(here: str, doc: Any) -> str:
        """`here`, the name of the thing an update replaces, when it's the package's own name
        numbered apart by Keep Both ("Greeter.001" for "Greeter"); "" otherwise."""
        name = doc.get("name") if isinstance(doc, dict) else None
        if isinstance(name, str) and re.fullmatch(rf"{re.escape(name.strip())}\.\d+", here):
            return here
        return ""

    def _names(self, kind: str) -> set[str]:
        """The names of what's here of a kind, so Keep Both can give `.001` names."""
        out = set()
        for pid in self._package_ids(kind):
            got = self._package_doc(kind, pid)
            if got:
                out.add(self._summary(kind, pid, got[0])["name"])
        return out

    def _prepared(
        self, kind: str, pid: str, doc: Any, rename: set[str] | None, keep_name: str = ""
    ) -> Any:
        """A document from a package, read as its kind's model under its id here (`pid`), named
        apart from `rename` (the names here) when it's a copy kept beside the one here, or
        under `keep_name`, the name the one it replaces has (an update's, of a Keep Both copy)."""

        def named(name: str) -> str:
            if keep_name:
                return keep_name
            if rename is None:
                return name
            new = names.unique_name(name, rename)
            rename.add(new)
            return new

        if kind in ("prompts", "skills"):
            # Their front matter holds their id, which follows a new one (Keep Both).
            if not isinstance(doc, str):
                raise ValueError("expected the file's text")
            if not ID_PATTERN.fullmatch(pid):
                raise ValueError(f"invalid id {pid!r}")
            if rename is None:
                return (
                    prompts.with_id(doc, pid)
                    if kind == "prompts"
                    else agents.skill_with_id(doc, pid)
                )
            if kind == "prompts":
                meta, body = prompts.parse(doc)
                meta = {"id": pid, **{k: v for k, v in meta.items() if k != "id"}}
                meta["name"] = named(str(meta.get("name") or pid))
                return prompts.text(meta, body.strip())
            meta, body = agents.parse_skill(doc)
            meta = {"id": pid, **{k: v for k, v in meta.items() if k != "id"}}
            meta["name"] = named(str(meta.get("name") or pid))
            return agents.skill_file(meta, body)
        if not isinstance(doc, dict):
            raise ValueError("expected a JSON object")
        if kind == "themes" and self.themes.is_built_in(pid):
            # Only a package made by hand has one; JIG's own are read only, never replaced.
            raise ValueError(f"it has the id of JIG's own theme {pid!r}")
        if kind == "workflows":
            wf = Workflow.model_validate({**doc, "id": pid})
            if rename is None and not keep_name:
                return wf
            name = named(wf.name)
            groups = dict(wf.groups)
            groups[wf.root] = groups[wf.root].model_copy(update={"name": name})
            return wf.model_copy(update={"name": name, "groups": groups})
        if kind == "workspaces":
            ws = sharing.workspace_document({**doc, "id": pid})
            return {**ws, "name": named(ws["name"])}
        model: Any = {
            "agents": agents.Agent,
            "layouts": layouts.Layout,
            "themes": themes.Theme,
            "fonts": fonts.Font,
            "dashboards": dashboards.Dashboard,
            "automations": Automation,
            "tasks": TaskList,
        }[kind]
        thing = model.model_validate({**doc, "id": pid})
        if kind == "themes":
            # Checked as one made here, but for a later JIG's keys, which are kept (H73).
            checked = {k: themes.imported(k, getattr(thing, k)) for k in themes.SECTIONS}
            thing = thing.model_copy(update=checked)
            check_size(thing)
        # A copy of a list gets new task ids, and so does a task whose id another list here has:
        # ids are unique across lists, and one found by its id would be the imported copy.
        ids: dict[str, str] = {}
        if kind == "tasks":
            for t in thing.tasks:
                if rename is not None or ((f := self.tasks.find(t.id)) and f[0].id != pid):
                    ids[t.id] = tasks.new_id()
        if ids:
            moved = [
                t.model_copy(
                    update={
                        "id": ids.get(t.id, t.id),
                        "parent": ids.get(t.parent, t.parent) if t.parent else None,
                        "links": [
                            lk.model_copy(update={"target": ids.get(lk.target, lk.target)})
                            if lk.kind == "task"
                            else lk
                            for lk in t.links
                        ],
                    }
                )
                for t in thing.tasks
            ]
            thing = thing.model_copy(update={"tasks": moved})
        if rename is not None or keep_name:
            thing = thing.model_copy(update={"name": named(thing.name)})
        return thing
