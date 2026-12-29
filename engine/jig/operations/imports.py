"""Importing a package: Keep Both's renames, what to write and what to leave, and writing what it
carries (docs/library/sharing/packages.md). Its documents are made ready in
`import_documents.py`."""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Mapping
from typing import Any

from pydantic import ValidationError

from .. import sharing
from ..messages import reason
from .base import (
    Cause,
    Invalid,
    OperationsBase,
    _first_error,
    by_run_or_agent,
    describe,
    user,
)

# What an import's record keeps of who signed it.
SIGNER = ("fingerprint", "type", "public", "name")


class ImportOps(OperationsBase):
    # ── Importing (docs/library/sharing/packages.md) ──────────────────────────
    async def import_package(
        self,
        source: Any,
        conflict: str = "ask",
        cause: Cause | None = None,
        *,
        layout: bool = False,
        backgrounds: bool = True,
        keep_automations: bool = False,
        keep_approvals: bool = False,
        file_name: str = "",
        record: bool = True,
        done: str = "Imported",
        fingerprint: str = "",
        allow_untrusted: bool = False,
        own: Mapping[tuple[str, str], bool] | None = None,
    ) -> dict[str, Any]:
        """Import a package or a single document, opened (`open_package`) or as JSON. Ids are kept
        where they're free. For one that's taken, `conflict` decides: "replace", "keep_both" (new
        ids and `.001` names, with references in the package following) or "skip"; "ask" imports
        nothing and lists the clashes. A backup's chats and database follow the same rule (a
        database can't be kept twice: Keep Both adds only records that aren't here). The window's
        layout is put back only when `layout` asks, and then every window loads again. One whose
        files need more room than the data folder has is refused first. With
        `backgrounds` off, the background pictures it carries are left out, and what names one shows
        none. What's here already as it is isn't a clash and isn't written (`unchanged`).
        Automations arrive off (`turned_off`), what runs when shown runs when asked (`manual`),
        and every Never Ask is made Default (`reset`), and
        what here runs what's written is turned off, reset or made to run when asked (`here`),
        unless `keep_automations` and `keep_approvals` say otherwise
        (docs/library/sharing/importing.md#trust-at-import). Unless it's a backup, or `record` is
        off (the Imports list's own Reset and Remove), it's recorded in the Imports list under
        `file_name`, or the file's (docs/library/sharing/importing.md#the-imports-list). `done` says
        what was done, in the log. With `fingerprint`, Inspect's or one the sender gave, a file that
        isn't that one is refused (docs/library/sharing/signing.md#fingerprints). A broken signature
        is refused, and one unsigned or signed by a key JIG doesn't trust is imported only with
        `allow_untrusted`, which only the user gives, once they've seen what's in it. The Imports
        list passes it for what it puts back (its own copies, of an import already let in) and
        Append Asset for what it copies from an asset library, which is linked from as it is
        (docs/library/sharing/signing.md#checked-at-import). `own` is an update's
        (`operations/updates.py`): the earlier import's things, by kind and id here, each True
        when it's unchanged since, so it's replaced unasked; a changed one is a clash marked
        `changed`; none of them is kept as replaced. Returns what was imported, its
        `signature`, and its record in the Imports list (`import`, "" for none)."""
        if conflict not in sharing.CONFLICTS:
            raise Invalid("unknown conflict rule {conflict}", conflict=repr(conflict))
        opened = self._opened(source)
        if (
            fingerprint.strip()
            and self.compare_fingerprint(fingerprint, opened.fingerprint or "-") != "match"
        ):
            raise Invalid(
                "the file isn't the one with that fingerprint: it changed since it was "
                "inspected, or it isn't the one expected"
            )
        signature = self._signature_allowed(opened, allow_untrusted)
        c, found = opened.contents, opened.files
        if not backgrounds:
            c, found = sharing.without_backgrounds(c, found)
        try:
            sharing.room_for(found, self.paths.data)
        except sharing.PackageError as e:
            raise Invalid(str(e)) from e
        # Its scripts' Scripts name where they'll be, so one imported before is here already.
        c, moved = self._placed_scripts(c, found)
        clashes, unchanged = await self._clashes(c, found)
        nothing: dict[str, Any] = {"workflows": [], "workspaces": [], "skipped": [], "imported": {}}
        nothing["unchanged"] = unchanged
        nothing["signature"] = signature
        plural = {v: k for k, v in sharing.SINGULAR.items()}
        own = own or {}
        # An update's own things, unchanged since they arrived: replaced, never asked about.
        quiet = {k for x in clashes if own.get(k := (plural[x["kind"]], x["id"]))}
        asked = [x for x in clashes if (plural[x["kind"]], x["id"]) not in quiet]
        for x in asked:
            if (plural[x["kind"]], x["id"]) in own:
                x["changed"] = True  # the earlier import's, changed since it arrived
        if conflict == "ask" and asked:
            return {"conflicts": asked, **nothing}
        try:
            # Every file checked against its hash before anything is written, away from the
            # event loop, and not on the pass that only asks what to do about clashes.
            await asyncio.to_thread(sharing.check_files, found)
        except sharing.PackageError as e:
            raise Invalid(str(e)) from e
        clash = {(plural[x["kind"]], x["id"]): x for x in clashes}

        def rule(key: tuple[str, str]) -> str:
            return "replace" if key in quiet else conflict

        same = {(plural[x["kind"]], x["id"]) for x in unchanged}

        renames = sharing.Renames()
        # A saved workspace's id is never a window tab's (`workspace:` in Show names a tab): one
        # that arrives gets an id of its own, unless it replaces, or is, one that's here, or comes
        # back in a backup, which restores what was. Only the shipped ones keep theirs, which
        # their start-up tabs share (docs/library/sharing/importing.md).
        restoring = opened.meta.get("kind") == "backup"
        for pid in [] if restoring else c["workspaces"]:
            here = clash.get(("workspaces", pid))
            if ("workspaces", pid) in same or (here and rule(("workspaces", pid)) != "keep_both"):
                continue
            renames.ids["workspaces"][pid] = self._new_workspace_id()
        if conflict == "keep_both":
            for kind in sharing.DOCUMENT_KINDS:
                taken = set(self._package_ids(kind)) | set(c[kind])
                for pid in c[kind]:
                    if (kind, pid) in clash and kind != "workspaces" and (kind, pid) not in quiet:
                        renames.ids[kind][pid] = new = self._new_id(kind, taken)
                        taken.add(new)
        had = {cat["id"] for cat in self.library.catalogues()} if c["catalogues"] else set()
        if c["catalogues"]:
            # Planned now, so the documents follow the ids here; saved after they're read.
            planned, _, _ = self.library.planned_catalogues(c["catalogues"])
            renames.catalogues = {old: new for old, new in planned.items() if old != new}

        # Read everything first, so a document that can't be read stops the import before
        # anything is written.
        skipped: list[dict[str, Any]] = []
        ready: list[tuple[str, str, str, Any]] = []
        turned_off: list[dict[str, str]] = []
        reset: list[dict[str, Any]] = []
        asked: list[dict[str, Any]] = []
        written: dict[tuple[str, str], tuple[Any, bool]] = {}

        def mine(wid: str) -> Any:
            return None if wid in c["layouts"] else self._here_doc("layouts", wid)

        def unsaved(wid: str) -> bool:
            """A run's or an agent's import leaves a workflow open with unsaved changes
            (docs/ai/building-workflows.md#open-workflows)."""
            return by_run_or_agent(cause) and self._open_unsaved(wid)

        for kind in sharing.DOCUMENT_KINDS:
            # Workspaces', prompts' and skills' names are always kept apart (Blender's ".001").
            apart = kind in ("workspaces", "prompts", "skills")
            names = self._names(kind) if conflict == "keep_both" or apart else set()
            for pid, raw in c[kind].items():
                if (kind, pid) in same:
                    continue  # Here already as it is: nothing to write.
                here = clash.get((kind, pid))
                how = rule((kind, pid))
                if here and how == "skip":
                    skipped.append({"id": pid, "name": here["name"], "why": "it's here already"})
                    continue
                if here and how == "replace" and here.get("locked"):
                    skipped.append({"id": pid, "name": here["name"], "why": "it's locked"})
                    continue
                if here and how == "replace" and kind == "workflows" and unsaved(pid):
                    why = "it's open with unsaved changes"
                    skipped.append({"id": pid, "name": here["name"], "why": why})
                    continue
                new = renames.ids[kind].get(pid) or pid
                keep = here is not None and how == "keep_both"
                if kind == "workspaces":
                    # A workspace's name is kept apart, unless it replaces the one it was.
                    keep = not (here and how == "replace")
                elif apart:
                    # One that replaces another frees that one's name.
                    keep = True
                    if here and how == "replace":
                        names.discard(here["name"])
                # A model could call its tools unasked: the user's own settings decide.
                raw, never = (raw, 0) if keep_approvals else sharing.without_never(kind, raw)
                # It would run a workflow when shown: it runs when asked, for the user to look at,
                # and its wires don't start the package's after a widget here runs.
                if keep_automations:
                    shown = 0
                else:
                    raw, shown = sharing.without_shown(kind, raw, mine)
                raw = renames.document(raw)
                if kind == "themes":
                    raw = renames.theme(raw)
                # An update keeps the name Keep Both gave the user's copy of what it replaces.
                same_name = (
                    self._numbered_copy_name(here["name"], raw)
                    if here
                    and (kind, pid) in quiet
                    and kind not in ("workspaces", *sharing.TEXT_KINDS)
                    else ""
                )
                try:
                    thing = self._prepared(kind, new, raw, names if keep else None, same_name)
                except (ValueError, ValidationError, AttributeError, TypeError, KeyError) as e:
                    said = dict(
                        kind=sharing.SINGULAR[kind],
                        label=raw.get("name", pid) if isinstance(raw, dict) else pid,
                        why=_first_error(e) if isinstance(e, ValidationError) else reason(e),
                    )
                    raise Invalid("The {kind} “{label}” can't be read: {why}", **said) from e
                if kind == "fonts" and isinstance(raw, dict) and raw.get("name") != thing.name:
                    # A copy's new name, which the package's themes name it by.
                    renames.families[str(raw.get("name", "")).strip().lower()] = thing.name
                # One whose trigger reads the user's data is off whatever's kept, worked out
                # from what arrives, a backup's too; only a schedule and start-up follow Keep.
                off = not keep_automations or sharing.arrives_off(raw)
                # A project is this install's, or one the file brings (a backup's): never the
                # file's kind, which its author sets.
                if (
                    kind == "automations"
                    and thing.project
                    and not self._project_known(thing.project, c["projects"])
                ):
                    thing = thing.model_copy(update={"project": None})
                if kind == "automations" and thing.enabled and off:
                    # It could run commands at the next trigger: it arrives off, for the user to
                    # look at and turn on (docs/library/sharing/importing.md).
                    thing = thing.model_copy(update={"enabled": False})
                    turned_off.append({"id": new, "name": thing.name})
                ready.append((kind, new, pid, thing))
                written[(kind, new)] = (raw, here is not None)
                if never:
                    reset.append({"kind": sharing.SINGULAR[kind], "id": new, "count": never})
                if shown:
                    asked.append({"kind": sharing.SINGULAR[kind], "id": new, "count": shown})

        # What here runs what's written, which the package can't show: changed as it arrives.
        onto, changes = self._onto_here(
            c["catalogues"],
            written,
            automations=not keep_automations,
            approvals=not keep_approvals,
            held={w["id"] for w in self.store.list() if unsaved(w["id"])},
        )

        # What Replace overwrites is kept first, for the Imports list's Remove.
        # An update's own things aren't: Remove deletes them, as it would have before.
        replacing = {
            (k, new)
            for k, new, was, _ in ready
            if (k, was) in clash and rule((k, was)) == "replace" and (k, was) not in own
        }
        listed = record and ready and opened.meta.get("kind") != "backup"
        folder = self._record_start(replacing) if listed else None
        put: list[tuple[str, str]] = []  # what's been written
        writing: list[tuple[str, str]] = []  # what is being, which may be half

        def finish(arrived: list[tuple[str, str]]) -> None:
            """The Imports list's record (`_record_finish`), with who signed it, who must sign an
            update (docs/library/sharing/versions.md#updating)."""
            if folder is None:
                return
            ticks = {"conflict": conflict, "keep_automations": keep_automations}
            ticks["keep_approvals"] = keep_approvals
            added = [cat["id"] for cat in self.library.catalogues() if cat["id"] not in had]
            who = signature.get("signer")
            ticks["signer"] = {k: who.get(k, "") for k in SIGNER} if who else None
            was = {(k, new): old for k, new, old, _ in ready}
            self._record_finish(
                folder, opened, arrived, replacing, ticks, file_name, added, was
            )  # fmt: skip

        try:
            if c["catalogues"]:
                self.library.merge_catalogues(c["catalogues"])
            for kind, new, was, thing in ready:
                writing[:] = [(kind, new)]
                self._write_imported(kind, new, thing, found, was)
                put.append((kind, new))
                writing.clear()
            for kind, pid, doc in changes:
                self._write_here(kind, pid, doc)
        except BaseException:
            # What was written stays listed, for Remove to take away; nothing written, no record.
            try:
                if writing and self._package_doc(*writing[0]) is not None:
                    put.append(writing[0])  # half written, but there
                if put or c["catalogues"]:
                    finish(put)
                else:
                    self._record_drop(folder)
            except Exception:
                self._record_drop(folder)
            raise

        try:
            done_files = await self._import_rest(
                c, found, conflict, clash, renames, skipped, layout, keep_automations, asked,
                moved, cause,
            )  # fmt: skip
        except BaseException:
            # What was written stays listed, for Remove to take away.
            with contextlib.suppress(Exception):
                finish([(k, new) for k, new, _, _ in ready])
            raise
        finish([(k, new) for k, new, _, _ in ready])
        chat_count, db_done, put_layout, pictures, scripts, backup_parts = done_files
        imported: dict[str, list[dict[str, Any]]] = {}
        for kind, new, _, thing in ready:
            name = thing["name"] if isinstance(thing, dict) else getattr(thing, "name", None)
            if isinstance(thing, str):
                name = self._summary(kind, new, thing)["name"]
            imported.setdefault(kind, []).append({"id": new, "name": name})
        imported.update(backup_parts)

        parts = [
            f"{len(v)} {sharing.SINGULAR[k]}{'s' if len(v) != 1 else ''}"
            for k, v in imported.items()
            if k not in ("chats", "database")
        ]
        if chat_count:
            parts.append(f"{chat_count} chat{'s' if chat_count != 1 else ''}")
        if db_done:
            parts.append("the database")
        if pictures:
            parts.append(f"{pictures} image{'s' if pictures != 1 else ''}")
        if put_layout:
            parts.append("the window's layout")
        what = sharing.words(parts) or "nothing"
        wfs = imported.get("workflows", [])
        first = f" (“{wfs[0]['name']}”)" if len(wfs) == 1 and len(parts) == 1 else ""
        self._done(f"{done} {what}{first}", cause)
        by = describe(cause or user())
        for wf in wfs:
            self._changed("workflow", id=wf["id"], action="saved", by=by)
        if c["catalogues"]:
            self._changed("catalogues")
        if imported.keys() - {"workflows", "workspaces"} or db_done or changes:
            # Many kinds at once: every editor reads what it shows again.
            self._changed("assets")
            self._changed("*")
        if imported.get("workspaces"):
            # Saved workspaces, which the Resource Manager lists too.
            self._changed("workspaces")
            self._changed("assets")
        if put_layout:
            self._changed("reset")
        spaces = [t for k, _, _, t in ready if k == "workspaces"]
        return {
            "conflicts": [],
            "workflows": wfs,
            "workspaces": spaces,
            "skipped": skipped,
            "turned_off": turned_off,
            "reset": reset,
            "manual": asked,
            "here": onto,
            "unchanged": unchanged,
            "imported": imported,
            "renamed": {k: dict(v) for k, v in renames.ids.items() if v},
            "layout": put_layout,
            "images": pictures,
            "scripts": scripts,
            "signature": signature,
            "import": folder.name if folder is not None else "",
        }
