"""Skills (docs/ai/skills/README.md)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from .. import agents
from ..messages import Message
from ..names import unique_name

if TYPE_CHECKING:
    from ..context import NodeContext

from .base import (
    Cause,
    Invalid,
    NotFound,
    OperationsBase,
)


def skill_fields(fields: dict[str, Any]) -> dict[str, Any]:
    """Asset fields as a SKILL.md's front matter has them: its licence is Agent Skills' own
    `license` field (agentskills.io), so it keeps that spelling."""
    if "licence" not in fields:
        return fields
    out = {k: v for k, v in fields.items() if k != "licence"}
    out[agents.SKILL_LICENCE] = fields["licence"]
    return out


class SkillOps(OperationsBase):
    # ── Skills (docs/ai/skills/README.md) ─────────────────────────────────────

    def skill_assets(self) -> list[dict[str, Any]]:
        return sorted(
            (self._skill_asset(s) for s in self.skills.list()), key=lambda s: s["name"].lower()
        )

    @staticmethod
    def _skill_asset(s: agents.Skill) -> dict[str, Any]:
        meta = s.meta
        return {
            "key": s.key,
            "type": "skill",
            "name": s.name,
            "description": s.description,
            "catalogue": meta.get("catalogue") or None,
            "tags": meta.get("tags") if isinstance(meta.get("tags"), list) else [],
            "author": str(meta.get("author") or ""),
            "licence": str(meta.get(agents.SKILL_LICENCE) or ""),
            "copyright": str(meta.get("copyright") or ""),
            "preview": str(meta.get("preview") or ""),
            "path": str(s.path),
            "tools": s.tools,
            "updated": datetime.fromtimestamp(s.updated, UTC).isoformat(),
        }

    def resolve_skills(self, value: Any) -> list[agents.Skill]:
        """A `skills` value's skills, each once."""
        found: dict[str, agents.Skill] = {}
        all_skills = None
        for e in agents.skill_entries(value):
            if e["kind"] == "skill":
                s = self.skills.get(e["ref"])
                if s is not None:
                    found.setdefault(s.id, s)
                continue
            ids = self.library.catalogue_ids(e["ref"], e["children"])
            if not ids:
                continue
            all_skills = all_skills if all_skills is not None else self.skills.list()
            for s in all_skills:
                if s.meta.get("catalogue") in ids:
                    found.setdefault(s.id, s)
        return list(found.values())

    def _load_skill(
        self,
        tools: list[agents.Tool],
        args: dict[str, Any],
        ctx: NodeContext,
        call: str,
        skills: list[agents.Skill],
    ) -> dict[str, Any]:
        """`load_skill`: the skill's instructions, and the tools it lends for the rest of the turn
        as `lent` (docs/ai/skills/how-skills-work.md#skills-as-helpers)."""
        wanted = str(args.get("name") or "")
        skill = next((s for s in skills if s.name == wanted), None)
        lent = self.lent_tools(skill, tools, ctx) if skill else []
        missing = Message("There's no skill called {name}.", name=repr(wanted))
        content = skill.instructions if skill else str(missing)
        if lent:
            names = ", ".join(t.name for t in lent)
            content += f"\n\nLoading it gave you these tools for now: {names}."
        ctx.event(
            "tool_call",
            call=call,
            tool=agents.LOAD_SKILL,
            label=f"Load skill {wanted}",
            label_said=Message("Load skill {name}", name=wanted).said(),
            kind="skill",
            arguments=args,
            side_effects=[],
        )
        with_tools = f", with {len(lent)} tool{'s' if len(lent) != 1 else ''}" if lent else ""
        ctx.event(
            "tool_result",
            call=call,
            ok=bool(skill),
            duration_ms=0,
            **(
                {"result": f"Loaded {wanted}{with_tools}"}
                if skill
                else {"error": content, "error_said": missing.said()}
            ),
        )
        return {
            "call": call,
            "tool": agents.LOAD_SKILL,
            "label": f"Skill {wanted}",
            "ok": bool(skill),
            "arguments": args,
            "content": content,
            "lent": lent,
        }

    def lent_tools(
        self, skill: agents.Skill, offered: list[agents.Tool], ctx: NodeContext
    ) -> list[agents.Tool]:
        """The tools a loaded skill lends that the agent isn't offered already, named apart from
        those; one that can't be used is left out, and said."""
        have = {t.key for t in offered}
        taken = {t.name for t in offered} | {agents.LOAD_SKILL}
        lent = []
        for t in self.resolve_tools(skill.tools):
            if not t.available:
                ctx.log(f"{skill.name}'s “{t.label}” can't be used as a tool: {t.why}", "warning")
            elif t.key not in have:
                t.name = agents.unique(t.name or agents.snake(t.label), taken)
                t.lent_by = skill.name
                have.add(t.key)
                lent.append(t)
        return lent

    def create_skill(
        self,
        name: str,
        description: str = "",
        instructions: str = "",
        cause: Cause | None = None,
    ) -> dict[str, Any]:
        """A new skill folder with its SKILL.md, named by a new id. Its name is unique: a taken
        one gets ".001"."""
        name = name.strip()
        if not name:
            raise Invalid("a skill needs a name")
        # Names are unique, as Blender's: a taken one gets ".001".
        name = unique_name(name, {s.name for s in self.skills.list()})
        try:
            # Always an asset, so it gets the defaults (docs/library/assets.md#defaults).
            skill = self.skills.create(
                uuid.uuid4().hex,
                name,
                description,
                instructions,
                skill_fields(self._asset_defaults()),
            )
        except ValueError as e:
            raise Invalid(str(e)) from e
        self._done(f"Made the skill “{name}”", cause, skill={"key": skill.key})
        self._changed("assets")
        self._join_made(cause, keys=[skill.key])
        return self._skill_asset(skill)

    def get_skill(self, ref: str) -> dict[str, Any]:
        """A skill with its instructions, its other files, the agents that use it and its size
        (docs/editors/skills.md)."""
        s = self.skills.get(ref)
        if s is None:
            raise NotFound("no skill {ref}", ref=repr(ref))
        info = self._skill_asset(s)
        used_by = []
        for a, _ in self.agents.list():
            if any(k.id == s.id for k in self.resolve_skills(a.values.get("agent_skills"))):
                used_by.append({"key": a.key, "name": a.name})
        return {
            **info,
            "instructions": s.instructions,
            "folder": str(s.path.parent),
            "files": self.skills.files(s.id),
            "used_by": used_by,
            # Loading it sends its instructions to the model: about four characters a token.
            "tokens": round(len(s.instructions) / 4),
        }

    def update_skill(self, ref: str, changes: dict[str, Any], cause: Cause | None = None) -> dict:
        """Change a skill's name, description, catalogue, tags, author, licence, copyright or
        tools (its SKILL.md's front matter), or its instructions (the rest of it). A name another
        skill has gets ".001"."""
        s = self.skills.get(ref)
        if s is None:
            raise NotFound("no skill {ref}", ref=repr(ref))
        allowed = {
            "name",
            "description",
            "catalogue",
            "tags",
            "author",
            "licence",
            "copyright",
            "preview",
            "tools",
            "instructions",
        }
        unknown = set(changes) - allowed
        if unknown:
            raise Invalid("a skill has no {list}", list=", ".join(sorted(unknown)))
        if "name" in changes:
            name = str(changes["name"] or "").strip()
            if not name:
                raise Invalid("a skill needs a name")
            others = {x.name for x in self.skills.list() if x.id != s.id}
            changes = {**changes, "name": unique_name(name, others)}
        if changes.get("tools") is not None:
            # A `tools` value's entries, listed as briefly as each allows.
            given = self.capped_skill_tools(s.tools, agents.entries(changes["tools"]))
            dumped = [e.model_dump(mode="json", exclude_defaults=True) for e in given]
            changes = {**changes, "tools": agents.tool_items(dumped)}
        try:
            done = self.skills.update(s.id, skill_fields(changes))
        except (ValueError, OSError) as e:
            raise Invalid(str(e)) from e
        self._done(f"Changed the skill “{done.name}”", cause, skill={"key": done.key})
        self._changed("assets")
        return self._skill_asset(done)

    def delete_skill(self, ref: str, cause: Cause | None = None) -> str:
        s = self.skills.get(ref)
        if s is None:
            raise NotFound("no skill {ref}", ref=repr(ref))
        self.skills.delete(s.id)
        self._done(f"Deleted the skill “{s.name}”", cause, skill={"key": s.key})
        self._changed("assets")
        self._forget(s.key, cause=cause)
        return s.key
