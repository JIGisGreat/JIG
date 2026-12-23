"""The Imports list (docs/library/sharing/importing.md#the-imports-list): every import but a backup
recorded in `data/imports/<id>/`, with the file as imported, its things as they arrived and what
Replace overwrote, each kept as a package; their states worked out as duplicates are; and Reset,
Remove and Forget, which put things back through `import_package`.

    import.json      when, the file's name and fingerprint, the rule and Keep ticks, the things
                     added or replaced (`kind`, `id` here, `was`, its id in the file), the
                     catalogues added, the author's `package` (id and version) and who signed
                     it (`signer`), which an update is checked against (`updates.py`),
                     and `separate` when it was imported beside an earlier import of that
                     package rather than updating it
    original.jig     the file as imported (.json or .md for those)
    arrived.jig      what was written, as it arrived
    replaced.jig     what Replace overwrote, as it was
"""

from __future__ import annotations

import contextlib
import inspect
import re
import shutil
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .. import files, sharing
from ..storage import read_json, write_json
from .base import Cause, Invalid, Locked, NotFound, OperationsBase

IMPORT_ID = re.compile(r"[0-9a-f]{32}")
RECORD = "import.json"
ARRIVED = "arrived.jig"
REPLACED = "replaced.jig"


def _ref(kind: str, pid: str) -> str:
    """How a thing in an import is named: its kind's folder and its id, as in a package."""
    return f"{kind}/{pid}"


