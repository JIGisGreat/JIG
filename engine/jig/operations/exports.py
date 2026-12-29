"""Exporting packages, backups, files and prompts (docs/library/sharing/packages.md)."""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from .. import (
    files,
    prompts,
    sharing,
)
from ..storage import read_json
from .base import Cause, Invalid, NotFound, OperationsBase


class ExportOps(OperationsBase):
    # ── Exporting (docs/library/sharing/packages.md) ──────────────────────────
    def export_package(
        self,
        workflows: list[str] | None = None,
        *,
        items: list[str] | None = None,
        kind: str = "",
        include_links: bool = True,
        local: bool = False,
        workspaces: list[dict[str, Any]] | None = None,
        name: str = "",
        description: str = "",
        backgrounds: bool = True,
        tool_catalogues: bool = False,
        version: str = "",
        package_id: str = "",
    ) -> sharing.Package:
        """A package of saved workflows and other things by key (`items`), with what they use
        (or, `local`, workflows with their links copied in), and workspaces, without their
        editors' content view state or the secrets typed on nodes, which its manifest lists
        (docs/library/sharing/exporting.md#what-exports-leave-out). A shared
        package (`kind` "share") takes assets, each with its description, author and licence, and
        automations (`automation:<id>`), and always carries what they use; an automation goes
        without what names this install's things (`sharing.shared_automation`). Background
        pictures go too unless `backgrounds` is off; the workflows in the catalogues tool entries
        name only with `tool_catalogues`. With `version`, the author's, it carries that and an id,
        `package_id` or its name's, so a later version updates what this one brought
        (docs/library/sharing/versions.md). Written with `export_file`, a single workflow too."""
        if kind not in ("", "share"):
            raise Invalid("a package to export is shared or not, not {kind}", kind=repr(kind))
        keys = [k.strip() for k in items or [] if k.strip()]
        wanted = [("workflows", w.strip()) for w in workflows or [] if w.strip()]
        for key in keys:
            ref = sharing.item_reference(key)
            if ref is None or ref[0] not in sharing.SHARED_KINDS:
                raise Invalid("{key} isn't something a package can carry", key=repr(key))
            wanted.append(ref)
        if kind == "share":
            if not keys:
                raise Invalid("choose the assets to share")
            if workflows:
                raise Invalid("a shared package takes assets, by key")
            if problems := self.share_problems(keys):
                raise Invalid(
                    "Not ready to share: "
                    + "; ".join(f"“{p['name']}”: {p['why']}" for p in problems)
                )
        if not wanted and not workspaces:
            raise Invalid("there's nothing to export")
        if local:
            if any(k != "workflows" for k, _ in wanted):
                raise Invalid("only workflows can be made local")
            c = sharing.empty_contents()
            for _, wid in wanted:
                wf = self.library.load(wid)
                if wf is None:
                    raise NotFound("no saved workflow {wid}", wid=repr(wid))
                try:
                    wf = sharing.make_local(self.library, wf.model_copy(update={"locked": False}))
                except sharing.PackageError as e:
                    raise Invalid(str(e)) from e
                c["workflows"][wf.id] = wf.dump()
            found: dict[str, sharing.Source] = {}
        else:
            follow = include_links or kind == "share"
            c, found = self._gather(wanted, follow, catalogues=tool_catalogues)
        # An automation names this install's calendars, accounts, sites, folders and project,
        # which aren't the receiver's
        # (docs/library/sharing/exporting.md#automations-in-a-shared-package).
        behind: list[dict[str, Any]] = []
        for pid, doc in c["automations"].items():
            out = c["automations"][pid] = sharing.shared_automation(doc, self.paths.files)
            if what := sharing.left_behind(doc, out):
                behind.append({"name": out.get("name") or pid, "what": what})
        try:
            # The window's, beside the saved ones `items` names.
            c["workspaces"] |= {
                w["id"]: sharing.workspace_document({**w, **sharing.layout_without_content(w)})
                for w in workspaces or []
            }
        except sharing.PackageError as e:
            raise Invalid(str(e)) from e
        c, found = self._backgrounds(c, found, backgrounds)
        found = self._package_previews(c, found)
        found = self._package_images(c, found)
        c, found, not_carried = self._package_scripts(c, found)
        c, left_out = sharing.without_secrets(c, self._secret_inputs, self._walk_role)
        docs = [d for k in sharing.DOCUMENT_KINDS for d in c[k].values()]
        if not name:
            single = docs[0] if len(docs) == 1 else None
            name = single.get("name", "Package") if isinstance(single, dict) else "Package"
        try:
            made = sharing.release(name, package_id, version)
        except sharing.PackageError as e:
            raise Invalid(str(e)) from e
        pkg = self._package(kind, name, description, c, found, keys or None)
        pkg.left_behind = sorted(behind, key=lambda b: str(b["name"]).casefold())
        if made:
            pkg.meta[sharing.RELEASE] = made
        if left_out:
            pkg.meta[sharing.LEFT_OUT] = left_out
        if not_carried:
            pkg.meta[sharing.NOT_CARRIED] = not_carried
        return pkg

    def _secret_inputs(self, node_type: str) -> sharing.SecretInputs | None:
        """A node type's secret inputs and item lists, which an export leaves out
        (docs/library/sharing/exporting.md#secrets)."""
        spec = self.registry.nodes.get(node_type) if self.registry else None
        if spec is None:
            return None
        inputs = {i.id: i.name for i in spec.inputs if i.secret}
        lists = {lst.id: lst.name for lst in spec.items if lst.secret and not lst.output}
        return sharing.SecretInputs(spec.label, inputs, lists) if inputs or lists else None

    def _walk_role(self, node_type: str) -> tuple[str, str] | None:
        """What a node type is to the walk back from a secret input, and its label
        (sharing/secret_links.py): a constant is an Input node whose input and output share an
        id (String, Value)."""
        spec = self.registry.nodes.get(node_type) if self.registry else None
        if spec is None:
            return None
        role = None
        if spec.kind in ("reroute", "group"):
            role = spec.kind
        # Agent Input and Output declare their sockets; a group's come from its interface.
        elif spec.kind in ("group_input", "group_output"):
            role = None if spec.inputs or spec.outputs else spec.kind
        elif spec.category == "Input" and {i.id for i in spec.inputs} & {
            o.id for o in spec.outputs
        }:
            role = "constant"
        return (role, spec.label) if role else None

    async def export_backup(
        self,
        *,
        chats: bool = True,
        database_: bool = True,
        layout: bool = True,
        backgrounds: bool = True,
        name: str = "",
    ) -> sharing.Package:
        """A backup (docs/library/sharing/exporting.md#backups-and-shared-packages): everything the
        user has made, asset or not, with no details asked for. Chats, the database and the window's
        layout (with the Preferences kept in it) can be left out, and so can background
        pictures. Projects and collections go, without their variables, calendars with their
        events and address books with their contacts. Environment variables, the files folder,
        the log and the cache never go in."""
        kinds = sharing.DOCUMENT_KINDS
        c, found = self._gather([(k, i) for k in kinds for i in self._package_ids(k)], False)
        c["catalogues"] = self.library.catalogues()
        with self._db():
            if chats:
                c["chats"] = await self.chats.everything()
                for chat in c["chats"]["chats"]:
                    name = chat.get("background")
                    if name and (path := self.chats.picture(chat["id"], name)):
                        found[f"chats/{chat['id']}/{name}"] = path
            if database_ and (tables := [t["name"] for t in await self.database.tables()]):
                c["database"] = {"tables": tables, "surql": await self.database.export(backup=True)}
        if layout:
            c["layout"] = read_json(self.paths.layout) or None
        c["projects"] = self._backup_projects()
        c["calendars"] = await self._backup_calendars()
        c["contacts"] = await self._backup_contacts()
        c, found = self._backgrounds(c, found, backgrounds)
        found = self._package_previews(c, found)
        found = self._package_images(c, found, everything=True)
        # Named for when what it carries last changed, so it's the same file the next day.
        when = self._updated(c, found) or datetime.now().strftime("%Y-%m-%d")
        return self._package("backup", name or f"Backup {when[:10]}", "", c, found)

    def _backgrounds(
        self, c: dict[str, Any], found: dict[str, sharing.Source], wanted: bool
    ) -> tuple[dict[str, Any], dict[str, sharing.Source]]:
        """A package's background pictures (docs/library/sharing/packages.md#background-pictures):
        with `wanted`, the window's that anything in it names (the layout, a workspace's areas, a
        dashboard's area widgets) join its files; without, none goes, and nothing names one."""
        if not wanted:
            c, kept = sharing.without_backgrounds(c, found)
            return c, dict(kept)
        folder = self.paths.backgrounds
        if folder.is_dir():
            text = json.dumps(c)
            for f in folder.iterdir():
                if f.is_file() and f.name in text:
                    found[f"{sharing.WINDOW_BACKGROUNDS}/{f.name}"] = f
        return c, found

    def export_file(
        self, path: Any, data: sharing.Package, cause: Cause | None = None
    ) -> dict[str, Any]:
        """Write an export to a file, a zip ending in `.jig` whatever the name given ends in,
        unsigned: only the user signs one (`signing.export_signed`,
        docs/architecture/operations/how-it-works.md#the-exceptions). Returns where, its fingerprint
        (docs/library/sharing/signing.md#fingerprints), and the secrets left out of it, if any
        (`left_out`), and what its automations left behind (`left_behind`)."""
        return self._export_file(path, data, cause, None)

    def _export_file(
        self,
        path: Any,
        data: sharing.Package,
        cause: Cause | None,
        signer: tuple[sharing.Signer, Any] | None,
    ) -> dict[str, Any]:
        target = sharing.named(self.path(path))
        self._keep_out(cause, target)
        made = self._made(target)
        with self._fs():
            fingerprint = self._write_export(target, data, signer)
        what = data.meta.get("name") or "a package"
        signed = f", signed with “{signer[1].name}” ({signer[1].fingerprint})" if signer else ""
        self._files_changed(f"Exported “{what}” to {target}{signed}", cause, target, made=made)
        left_out = data.meta.get(sharing.LEFT_OUT)
        not_carried = data.meta.get(sharing.NOT_CARRIED)
        return (
            {"path": str(target), "fingerprint": fingerprint}
            | ({"left_out": left_out} if left_out else {})
            | ({"not_carried": not_carried} if not_carried else {})
            | ({"left_behind": data.left_behind} if data.left_behind else {})
        )

    @staticmethod
    def _write_export(
        target: Path, data: sharing.Package, signer: tuple[sharing.Signer, Any] | None
    ) -> str:
        try:
            return sharing.write_zip(target, data, signer[0].sign if signer else None)
        except sharing.PackageError as e:
            raise Invalid(str(e)) from e

    def export_download(self, data: sharing.Package) -> tuple[Path, str]:
        """An export written to the cache, to send and then remove (the API without a path),
        and the name to send it under; unsigned, as `export_file`'s."""
        return self._export_download(data, None)

    def _export_download(
        self, data: sharing.Package, signer: tuple[sharing.Signer, Any] | None
    ) -> tuple[Path, str]:
        name = data.meta.get("name") or "export"
        target = self.paths.tmp / "exports" / f"{uuid.uuid4().hex}.jig"
        with self._fs():
            self._write_export(target, data, signer)
        safe = "".join(ch if ch.isalnum() or ch in " -_." else " " for ch in str(name)).strip()
        return target, sharing.named(Path(safe or "export")).name

    def export_prompt(self, ref: str, path: Any, cause: Cause | None = None) -> dict[str, str]:
        """Write a prompt's own Markdown file, its id in its front matter, to a file
        (docs/library/sharing/exporting.md#a-single-prompt). Returns where, and its fingerprint."""
        p = self.prompts.get(str(ref or ""))
        if p is None:
            raise NotFound("no prompt {ref}", ref=repr(str(ref).strip()))
        target = self.path(path)
        self._keep_out(cause, target)
        made = self._made(target)
        text = prompts.with_id(p.path.read_text(), p.id)
        with self._fs():
            files.write_text(target, text)
        self._files_changed(f"Exported the prompt “{p.name}” to {target}", cause, target, made=made)
        return {"path": str(target), "fingerprint": sharing.file_fingerprint(text.encode())}
