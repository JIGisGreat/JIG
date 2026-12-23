"""Themes (docs/library/themes.md): listed, read, made, changed and deleted, the built-in ones
read-only. What a theme sets is checked as it's set (`themes.values`)."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from typing import Any

from pydantic import ValidationError

from .. import themes
from ..messages import Wrong
from ..names import clean_name, unique_name
from .base import Cause, Invalid, Locked, NotFound, OperationsBase, _first_error, describe, user

# What a theme has besides what it sets: its name and asset metadata.
META = ("name", "description", "catalogue", "tags", "author", "licence", "copyright", "preview")


def check_size(t: themes.Theme) -> None:
    """A theme no bigger than a theme holds, made here or imported."""
    if len(json.dumps(t.model_dump(mode="json"))) > themes.MAX_THEME_BYTES:
        raise Invalid("a theme holds at most {n} bytes", n=themes.MAX_THEME_BYTES)


class ThemeOps(OperationsBase):
    # ── Themes (docs/library/themes.md) ────────────────────────────────────────

    def _theme(self, ref: str) -> themes.Theme:
        t = self.themes.get(str(ref or ""))
        if t is None:
            raise NotFound("no theme {ref}", ref=repr(ref))
        return t

    def theme_info(self, t: themes.Theme) -> dict[str, Any]:
        """A theme as the editor and nodes see it: its key, whether it's built in, and when it
        last changed (a built-in one, never)."""
        updated = self.themes.updated(t.id)
        return {
            **t.model_dump(mode="json", exclude={"format", "version"}),
            "key": t.key,
            "type": "theme",
            "built_in": self.themes.is_built_in(t.id),
            "updated": datetime.fromtimestamp(updated, UTC).isoformat() if updated else None,
        }

    def list_themes(self) -> list[dict[str, Any]]:
        """Every theme, the built-in ones first, JIG Default the first of them, then the user's
        by name."""
        found = [self.theme_info(t) for t, _ in self.themes.list()]
        built_in = [t for t in found if t["built_in"]]
        own = sorted((t for t in found if not t["built_in"]), key=lambda t: t["name"].lower())
        return built_in + own

    def theme_assets(self) -> list[dict[str, Any]]:
        """Themes as the asset library and the Resource Manager list them: always assets."""
        return [{**t, "asset": True} for t in self.list_themes()]

    def get_theme(self, ref: str) -> dict[str, Any]:
        return self.theme_info(self._theme(ref))

    def _theme_writable(self, ref: str) -> themes.Theme:
        """A theme that can be changed: the built-in ones can't, by anyone."""
        t = self._theme(ref)
        if self.themes.is_built_in(t.id):
            raise Locked("“{name}” is built in: duplicate it to change it", name=t.name)
        return t

    def _theme_saved(
        self, t: themes.Theme, message: str, cause: Cause | None, action: str
    ) -> dict[str, Any]:
        check_size(t)
        self.themes.put(t)
        self._done(message, cause, theme={"key": t.key, "name": t.name})
        self._changed("themes", key=t.key, action=action, by=describe(cause or user()))
        self._changed("assets")
        return self.theme_info(t)

    def _theme_named(self, name: Any, but: str = "") -> str:
        """A theme's name, unique as Blender's are: a taken one gets ".001"."""
        text = clean_name(str(name or ""))
        if not text:
            raise Invalid("a theme needs a name")
        return unique_name(text, {t.name for t, _ in self.themes.list() if t.id != but})

    def _theme_changed(self, data: dict[str, Any], changes: dict[str, Any]) -> dict[str, Any]:
        """`data` with `changes` set over it: metadata as given, and each section's keys set,
        checked, or put back to JIG Default's with null."""
        unknown = set(changes) - {*META, *themes.SECTIONS}
        if unknown:
            raise Invalid("a theme has no {list}", list=", ".join(sorted(unknown)))
        try:
            for k in themes.SECTIONS:
                if k in changes:
                    data[k] = themes.merged(data.get(k) or {}, changes[k], k)
        except Wrong as e:
            raise Invalid(e.key, **e.values) from e
        for k in META:
            if k in changes:
                data[k] = changes[k]
        if data.get("tags") is None:
            data["tags"] = []
        for k in ("description", "author", "licence", "copyright", "preview"):
            data[k] = "" if data.get(k) is None else data[k]
        data["catalogue"] = data.get("catalogue") or None
        return data

    def _theme_model(self, data: dict[str, Any]) -> themes.Theme:
        try:
            return themes.Theme.model_validate(data)
        except ValidationError as e:
            raise Invalid(_first_error(e)) from e

    def create_theme(
        self, data: dict[str, Any] | None = None, cause: Cause | None = None
    ) -> dict[str, Any]:
        """A new theme: `from`, a theme's key to start from (Duplicate; JIG Default, which sets
        nothing, when empty), with what `data` gives over it (a name, its metadata, palettes,
        light, dark and tokens, each checked as Update Theme checks them; an `id`, to make one
        again when its delete is undone). Always an asset, it gets Preferences' asset defaults
        for what neither gives."""
        data = {k: v for k, v in (data or {}).items() if k not in ("format", "version", "key")}
        source = str(data.pop("from", "") or "").strip()
        tid = str(data.pop("id", "") or "") or uuid.uuid4().hex
        if self.themes.get(tid) is not None:
            raise Invalid("there's a theme {id} already", id=repr(tid))
        base: dict[str, Any] = {}
        if source:
            was = self._theme(source)
            base = was.model_dump(mode="json", exclude={"id", "format", "version"})
            # A copy of a built-in one is the user's, by its metadata too.
            if self.themes.is_built_in(was.id):
                base.update(author="", licence="", copyright="")
            if not str(data.get("name") or "").strip():
                data["name"] = was.name
        base.update(self._asset_defaults({k for k, v in base.items() if v}))
        doc = self._theme_changed({**base, "id": tid}, data)
        doc["name"] = self._theme_named(doc.get("name") or "Theme")
        t = self._theme_model(doc)
        done = self._theme_saved(t, f"Made the theme “{t.name}”", cause, "created")
        self._join_made(cause, keys=[t.key])
        return done

    def update_theme(
        self, ref: str, changes: dict[str, Any], cause: Cause | None = None
    ) -> dict[str, Any]:
        """Change a theme: its name, description, catalogue, tags, author, licence, copyright or
        preview, or what it sets: `palettes`, `light`, `dark` and `tokens`, each an object of
        the keys to set (docs/library/themes.md#what-a-theme-sets), a key's null putting it
        back to JIG Default's and the section's null every key. A value JIG can't read, or a
        key it doesn't know, is refused, naming it. A built-in theme can't be changed."""
        t = self._theme_writable(ref)
        changes = dict(changes or {})
        if "name" in changes and changes["name"] != t.name:
            changes["name"] = self._theme_named(changes["name"], but=t.id)
        data = self._theme_changed(t.model_dump(mode="json"), changes)
        new = self._theme_model(data)
        if new == t:
            return self.theme_info(t)  # nothing changed, so nothing is recorded
        return self._theme_saved(new, f"Changed the theme “{new.name}”", cause, "updated")

    def delete_theme(self, ref: str, cause: Cause | None = None) -> str:
        """Delete a theme; a built-in one can't be."""
        t = self._theme_writable(ref)
        self.themes.delete(t.id)
        self._done(f"Deleted the theme “{t.name}”", cause, theme={"key": t.key, "name": t.name})
        self._changed("themes", key=t.key, action="deleted", by=describe(cause or user()))
        self._changed("assets")
        self._forget(t.key, cause=cause)
        return t.key
