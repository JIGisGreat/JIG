"""Withdrawn defaults: what an earlier version of JIG shipped and this one doesn't, removed at
start-up while it's still exactly as shipped (docs/library/sharing/defaults.md#withdrawn-defaults).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .. import layout_file, sharing
from .base import Cause, OperationsBase


class RetiredOps(OperationsBase):
    def retire_defaults(self) -> None:
        """Delete each withdrawn default whose copy still matches what was seeded, and forget
        what was seeded of it, so one the user changed is theirs from then on. A locked workflow
        is kept, as locking it was the user's choice. Run before the defaults are updated."""
        cause: Cause = {"kind": "jig"}
        removed = 0
        for kind, ids in self.defaults.retired().documents.items():
            seeded = self.defaults.state().get(kind) or {}
            for did in ids:
                was = seeded.get(did)
                if was is None:
                    continue
                if self._retired_unchanged(kind, did, was):
                    self._delete_retired(kind, did, cause)
                    removed += 1
                self.defaults.remember(did, None, kind)
        if removed:
            self._done(f"Removed {removed} defaults this version no longer ships", cause)

    def _retired_unchanged(self, kind: str, did: str, was: str) -> bool:
        if kind == "workflows":
            have = self.store.get(did)
            if have is None or have.get("locked"):
                return False
            try:
                return sharing.fingerprint(have) == was
            except ValueError:
                return False
        have = self._default_doc(kind, did)
        return have is not None and sharing.doc_fingerprint(kind, have) == was

    def _delete_retired(self, kind: str, did: str, cause: Cause) -> None:
        deletes: dict[str, Any] = {
            "workflows": self.delete_workflow,
            "prompts": self.delete_prompt,
            "skills": self.delete_skill,
            "agents": self.delete_agent,
            "automations": self.delete_automation,
            "dashboards": self.delete_dashboard,
            "layouts": self.delete_layout,
            "workspaces": self.delete_workspace,
        }
        deletes[kind](did, cause)

    def retire_catalogues(self) -> None:
        """Delete each withdrawn catalogue while it's at its shipped path, holds no other
        catalogue and nothing is filed in it. Run after the defaults are updated, as an
        unchanged one filed there before moves out."""
        cats = self.library.catalogues()
        filed = {r.get("catalogue") for r in self._resources()}
        for c in self.defaults.retired().catalogues:
            here = next((x for x in cats if x["id"] == c["id"]), None)
            if here is None or here["path"] != c["path"] or here["id"] in filed:
                continue
            if any(x["path"].startswith(f"{here['path']}/") for x in cats):
                continue
            self.delete_catalogue(here["id"], {"kind": "jig"})

    def mend_files_tab(self) -> None:
        """The Files tab an install started with before it opened the files folder pointed at
        `/files`, Docker's files folder. On an install whose files folder is elsewhere and that
        has no `/files`, its File Browser still pointing there is made to open the files folder,
        as the shipped one now does. Nothing else in the window is touched."""
        docker = Path("/files")
        if self.paths.files.resolve() == docker or docker.is_dir():
            return
        layout = layout_file.read(self.paths.layout)
        mended = False
        for ws in layout.get("workspaces") or []:
            if not isinstance(ws, dict) or ws.get("id") != "ws-files":
                continue
            stack = [ws.get("root")]
            while stack:
                node = stack.pop()
                if not isinstance(node, dict):
                    continue
                stack += [node.get("a"), node.get("b")]
                space = (node.get("spaces") or {}).get("files")
                if not isinstance(space, dict) or node.get("type") != "files":
                    continue
                if space.get("path") == "/files":
                    space["path"] = None
                    mended = True
        if mended:
            layout_file.write(self.paths.layout, layout)
