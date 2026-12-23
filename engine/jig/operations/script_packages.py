"""Python Scripts' files in packages (docs/library/sharing/packages.md#scripts-carried): an export
carries each File mode Python Script's file and the local modules it imports under
`scripts/<folder>/`, its Script naming that place in the files folder; an import puts them there, in
a free folder beside it when something else is, never over what's here."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from .. import files, sharing
from ..sharing import carried_scripts as carried
from .base import Cause, OperationsBase


class ScriptPackageOps(OperationsBase):
    def _package_scripts(
        self, c: dict[str, Any], found: dict[str, sharing.Source]
    ) -> tuple[dict[str, Any], dict[str, sharing.Source], list[str]]:
        """A package's contents with its Python Scripts' files (`carried.carry`), and what
        can't go, in words."""
        if not c["workflows"]:
            return c, found, []
        wfs, scripts, left = carried.carry(
            c["workflows"], lambda p: files.resolve(self.paths.files, p)
        )
        return {**c, "workflows": wfs}, {**found, **scripts}, left

    def _placed_scripts(
        self, c: dict[str, Any], found: Mapping[str, Any]
    ) -> tuple[dict[str, Any], dict[str, str]]:
        """A package's contents with each carried script's Script naming where it'll be in the
        files folder, and each folder's place by its name in the package (`carried.placed`)."""
        if not carried.folders_in(found):
            return c, {}
        wfs, moved = carried.placed(c["workflows"], found, self._scripts_folder())
        return {**c, "workflows": wfs}, moved

    def _scripts_folder(self) -> Path:
        return self.paths.files / carried.SCRIPTS.rstrip("/")

    def _import_scripts(
        self,
        found: Mapping[str, Any],
        moved: Mapping[str, str],
        written: Mapping[str, Any],
        cause: Cause | None,
    ) -> int:
        """Put the scripts the `written` workflows name in the files folder, each folder in the
        place `_placed_scripts` chose; one that's there already holds the same files. How many
        files were written."""
        wanted = carried.used(written)
        here = self._scripts_folder()
        put: list[Path] = []
        count = 0
        for name, names in sorted(carried.folders_in(found).items()):
            place = moved.get(name, name)
            target = here / place
            if place not in wanted or target.exists() or target.is_symlink():
                continue
            self._keep_out(cause, target)
            with self._fs():
                for f in names:
                    dest = target / f
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    sharing.save_file(found, f"{carried.SCRIPTS}{name}/{f}", dest)
            put.append(target)
            count += len(names)
        if put:
            where = ", ".join(str(p) for p in put)
            self._files_changed(f"Put the scripts a package carries in {where}", cause, *put)
        return count
