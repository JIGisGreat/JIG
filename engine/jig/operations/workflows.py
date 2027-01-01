"""Workflows, and unlocking one (docs/architecture/operations/how-it-works.md#the-exceptions)."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING, Any

from pydantic import ValidationError

from .. import moving, revisions, sharing
from ..compiler import Plan, compile_workflow
from ..document import Asset, Group, LinkRef, Workflow
from ..library import is_linked, link_key, parse_key
from ..messages import Listed, Message
from ..migrate import TooNew, migrate
from ..names import clean_name
from ..workflow_diff import changes
from ..workflow_names import workflow_named
from ..workflow_placing import placed, unplaced
from ..workflow_sound import contains_itself, duplicates
from ..workflow_writing import Problem, checked, filled
from .base import (
    Cause,
    Invalid,
    Locked,
    NotFound,
    OperationsBase,
    by_run_or_agent,
    describe,
    user,
)

if TYPE_CHECKING:
    from . import Operations


class WorkflowOps(OperationsBase):
    # ── Workflows ────────────────────────────────────────────────────────────

    def list_workflows(self) -> list[dict[str, Any]]:
        """The saved workflows, newest first: id, name, updated, locked, and for a default
        whether it's been changed (`default`: "unchanged" or "changed")."""
        seeded = self.defaults.state()["workflows"]
        out = []
        for item in self.store.list():
            if item["id"] in seeded:
                data = self.store.get(item["id"]) or {}
                try:
                    same = sharing.fingerprint(data) == seeded[item["id"]]
                except ValueError:
                    same = False
                item = {**item, "default": "unchanged" if same else "changed"}
            out.append(item)
        return out

    def get_workflow(self, wf_id: str) -> dict[str, Any]:
        """A saved workflow's document, migrated to the current version
        (docs/graph/model.md#versions-and-migration)."""
        data = self.store.get(wf_id)
        if data is None:
            raise NotFound("no saved workflow {wf_id}", wf_id=repr(wf_id))
        try:
            return migrate(data)
        except TooNew as e:
            raise Invalid(str(e)) from e

    def _unlocked(self, wf_id: str, cause: Cause | None = None) -> dict[str, Any] | None:
        """The saved workflow, if there is one, after checking it isn't locked, and, for a run or
        an agent (`cause`), that no window has it open with unsaved changes."""
        data = self.store.get(wf_id)
        if data and data.get("locked"):
            raise Locked(
                "“{get}” is locked. Unlock it in the editor first.", get=data.get("name", wf_id)
            )
        if data is not None:
            self._not_open_unsaved(wf_id, cause, data.get("name") or wf_id)
        return data

    def _not_open_unsaved(self, wf_id: str, cause: Cause | None, name: str) -> None:
        """Refuse a run or an agent a change to a saved workflow a window has open with unsaved
        changes, which saving it there would replace (docs/ai/building-workflows.md#open-workflows).
        Every operation that writes or deletes a saved workflow asks, through `_unlocked`."""
        if by_run_or_agent(cause) and self._open_unsaved(wf_id):
            raise Invalid(
                "“{name}” is open with unsaved changes, so it wasn't changed. Ask the user to "
                "save or close it first, then try again.",
                name=name,
            )

    def save_workflow(
        self, workflow: Workflow, cause: Cause | None = None, expect: str | None = None
    ) -> bool:
        """Save a workflow. With `expect`, the revision the caller last saw
        (docs/architecture/operations/how-it-works.md#whole-document-writes), one saved since is
        left as it is (`Changed`); a node or an agent sends none and replaces it. Saving one
        locked locks it; a locked one can't be saved over. What's saved already isn't written,
        recorded or announced again, and False says so; otherwise the record says what changed
        (docs/architecture/logging.md#saves). A run or an agent can't save over one a window has
        open with unsaved changes (docs/ai/building-workflows.md#open-workflows)."""
        with revisions.held:
            return self._save_workflow(workflow, cause, expect)

    def _save_workflow(self, workflow: Workflow, cause: Cause | None, expect: str | None) -> bool:
        data = self._unlocked(workflow.id)
        self._refuse_unsound(workflow)
        if expect is not None:
            revisions.check(expect, self.store._path(workflow.id), workflow.name)
        try:
            old = Workflow.model_validate(data) if data is not None else None
        except (ValidationError, TooNew):
            old = None  # what's there can't be read, so this replaces it
        workflow = workflow_named(workflow, old)  # names as a save sets them
        if old is not None and old.dump() == workflow.dump():
            return False
        if data is not None:
            self._not_open_unsaved(workflow.id, cause, data.get("name") or workflow.name)
        self.store.put(workflow)
        where = {"id": workflow.id, "name": workflow.name}
        if old is None:
            message = f"Saved the new workflow “{workflow.name}”"
        else:
            message = f"Saved “{workflow.name}”: {changes(old, workflow, self._node_label)}"
        self._done(message, cause, workflow=where)
        self._changed("workflow", id=workflow.id, action="saved", by=describe(cause or user()))
        self._prune_state_soon(workflow)
        if data is None:
            self._join_made(cause, keys=[link_key(workflow.id, workflow.root)])
        return True

    def _refuse_unsound(self, workflow: Workflow) -> None:
        """Refuse what no run or window can open: an id said twice, a group inside itself."""
        said = [
            Message("group {group} has {what} {id} twice", group=repr(g), what=w, id=repr(i))
            for g, w, i in duplicates(workflow)
        ]
        if said:
            raise Invalid("The workflow wasn't saved: {problems}", problems=Listed(said))
        loop = contains_itself(workflow, self.library.load)
        if loop is not None:
            raise Invalid(
                "The workflow wasn't saved: the group “{name}” would contain itself", name=loop
            )

    def write_workflow(
        self, document: Any, wf_id: str = "", cause: Cause | None = None
    ) -> dict[str, Any]:
        """Save a document written whole, by an agent or a workflow
        (docs/ai/building-workflows.md#saving): what's left out filled in, then checked, and
        saved as Ctrl+S saves one (`save_workflow`), new or over the saved workflow with its id
        (`wf_id`, else the document's), nodes without a position placed (`#placing`).
        Refused, every problem said with where it is and what would fix it, if any is an error,
        and refused if the saved one is locked. Returns its id, whether it was written (false:
        saved already) and the warnings."""
        reg = self._node_types()
        doc, problems = filled(document, wf_id.strip() or None, reg, self._link_entry)
        wf = None
        if doc is not None:
            self._unlocked(doc["id"])
            wf, more = checked(doc, reg)
            problems += more
        errors = [p.message for p in problems if p.severity == "error"]
        if wf is None or errors:
            raise Invalid("The workflow wasn't saved:\n{problems}", problems="\n".join(errors))
        wf = placed(wf, unplaced(doc or {}), reg)
        saved = self.save_workflow(wf, cause)
        warnings = [p.to_dict() for p in problems]
        return {"workflow": wf.id, "name": wf.name, "saved": saved, "warnings": warnings}

    def check_workflow(self, document: Any = None, wf_id: str = "") -> dict[str, Any]:
        """What's wrong with a workflow, without saving or running it
        (docs/ai/building-workflows.md#checking): a document written whole, filled in and
        checked as `write_workflow` does, or the saved workflow `wf_id` when there's no
        document; then, if that found no errors, compiled as a run is, for what a run would
        refuse. Returns `ok` (no errors) and the problems, each said once."""
        given = document not in (None, "", {})
        if not given and not wf_id.strip():
            raise Invalid("Give a workflow's document, or a saved workflow's id")
        reg = self._node_types()
        source = document if given else self.get_workflow(wf_id.strip())
        doc, problems = filled(source, wf_id.strip() or None, reg, self._link_entry)
        wf, more = checked(doc, reg) if doc is not None else (None, [])
        problems += more
        if wf is not None and all(p.severity != "error" for p in problems):
            problems += [Problem.of(i) for i in self.validate_workflow(wf).issues]
        said = {p.message: p for p in problems}.values()
        ok = all(p.severity != "error" for p in said)
        return {"ok": ok, "problems": [p.to_dict() for p in said]}

    def validate_workflow(self, workflow: Workflow) -> Plan:
        """`workflow` compiled as a run would be, its linked groups resolved: the node editor's
        warnings, and Check Workflow's (docs/graph/execution/running.md#pipeline)."""
        wf, missing = self.library.resolve_workflow(workflow)
        return compile_workflow(wf, self._node_types(), missing=missing)

    def _link_entry(self, key: str) -> Group | None:
        """The entry a document keeps for a saved workflow's group it links: its name and
        interface, as the editor adds one (docs/graph/groups.md#linked-workflows)."""
        parsed = parse_key(key)
        src = self.library.load(parsed[0]) if parsed else None
        g = src.groups.get(parsed[1]) if src and parsed else None
        if g is None or parsed is None:
            return None
        ref = g.link or LinkRef(workflow=parsed[0], group=parsed[1])
        return Group(name=g.name, usage=g.usage, interface=g.interface, link=ref)

    def lock_workflow(self, wf_id: str, cause: Cause | None = None) -> bool:
        """Lock a saved workflow. Returns False if it was locked already. There's no operation
        to unlock: only the user can, in the editor (`unlock_workflow` below). Read and written
        under `held`, so a save checked against what it read can't land between the two
        (docs/architecture/operations/how-it-works.md#whole-document-writes)."""
        with revisions.held:
            data = self.get_workflow(wf_id)
            if data.get("locked"):
                return False
            self._not_open_unsaved(wf_id, cause, data.get("name") or wf_id)
            wf = Workflow.model_validate({**data, "locked": True})
            self.store.put(wf)
        self._done(f"Locked “{wf.name}”", cause, workflow={"id": wf.id, "name": wf.name})
        self._changed("workflow", id=wf.id, action="locked", by=describe(cause or user()))
        return True

    def delete_workflow(self, wf_id: str, cause: Cause | None = None) -> str:
        data = self.get_workflow(wf_id)
        self._unlocked(wf_id, cause)
        self.store.delete(wf_id)
        self._done(f"Deleted the saved workflow “{data.get('name', wf_id)}”", cause)
        self._changed("workflow", id=wf_id, action="deleted", by=describe(cause or user()))
        self._forget(prefix=f"lib:{wf_id}:", cause=cause)
        self._drop_state_soon(wf_id)
        return wf_id

    def update_group(
        self,
        wf_id: str,
        group_id: str,
        *,
        name: str | None = None,
        asset: Asset | None = None,
        set_asset: bool = False,
        cause: Cause | None = None,
    ) -> Workflow:
        """Rename a group of a saved workflow (the root: the workflow), or set its asset
        metadata (`set_asset` with `asset` None clears the asset). Read and written under `held`
        (docs/architecture/operations/how-it-works.md#whole-document-writes)."""
        with revisions.held:
            return self._update_group(wf_id, group_id, name, asset, set_asset, cause)

    def _update_group(
        self,
        wf_id: str,
        group_id: str,
        name: str | None,
        asset: Asset | None,
        set_asset: bool,
        cause: Cause | None,
    ) -> Workflow:
        wf = self.library.load(wf_id) if self._unlocked(wf_id, cause) is not None else None
        if wf is None or group_id not in wf.groups or wf.groups[group_id].link is not None:
            raise NotFound("group not found")
        g = wf.groups[group_id]
        update: dict[str, Any] = {}
        top: dict[str, Any] = {}
        if set_asset and asset is not None and g.asset is None:
            asset = asset.model_copy(update=self._asset_defaults(asset.model_fields_set))
        if set_asset and group_id == wf.root:
            # The workflow's catalogue moves into the asset's metadata and back, so it's kept in
            # one place (docs/library/assets.md#catalogues).
            if asset is None:
                top["catalogue"] = g.asset.catalogue if g.asset else wf.catalogue
            else:
                if g.asset is None and asset.catalogue is None and wf.catalogue:
                    asset = asset.model_copy(update={"catalogue": wf.catalogue})
                top["catalogue"] = None
        if set_asset:
            update["asset"] = asset
        if name and clean_name(name):
            update["name"] = clean_name(name)
        groups = {**wf.groups, group_id: g.model_copy(update=update)}
        if group_id == wf.root and "name" in update:
            top["name"] = update["name"]
        changed = wf.model_copy(update={"groups": groups, **top})
        new_name = top.get("name")
        was = self.store.revision(wf_id)
        self.store.put(changed)
        label = new_name or groups[group_id].name or wf.name
        where = {"id": wf.id, "name": changed.name}
        if set_asset and asset is None:
            self._done(f"Cleared the asset “{label}”", cause, workflow=where)
        elif set_asset and g.asset is None:
            self._done(f"Marked “{label}” as an asset", cause, workflow=where)
        elif set_asset:
            self._done(f"Changed the asset “{label}”", cause, workflow=where)
        elif "name" in update:
            self._done(f"Renamed “{g.name or wf.name}” to “{label}”", cause, workflow=where)
        place = {"name": new_name} if new_name and new_name != wf.name else {}
        if set_asset:
            # Read again by open windows, unless only filed: an asset's catalogue is its place.
            as_filed = None
            if group_id == wf.root and g.asset and asset and not place:
                as_filed = asset.model_copy(update={"catalogue": g.asset.catalogue})
            place = {}
            if asset and as_filed and as_filed == g.asset:
                place = {"catalogue": asset.catalogue}
        self._workflow_placed(wf.id, cause, was, place)
        return changed

    def _workflow_placed(
        self, wf_id: str, cause: Cause | None, was: str, place: dict[str, Any]
    ) -> None:
        """Announce a saved workflow changed, and, for a rename or a filing and nothing else
        (`place`), the revision it replaced and the one it has now, so a window with it open
        takes it in without reading it again, its unsaved edits kept
        (docs/editors/window/saving-and-undo.md#saving)."""
        more = {"place": place, "was": was, "revision": self.store.revision(wf_id)} if place else {}
        self._changed("workflow", id=wf_id, action="saved", by=describe(cause or user()), **more)

    def move_to_new_workflow(
        self,
        wf_id: str,
        group_id: str,
        *,
        name: str = "",
        asset: Asset | None = None,
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """Move a local group of a saved workflow, with the local groups nested in it, into a new
        saved workflow marked as an asset, and link it where it was
        (docs/graph/groups.md#move-to-new-workflow). `name` is the new workflow's, the group's
        when empty; `asset` its metadata, Preferences' defaults for what it doesn't give. Refused
        when something else links a group that would leave this workflow. Returns the new
        workflow's id and asset key, and this workflow's document as it's now saved."""
        with revisions.held:  # read and written whole, as a save is
            return self._move_to_new_workflow(wf_id, group_id, name, asset, cause)

    def _move_to_new_workflow(
        self, wf_id: str, group_id: str, name: str, asset: Asset | None, cause: Cause | None
    ) -> dict[str, Any]:
        wf = self.library.load(wf_id) if self._unlocked(wf_id, cause) is not None else None
        if wf is None or group_id not in wf.groups:
            raise NotFound("group not found")
        g = wf.groups[group_id]
        if group_id == wf.root:
            raise Invalid("That's the whole workflow: save a copy of it instead.")
        if is_linked(group_id):
            raise Invalid(
                "“{name}” is linked from another workflow: make it local first.", name=g.name
            )
        name = clean_name(name) or g.name
        given = asset.model_fields_set if asset is not None else set()
        meta = (asset or Asset()).model_copy(update=self._asset_defaults(given))
        made, left = moving.move_out(wf, group_id, uuid.uuid4().hex, name, meta)
        users = self.resource_users()
        here = link_key(wf.id, wf.root)
        using = sorted(
            {
                u["name"]
                for gid in moving.gone(wf, left)
                for u in users.get(link_key(wf.id, gid), [])
                if u["key"] != here
            }
        )
        if using:
            raise Invalid(
                "“{name}” can't move: {list} link it from “{workflow}”. Make those local first.",
                name=g.name,
                list=", ".join(using),
                workflow=wf.name,
            )
        self.store.put(made)
        self.store.put(left)
        self._prune_state_soon(left)
        self._done(
            f"Moved “{g.name}” out of “{wf.name}” into the new workflow “{name}”",
            cause,
            workflow={"id": made.id, "name": made.name},
        )
        by = describe(cause or user())
        self._changed("workflow", id=made.id, action="saved", by=by)
        self._changed("workflow", id=wf.id, action="saved", by=by)
        key = link_key(made.id, made.root)
        self._join_made(cause, keys=[key])
        return {"workflow": made.id, "key": key, "source": left.dump()}


# ── An exception (docs/architecture/operations/how-it-works.md#the-exceptions) ──────────────


def unlock_workflow(ops: Operations, wf_id: str) -> bool:
    """Unlock a workflow. Deliberately not a method of `Operations`, which nodes reach through
    `ctx.ops`: only the editor's Unlock calls this, through its endpoint, so a workflow or an
    agent can never undo a lock the user set. Returns False if it wasn't locked."""
    with revisions.held:  # read and written whole, as a save is
        data = ops.get_workflow(wf_id)
        if not data.get("locked"):
            return False
        wf = Workflow.model_validate({**data, "locked": False})
        ops.store.put(wf)
    ops._done(f"Unlocked “{wf.name}”", None, workflow={"id": wf.id, "name": wf.name})
    ops._changed("workflow", id=wf.id, action="unlocked", by=describe(user()))
    return True
