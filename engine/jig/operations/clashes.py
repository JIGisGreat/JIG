"""What in a package is here already: clashes, what's here as it is (review Q4), and what in it
can act (docs/library/sharing/importing.md, #trust-at-import)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from .. import sharing
from ..automations import Automation, sentence, summary
from ..document import Workflow
from ..messages import sent
from .base import OperationsBase

Key = tuple[str, str]


class ClashOps(OperationsBase):
    # What can act, for `sharing.acting` (docs/library/sharing/importing.md#trust-at-import).
    def _side_effects(self, node_type: str) -> str | None:
        spec = self.registry.nodes.get(node_type) if self.registry else None
        return spec.side_effects if spec else None

    def _label(self, node_type: str) -> str:
        spec = self.registry.nodes.get(node_type) if self.registry else None
        return spec.label if spec else node_type

    @staticmethod
    def _trigger(doc: dict[str, Any]) -> tuple[str, Any]:
        try:
            words = summary(Automation.model_validate(doc))
        except ValueError:
            return "", None
        return sentence(words), sent(words)

    def _here(
        self, kind: str, pid: str, listed: dict[str, dict[str, Any]] | None = None
    ) -> dict[str, Any] | None:
        """What's here with this id, for a clash: its name, and whether it's locked. `listed`
        is the workflows here by id, listed once for many (`_here_index`)."""
        listed = listed if listed is not None else self._here_index()
        if kind == "workflows":
            wf = listed.get(f"workflows/{pid}")
            return {"name": wf["name"], "locked": bool(wf.get("locked"))} if wf else None
        if kind == "tasks":
            # An empty one too, the Inbox above all: replaced unasked, Remove would delete it.
            lst = self.tasks.lists.get(pid)
            return {"name": lst.name} if lst else None
        if kind == "automations":
            a = self.automations.get(pid)
            return {"name": a.name} if a else None
        try:
            got = self._package_doc(kind, pid)
        except (ValueError, OSError):
            return None
        return {"name": self._summary(kind, pid, got[0])["name"]} if got else None

    def _here_index(self) -> dict[str, dict[str, Any]]:
        """The workflows here, by "<kind>/<id>": listed once, not per thing."""
        return {f"workflows/{w['id']}": w for w in self.store.list()}

    def _unchanged(
        self, kind: str, pid: str, doc: Any, found: Mapping[str, Any], listed: dict[str, Any]
    ) -> bool:
        """Whether a thing in a package is here already as it is, its files too (Q4)."""
        try:
            got = self._package_doc(kind, pid)
        except (ValueError, OSError):
            return False
        if got is None or not sharing.unchanged(kind, pid, got[0], doc):
            return False
        own = f"{kind}/{pid}/"
        theirs = sorted(p for p in found if p.startswith(own))
        if theirs != sorted(got[1]):
            return False
        try:
            return all(sharing.same_file(found, p, got[1][p]) for p in theirs)
        except OSError:
            return False

    async def _clashes(
        self, c: dict[str, Any], found: Mapping[str, Any]
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """What in a package is here already: the clashes, and what's here as it is (no clash,
        and not written). Chats are counted as one clash, and the database is one when tables
        it fills have records here."""
        out, same = [], []
        listed = self._here_index()
        for kind in sharing.DOCUMENT_KINDS:
            for pid, doc in c[kind].items():
                if here := self._here(kind, pid, listed):
                    entry = {"kind": sharing.SINGULAR[kind], "id": pid, **here}
                    unchanged = self._unchanged(kind, pid, doc, found, listed)
                    (same if unchanged else out).append(entry)
        if c["chats"]:
            ids = [str(x.get("id")) for x in c["chats"].get("chats") or []]
            with self._db():
                n = sum([1 for cid in ids if await self.chats.exists(cid)])
            if n:
                out.append({"kind": "chat", "id": "*", "name": f"{n} chat{'s' if n != 1 else ''}"})
        if n := self._projects_here(c["projects"]):
            out.append(
                {"kind": "project", "id": "*", "name": f"{n} project{'s' if n != 1 else ''}"}
            )
        if n := self._calendars_here(c["calendars"]):
            out.append(
                {"kind": "calendar", "id": "*", "name": f"{n} calendar{'s' if n != 1 else ''}"}
            )
        if n := self._address_books_here(c["contacts"]):
            name = f"{n} address book{'s' if n != 1 else ''}"
            out.append({"kind": "address book", "id": "*", "name": name})
        if c["database"]:
            with self._db():
                here = {t["name"]: t["count"] for t in await self.database.tables()}
            for t in c["database"].get("tables") or []:
                if here.get(t):
                    out.append({"kind": "database", "id": t, "name": f"the table “{t}”"})
        return out, same

    # ── What here runs what's written (docs/library/sharing/importing.md#trust-at-import) ──

    def _acting(
        self,
        contents: Mapping[str, Any],
        files: Iterable[str],
        moved: Mapping[str, str] | None = None,
    ) -> list[dict[str, Any]]:
        """What in a package can act (`sharing.acting`), a linked workflow and a placed widget
        from here too; `moved`, where its scripts' folders go (`_placed_scripts`)."""
        effects, label, trigger = self._side_effects, self._label, self._trigger
        return sharing.acting(contents, files, effects, label, trigger, self._here_doc, moved)

    def _here_doc(self, kind: str, pid: str) -> Any:
        """A document here, as a package carries it, or None."""
        try:
            got = self._package_doc(kind, pid)
        except (ValueError, OSError):
            return None
        return got[0] if got else None

    def _here_docs(self, skip: set[Key] | frozenset[Key] = frozenset()) -> dict[Key, Any]:
        """Every document here but `skip`, by (kind, id), as a package carries it."""
        out: dict[Key, Any] = {}
        for kind in sharing.DOCUMENT_KINDS:
            for pid in self._package_ids(kind):
                if (kind, pid) not in skip and (got := self._package_doc(kind, pid)):
                    out[(kind, pid)] = got[0]
        return out

    def _filed(self, catalogues: list[dict[str, Any]], written: Mapping[Key, Any]) -> sharing.Filed:
        """The workflows written that a catalogue entry here takes in, by the catalogues they're
        filed in, once the package's `catalogues` are merged."""
        ids, cats, _ = self.library.planned_catalogues(catalogues)
        into: dict[str, set[Key]] = {}
        for (kind, pid), doc in written.items():
            doc = doc.dump() if isinstance(doc, Workflow) else doc
            if kind != "workflows" or not isinstance(doc, dict):
                continue
            for g in (doc.get("groups") or {}).values():
                asset = g.get("asset") if isinstance(g, dict) and not g.get("link") else None
                if isinstance(asset, dict) and isinstance(cat := asset.get("catalogue"), str):
                    into.setdefault(ids.get(cat) or cat, set()).add((kind, pid))
        known: dict[tuple[str, bool], set[Key]] = {}

        def filed(ref: str, children: bool) -> set[Key]:
            if (ref, children) not in known:
                found = self.library.catalogue_ids(ref, children, cats) if into else set()
                known[(ref, children)] = set().union(*(into.get(i, set()) for i in found))
            return known[(ref, children)]

        return filed

    def _onto_here(
        self,
        catalogues: list[dict[str, Any]],
        written: Mapping[Key, tuple[Any, bool]],
        *,
        automations: bool = True,
        approvals: bool = True,
        held: set[str] | None = None,
    ) -> tuple[list[dict[str, Any]], list[tuple[str, str, Any]]]:
        """What here runs what an import writes (`written`: each thing by where it's written, and
        whether it replaces one), and what's done about it (`sharing.onto`): listed, each with
        what it reaches (`uses`) and whether only replacing makes it so (`replace_only`); and
        the documents changed, to save. A locked workflow is listed and left (`locked`), as is one
        `held`: open with unsaved changes, for a run's import."""
        docs = {k: d for k, (d, _) in written.items()}
        here = self._here_docs(set(written))
        filed = self._filed(catalogues, docs)
        users = sharing.reach(here, written, filed)
        reached = set(written) | {k for k in users if k[0] in sharing.RUNNERS}
        locked = {w["id"] for w in self.store.list() if w.get("locked")}
        items: list[dict[str, Any]] = []
        changed: list[tuple[str, str, Any]] = []
        for (kind, pid), uses in sorted(users.items()):
            was = here[(kind, pid)]
            doc, info = sharing.onto(
                kind, was, reached, filed, self._label, automations=automations, approvals=approvals
            )
            if not info:
                continue
            item = {"kind": sharing.SINGULAR[kind], "id": pid, **info}
            item["name"] = self._summary(kind, pid, was)["name"]
            item["uses"] = sorted(self._summary(k, i, docs[(k, i)])["name"] for k, i in uses)
            item["replace_only"] = all(written[t][1] for t in uses)
            if kind == "workflows" and pid in locked:
                item["locked"] = True
            elif kind == "workflows" and pid in (held or set()):
                pass  # left as it is, which the user's save would replace
            elif doc != was:
                changed.append((kind, pid, doc))
            items.append(item)
        return items, changed

    def _write_here(self, kind: str, pid: str, doc: Any) -> None:
        """Save a thing here that `_onto_here` changed, as it saves one imported."""
        self._write_imported(kind, pid, self._prepared(kind, pid, doc, None), {}, pid)

    def _here_running(
        self, c: dict[str, Any], clashes: list[dict[str, Any]], same: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        """What here runs what a package would write, for the Import dialog: everything in it but
        what's here as it is, each marked as replacing when it clashes."""
        plural = {v: k for k, v in sharing.SINGULAR.items()}
        kept = {(plural[x["kind"]], x["id"]) for x in same}
        clash = {(plural[x["kind"]], x["id"]) for x in clashes}
        written = {
            (kind, pid): (doc, (kind, pid) in clash)
            for kind in sharing.DOCUMENT_KINDS
            for pid, doc in c[kind].items()
            if (kind, pid) not in kept
        }
        return self._onto_here(c["catalogues"], written)[0]
