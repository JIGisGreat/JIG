"""Prompts (docs/ai/prompts.md)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from .. import prompts
from ..names import set_name, unique_name

if TYPE_CHECKING:
    pass

from .base import (
    Cause,
    Invalid,
    NotFound,
    OperationsBase,
    describe,
    user,
)


class PromptOps(OperationsBase):
    # ── Prompts (docs/ai/prompts.md) ───────────────────────────────────

    def prompt_assets(self) -> list[dict[str, Any]]:
        """Every prompt with its metadata, its variables and, for the node editor, the
        interface its linked group has."""
        out = [self._prompt_asset(p) for p in self.prompts.list()]
        return sorted(out, key=lambda p: p["name"].lower())

    @staticmethod
    def _prompt_asset(p: prompts.Prompt) -> dict[str, Any]:
        meta = p.meta
        return {
            "key": p.key,
            "type": "prompt",
            "name": p.name,
            "description": p.description,
            "catalogue": meta.get("catalogue") or None,
            "tags": [str(t) for t in meta["tags"]] if isinstance(meta.get("tags"), list) else [],
            "author": str(meta.get("author") or ""),
            "licence": str(meta.get("licence") or ""),
            "copyright": str(meta.get("copyright") or ""),
            "preview": str(meta.get("preview") or ""),
            "path": str(p.path),
            "variables": [v.info() for v in p.variables],
            "interface": prompts.interface(p).model_dump(mode="json"),
            "icon": prompts.ICON,
            "problem": p.problem,
            "updated": datetime.fromtimestamp(p.updated, UTC).isoformat(),
        }

    def _prompt(self, ref: str) -> prompts.Prompt:
        p = self.prompts.get(ref)
        if p is None:
            raise NotFound("no prompt {ref}", ref=repr(ref.strip()))
        return p

    def _prompt_fields(self, changes: dict[str, Any], was: str | None = None) -> dict[str, Any]:
        allowed = {
            "name",
            "description",
            "catalogue",
            "tags",
            "author",
            "licence",
            "copyright",
            "preview",
            "variables",
            "template",
        }
        unknown = set(changes) - allowed
        if unknown:
            raise Invalid("a prompt has no {list}", list=", ".join(sorted(unknown)))
        out = dict(changes)
        if "name" in out:
            out["name"] = set_name(out["name"], was)
            if not out["name"].strip():
                raise Invalid("a prompt needs a name")
        if out.get("variables") is not None:
            try:
                out["variables"] = prompts.check_variables(out["variables"])
            except ValueError as e:
                raise Invalid(str(e)) from e
        if out.get("tags") is not None:
            if not isinstance(out["tags"], list):
                raise Invalid("tags must be a list")
            out["tags"] = [str(t).strip() for t in out["tags"] if str(t).strip()]
        if out.get("catalogue"):
            out["catalogue"] = self._catalogues(lambda: self.library.catalogue(out["catalogue"]))[
                "id"
            ]
        return out

    def create_prompt(
        self,
        name: str,
        template: str = "",
        description: str = "",
        variables: list[Any] | None = None,
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """A new prompt file, named by a new id. Its name is unique: a taken one gets ".001"."""
        fields = self._prompt_fields(
            {"name": name, "description": description, "variables": variables or []}
        )
        fields["name"] = unique_name(fields["name"], {p.name for p in self.prompts.list()})
        # Always an asset, so it gets the defaults (docs/library/assets.md#defaults).
        fields |= self._asset_defaults(fields)
        try:
            p = self.prompts.create(prompts.new_id(), fields, template)
        except (ValueError, OSError) as e:
            raise Invalid(str(e)) from e
        self._done(f"Made the prompt “{p.name}”", cause, prompt={"key": p.key})
        self._prompt_changed(p.key, "created", cause)
        self._join_made(cause, keys=[p.key])
        return self._prompt_asset(p)

    def get_prompt(self, ref: str) -> dict[str, Any]:
        """A prompt with its template, the workflows and agents that use it and its size
        (docs/editors/prompts.md)."""
        p = self._prompt(ref)
        info = self._prompt_asset(p)
        used_by = []
        for w in self.store.list():
            wf = self.library.load(w["id"])
            if wf is not None and p.key in wf.groups:
                used_by.append({"kind": "workflow", "id": wf.id, "name": wf.name})
        for a, _ in self.agents.list():
            if a.prompt == p.key:
                used_by.append({"kind": "agent", "id": a.key, "name": a.name})
        return {
            **info,
            "template": p.template,
            "used_by": used_by,
            # About four characters a token, before its variables are filled in.
            "tokens": round(len(p.template) / 4),
        }

    def update_prompt(self, ref: str, changes: dict[str, Any], cause: Cause | None = None) -> dict:
        """Change a prompt's name, description, catalogue, tags, author, licence, copyright or
        variables (its file's front matter; None removes a field), or its template (the rest of
        it). A name another prompt has gets ".001"."""
        p = self._prompt(ref)
        fields = self._prompt_fields(changes, p.name)
        if "name" in fields and fields["name"] != p.name:
            others = {x.name for x in self.prompts.list() if x.id != p.id}
            fields["name"] = unique_name(fields["name"], others)
        try:
            done = self.prompts.update(p.id, fields)
        except (ValueError, OSError) as e:
            raise Invalid(str(e)) from e
        self._done(f"Changed the prompt “{done.name}”", cause, prompt={"key": done.key})
        self._prompt_changed(done.key, "saved", cause)
        return self._prompt_asset(done)

    def delete_prompt(self, ref: str, cause: Cause | None = None) -> str:
        """Delete a prompt's file. Workflows that link it keep its sockets, as for any missing
        linked group."""
        p = self._prompt(ref)
        self.prompts.delete(p.id)
        self._done(f"Deleted the prompt “{p.name}”", cause, prompt={"key": p.key})
        self._prompt_changed(p.key, "deleted", cause)
        self._forget(p.key, cause=cause)
        return p.key

    def fill_prompt(self, ref: str, values: dict[str, Any] | None = None) -> str:
        """A prompt's template filled in with `values` (by variable name), the rest from their
        defaults."""
        try:
            return prompts.fill(self._prompt(ref), values or {})
        except (ValueError, KeyError, IndexError) as e:
            raise Invalid(str(e)) from e

    def _prompt_changed(self, key: str, action: str, cause: Cause | None) -> None:
        self._changed("assets")
        # Workflows that link it follow, as they follow a saved workflow they link.
        self._changed("prompt", key=key, action=action, by=describe(cause or user()))
