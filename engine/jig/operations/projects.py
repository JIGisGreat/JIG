"""Projects and collections (docs/library/projects.md#operations-and-nodes): made, changed and
deleted, what's in them, and their pointers kept true as what they point to is deleted or moved."""

from __future__ import annotations

import contextlib
import os
from collections.abc import Callable, Iterable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from .. import files, names, projects
from ..projects import Project
from .base import Cause, Invalid, NotFound, OperationsBase, _first_error, describe, user


def _texts(values: Iterable[Any] | None) -> list[str]:
    return [t for t in (str(v).strip() for v in values or ()) if t]


class ProjectOps(OperationsBase):
    # ── Reading ───────────────────────────────────────────────────────────────

    def _project(self, ref: str) -> Project:
        p = self.projects.get(str(ref or ""))
        if p is None:
            raise NotFound("no project or collection {ref}", ref=repr(ref))
        return p

    def project_info(
        self, p: Project, records: Mapping[str, Project] | None = None
    ) -> dict[str, Any]:
        """A project or collection as the editor and nodes see it: its fields (of its settings, the
        variables it sets and its default models), `key`, the keys of the `projects` it belongs
        to (a project's own; none for a collection in no project), and when it last changed.
        `records`: every record, read once for a list."""
        t = self.projects.updated(p.id)
        if p.parents and records is None:
            records = self.projects.all()
        tops = projects.projects_of(p, records or {})
        return {
            **p.model_dump(mode="json", exclude={"format", "version", "settings"}),
            # What its settings override, never their values (docs/library/projects.md#settings).
            "settings": {
                "variables": sorted(p.settings.environment),
                "default_models": dict(p.settings.default_models),
            },
            "key": p.key,
            "projects": [x.key for x in tops],
            "updated": datetime.fromtimestamp(t, UTC).isoformat() if t else None,
        }

    def list_projects(self, kind: str = "project", parent: str = "") -> list[dict[str, Any]]:
        """Every project, by name; or with `kind` collection, the collections, those directly in
        `parent` (a project's or collection's key) when it's given."""
        if kind not in projects.KINDS:
            raise Invalid("a kind is project or collection, not {kind}", kind=repr(kind))
        within = projects.record_id(parent) if parent.strip() else None
        records = self.projects.all()
        found = [
            p
            for p in records.values()
            if p.type == kind
            and (within is None or within in {projects.record_id(k) for k in p.parents})
        ]
        return [self.project_info(p, records) for p in sorted(found, key=lambda p: p.name.lower())]

    def get_project(self, ref: str) -> dict[str, Any]:
        return self.project_info(self._project(ref))

    def list_project_items(self, ref: str, kind: str = "") -> list[dict[str, Any]]:
        """What a project or collection points to, each with its `kind` (a resource's, `file` or
        `folder`) and `name`: a resource's key with `key`, a file's path with `path`; a file
        that's gone (moved or deleted outside JIG) is `missing`, and one that's there has its
        `mime`, `size` and `modified`, for its thumbnail. With `kind`, only those of that kind.
        One that's gone is taken for a folder when its name has no extension. Files and folders
        alone (`files`) are listed without reading every resource for their names."""
        p = self._project(ref)
        want = kind.strip().lower()
        out: list[dict[str, Any]] = []
        if want not in ("file", "folder", "files"):
            names = {r["key"]: r["name"] for r in self._resources()}
            for k in p.keys:
                out.append({"key": k, "kind": projects.key_kind(k), "name": names.get(k, "")})
        for path in p.paths:
            there = Path(path)
            gone = not there.exists()
            folder = there.is_dir() or (gone and not there.suffix)
            item = {
                "path": path,
                "kind": "folder" if folder else "file",
                "name": there.name or path,
                "missing": gone,
            }
            if not gone and not folder:
                # For a thumbnail: what it is, and its time and size to keep its copy fresh.
                with contextlib.suppress(OSError):
                    info = files.describe(there, items=False)
                    item.update(mime=info["mime"], size=info["size"], modified=info["modified"])
            out.append(item)
        if want == "files":
            return out
        return [i for i in out if not want or i["kind"] == want]

    # ── Changing ──────────────────────────────────────────────────────────────

    def _project_model(self, data: dict[str, Any]) -> Project:
        try:
            return Project.model_validate(data)
        except ValidationError as e:
            raise Invalid(_first_error(e)) from e

    def _project_saved(
        self, p: Project, message: str, cause: Cause | None, action: str
    ) -> dict[str, Any]:
        self.projects.put(p)
        self._done(message, cause, project={"key": p.key, "name": p.name})
        self._changed("projects", key=p.key, action=action, by=describe(cause or user()))
        return self.project_info(p)

    def _placed(self, p: Project) -> Project:
        """Check a collection's parents: each there and not inside the collection itself. Its
        pointers, with its collections', join every project it's now in."""
        if not p.parents:
            return p
        records = self.projects.all()
        ups: list[Project] = []
        for ref in p.parents:
            up = records.get(projects.record_id(ref))
            if up is None:
                raise NotFound("no project or collection {ref}", ref=repr(ref))
            ups.append(up)
        p = p.model_copy(update={"parents": list(dict.fromkeys(u.key for u in ups))})
        records[p.id] = p
        within = [p, *projects.descendants(p, records)]
        inner = {d.id for d in within[1:]}
        for up in ups:
            if up.id in inner:
                raise Invalid(
                    "“{name}” can't go into “{parent}”, which is inside it",
                    name=p.name,
                    parent=up.name,
                )
        keys = [k for c in within for k in c.keys]
        paths = [x for c in within for x in c.paths]
        for top in projects.projects_of(p, records):
            self._join(top, keys, paths, None)
        return p

    def create_project(
        self, data: dict[str, Any] | None = None, cause: Cause | None = None
    ) -> dict[str, Any]:
        """A new project, or with `type` collection a collection, in its `parents` or none. `data`
        gives its name (numbered if one of its type has it), maybe `id` (undone), keys and paths."""
        # Its settings are set through the operations that seal its secrets, never given here.
        omit = ("format", "version", "key", "settings")
        data = names.named({k: v for k, v in (data or {}).items() if k not in omit})
        if data.get("id") and self.projects.get(str(data["id"])) is not None:
            raise Invalid("there's a project or collection {id} already", id=repr(data["id"]))
        if "paths" in data:
            data["paths"] = [str(self.path(x)) for x in _texts(data["paths"])]
        if str(data.get("name", "")).strip():  # a blank one is the model's to refuse
            data["name"] = self.projects.free_name(str(data["name"]), data.get("type") or "project")
        p = self._placed(self._project_model(data))
        what = "collection" if p.type == "collection" else "project"
        return self._project_saved(p, f"Made the {what} “{p.name}”", cause, "created")

    def update_project(
        self, ref: str, changes: dict[str, Any], cause: Cause | None = None
    ) -> dict[str, Any]:
        """Change a project's or collection's `name`, or a collection's `parents` (projects' and
        collections' keys; none for a collection in no project)."""
        p = self._project(ref)
        data = p.model_dump(mode="json")
        changes = dict(changes or {})
        if "name" in changes:
            data["name"] = names.set_name(changes.pop("name"), p.name)
        if "parents" in changes:
            data["parents"] = _texts(changes.pop("parents"))
        if changes:
            raise Invalid("a project has no {list} to change", list=", ".join(sorted(changes)))
        new = self._project_model(data)
        if new == p:
            return self.project_info(p)
        if new.parents != p.parents:
            new = self._placed(new)
        return self._project_saved(new, f"Changed “{new.name}”", cause, "updated")

    def delete_project(self, ref: str, cause: Cause | None = None) -> str:
        """Delete a project or collection. What they point to stays."""
        return self.delete_project_undoably(ref, cause)["key"]

    def delete_project_undoably(self, ref: str, cause: Cause | None = None) -> dict[str, Any]:
        """Delete a project or collection, unlinking the collections in it and deleting those it
        was the last parent of, and theirs in turn. Returns its `key`, what was `deleted`
        (parents before what's in them, each as it was) and what was `unlinked` (each `key` with
        the `parents` it had), so the editor can undo it."""
        p = self._project(ref)
        records = self.projects.all()
        was = dict(records)
        inside = projects.children(records)
        gone, unlinked = [p], {}
        stack = [p.id]
        while stack:
            at = stack.pop()
            for child in inside.get(at, []):
                now = records[child.id]
                if not now.parents:  # deleted already, through another parent
                    continue
                left = [k for k in now.parents if projects.record_id(k) != at]
                unlinked.setdefault(child.id, child.parents)
                records[child.id] = now.model_copy(update={"parents": left})
                if not left:
                    gone.append(child)
                    stack.append(child.id)
        for g in gone:
            self.projects.delete(g.id)
        gone_ids = {g.id for g in gone}
        kept = [records[i] for i in unlinked if i not in gone_ids]
        for k in kept:
            self.projects.put(k)
        more = len(gone) - 1
        also = f" and {more} collection{'s' if more != 1 else ''} in it" if more else ""
        self._done(f"Deleted “{p.name}”{also}", cause, project={"key": p.key, "name": p.name})
        by = describe(cause or user())
        for g in gone:
            self._changed("projects", key=g.key, action="deleted", by=by)
        for k in kept:
            self._changed("projects", key=k.key, action="updated", by=by)
        omit = {"format", "version", "settings"}
        return {
            "key": p.key,
            "deleted": [was[g.id].model_dump(mode="json", exclude=omit) for g in gone],
            "unlinked": [{"key": k.key, "parents": unlinked[k.id]} for k in kept],
        }

    def _pointers(self, keys: Iterable[Any] | None, paths: Iterable[Any] | None, adding: bool):
        """Keys checked, and paths resolved as every operation's are (one being added must be
        there)."""
        ks = _texts(keys)
        for k in ks:
            if not projects.is_key(k):
                raise Invalid(
                    "{key} isn't a key (agent:<id>, lib:<workflow>:<group>…)", key=repr(k)
                )
        ps = [os.path.normpath(self.path(x)) for x in _texts(paths)]
        if adding:
            for x in ps:
                if not os.path.exists(x):
                    raise NotFound("there's no file or folder {path}", path=x)
        if not ks and not ps:
            raise Invalid("give keys or paths")
        return ks, ps

    def _join(self, p: Project, keys: list[str], paths: list[str], cause: Cause | None) -> bool:
        """Add pointers to one record, saving and announcing it if that changed it."""
        new = p.model_copy(update={"keys": [*p.keys, *keys], "paths": [*p.paths, *paths]})
        new = self._project_model(new.model_dump(mode="json"))
        if new == p:
            return False
        self.projects.put(new)
        self._changed("projects", key=new.key, action="items", by=describe(cause or user()))
        return True

    def add_to_project(
        self,
        ref: str,
        keys: Iterable[Any] | None = None,
        paths: Iterable[Any] | None = None,
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """Point a project or collection to resources (their keys) and files or folders (their
        paths); added to a collection, they join every project it's in too."""
        p = self._project(ref)
        ks, ps = self._pointers(keys, paths, adding=True)
        tops = projects.projects_of(p, self.projects.all())
        changed = self._join(p, ks, ps, cause)
        for top in tops:
            if top.id != p.id:
                changed = self._join(top, ks, ps, cause) or changed
        if changed:
            self._done(f"Added {len(ks) + len(ps)} to “{p.name}”", cause, project={"key": p.key})
        return self.get_project(p.id)

    def remove_from_project(
        self,
        ref: str,
        keys: Iterable[Any] | None = None,
        paths: Iterable[Any] | None = None,
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """Take resources and files out of a project or collection, never deleting them; out of
        a project, they leave every collection in it too, one linked into another project as
        well, as a collection's pointers are kept within each of its projects'."""
        p = self._project(ref)
        given = self._pointers(keys, paths, adding=False)
        ks, ps = set(given[0]), set(given[1])
        records = self.projects.all()
        within = [p, *projects.descendants(p, records)] if p.type == "project" else [p]
        removed = self._unpoint_in(within, lambda k: k in ks, lambda x: x in ps, cause)
        if removed:
            self._done(f"Removed {removed} from “{p.name}”", cause, project={"key": p.key})
        return self.get_project(p.id)

    # ── Where runs run, and what's made joins ─────────────────────────────────

    def _place(self, given: Mapping[str, Any] | None) -> dict[str, str]:
        """The project and collection a cause, a request or a run names, as they are now
        (docs/library/projects.md#runs-carry-their-project): one that's gone, or a collection
        that isn't in the project named (or is, when none is), is left out. Only those named are
        read, as this is asked for everything made."""
        if not given or not (given.get("project") or given.get("collection")):
            return {}
        out: dict[str, str] = {}
        p = self.projects.get(str(given.get("project") or ""))
        if p is not None and p.type == "project":
            out["project"] = p.key
        c = self.projects.get(str(given.get("collection") or ""))
        if c is not None and c.type == "collection":
            tops = [x.key for x in projects.projects_of(c, self.projects)]
            if out.get("project") in tops if out.get("project") else not tops:
                out["collection"] = c.key
        return out

    def _join_made(
        self, by: Mapping[str, Any] | None, keys: Iterable[str] = (), paths: Iterable[Any] = ()
    ) -> None:
        """Something just made by `by` (a cause, or a run's place; None, the user): it joins the
        project and the collection that names, as a new object joins Blender's active
        collection, and so every project that collection is in, as what's added to it does. A
        file in a folder already there isn't added again."""
        by = user() if by is None else by
        place = self._place(by)
        made = [os.path.normpath(x) for x in paths]
        cause = dict(by) if by.get("kind") else None
        c = self.projects.get(place["collection"]) if place.get("collection") else None
        p = self.projects.get(place["project"]) if place.get("project") else None
        tops = projects.projects_of(c, self.projects) if c else []
        joins = {r.id: r for r in [c, p, *tops] if r}
        for r in joins.values():
            fresh = [x for x in made if not any(projects.inside(x, f) for f in r.paths)]
            self._join(r, list(keys), fresh, cause)

    # ── Keeping pointers true ─────────────────────────────────────────────────

    def _unpoint_in(
        self,
        records: Iterable[Project],
        key_gone: Callable[[str], bool],
        path_gone: Callable[[str], bool],
        cause: Cause | None,
    ) -> int:
        """Drop the pointers matched from each record, saving and announcing those changed.
        Returns how many were dropped."""
        dropped = 0
        by = describe(cause or user())
        for r in records:
            keys = [k for k in r.keys if not key_gone(k)]
            paths = [x for x in r.paths if not path_gone(x)]
            if len(keys) == len(r.keys) and len(paths) == len(r.paths):
                continue
            dropped += len(r.keys) - len(keys) + len(r.paths) - len(paths)
            self.projects.put(r.model_copy(update={"keys": keys, "paths": paths}))
            self._changed("projects", key=r.key, action="items", by=by)
        return dropped

    def _forget(self, *keys: str, prefix: str = "", cause: Cause | None = None) -> None:
        """Something deleted: its keys go from every project and collection
        (docs/library/projects.md#what-a-project-is). `prefix` takes every key starting so (a
        workflow's link keys, `lib:<id>:`)."""
        gone = set(keys)
        self._unpoint_in(
            self.projects.all().values(),
            lambda k: k in gone or bool(prefix and k.startswith(prefix)),
            lambda _: False,
            cause,
        )

    def _files_gone(self, *paths: Path, cause: Cause | None = None) -> None:
        """Files or folders deleted in JIG: their pointers go, and those inside a folder."""
        where = [os.path.normpath(p) for p in paths]
        self._unpoint_in(
            self.projects.all().values(),
            lambda _: False,
            lambda x: any(projects.inside(x, w) for w in where),
            cause,
        )

    def _files_moved(self, source: Path, target: Path, cause: Cause | None = None) -> None:
        """A file or folder moved or renamed in JIG: its pointers follow it."""
        by = describe(cause or user())
        src, dest = os.path.normpath(source), os.path.normpath(target)
        for r in self.projects.all().values():
            new = projects.with_move(r, src, dest)
            if new is not None:
                self.projects.put(new)
                self._changed("projects", key=new.key, action="items", by=by)
