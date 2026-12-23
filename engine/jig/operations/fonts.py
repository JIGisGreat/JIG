"""Fonts (docs/library/fonts.md): font files added, each to its family's font, listed, renamed,
described and filed, removed, and deleted. A theme names a font by its family's name; what names
it is found here for packages and for its users."""

from __future__ import annotations

import re
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from .. import fonts
from ..messages import Wrong
from ..names import unique_name
from .base import Cause, Invalid, NotFound, OperationsBase, _first_error, describe, user

# What a font has besides its files: its name and asset metadata.
META = ("name", "description", "catalogue", "tags", "author", "licence", "copyright", "preview")
_UNSAFE = re.compile(r"[^A-Za-z0-9 ._()+-]+")
# What a file's name can't start with (fonts.FILE_NAME), or end with.
_LEADING, _TRAILING = re.compile(r"^[^A-Za-z0-9]+"), re.compile(r"[ .-]+$")


def _file_name(name: str, taken: set[str]) -> str:
    """A file's name as a font's folder keeps it: what isn't safe made a hyphen, its start a
    letter or digit, one taken given a number."""
    path = Path(Path(name).name)
    stem = _TRAILING.sub("", _LEADING.sub("", _UNSAFE.sub("-", path.stem))[:80]) or "font"
    ext = path.suffix.lower()
    out, n = f"{stem}{ext}", 1
    while out in taken:
        n += 1
        out = f"{stem}-{n}{ext}"
    return out


