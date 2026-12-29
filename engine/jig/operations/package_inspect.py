"""Inspecting a package: what it holds, before anything is imported
(docs/library/sharing/README.md)."""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from .. import agents, prompts, sharing
from ..automations import Automation
from ..library import link_key
from ..messages import reason, said_of
from .base import OperationsBase, _first_error


class PackageInspectOps(OperationsBase):
    def _summary(self, kind: str, pid: str, doc: Any) -> dict[str, Any]:
        """What a package says about one thing in it: its name and details."""
        meta: dict[str, Any] = {}
        name, description = pid, ""
        if isinstance(doc, str):
            meta = (prompts.parse(doc) if kind == "prompts" else agents.parse_skill(doc))[0]
            name, description = str(meta.get("name") or pid), str(meta.get("description") or "")
        elif isinstance(doc, dict):
            name, description = str(doc.get("name") or pid), str(doc.get("description") or "")
            # A theme and a font keep their asset's details beside their name; the rest, in `asset`.
            meta = doc if kind in ("themes", "fonts") else doc.get("asset") or {}
            if kind == "workflows":
                root = (doc.get("groups") or {}).get(doc.get("root") or "root") or {}
                meta = root.get("asset") or {}
                description = str(meta.get("description") or doc.get("description") or "")
        key = sharing.PREFIXES.get(kind, "") + pid if kind in sharing.PREFIXES else ""
        if kind == "automations":
            key = sharing.AUTOMATION_PREFIX + pid
        if kind == "workflows" and isinstance(doc, dict):
            key = link_key(pid, doc.get("root") or "root")
        out = {
            "kind": sharing.SINGULAR[kind],
            "id": pid,
            "key": key,
            "name": name,
            "description": description,
            "author": str(meta.get("author") or ""),
            "licence": str(meta.get(agents.SKILL_LICENCE if kind == "skills" else "licence") or ""),
        }
        if isinstance(doc, dict) and doc.get("icon"):
            out["icon"] = doc["icon"]
        return out

    def _readable(self, c: dict[str, Any], acts: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """`acts`, with each automation Import would refuse the package over saying why
        (`unreadable`): read as Import reads it, so it's known before."""
        for a in acts:
            if a["kind"] != "automations":
                continue
            try:
                Automation.model_validate({**c["automations"][a["id"]], "id": a["id"]})
            except (ValueError, TypeError) as e:  # a ValidationError is a ValueError
                why = _first_error(e) if isinstance(e, ValidationError) else reason(e)
                a |= {"unreadable": str(why), "unreadable_said": said_of(why)}
        return acts

    async def inspect_package(self, source: Any, expected: str = "") -> dict[str, Any]:
        """What a JIG file holds, before anything is imported (docs/library/sharing/README.md):
        its kind, name and description, its fingerprint, each thing in it with its details (and
        which the author picked, in a shared package), what else it carries, what can act and
        what here runs what it writes, and what's here already. `source` is an opened file
        (`open_package`), or its contents as JSON. With `expected`, a fingerprint the sender
        gave, whether it's this file's (`compared`, as `compare_fingerprint` answers; "" without
        one or a fingerprint)."""
        opened = self._opened(source)
        c, found, fmt, pkg = opened.contents, opened.files, opened.format, opened.meta
        picked = {str(k) for k in pkg.get("items") or []}
        # Automations by name: their ids, a file's order, say nothing.
        named = sorted(
            c["automations"].items(),
            key=lambda x: str(self._summary("automations", *x)["name"]).casefold(),
        )
        c = {**c, "automations": dict(named)}
        things = []
        for kind in sharing.DOCUMENT_KINDS:
            for pid, doc in c[kind].items():
                s = self._summary(kind, pid, doc)
                s["picked"] = s["key"] in picked or any(
                    kind == "workflows" and k.startswith(f"lib:{pid}:") for k in picked
                )
                things.append(s)
        chats = c["chats"] or {}
        db = c["database"] or {}
        c, moved = self._placed_scripts(c, found)  # where its scripts would go
        clashes, same = await self._clashes(c, found)
        single = next((t for t in things), None) if not pkg else None
        return {
            "format": fmt,
            "kind": str(pkg.get("kind") or ""),
            "name": str(pkg.get("name") or (single["name"] if single else "")),
            "description": str(pkg.get("description") or ""),
            "jig": str(pkg.get("jig") or ""),
            # When what it carries last changed; a JSON package has when it was made.
            "updated": pkg.get("updated") or pkg.get("created"),
            "fingerprint": opened.fingerprint,
            "items": things,
            "catalogues": len(c["catalogues"]),
            "chats": len(chats.get("chats") or []),
            "folders": len(chats.get("folders") or []),
            "database": list(db.get("tables") or []),
            "layout": bool(c["layout"]),
            "projects": len(c["projects"] or {}),
            "calendars": len(c["calendars"] or {}),
            "address_books": len(c["contacts"] or {}),
            "contacts": sum(
                len(x.get("contacts") or [])
                for x in (c["contacts"] or {}).values()
                if isinstance(x, dict)
            ),
            "events": sum(
                len(x.get("events") or [])
                for x in (c["calendars"] or {}).values()
                if isinstance(x, dict)
            ),
            "files": len(found),
            "size": sum(sharing.file_size(found, p) for p in found),
            "backgrounds": sum(1 for p in found if sharing.is_background(p)),
            "images": sum(1 for p in found if p.startswith(sharing.IMAGES) and p.endswith(".webp")),
            "conflicts": clashes,
            "unchanged": same,
            # An automation whose trigger reads the user's data arrives off, and what it reads.
            "acts": [
                {**a, "arrives_off": True, "reads": took}
                if a["kind"] == "automations"
                and (took := sharing.reads(c["automations"].get(a["id"])))
                else a
                for a in self._readable(c, self._acting(c, found, moved))
            ],
            "left_out": sharing.left_out(pkg),  # to type here (#secrets)
            "not_carried": sharing.not_carried(pkg),  # #scripts-carried
            "here": self._here_running(c, clashes, same),
            "compared": self.compare_fingerprint(expected, opened.fingerprint),
            # Who signed it, and whether they're trusted (#signing).
            "signature": self._package_signature(opened),
            # Its author's version, and whether it updates an import (#authors-versions).
            "package": sharing.release_of(pkg),
            "update": await self._update_inspected(opened, clashes),
        }

    @staticmethod
    def compare_fingerprint(expected: str, fingerprint: str | None) -> str:
        """Whether a fingerprint the sender gave is a file's
        (docs/library/sharing/signing.md#fingerprints): `match`, `different` or `invalid`; "" when
        nothing was given, or the file has none (its contents were sent as JSON)."""
        if not expected.strip() or not fingerprint:
            return ""
        return sharing.compare_fingerprint(expected, fingerprint)
