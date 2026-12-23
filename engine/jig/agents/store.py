"""Agents: an agent asset, a behaviour by link key and the values of its inputs, and the store
that keeps them in `data/agents/` (docs/ai/agents/agents.md)."""

from __future__ import annotations

import shutil
import uuid
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator

from ..document import THEME_COLOUR, Asset
from ..storage import (
    ID_PATTERN,
    copy_picture,
    picture_in,
    read_json,
    sweep_pictures,
    write_json,
)

if TYPE_CHECKING:
    pass


AGENT_FORMAT = "jig.agent"
AGENT_PREFIX = "agent:"
# The behaviour JIG ships (docs/library/sharing/defaults.md), preselected for new
# agents.
DEFAULT_BEHAVIOUR = "lib:default-behaviour:root"


# ── Agents ────────────────────────────────────────────────────────────────────

# Its pictures, files in the agent's own folder (`data/agents/<id>/`).
PICTURES = ("avatar", "background")


class Property(BaseModel):
    """One of an agent's notes, as Blender's custom properties: anything the user keeps with it
    (docs/editors/agents.md#body). Agents don't read them."""

    name: str = "Property"
    type: Literal["text", "number", "link"] = "text"
    value: str | float = ""


class Agent(BaseModel):
    """A configured agent: its behaviour and the values of that behaviour's inputs, by interface
    socket id (`agent_model`, `agent_system`, `agent_tools`, `agent_skills` and the behaviour's
    own Group Input sockets), and how it's shown."""

    format: Literal["jig.agent"] = AGENT_FORMAT
    version: Literal[3] = 3
    id: str = Field(default_factory=lambda: uuid.uuid4().hex)
    name: str = "Agent"
    # What it's for: shown in lists, and what another agent reads when it's offered as a tool.
    description: str = ""
    # The catalogue it's filed in, asset or not (docs/library/assets.md#catalogues).
    catalogue: str | None = None
    behaviour: str = DEFAULT_BEHAVIOUR
    values: dict[str, Any] = Field(default_factory=dict)
    # A prompt asset, by key, whose text is its System Prompt in place of the one written in
    # `values` (kept for going back); None for that one.
    prompt: str | None = None
    # Its prompt's variables set here, by variable id; the rest take the prompt's defaults. Kept
    # when the prompt changes, so a value comes back with its variable.
    prompt_variables: dict[str, Any] = Field(default_factory=dict)
    # How its tools set to Default ask before a call with side effects (a996): default
    # (Preferences' setting), ask, once (per chat) or never. Each tool can still set its own.
    tool_approval: Literal["default", "ask", "once", "never"] = "default"
    # An Iconify name, shown beside its name and its replies.
    icon: str | None = None
    # Its icon's colour: the theme's primary or accent, or hex; None for the text's.
    icon_colour: str | None = Field(default=None, pattern=THEME_COLOUR)
    # Opens a new chat with it.
    greeting: str = ""
    # The voice its replies are read aloud in (docs/editors/chat/composer.md#reading-aloud): one of
    # Speak Text's, by key; empty for Phonon's default.
    voice: str = ""
    # Shown at the top of the Chats list, to start a chat with it in a click.
    pinned: bool = False
    # Its pictures: file names in its folder, shown for it and behind its chats.
    avatar: str | None = None
    background: str | None = None
    # How its chat background is shown, as an area's background is: how far it fades into the
    # editor's colour (half unless set) and how much it's blurred, in pixels.
    background_dim: int = Field(default=50, ge=0, le=100)
    background_blur: int = Field(default=0, ge=0, le=40)
    # The user's notes on it: text, numbers, links (docs/editors/agents.md#body). Agents don't
    # read them.
    properties: list[Property] = Field(default_factory=list)
    # The rest of the asset metadata (tags, author, licence, copyright) while it's an asset,
    # offered as a tool to other agents (docs/library/assets.md#kinds); None when it isn't. Its
    # description and catalogue are the agent's own, above.
    asset: Asset | None = Field(default_factory=Asset)

    @model_validator(mode="before")
    @classmethod
    def _older_versions(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        # Version 1 kept the description and catalogue in the asset metadata, and was always an
        # asset.
        if data.get("version", 1) == 1:
            data = dict(data, version=2)
            asset = dict(data.get("asset") or {})
            data.setdefault("description", asset.pop("description", "") or "")
            data.setdefault("catalogue", asset.pop("catalogue", None))
            data["asset"] = asset
        # Version 2 called its behaviour its workflow, and the shipped one was `default-agent`.
        if data.get("version") == 2:
            data = dict(data, version=3)
            if "workflow" in data:
                data.setdefault("behaviour", data.pop("workflow"))
            if data.get("behaviour") == "lib:default-agent:root":
                data["behaviour"] = DEFAULT_BEHAVIOUR
        return data

    @model_validator(mode="after")
    def _own_fields(self) -> Agent:
        if self.asset is not None and (self.asset.description or self.asset.catalogue):
            self.asset = self.asset.model_copy(update={"description": "", "catalogue": None})
        return self

    @field_validator("id")
    @classmethod
    def _id(cls, v: str) -> str:
        if not ID_PATTERN.fullmatch(v):
            raise ValueError(f"invalid agent id {v!r}")
        return v

    @field_validator("voice")
    @classmethod
    def _voice(cls, v: str) -> str:
        # Here, as the runtime's package imports what imports the agents.
        from ..runtimes.pytorch import voices

        if v and v not in voices.IDS:
            raise ValueError(
                f"Voice is one of Phonon's ({', '.join(list(voices.IDS)[:5])}…), not {v!r}"
            )
        return v

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        return v.strip() or "Agent"

    @field_validator("avatar", "background")
    @classmethod
    def _picture(cls, v: str | None) -> str | None:
        # A file name in its folder, never a path.
        if v and (v != Path(v).name or v.startswith(".")):
            raise ValueError(f"invalid picture {v!r}")
        return v or None

    @property
    def key(self) -> str:
        return f"{AGENT_PREFIX}{self.id}"


def agent_id(key: str) -> str:
    """The id an agent key (`agent:<id>`) or a bare id names."""
    return key.strip().removeprefix(AGENT_PREFIX)


class AgentStore:
    """Agents, one file each in `data/agents/`, and a folder each beside it for their pictures
    (`data/agents/<id>/`). A deleted agent's folder is kept in `.deleted/` until the engine
    restarts, so undoing the delete brings its pictures back; undo doesn't outlive the editor's
    session either (docs/editors/window/saving-and-undo.md#undo)."""

    def __init__(self, folder: Path):
        self.folder = folder

    def _path(self, aid: str) -> Path:
        if not ID_PATTERN.fullmatch(aid):
            raise ValueError(f"invalid agent id {aid!r}")
        return self.folder / f"{aid}.json"

    def files(self, aid: str) -> Path:
        """The agent's own folder, for its pictures."""
        return self._path(agent_id(aid)).with_suffix("")

    def _deleted(self, aid: str) -> Path:
        return self.folder / ".deleted" / aid

    def list(self) -> list[tuple[Agent, float]]:
        """Every readable agent, with when its file last changed."""
        out = []
        if not self.folder.is_dir():
            return out
        for path in sorted(self.folder.glob("*.json")):
            try:
                out.append((Agent.model_validate(read_json(path)), path.stat().st_mtime))
            except (ValidationError, OSError):
                continue
        return out

    def get(self, aid: str) -> Agent | None:
        try:
            path = self._path(agent_id(aid))
        except ValueError:
            return None
        if not path.is_file():
            return None
        try:
            return Agent.model_validate(read_json(path))
        except ValidationError:
            return None

    def put(self, agent: Agent) -> None:
        path = self._path(agent.id)
        # Made again after a delete (its undo): its pictures come back.
        kept = self._deleted(agent.id)
        if not path.exists() and kept.is_dir() and not self.files(agent.id).exists():
            kept.rename(self.files(agent.id))
        write_json(path, agent.model_dump(mode="json"))

    def delete(self, aid: str) -> bool:
        aid = agent_id(aid)
        path = self._path(aid)
        if not path.is_file():
            return False
        path.unlink()
        own = self.files(aid)
        if own.is_dir():
            kept = self._deleted(aid)
            shutil.rmtree(kept, ignore_errors=True)
            kept.parent.mkdir(parents=True, exist_ok=True)
            own.rename(kept)
        return True

    def add_picture(self, aid: str, slot: str, source: Path) -> str:
        """Copy a picture into the agent's folder; returns its file name. Named by its content,
        so replacing it keeps the old one for undo until `sweep`."""
        if slot not in PICTURES:
            raise ValueError(f"an agent has no picture {slot!r}")
        return copy_picture(self.files(aid), slot, source)

    def picture(self, aid: str, name: str) -> Path | None:
        return picture_in(self.files(aid), name)

    def sweep(self) -> None:
        """At start-up: forget deleted agents' folders and pictures no agent shows any more,
        which were kept only so undo could bring them back."""
        shutil.rmtree(self.folder / ".deleted", ignore_errors=True)
        for agent, _ in self.list():
            sweep_pictures(self.files(agent.id), PICTURES, {agent.avatar, agent.background})


# ── Tool entries and tools ────────────────────────────────────────────────────
