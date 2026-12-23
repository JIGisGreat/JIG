"""Updating a package imported before (docs/library/sharing/versions.md#updating): a newer version
of a package its author versioned (`sharing/versions.py`) replaces what the earlier import brought,
at the ids that import gave them, rather than clashing with each, and leaves the user's other
things to the conflict rule. Its signer must be the one the earlier import recorded, as a host's
key must be the one known; the earlier import's record then becomes the update's."""

from __future__ import annotations

import contextlib
import dataclasses
import shutil
import tempfile
from pathlib import Path
from typing import Any

from .. import files, sharing
from ..messages import said_of
from ..storage import read_json, write_json
from .base import Cause, Invalid, OperationsBase
from .errors import SignerChanged
from .import_list import ARRIVED, RECORD, REPLACED, _ref
from .imports import SIGNER


def _signer_key(record: dict[str, Any]) -> str:
    """The fingerprint of the key that signed an import (or a package's signature), "" for
    none."""
    return str((record.get("signer") or {}).get("fingerprint") or "")


class UpdateOps(OperationsBase):
    def _earlier_import(
        self, package_id: str, fingerprint: str = ""
    ) -> tuple[Path, dict[str, Any]] | None:
        """The import an update of the package with this id, signed by the key with this
        fingerprint ("" for none), is held to, and its record
        (docs/library/sharing/versions.md#updating): the newest its own signer signed, or unsigned
        like it, but not an unsigned one imported separately beside a signed one, which proves
        nothing; failing that, of those not imported separately (all, when each was), the newest
        signed, else the newest, so a changed signer is refused against the line it would join."""
        found = self._imports_of(package_id)
        signed = any(_signer_key(r) for _, r in found)
        own = [
            x
            for x in found
            if _signer_key(x[1]) == fingerprint
            and (fingerprint or not signed or not x[1].get("separate"))
        ]
        line = [x for x in found if not x[1].get("separate")] or found
        return next(iter([*own, *(x for x in line if _signer_key(x[1])), *line]), None)

    @staticmethod
    def _signer_refused(record: dict[str, Any], signature: dict[str, Any]) -> Invalid | None:
        """Why an update can't replace what this import brought, by who signed each, as a host
        key that changed is refused: another key than the one that signed the version imported,
        or none where that was signed. None when it can."""
        kept, new = record.get("signer") or None, signature.get("signer") or None
        if kept is None or (new and new.get("fingerprint") == kept.get("fingerprint")):
            return None
        name, version = record.get("name"), (record.get("package") or {}).get("version")
        if new is None:
            return SignerChanged(
                "It isn't signed, but the version imported (“{name}” {version}) was signed by "
                "{kept}. Someone may be passing off a package of their own: check with its "
                "author. To take it anyway, forget the earlier import in Preferences › Imports, "
                "then import this one",
                name=name, version=version, kept=kept.get("fingerprint"),
            )  # fmt: skip
        return SignerChanged(
            "It's signed by {new}, not the {kept} that signed the version imported (“{name}” "
            "{version}). Its author may have changed keys, or someone may be passing off a "
            "package of their own: check with its author, then forget the earlier import in "
            "Preferences › Imports and import this one",
            new=new.get("fingerprint"), kept=kept.get("fingerprint"), name=name, version=version,
        )  # fmt: skip

    def _update_check(
        self, pkg: sharing.Package
    ) -> tuple[dict[str, Any] | None, Invalid | None, tuple[Path, dict[str, Any]] | None]:
        """Whether a package updates one imported before, as Inspect says it: the earlier
        `import`, its `installed` version and this one's, `compared` ("newer", "same" or
        "older"), `signer` ("same", "added" when only this one is signed, "none" when neither
        is, or "changed"), and whether it can update (`allowed`), with `why` not; and why not,
        to raise; and the earlier import (`_earlier_import`). None when nothing imported is an
        earlier version of it."""
        made = sharing.release_of(pkg.meta)
        signature = self._package_signature(pkg) if made else {}
        found = self._earlier_import(made["id"], _signer_key(signature)) if made else None
        if made is None or found is None:
            return None, None, None
        record = found[1]
        installed = str((record.get("package") or {}).get("version") or "")
        how = sharing.version_compared(made["version"], installed)
        kept, new = record.get("signer"), signature.get("signer")
        refused: Invalid | None = self._signer_refused(record, signature)
        signer = "changed" if refused else "same" if kept else "added" if new else "none"
        if refused is None and how != "newer":
            refused = Invalid(
                "It's the version imported already ({version})"
                if how == "same"
                else "It's an older version ({version}) than the one imported ({installed})",
                version=made["version"], installed=installed,
            )  # fmt: skip
        offer = {
            "import": record.get("id"),
            "name": record.get("name"),
            "installed": installed,
            "version": made["version"],
            "compared": how,
            "signer": signer,
            "allowed": refused is None and signature["state"] != "broken",
            "why": str(refused) if refused else "",
            "why_said": said_of(refused) if refused else None,
        }
        return offer, refused, found

    async def update_package(
        self,
        source: Any,
        conflict: str = "ask",
        cause: Cause | None = None,
        *,
        backgrounds: bool = True,
        keep_automations: bool = False,
        keep_approvals: bool = False,
        file_name: str = "",
        fingerprint: str = "",
        allow_untrusted: bool = False,
    ) -> dict[str, Any]:
        """Import a newer version of a package imported before over what that import brought
        (docs/library/sharing/versions.md#updating): each of its things unchanged since it arrived
        is replaced, at the id that import gave it, without asking; one changed since is a clash
        (`changed`), which `conflict` settles as for any other, so "ask" lists it; what the
        new version no longer carries is left as it is, still the import's. Refused when it
        isn't newer, or isn't signed by the key that signed the version imported (a
        SignerChanged). The import's checks are `import_package`'s, `allow_untrusted` too; its
        record becomes this one's. Returns what `import_package` does, with `update`, as
        Inspect offered it."""
        opened = self._opened(source)
        made = sharing.release_of(opened.meta)
        if made is None:
            raise Invalid("It has no version from its author, so it updates nothing: import it")
        offer, refused, found = self._update_check(opened)
        if offer is None or found is None:
            raise Invalid(
                "Nothing imported is an earlier version of the package {id}: import it",
                id=made["id"],
            )
        folder, record = found
        if refused is not None:
            raise refused
        own, ids = self._update_plan(folder, record, opened)
        done = await self.import_package(
            self._moved_into(opened, ids), conflict, cause,
            backgrounds=backgrounds, keep_automations=keep_automations,
            keep_approvals=keep_approvals, file_name=file_name, fingerprint=fingerprint,
            allow_untrusted=allow_untrusted, own=own,
            done=f"Updated “{record.get('name')}” from {offer['installed']} to {made['version']}:",
        )  # fmt: skip
        if not done["conflicts"]:
            self._record_update(folder, record, opened, done["import"], ids, done["signature"])
        return {**done, "update": offer}

    @staticmethod
    def _moved_into(pkg: sharing.Package, ids: sharing.Renames) -> sharing.Package:
        """A package with its things under the ids an earlier import gave them, what names them
        following, and their files with them."""
        if not ids:
            return pkg
        c = dict(pkg.contents)
        for kind in sharing.DOCUMENT_KINDS:
            moves = ids.ids[kind]
            c[kind] = {moves.get(p, p): ids.document(d) for p, d in pkg.contents[kind].items()}
        folders = {
            f"{k}/{old}/": f"{k}/{new}/" for k, m in ids.ids.items() for old, new in m.items()
        }
        return dataclasses.replace(pkg, contents=c, files=sharing.moved(pkg.files, folders))

    def _record_update(
        self,
        folder: Path,
        record: dict[str, Any],
        opened: sharing.Package,
        new_id: str,
        ids: sharing.Renames,
        signature: dict[str, Any],
    ) -> None:
        """The earlier import's record made the update's: its things the update wrote, as
        they arrived now, and those it didn't (left as they are, or here already as they
        came) as they arrived before; what either replaced; the catalogues either added."""
        if not new_id:
            # Nothing written: the earlier record is this version's now.
            record["updated_from"] = (record.get("package") or {}).get("version")
            record["package"] = sharing.release_of(opened.meta)
            who = signature.get("signer")
            record["signer"] = {k: who.get(k, "") for k in SIGNER} if who else None
            write_json(folder / RECORD, record)
            self._changed("imports")
            return
        into = self.paths.imports / new_id
        new = read_json(into / RECORD) or {}
        back = {(k, new_pid): old for k, m in ids.ids.items() for old, new_pid in m.items()}
        before = {(str(t["kind"]), str(t["id"])): t for t in record.get("things") or []}
        written = set()
        for t in new.get("things") or []:
            key = (str(t["kind"]), str(t["id"]))
            written.add(key)
            t["was"] = back.get(key, t.get("was") or t["id"])
            if key in before:
                t["replaced"] = bool(before[key].get("replaced"))
        left = [t for key, t in before.items() if key not in written]
        new["things"] = [*new.get("things", []), *left]
        self._kept_with(into / ARRIVED, folder / ARRIVED, {_ref(t["kind"], t["id"]) for t in left})
        replaced = {_ref(k, p) for (k, p), t in before.items() if t.get("replaced")}
        self._kept_with(into / REPLACED, folder / REPLACED, replaced)
        new["catalogues"] = sorted({*new.get("catalogues", []), *record.get("catalogues", [])})
        new["updated_from"] = (record.get("package") or {}).get("version")
        # The update joins the earlier import's line, not one beside it (`_record_finish`).
        new.pop("separate", None)
        new.update({"separate": True} if record.get("separate") else {})
        write_json(into / RECORD, new)
        files.remove(folder)
        self._changed("imports")

    def _kept_with(self, target: Path, earlier: Path, refs: set[str]) -> None:
        """Add to the copies kept in `target` the things named (`<kind>/<id>`) from `earlier`,
        each file through a folder on disk, so none is held in memory whole."""
        if not refs or not earlier.is_file():
            return
        with contextlib.ExitStack() as stack:
            old = stack.enter_context(sharing.open_file(earlier))
            base = stack.enter_context(sharing.open_file(target)) if target.is_file() else None
            c = sharing.empty_contents()
            found: dict[str, sharing.Source] = {}
            room = Path(stack.enter_context(tempfile.TemporaryDirectory(dir=target.parent)))
            for n, (pkg, take) in enumerate([(base, None), (old, refs)]):
                if pkg is None:
                    continue
                for kind in sharing.DOCUMENT_KINDS:
                    for pid, doc in pkg.contents[kind].items():
                        if take is None or _ref(kind, pid) in take:
                            c[kind][pid] = doc
                for i, path in enumerate(pkg.files):
                    if take is None or any(path.startswith(f"{r}/") for r in take):
                        sharing.save_file(pkg.files, path, dest := room / f"{n}-{i}")
                        found[path] = dest
            meta = (base or old).meta
            out = target.with_suffix(".new")
            kept = sharing.Package(sharing.PACKAGE, meta, c, dict(sorted(found.items())))
            sharing.write_zip(out, kept)
            shutil.move(out, target)