class ImportListOps(OperationsBase):
    # ── Recording an import (from `import_package`) ──────────────────────────

    def _snapshot(self, things: list[tuple[str, str]] | set[tuple[str, str]]) -> sharing.Package:
        """Things here, as a package carries them, to keep."""
        c = sharing.empty_contents()
        found: dict[str, sharing.Source] = {}
        for kind, pid in sorted(things):
            got = self._package_doc(kind, pid)
            if got is not None:
                c[kind][pid] = got[0]
                found.update(got[1])
        return self._package("", "Import", "", c, found)

    def _record_start(self, replacing: set[tuple[str, str]]) -> Path:
        """A new import's folder, with what Replace is about to overwrite kept in it."""
        folder = self.paths.imports / uuid.uuid4().hex
        folder.mkdir(parents=True)
        if replacing:
            sharing.write_zip(folder / REPLACED, self._snapshot(replacing))
        return folder

    @staticmethod
    def _record_drop(folder: Path | None) -> None:
        """An import that failed isn't listed."""
        if folder is not None:
            files.remove(folder)

    def _record_finish(
        self,
        folder: Path,
        opened: sharing.Package,
        arrived: list[tuple[str, str]],
        replacing: set[tuple[str, str]],
        ticks: dict[str, Any],
        file_name: str,
        catalogues: list[str],
        was: dict[tuple[str, str], str] | None = None,
    ) -> None:
        """Keep the file as imported and what was written, then the record that lists it."""
        kept = self._snapshot(arrived)
        sharing.write_zip(folder / ARRIVED, kept)
        original = opened.original
        suffix = ".jig" if opened.zip else ".md" if opened.format == sharing.PROMPT else ".json"
        target = folder / f"original{suffix}"
        if isinstance(original, Path):
            shutil.copyfile(original, target)
        elif original is not None:
            target.write_bytes(original)
        file_name = file_name or opened.name
        made = sharing.release_of(opened.meta)
        # Imported beside an earlier import of the package (Import Separately), not its update.
        separate = bool(made and self._imports_of(made["id"]))
        things = []
        for kind, pid in arrived:
            doc = kept.contents[kind].get(pid)
            name = self._summary(kind, pid, doc)["name"] if doc is not None else pid
            replaced = (kind, pid) in replacing
            old = (was or {}).get((kind, pid), pid)
            things.append(
                {"kind": kind, "id": pid, "was": old, "name": name, "replaced": replaced}
            )  # fmt: skip
        record = {
            "id": folder.name,
            "when": datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"),
            "name": file_name or str(opened.meta.get("name") or "") or things[0]["name"],
            "file": target.name if target.exists() else "",
            "fingerprint": opened.fingerprint,
            "kind": str(opened.meta.get("kind") or ""),
            **ticks,
            "things": things,
            "catalogues": catalogues,
            **({"package": made} if made else {}),
            **({"separate": True} if separate else {}),
        }
        write_json(folder / RECORD, record)
        self._changed("imports")

    # ── The list ───────────────────────────────────────────────────────────────

    def _import(self, import_id: str) -> tuple[Path, dict[str, Any]]:
        if not IMPORT_ID.fullmatch(str(import_id)):
            raise Invalid("no import {import_id}", import_id=repr(import_id))
        folder = self.paths.imports / import_id
        record = read_json(folder / RECORD)
        if not record:
            raise NotFound("no import {import_id}", import_id=repr(import_id))
        return folder, record

    def _imports_of(self, package_id: str) -> list[tuple[Path, dict[str, Any]]]:
        """The imports of the package with this id, and their records, newest first."""
        root, out = self.paths.imports, []
        for folder in root.iterdir() if root.is_dir() else ():
            record = read_json(folder / RECORD) if IMPORT_ID.fullmatch(folder.name) else None
            if record and (record.get("package") or {}).get("id") == package_id:
                out.append((folder, record))
        return sorted(out, key=lambda x: str(x[1].get("when")), reverse=True)

    def _states(
        self, folder: Path, record: dict[str, Any], listed: dict[str, Any]
    ) -> list[dict[str, Any]]:
        """Each thing in an import and its state: "unchanged" since it arrived, "changed", or
        "removed" (docs/library/sharing/importing.md#the-imports-list)."""
        out = []
        try:
            pkg = sharing.open_file(folder / ARRIVED)
        except (sharing.PackageError, OSError):
            pkg = None
        with pkg or contextlib.nullcontext():
            for t in record.get("things") or []:
                kind, pid = str(t["kind"]), str(t["id"])
                doc = pkg.contents[kind].get(pid) if pkg else None
                here = self._here(kind, pid, listed)
                if here is None:
                    state = "removed"
                elif doc is not None and pkg and self._unchanged(kind, pid, doc, pkg.files, listed):
                    state = "unchanged"
                else:
                    state = "changed"
                out.append(
                    {
                        "ref": _ref(kind, pid),
                        "kind": sharing.SINGULAR[kind],
                        "id": pid,
                        "name": t.get("name") or pid,
                        "replaced": bool(t.get("replaced")),
                        "state": state,
                        **({"locked": True} if here and here.get("locked") else {}),
                    }
                )
        return out

    def _info(self, folder: Path, record: dict[str, Any], listed: dict[str, Any]) -> dict[str, Any]:
        size = sum(f.stat().st_size for f in folder.iterdir() if f.is_file())
        keys = ("id", "when", "name", "fingerprint", "kind", "conflict")
        return {
            **{k: record.get(k) for k in keys},
            "keep_automations": bool(record.get("keep_automations")),
            "keep_approvals": bool(record.get("keep_approvals")),
            "size": size,
            "package": record.get("package"),
            "signer": record.get("signer"),
            "updated_from": record.get("updated_from"),
            "separate": bool(record.get("separate")),
            "things": self._states(folder, record, listed),
        }

    def list_imports(self) -> list[dict[str, Any]]:
        """The Imports list, newest first: each import, its size (the copies it keeps too), and
        its things with their states."""
        root = self.paths.imports
        if not root.is_dir():
            return []
        listed = self._here_index()
        out = []
        for folder in root.iterdir():
            record = read_json(folder / RECORD) if IMPORT_ID.fullmatch(folder.name) else None
            if record:
                out.append(self._info(folder, record, listed))
        return sorted(out, key=lambda i: str(i["when"]), reverse=True)

    def get_import(self, import_id: str) -> dict[str, Any]:
        """One import, as listed, with what else here uses each of its things (`used_by`): what
        Remove would leave with something missing."""
        folder, record = self._import(import_id)
        info = self._info(folder, record, self._here_index())
        own = {(str(t["kind"]), str(t["id"])) for t in record.get("things") or []}
        users = self._users(own)
        for t, r in zip(info["things"], record.get("things") or [], strict=True):
            t["used_by"] = users.get((str(r["kind"]), str(r["id"])), [])
        return info

    def _users(self, wanted: set[tuple[str, str]]) -> dict[tuple[str, str], list[dict[str, Any]]]:
        """What here names each of `wanted` by key, besides `wanted` themselves."""
        out: dict[tuple[str, str], list[dict[str, Any]]] = {}
        for (kind, pid), doc in self._here_docs(wanted).items():
            for used in sharing.references(doc) & wanted:
                name = self._summary(kind, pid, doc)["name"]
                out.setdefault(used, []).append(
                    {"kind": sharing.SINGULAR[kind], "id": pid, "name": name}
                )
        return out

    # ── Reset, Remove and Forget ───────────────────────────────────────────────

    async def reset_import(
        self, import_id: str, things: list[str] | None = None, cause: Cause | None = None
    ) -> dict[str, Any]:
        """Bring an import's things (`things`, by ref, `<kind>/<id>`; all when empty) back as
        they arrived, under the import's Keep ticks: automations off, Never Ask reset and what
        here runs them changed unless the import kept them, and one removed since added again. A
        locked workflow is left, and listed as skipped."""
        folder, record = self._import(import_id)
        refs = {_ref(str(t["kind"]), str(t["id"])) for t in record.get("things") or []}
        wanted = {r.strip() for r in things or [] if r.strip()} or refs
        if unknown := sorted(wanted - refs):
            raise Invalid("the import has no {words}", words=sharing.words(unknown))
        with sharing.open_file(folder / ARRIVED) as pkg:
            c = sharing.empty_contents()
            for kind in sharing.DOCUMENT_KINDS:
                c[kind] = {p: d for p, d in pkg.contents[kind].items() if _ref(kind, p) in wanted}
            own = tuple(f"{r}/" for r in wanted)
            # Unread: a file is copied a piece at a time, as at import.
            found = sharing.only(pkg.files, [p for p in pkg.files if p.startswith(own)])
            sub = sharing.Package(sharing.PACKAGE, {}, c, found)
            # As at import: what was kept is kept, and what here runs these is changed again.
            done = await self.import_package(
                sub, "replace", cause,
                keep_automations=bool(record.get("keep_automations")),
                keep_approvals=bool(record.get("keep_approvals")),
                record=False, done=f"Reset from the import “{record.get('name')}”:",
                allow_untrusted=True,  # its own copy, of an import already let in
            )  # fmt: skip
        return {
            "reset": [t for v in done["imported"].values() for t in v],
            "skipped": done["skipped"],
            "unchanged": done["unchanged"],
        }

    async def _delete_thing(self, kind: str, pid: str, cause: Cause | None) -> None:
        delete: Any = {
            "workflows": self.delete_workflow,
            "prompts": self.delete_prompt,
            "skills": self.delete_skill,
            "agents": self.delete_agent,
            "themes": self.delete_theme,
            "fonts": self.delete_font,
            "layouts": self.delete_layout,
            "dashboards": self.delete_dashboard,
            "automations": self.delete_automation,
            "tasks": self.delete_task_list,
            "workspaces": self.delete_workspace,
        }[kind]
        if inspect.isawaitable(done := delete(pid, cause)):  # a task list's, sent first
            await done

    async def remove_import(self, import_id: str, cause: Cause | None = None) -> dict[str, Any]:
        """Undo an import: delete what it added, put back what it replaced as it was, and delete
        the catalogues it added that are left empty; then forget it. A locked workflow it added
        is left, and listed as kept. Changes since are lost: ask first."""
        folder, record = self._import(import_id)
        removed: list[dict[str, Any]] = []
        kept: list[dict[str, Any]] = []
        for t in record.get("things") or []:
            kind, pid = str(t["kind"]), str(t["id"])
            if t.get("replaced"):
                continue
            entry = {"kind": sharing.SINGULAR[kind], "id": pid, "name": t.get("name") or pid}
            try:
                await self._delete_thing(kind, pid, cause)
            except Locked:
                kept.append({**entry, "why": "it's locked"})
                continue
            except Invalid as e:  # The Inbox, say: it stays.
                kept.append({**entry, "why": str(e)})
                continue
            except NotFound:
                continue  # Gone already.
            removed.append(entry)
        put_back: list[dict[str, Any]] = []
        if (folder / REPLACED).is_file():
            with sharing.open_file(folder / REPLACED) as pkg:
                done = await self.import_package(
                    pkg, "replace", cause, keep_automations=True, keep_approvals=True,
                    record=False, done="Put back what an import replaced:",
                    allow_untrusted=True,  # what was here, as it was
                )  # fmt: skip
            put_back = [t for v in done["imported"].values() for t in v]
            kept += done["skipped"]
        cats = self._empty_catalogues([str(c) for c in record.get("catalogues") or []])
        for cid in cats:
            with contextlib.suppress(NotFound, Invalid):
                self.delete_catalogue(cid, cause)
        files.remove(folder)
        self._done(f"Removed the import “{record.get('name')}”", cause)
        self._changed("imports")
        return {"removed": removed, "put_back": put_back, "kept": kept, "catalogues": cats}

    def _empty_catalogues(self, ids: list[str]) -> list[str]:
        """Of these catalogues, those with nothing filed in them or in any inside them."""
        cats = {c["id"]: c["path"] for c in self.library.catalogues()}
        used = {cats.get(r.get("catalogue") or "") for r in self.list_resources()} - {None}
        out = []
        for cid in ids:
            path = cats.get(cid)
            if path and not any(u == path or str(u).startswith(f"{path}/") for u in used):
                out.append(cid)
        return out

    def forget_import(self, import_id: str, cause: Cause | None = None) -> str:
        """Drop an import's record and copies, leaving its things as ordinary saved
        documents."""
        folder, record = self._import(import_id)
        files.remove(folder)
        self._done(f"Forgot the import “{record.get('name')}”", cause)
        self._changed("imports")
        return import_id
