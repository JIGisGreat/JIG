"""Asset libraries (docs/library/assets.md#asset-libraries): the folders of assets set in
Preferences, and Essentials, listed, browsed and appended from. What's in them is never changed:
a workflow or a prompt is linked by its library key (`library.Library.resolve`), and anything is
appended, copied into this install as an import is (`append_asset`)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .. import agents, prompts, sharing
from ..asset_libraries import (
    PREFIX,
    LibraryError,
    Location,
    Shelf,
    Shelves,
    library_key,
    parse_library_key,
)
from .base import Cause, Invalid, NotFound, OperationsBase
from .errors import UntrustedLibrary

# What a library's assets of each kind are called, as `list_assets` gives `type`.
TYPE = {
    "workflows": "workflow",
    "prompts": "prompt",
    "skills": "skill",
    "agents": "agent",
    "layouts": "layout",
    "dashboards": "dashboard",
    "workspaces": "workspace",
}


def _meta(meta: dict[str, Any], licence: str = "licence") -> dict[str, Any]:
    tags = meta.get("tags")
    return {
        "catalogue": meta.get("catalogue") or None,
        "tags": [str(t) for t in tags] if isinstance(tags, list) else [],
        "author": str(meta.get("author") or ""),
        "licence": str(meta.get(licence) or ""),
        "copyright": str(meta.get("copyright") or ""),
        "preview": str(meta.get("preview") or ""),
    }


def _packages_in(where: Path) -> list[Path]:
    """The packages a library is or holds: the file it is, or its folder's `.jig` files."""
    if where.is_file():
        return [where]
    return sorted(where.glob("*.jig")) if where.is_dir() else []


def _with_parents(shelf: Shelf, ids: set[str]) -> list[dict[str, Any]]:
    """A library's catalogues with these ids, with their parents, as an import takes them."""
    by_id = {c.get("id"): c for c in shelf.catalogues if isinstance(c, dict)}
    by_path = {c.get("path"): c for c in by_id.values()}
    out: dict[str, dict[str, Any]] = {}
    for cid in ids:
        cat = by_id.get(cid)
        parts = str(cat.get("path") or "").split("/") if cat else []
        for i in range(1, len(parts) + 1):
            if parent := by_path.get("/".join(parts[:i])):
                out[parent["id"]] = {"id": parent["id"], "path": parent["path"]}
    return sorted(out.values(), key=lambda c: c["path"])