class FontOps(OperationsBase):
    # ── Fonts (docs/library/fonts.md) ──────────────────────────────────────────

    def _font(self, ref: str) -> fonts.Font:
        f = self.fonts.get(str(ref or ""))
        if f is None:
            raise NotFound("no font {ref}", ref=repr(ref))
        return f

    def font_info(self, f: fonts.Font) -> dict[str, Any]:
        """A font as the editor and nodes see it: its key, and when it last changed."""
        updated = self.fonts.updated(f.id)
        return {
            **f.model_dump(mode="json", exclude={"format", "version"}),
            "key": f.key,
            "type": "font",
            "updated": datetime.fromtimestamp(updated, UTC).isoformat() if updated else None,
        }

    def list_fonts(self) -> list[dict[str, Any]]:
        """Every font, by name."""
        found = [self.font_info(f) for f, _ in self.fonts.list()]
        return sorted(found, key=lambda f: f["name"].lower())

    def font_assets(self) -> list[dict[str, Any]]:
        """Fonts as the asset library and the Resource Manager list them: always assets."""
        return [{**f, "asset": True} for f in self.list_fonts()]

    def get_font(self, ref: str) -> dict[str, Any]:
        return self.font_info(self._font(ref))

    def font_file(self, ref: str, name: str) -> Path:
        """One of a font's files, to serve."""
        f = self._font(ref)
        path = self.fonts.file(f.id, name) if any(x.file == name for x in f.files) else None
        if path is None:
            raise NotFound("{font} has no file {name}", font=f.name, name=repr(name))
        return path

    def _font_saved(self, f: fonts.Font, message: str, cause: Cause | None, action: str) -> None:
        self.fonts.put(f)
        self._done(message, cause, font={"key": f.key, "name": f.name})
        self._changed("fonts", key=f.key, action=action, by=describe(cause or user()))
        self._changed("assets")

    def _font_model(self, data: dict[str, Any]) -> fonts.Font:
        try:
            return fonts.Font.model_validate(data)
        except ValidationError as e:
            raise Invalid(_first_error(e)) from e

    def add_font(
        self,
        path: str,
        font: str = "",
        cause: Cause | None = None,
        *,
        catalogue: str | None = None,
        id: str = "",
    ) -> dict[str, Any]:
        """Add a font file (TTF, OTF, WOFF or WOFF2) on disk, as `add_font_bytes` adds one."""
        p = self.path(path)
        self._keep_out(cause, p)
        if not p.is_file():
            raise NotFound("There's no file at {value}", value=path)
        data = p.read_bytes()
        return self.add_font_bytes(data, p.name, font, cause, catalogue=catalogue, id=id)

    def add_font_bytes(
        self,
        data: bytes,
        file_name: str,
        font: str = "",
        cause: Cause | None = None,
        *,
        catalogue: str | None = None,
        id: str = "",
    ) -> dict[str, Any]:
        """Add a font file to `font` (a font's key), or else to the font of its family, made if
        there's none (or to the font `id`, made with that id if it isn't here, to make one again
        when its delete is undone), its author,
        licence and copyright from the file. A file of the same weight and style, or the same
        name, is replaced. The font, and the file's name in it as `added`."""
        try:
            face = fonts.read(data, file_name)
        except Wrong as e:
            raise Invalid(e.key, **e.values) from e
        if font.strip():
            f = self._font(font)
        elif id.strip():
            f = self.fonts.get(id.strip())
        else:
            same = face.family.lower()
            f = next((x for x, _ in self.fonts.list() if x.name.lower() == same), None)
        made = f is None
        if f is None:
            fid = id.strip() or uuid.uuid4().hex
            if catalogue:
                ref = catalogue
                catalogue = self._catalogues(lambda: self.library.catalogue(ref))["id"]
            f = self._font_model(
                {
                    "id": fid,
                    "name": face.family,
                    "catalogue": catalogue or None,
                    "author": face.author,
                    "licence": face.licence,
                    "copyright": face.copyright,
                }
            )
        wanted = Path(file_name).name
        gone = [
            x
            for x in f.files
            if (x.weight, x.style) == (face.weight, face.style) or x.file == wanted
        ]
        kept = [x for x in f.files if x not in gone]
        if len(kept) >= fonts.MAX_FILES:
            raise Invalid("a font has at most {n} files", n=fonts.MAX_FILES)
        name = _file_name(wanted, {x.file for x in kept})
        entry = fonts.FontFile(
            file=name, weight=face.weight, style=face.style, style_name=face.style_name
        )
        order = sorted(
            [*kept, entry], key=lambda x: (x.style != "normal", int(x.weight.split()[0]))
        )
        new = f.model_copy(update={"files": order})
        self.fonts.write_file(new.id, name, data)
        for x in gone:
            if x.file != name:
                self.fonts.remove_file(new.id, x.file)
        message = f"Added {face.style_name} to the font “{new.name}”"
        self._font_saved(new, message, cause, "created" if made else "updated")
        if made:
            self._join_made(cause, keys=[new.key])
        return {**self.font_info(new), "added": name}

    def update_font(
        self, ref: str, changes: dict[str, Any], cause: Cause | None = None
    ) -> dict[str, Any]:
        """Change a font's name (its family's, as themes name it), description, catalogue,
        tags, author, licence, copyright or preview."""
        f = self._font(ref)
        changes = dict(changes or {})
        unknown = set(changes) - set(META)
        if unknown:
            raise Invalid("a font has no {list}", list=", ".join(sorted(unknown)))
        if "name" in changes:
            text = fonts.family_name(str(changes["name"] or ""))
            if not text:
                raise Invalid("a font needs a name")
            others = {x.name for x, _ in self.fonts.list() if x.id != f.id}
            changes["name"] = unique_name(text, others)
        data = f.model_dump(mode="json")
        empty: dict[str, Any] = {"tags": [], "catalogue": None}
        for k, v in changes.items():
            data[k] = v if v is not None else empty.get(k, "")
        new = self._font_model(data)
        if new == f:
            return self.font_info(f)
        self._font_saved(new, f"Changed the font “{new.name}”", cause, "updated")
        return self.font_info(new)

    def remove_font_file(self, ref: str, name: str, cause: Cause | None = None) -> dict[str, Any]:
        """Remove one of a font's files; the font stays, to be given others."""
        f = self._font(ref)
        if not any(x.file == name for x in f.files):
            raise NotFound("{font} has no file {name}", font=f.name, name=repr(name))
        new = f.model_copy(update={"files": [x for x in f.files if x.file != name]})
        self.fonts.remove_file(f.id, name)
        self._font_saved(new, f"Removed {name} from the font “{f.name}”", cause, "updated")
        return self.font_info(new)

    def delete_font(self, ref: str, cause: Cause | None = None) -> str:
        """Delete a font and its files. Themes that name it fall back to the next of their
        names."""
        f = self._font(ref)
        self.fonts.delete(f.id)
        self._done(f"Deleted the font “{f.name}”", cause, font={"key": f.key, "name": f.name})
        self._changed("fonts", key=f.key, action="deleted", by=describe(cause or user()))
        self._changed("assets")
        self._forget(f.key, cause=cause)
        return f.key

    def fonts_named(self, doc: Any) -> set[str]:
        """The ids of the fonts a theme's document names in its font families."""
        tokens = doc.get("tokens") if isinstance(doc, dict) else None
        if not isinstance(tokens, dict):
            return set()
        names = {
            str(n).strip().lower()
            for k, v in tokens.items()
            if k.startswith("font-family-") and isinstance(v, list)
            for n in v
        }
        if not names:
            return set()
        return {f.id for f, _ in self.fonts.list() if f.name.lower() in names}
