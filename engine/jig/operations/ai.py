"""Agents (docs/ai/agents/agents.md)."""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from pydantic import ValidationError

from .. import agents, prompts
from ..document import AGENT_SETTINGS, Asset, Workflow
from ..messages import Message
from ..names import named
from ..types import coerce

if TYPE_CHECKING:
    pass

from .base import (
    Cause,
    Invalid,
    NotFound,
    OperationsBase,
    _first_error,
    describe,
    user,
)
from .meta import own_meta


class AgentOps(OperationsBase):
    # ── Agents (docs/ai/agents/agents.md) ─────────────────────────────────────

    def _agent(self, ref: str) -> agents.Agent:
        a = self.agents.get(str(ref or ""))
        if a is None:
            raise NotFound("no agent {ref}", ref=repr(ref))
        return a

    def agent_info(
        self, a: agents.Agent, updated: float | None = None, base: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """An agent as the editor and nodes see it, with what its behaviour takes (`base`, when
        it's been worked out already)."""
        if updated is None:
            try:
                updated = self.agents._path(a.id).stat().st_mtime
            except OSError:
                updated = time.time()
        return {
            "key": a.key,
            "id": a.id,
            "type": "agent",
            "name": a.name,
            "behaviour": a.behaviour,
            "values": a.values,
            "prompt": a.prompt,
            "prompt_variables": a.prompt_variables,
            "tool_approval": a.tool_approval,
            "icon": a.icon,
            "icon_colour": a.icon_colour,
            "greeting": a.greeting,
            "voice": a.voice,
            "pinned": a.pinned,
            "avatar": a.avatar,
            "background": a.background,
            "background_dim": a.background_dim,
            "background_blur": a.background_blur,
            "properties": [p.model_dump(mode="json") for p in a.properties],
            "folder": str(self.agents.files(a.id)),
            **own_meta(a),
            "updated": datetime.fromtimestamp(updated, UTC).isoformat(),
            "base": self.target_info(a.behaviour) if base is None else base,
        }

    def list_agents(self) -> list[dict[str, Any]]:
        """Every agent, by name, each behaviour worked out once for all the agents on it."""
        bases: dict[str, dict[str, Any]] = {}
        found = []
        for a, t in self.agents.list():
            if a.behaviour not in bases:
                bases[a.behaviour] = self.target_info(a.behaviour)
            found.append(self.agent_info(a, t, bases[a.behaviour]))
        return sorted(found, key=lambda a: a["name"].lower())

    def agents_listed(self) -> dict[str, Any]:
        """The agents as the window lists them: each one's `base` only its behaviour's key, and
        what each behaviour takes once in `behaviours`, by key. Most agents share a behaviour,
        whose inputs and hints were nine tenths of the list: 200 agents were 723 KB (QA-158)."""
        found = self.list_agents()
        behaviours = {a["behaviour"]: a["base"] for a in found}
        for a in found:
            a["base"] = {"key": a["behaviour"]}
        return {"agents": found, "behaviours": behaviours}

    def get_agent(self, ref: str) -> dict[str, Any]:
        return self.agent_info(self._agent(ref))

    def _behaviour(self, key: str) -> None:
        """An agent's behaviour must be one: a workflow with usage Behaviour."""
        info = self.target_info(key)
        if info.get("missing"):
            why = Message.taken(info["missing"], info["missing_said"])
            raise Invalid("its behaviour can't be used: {missing}", missing=why)
        if info.get("usage") != "behaviour":
            raise Invalid(
                "“{name}” isn't a behaviour: set its usage to Behaviour in the node editor's "
                "sidebar",
                name=info["name"],
            )

    def _agent_saved(self, a: agents.Agent, message: str, cause: Cause | None, action: str):
        self.agents.put(a)
        self._done(message, cause, agent={"key": a.key, "name": a.name})
        self._changed("agents", key=a.key, action=action, by=describe(cause or user()))
        self._changed("assets")
        return self.agent_info(a)

    def create_agent(self, data: dict[str, Any], cause: Cause | None = None) -> dict[str, Any]:
        """A new agent. Its behaviour is the default one unless it names another."""
        data = {k: v for k, v in (data or {}).items() if k not in ("format", "version", "key")}
        named(data)
        if data.get("id") and self.agents.get(str(data["id"])) is not None:
            raise Invalid("there's an agent {id} already", id=repr(data["id"]))
        # An agent is an asset unless it says otherwise (docs/library/assets.md#kinds).
        data["asset"] = self._marked(None, data.get("asset", True))
        if data.get("prompt"):
            data["prompt"] = self._prompt(str(data["prompt"])).key
        if data.get("prompt_variables"):
            data["prompt_variables"] = self._prompt_variables(
                data.get("prompt"), {}, data["prompt_variables"]
            )
        try:
            a = agents.Agent.model_validate(data)
        except ValidationError as e:
            raise Invalid(_first_error(e)) from e
        self._behaviour(a.behaviour)
        a = self.capped_agent(a, None)
        done = self._agent_saved(a, f"Made the agent “{a.name}”", cause, "created")
        self._join_made(cause, keys=[a.key])
        return done

    def update_agent(
        self, ref: str, changes: dict[str, Any], cause: Cause | None = None
    ) -> dict[str, Any]:
        """Change an agent's name, behaviour, values (merged: a null value removes one), prompt
        (a prompt asset as its System Prompt, or null for the one in its values), its prompt's
        variables (`prompt_variables`, by name or id, merged: a null value goes back to the
        prompt's default), tool approval,
        icon and its colour (`icon_colour`: primary, accent, #rrggbb, or null for the text's),
        greeting, voice (one of Speak Text's, empty for Phonon's default), whether it's pinned
        in Chats, notes (`properties`), asset metadata,
        which of the pictures in its folder it shows (`avatar`, `background`: a file name there,
        or null; new pictures come through `set_agent_picture`), or how its chat background is
        shown (`background_dim`, 0–100 %, and `background_blur`, 0–40 px)."""
        a = self._agent(ref)
        data = a.model_dump(mode="json")
        changes = named(dict(changes or {}), a.name)
        if "values" in changes:
            values = dict(data["values"])
            for k, v in (changes.pop("values") or {}).items():
                if v is None:
                    values.pop(k, None)
                else:
                    values[k] = v
            data["values"] = values
        if "asset" in changes:
            data["asset"] = self._marked(data["asset"], changes.pop("asset"))
        meta = {k: changes.pop(k) for k in list(changes) if k in Asset.model_fields}
        for k in ("description", "catalogue"):
            if k in meta:
                data[k] = meta.pop(k)
        if meta and data["asset"] is not None:
            data["asset"] = {**data["asset"], **meta}
        for k in ("icon", "icon_colour"):
            if k in changes and not changes[k]:
                changes[k] = None
        for k in (
            "name",
            "behaviour",
            "icon",
            "icon_colour",
            "greeting",
            "voice",
            "pinned",
            "description",
            "catalogue",
            "properties",
            "tool_approval",
            "background_dim",
            "background_blur",
        ):
            if k in changes:
                data[k] = changes.pop(k)
        if "prompt" in changes:
            ref = changes.pop("prompt")
            data["prompt"] = self._prompt(str(ref)).key if ref else None
        if "prompt_variables" in changes:
            data["prompt_variables"] = self._prompt_variables(
                data["prompt"], data["prompt_variables"], changes.pop("prompt_variables")
            )
        for k in agents.PICTURES:
            if k in changes:
                name = changes.pop(k) or None
                if name and self.agents.picture(a.id, str(name)) is None:
                    raise Invalid(
                        "“{name}” has no picture {picture}", name=a.name, picture=repr(name)
                    )
                data[k] = name
        try:
            new = agents.Agent.model_validate(data)
        except ValidationError as e:
            raise Invalid(_first_error(e)) from e
        new = self.capped_agent(new, a)  # a model's change asks at least once per chat
        if new == a:
            return self.agent_info(a)  # nothing changed, so nothing is recorded
        if new.behaviour != a.behaviour:
            self._behaviour(new.behaviour)
        return self._agent_saved(new, f"Changed the agent “{new.name}”", cause, "updated")

    def _prompt_variables(
        self, prompt: str | None, kept: dict[str, Any], changes: Any
    ) -> dict[str, Any]:
        """An agent's prompt variables with `changes` merged in: each named by its variable's
        name or id in the agent's prompt, kept by id and as the variable's type. A value that's
        null or what the prompt fills in anyway (its default, else its type's empty value) isn't
        kept, so the variable follows the prompt."""
        if not isinstance(changes, dict):
            raise Invalid("prompt_variables must be an object of variable name → value")
        if not changes:
            return kept
        if not prompt:
            raise Invalid("only a prompt asset as the System Prompt has variables")
        p = self._prompt(prompt)
        out = dict(kept)
        for k, value in changes.items():
            v = next((v for v in p.variables if k in (v.id, v.name)), None)
            if v is None:
                raise Invalid("the prompt “{name}” has no variable {key}", name=p.name, key=repr(k))
            if value is None:
                out.pop(v.id, None)
                continue
            value = coerce(value, v.type)
            if value == (prompts.EMPTY.get(v.type) if v.default is None else v.default):
                out.pop(v.id, None)
            else:
                out[v.id] = value
        return out

    def delete_agent(self, ref: str, cause: Cause | None = None) -> str:
        """Delete an agent. Its chats stay, and say it's missing."""
        a = self._agent(ref)
        self.agents.delete(a.id)
        self._done(f"Deleted the agent “{a.name}”", cause, agent={"key": a.key, "name": a.name})
        self._changed("agents", key=a.key, action="deleted", by=describe(cause or user()))
        self._changed("assets")
        self._forget(a.key, cause=cause)
        return a.key

    def set_agent_picture(
        self,
        ref: str,
        slot: str,
        path: str | None,
        cause: Cause | None = None,
        shown: dict[str, int] | None = None,
    ) -> dict[str, Any]:
        """Copy a picture, a file or an image reference (a resource's), into the agent's folder and
        show it as its `avatar` or its chats' `background` (docs/editors/agents.md#body); no path
        removes it. A background can come
        with how it's shown (`shown`: `dim` and `blur`)."""
        a = self._agent(ref)
        if slot not in agents.PICTURES:
            raise Invalid(
                "an agent has no picture {slot}: {list}",
                slot=repr(slot),
                list=" or ".join(agents.PICTURES),
            )
        name = None
        if path:
            with self._fs():
                source = self.image_file(path, cause=cause)
                name = self.agents.add_picture(a.id, slot, source)
        changes: dict[str, Any] = {slot: name}
        if slot == "background":
            changes |= {f"background_{k}": v for k, v in (shown or {}).items()}
        return self.update_agent(a.key, changes, cause)

    def agent_picture(self, ref: str, name: str) -> Path:
        """Where one of an agent's pictures is, to show it."""
        path = self.agents.picture(agents.agent_id(ref), name)
        if path is None:
            raise NotFound("no picture {name}", name=repr(name))
        return path

    def agent_size(self, ref: str) -> dict[str, Any]:
        """What an agent sends its model with every call, before the conversation: its system
        prompt, its tools' schemas and its skills' list, in characters and roughly in tokens
        (docs/editors/agents.md#sidebar-n)."""
        a = self._agent(ref)
        try:
            values = self.agent_values(a)
        except Invalid:  # its prompt is gone, or can't be filled: nothing is sent
            values = {**a.values, "agent_system": ""}
        system = str(values.get("agent_system") or "")
        toolbox = [t for t in self.resolve_tools(values.get("agent_tools")) if t.available]
        known = self.resolve_skills(values.get("agent_skills"))
        skills = ""
        if known:
            skills = agents.skills_prompt(known) + json.dumps(agents.load_skill_schema(known))
        parts = {
            "system": len(system),
            "tools": sum(len(json.dumps(t.schema())) for t in toolbox),
            "skills": len(skills),
        }
        chars = sum(parts.values())
        return {
            "key": a.key,
            "model": str(values.get("agent_model") or ""),
            "chars": parts,
            "tools": len(toolbox),
            "skills": len(known),
            # About four characters a token, for English and JSON alike.
            "tokens": round(chars / 4),
        }

    def agent_assets(self) -> list[dict[str, Any]]:
        """Agents as the asset library lists them."""
        out = []
        for a, t in self.agents.list():
            out.append(
                {
                    "key": a.key,
                    "type": "agent",
                    "name": a.name,
                    "icon": a.icon,
                    "icon_colour": a.icon_colour,
                    "behaviour": a.behaviour,
                    **own_meta(a),
                    "updated": datetime.fromtimestamp(t, UTC).isoformat(),
                }
            )
        return out

    def agent_inputs(self, a: agents.Agent) -> tuple[Workflow, dict[str, Any]]:
        """An agent's behaviour, ready to run, and its values for the behaviour's inputs: the
        values of inputs it no longer has are left out (docs/ai/agents/agents.md)."""
        try:
            wf = self.runnable(a.behaviour)
        except (NotFound, Invalid) as e:
            raise Invalid("“{name}” can't run: {error}", name=a.name, error=e) from e
        root = wf.groups[wf.root]
        if root.usage != "behaviour":
            raise Invalid(
                "“{name}” can't run: “{workflow}” isn't a behaviour", name=a.name, workflow=wf.name
            )
        ids = {s.id for s in root.interface.inputs}
        defaults = {s.id: s.default for s in root.interface.inputs}
        return wf, {k: v for k, v in self.agent_values(a, defaults).items() if k in ids}

    def agent_values(
        self, a: agents.Agent, defaults: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """An agent's values as its behaviour is given them: its prompt asset filled in as its
        System Prompt with its variables, if it has one (5927), and its tool approval for the
        tools set to Default (a996), the behaviour's own (`defaults`) when it sets none."""
        values = dict(a.values)
        if a.prompt:
            try:
                values["agent_system"] = self.fill_prompt(a.prompt, a.prompt_variables)
            except NotFound as e:
                raise Invalid("“{name}” can't run: its system prompt is gone", name=a.name) from e
            except Invalid as e:
                raise Invalid("“{name}” can't run: {error}", name=a.name, error=e) from e
        # Its profile's options give the settings the agent hasn't set itself, which would
        # otherwise reach the Agent node at its defaults and win over the profile's
        # (docs/ai/models/nodes.md#model-profiles).
        theirs, _ = self.profile_options(
            values.get("agent_profile", ""), self._for_model(values.get("agent_model") or "")
        )
        for sid, option in AGENT_SETTINGS.items():
            if sid not in values and option in theirs:
                values[sid] = theirs[option]
        tools = values.get("agent_tools", (defaults or {}).get("agent_tools"))
        if a.tool_approval != "default" and tools:
            values["agent_tools"] = [
                {**e, "approval": a.tool_approval}
                if isinstance(e, dict) and e.get("approval", "default") == "default"
                else e
                for e in tools
            ]
        return values