class AssetLibraryOps(OperationsBase):
    @property
    def _shelves(self) -> Shelves:
        shelves = self.library.shelves
        assert isinstance(shelves, Shelves)
        return shelves

    # ── The locations ─────────────────────────────────────────────────────────

    def list_asset_libraries(self) -> list[dict[str, Any]]:
        """Each library: its id, name, path, whether it's Essentials (`builtin`), the packages
        the user allowed (`allowed`, fingerprints), whether it's there, what couldn't be read in
        it (`problems`, and `held`, packages not read for their signature), and how many assets
        it has."""
        out = []
        for loc in self._shelves.locations():
            shelf = self._shelves.shelf(loc.id)
            out.append(
                {
                    **loc.__dict__,
                    "found": Path(loc.path).exists(),
                    "problems": shelf.problems if shelf else [],
                    # The packages in it that aren't read, and why: each one's signature.
                    "held": shelf.held if shelf else [],
                    "count": len(self._library_assets(loc, shelf)),
                }
            )
        return out

    def add_asset_library(
        self, name: str, path: Any, cause: Cause | None = None, allow_untrusted: bool = False
    ) -> dict[str, Any]:
        """A folder of assets, or a package, as a library. Its id is made from its name. Its
        packages must be signed by a trusted signer unless `allow_untrusted`
        (`_library_signed`)."""
        where = self.path(path)
        if not where.exists():
            raise NotFound("there's nothing at {path}", path=repr(str(where)))
        allowed = self._library_signed(where, allow_untrusted)
        try:
            made = self._shelves.add(name, str(where), allowed)
        except LibraryError as e:
            raise Invalid(str(e)) from e
        self._done(f"Added the asset library “{made.name}”", cause, path=made.path)
        self._changed("libraries")
        return made.__dict__

    def change_asset_library(
        self,
        lid: str,
        name: str | None = None,
        path: Any = None,
        cause: Cause | None = None,
        allow_untrusted: bool = False,
    ) -> dict[str, Any]:
        """A library renamed, or pointed at another folder or package (or the same one again,
        which is how the user allows a package that isn't read), whose packages are checked as
        adding checks them. A path that isn't there is refused, as adding refuses one."""
        where = str(self.path(path)) if path not in (None, "") else None
        allowed = None
        if where is not None:
            if not Path(where).exists():
                raise NotFound("there's nothing at {path}", path=repr(where))
            allowed = self._library_signed(Path(where), allow_untrusted)
        try:
            made = self._shelves.change(lid, name, where, allowed)
        except LibraryError as e:
            raise (NotFound if "no asset library" in str(e) else Invalid)(str(e)) from e
        self._done(f"Changed the asset library “{made.name}”", cause)
        self._changed("libraries")
        return made.__dict__

    def remove_asset_library(self, lid: str, cause: Cause | None = None) -> dict[str, Any]:
        """Stop offering a library's assets; the folder stays. Links to them go missing until
        it's added again with the same id."""
        try:
            gone = self._shelves.remove(lid)
        except LibraryError as e:
            raise (NotFound if "no asset library" in str(e) else Invalid)(str(e)) from e
        self._done(f"Removed the asset library “{gone.name}”", cause)
        self._changed("libraries")
        return gone.__dict__

    def _library_signed(self, where: Path, allow_untrusted: bool) -> tuple[str, ...]:
        """Refuse a library whose packages a trusted signer didn't sign
        (docs/library/assets.md#asset-libraries): its workflows run as they are, linked without
        an import, so they're held to what Import File takes. A broken signature is always
        refused; unsigned or unknown ones only with `allow_untrusted`, which Preferences sends
        once the user has said so and the nodes never do (an UntrustedLibrary, naming each).
        The fingerprints of those allowed, kept with the library so the shelf reads them until
        they're replaced (`_shelf_vet`). Each is read once, into a private copy, so what's
        checked is what's fingerprinted. A file that isn't a package is left to the library's
        problems, as before."""
        untrusted = []
        for p in _packages_in(where):
            copy, fingerprint = None, ""
            try:
                copy, fingerprint = sharing.private_copy(p, self._uploads)
                with sharing.open_file(copy, p.name, fingerprint) as pkg:
                    sig = self._package_signature(pkg)
            except (sharing.PackageError, ValueError, OSError):
                continue
            finally:
                if copy is not None:
                    copy.unlink(missing_ok=True)
            if sig["state"] == "broken":
                raise Invalid(
                    "The signature of {name} is broken, so the library isn't added: {why}",
                    name=p.name,
                    why=sig["why"],
                )
            if sig["state"] != "trusted":
                untrusted.append({"file": p.name, "signature": sig, "fingerprint": fingerprint})
        if not untrusted:
            return ()
        if allow_untrusted:
            return tuple(u["fingerprint"] for u in untrusted)
        raise UntrustedLibrary(
            "Not every package in it is signed by a trusted signer ({names}), and a library's "
            "workflows run as they are: add it from Preferences › Save & Load › Asset "
            "Libraries, which asks first and can trust their signer",
            [{"file": u["file"], "signature": u["signature"]} for u in untrusted],
            names=", ".join(u["file"] for u in untrusted),
        )

    def _shelf_vet(self, loc: Location, pkg: sharing.Package) -> dict[str, Any] | None:
        """Whether a library's package is read, each time the library is read
        (`library_shelf.Vet`): None when a trusted signer signed it, or it's one the user
        allowed as it is, by its fingerprint; else its signature, why it isn't. A broken
        signature is never read. Its signature is checked once per fingerprint
        (`_signed_by`); whether its key is trusted, every time."""
        sig = self._package_signature(pkg)
        if sig["state"] == "trusted":
            return None
        if sig["state"] != "broken" and pkg.fingerprint and pkg.fingerprint in loc.allowed:
            return None
        return sig

    # ── What they hold ────────────────────────────────────────────────────────

    def library_assets(self, lid: str = "") -> list[dict[str, Any]]:
        """The assets in one library (`lid`), or in all of them, each with `library` and its
        catalogue's path there (`catalogue_path`), since the library's catalogues aren't this
        install's."""
        out: list[dict[str, Any]] = []
        for loc in self._shelves.locations():
            if not lid or loc.id == lid:
                out += self._library_assets(loc)
        if lid and not any(x.id == lid for x in self._shelves.locations()):
            raise NotFound("no asset library {lid}", lid=repr(lid))
        return sorted(out, key=lambda a: a["name"].lower())

    def _library_assets(self, loc: Location, shelf: Shelf | None = None) -> list[dict[str, Any]]:
        shelf = shelf or self._shelves.shelf(loc.id)
        if shelf is None:
            return []
        if shelf.listed is None:
            shelf.listed = self._listing(loc, shelf)
        return [dict(a) for a in shelf.listed]

    def _listing(self, loc: Location, shelf: Shelf) -> list[dict[str, Any]]:
        paths = {c.get("id"): c.get("path") for c in shelf.catalogues if isinstance(c, dict)}
        out: list[dict[str, Any]] = []
        for kind in PREFIX:
            for pid in shelf.contents.get(kind, {}):
                for a in self._shelf_assets(loc, shelf, kind, pid):
                    a.update(library=loc.id, id=pid, type=a.get("type") or TYPE[kind])
                    a["catalogue_path"] = paths.get(a.get("catalogue")) or ""
                    out.append(a)
        return out

    def _shelf_assets(self, loc: Location, shelf: Shelf, kind: str, pid: str) -> list[dict]:
        doc = shelf.contents[kind][pid]
        if kind == "workflows":
            wf = shelf.workflow(pid)
            if wf is None:
                return []
            return [
                {
                    "key": library_key(kind, loc.id, pid, gid),
                    "type": "workflow",
                    "name": wf.name if gid == wf.root else g.name,
                    "workflow": {"id": pid, "name": wf.name},
                    "group": gid,
                    "root": gid == wf.root,
                    "usage": g.usage,
                    "interface": g.interface.model_dump(mode="json"),
                    **g.asset.model_dump(mode="json"),
                }
                for gid, g in wf.groups.items()
                if g.asset is not None and g.link is None
            ]
        key = library_key(kind, loc.id, pid)
        where = shelf.origin.get((kind, pid))
        if kind == "prompts" and isinstance(doc, str) and where:
            p = prompts.prompt_of(doc, where)
            return [
                {
                    "key": key,
                    "name": p.name,
                    "description": p.description,
                    **_meta(p.meta),
                    "variables": [v.info() for v in p.variables],
                    "interface": prompts.interface(p).model_dump(mode="json"),
                    "icon": prompts.ICON,
                }
            ]
        if kind == "skills" and isinstance(doc, str) and where:
            s = agents.skill_of(doc, where)
            meta = _meta(s.meta, agents.SKILL_LICENCE)
            return [{"key": key, "name": s.name, "description": s.description, **meta}]
        if not isinstance(doc, dict) or not doc.get("asset"):
            return []  # Only assets are offered.
        asset = doc["asset"] if isinstance(doc["asset"], dict) else {}
        return [
            {
                "key": key,
                "name": str(doc.get("name") or pid),
                "description": str(doc.get("description") or ""),
                "icon": str(doc.get("icon") or ""),
                **_meta({**asset, "catalogue": doc.get("catalogue")}),
                # A canvas is a workspace too, told apart for the Resource Manager's listing.
                **({"canvas": "canvas" in doc} if kind == "workspaces" else {}),
            }
        ]

    def library_preview(self, lid: str, name: str) -> bytes:
        """A preview picture an asset in a library names."""
        shelf = self._shelves.shelf(lid)
        path = f"{sharing.PREVIEWS}{name}"
        if shelf is None or "/" in name or path not in shelf.files:
            raise NotFound("no preview {name}", name=repr(name))
        return shelf.read(path)

    # ── Append ────────────────────────────────────────────────────────────────

    async def append_asset(self, key: str, cause: Cause | None = None) -> dict[str, Any]:
        """Copy an asset from a library into this install, with what it uses there, as Blender's
        Append: an import that keeps both where an id is taken, and reuses what's here already as
        it is. Returns its key here and what was imported."""
        got, here = await self._append([key], cause)
        return {"key": here[0], "imported": got["imported"]}

    async def _append(
        self, keys: list[str], cause: Cause | None = None
    ) -> tuple[dict[str, Any], list[str]]:
        """Append several assets of one library together, as one import, so what they share
        arrives once and each names the same copy (a site's starter templates and the site
        template they're drawn in). Returns the import's outcome and each one's key here."""
        refs: list[tuple[str, str, str, str]] = []
        for key in keys:
            ref = parse_library_key(key.strip())
            if ref is None:
                raise Invalid("{key} isn't an asset library's key", key=repr(key))
            refs.append(ref)
        lid = refs[0][1]
        shelf = self._shelves.shelf(lid)
        for kind, other, pid, _ in refs:
            if other != lid:
                raise Invalid("appended together, assets are of one library")
            if shelf is None or pid not in shelf.contents.get(kind, {}):
                raise NotFound(
                    "no {kind} {pid} in the asset library {lid}",
                    kind=TYPE[kind],
                    pid=repr(pid),
                    lid=repr(lid),
                )
        assert shelf is not None
        c = sharing.empty_contents()
        found: dict[str, sharing.Source] = {}
        cats: set[str] = set()
        stack = [(kind, pid) for kind, _, pid, _ in reversed(refs)]
        while stack:
            k, i = stack.pop()
            if k not in c or i in c[k] or i not in shelf.contents.get(k, {}):
                continue
            doc = shelf.contents[k][i]
            c[k][i] = doc
            cats |= sharing.catalogues_in(k, doc)
            for path in shelf.files:
                if path.startswith(f"{k}/{i}/"):
                    found[path] = shelf.read(path)
            stack.extend(sorted(sharing.references(doc)))
            if k == "workspaces":
                stack.extend(sorted(sharing.workspace_workflows(doc)))
        text = json.dumps({k: c[k] for k in PREFIX})
        for path in shelf.files:
            name = path.removeprefix(sharing.PREVIEWS)
            if path.startswith(sharing.PREVIEWS) and name in text:
                found[path] = shelf.read(path)
        c["catalogues"] = _with_parents(shelf, cats)
        meta = {"kind": "", "name": refs[0][2], "updated": datetime.now(UTC).isoformat()}
        pkg = sharing.Package(sharing.PACKAGE, meta, c, found)
        # A library's assets are linked from as they are; appending copies one the same way.
        got = await self.import_package(
            pkg, "keep_both", cause, record=False, done="Appended", allow_untrusted=True
        )
        here = []
        for kind, _, pid, gid in refs:
            new = got["renamed"].get(kind, {}).get(pid, pid)
            here.append(
                f"lib:{new}:{gid}" if kind == "workflows" else f"{sharing.PREFIXES[kind]}{new}"
            )
        return got, here
